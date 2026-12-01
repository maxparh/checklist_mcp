"""Measure complete JSON-RPC response lines over a persistent stdio connection."""

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4


def measure(process, repeats, history_cycles):
    sequence = 0
    records = {}

    def exchange(method, params, *, notification=False):
        nonlocal sequence
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            sequence += 1
            message["id"] = sequence
        start = perf_counter_ns()
        process.stdin.write(json.dumps(message).encode() + b"\n")
        process.stdin.flush()
        if notification:
            return None
        line = process.stdout.readline()
        elapsed = (perf_counter_ns() - start) / 1_000_000
        response = json.loads(line)
        assert response["id"] == sequence and "error" not in response, response
        return response["result"], len(line), elapsed

    initialized, _, _ = exchange(
        "initialize",
        {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "checklist-benchmark", "version": "1"},
        },
    )
    exchange("notifications/initialized", {}, notification=True)

    def call(tool, arguments, tasks, events, scenario, *, record=True):
        result, size, elapsed = exchange(
            "tools/call", {"name": "checklist_" + tool, "arguments": arguments}
        )
        assert not result.get("isError"), result
        text = result["content"][0]["text"]
        if record:
            key = (scenario, tool, tasks, events)
            records.setdefault(key, []).append(
                (size, len(text.encode("utf-8")), elapsed)
            )
        return json.loads(text)

    project_revision = 0
    for tasks in (1, 199):
        plan = [
            {
                "ref": f"task{i}",
                "title": f"Task {i}",
                "required": i == 0,
                "acceptance_criteria": ["Verified"],
            }
            for i in range(tasks)
        ]
        for _ in range(repeats):
            initialized_state = call(
                "llm",
                {
                    "action": "init",
                    "goal": "Measure response size and latency",
                    "plan": plan,
                    "expect_revision": project_revision,
                    "request_id": str(uuid4()),
                },
                0,
                0,
                str(tasks),
            )
            checklist_id = initialized_state["state"]["checklist_id"]
            revision = 1
            project_revision += 1
            target = {"checklist_id": checklist_id}

            def invoke(tool, count, **arguments):
                # This closure is called synchronously within this iteration.
                return call(tool, target | arguments, count, revision, str(tasks))  # noqa: B023

            def mutate(tool, count, **arguments):
                nonlocal revision
                result = invoke(
                    tool,
                    count,
                    request_id=str(uuid4()),
                    expect_revision=revision,
                    **arguments,
                )
                revision = result["state"]["revision"]

            if tasks > 1:
                for _ in range(history_cycles):
                    for action in ("block", "reopen"):
                        result = call(
                            "update",
                            target
                            | {
                                "action": action,
                                "task_id": "T-002",
                                "reason": "Extend benchmark history",
                                "expect_revision": revision,
                                "request_id": str(uuid4()),
                            },
                            tasks,
                            revision,
                            str(tasks),
                            record=False,
                        )
                        revision = result["state"]["revision"]
            invoke("get", tasks, view="tasks")
            next_task = invoke("next", tasks, max_tasks=1)
            assert len(next_task["tasks"]) == 1
            mutate(
                "add",
                tasks,
                tasks=[
                    {
                        "ref": "extra",
                        "title": "Extra",
                        "required": False,
                        "acceptance_criteria": ["Verified"],
                    }
                ],
            )
            mutate(
                "update", tasks + 1, action="start", task_id="T-001", method="Inspect"
            )
            mutate(
                "complete",
                tasks + 1,
                task_id="T-001",
                outcome="completed",
                result="Verified",
                evidence=["benchmark fixture"],
            )
            invoke("get", tasks + 1, view="events")
            invoke("export", tasks + 1, format="markdown")
            mutate(
                "llm",
                tasks + 1,
                action="replan",
                remove=[f"T-{number:03d}" for number in range(2, tasks + 2)],
                tasks=[],
                reason="Remove optional benchmark tasks before closing",
            )
            mutate("finalize", 1)
            project_revision += 1

    rows = []
    for (scenario, tool, tasks, events), samples in records.items():
        sizes, payloads, latencies = zip(*samples, strict=True)
        rows.append(
            {
                "scenario": scenario,
                "tool": "checklist_" + tool,
                "tasks_before_call": tasks,
                "events_before_call": events,
                "samples": len(samples),
                "bytes_min": min(sizes),
                "bytes_max": max(sizes),
                "payload_bytes_max": max(payloads),
                "median_ms": statistics.median(latencies),
                "p95_ms": sorted(latencies)[math.ceil(len(latencies) * 0.95) - 1],
                "max_ms": max(latencies),
            }
        )
    return {
        "protocol": initialized["protocolVersion"],
        "transport": "stdio",
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--history-cycles", type=int, default=20)
    args = parser.parse_args()
    if args.repeats < 20:
        parser.error("--repeats must be at least 20")
    if not 0 <= args.history_cycles <= 4996:
        parser.error("--history-cycles must be between 0 and 4996")
    command = [
        sys.executable,
        "-m",
        "checklist_llm_mcp",
        "--data-dir",
        str(args.data_dir.resolve()),
        "--project-id",
        str(uuid4()),
    ]
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as process:
        try:
            result = measure(process, args.repeats, args.history_cycles)
        finally:
            process.stdin.close()
            process.wait(timeout=20)
    result["environment"] = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
