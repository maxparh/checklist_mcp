"""Проверка канонических схем MCP; требуется jsonschema."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


def main():
    docs = Path(__file__).resolve().parents[1]
    schema = json.loads((docs / "mcp-tools.schema.json").read_text(encoding="utf-8"))
    examples = json.loads((docs / "review/MCP_EXAMPLES.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for example in examples:
        validator.validate(example)
    assert len({example["tool"] for example in examples}) == 8
    print(f"{len(examples)} examples across eight tools OK")

    by_tool = {example["tool"]: example for example in examples}
    for tool, field, value in (
        ("checklist_finalize", "allow_failed", True),
        ("checklist_complete", "waiver_reason", "waive"),
        ("checklist_add", "client_ref", "old"),
        ("checklist_llm", "plan", []),
        ("checklist_get", "view", None),
        ("checklist_next", "max_tasks", 11),
        ("checklist_update", "method", " \t"),
        ("checklist_export", "project", "elsewhere"),
    ):
        invalid = deepcopy(by_tool[tool])
        invalid["input"][field] = value
        assert not validator.is_valid(invalid), (tool, field)

    missing_revision = deepcopy(by_tool["checklist_add"])
    del missing_revision["input"]["expect_revision"]
    assert not validator.is_valid(missing_revision)
    wrong_action_output = deepcopy(by_tool["checklist_llm"])
    wrong_action_output["input"] = {"action": "resume"}
    assert not validator.is_valid(wrong_action_output)
    print("10 negative contract checks OK")

    output = by_tool["checklist_export"]["output"]
    digest = hashlib.sha256(output["content"].encode("utf-8")).hexdigest()
    assert digest == output["sha256"] == by_tool["checklist_finalize"]["output"]["report_hash"]
    print("Markdown export hash matches finalize example")


if __name__ == "__main__":
    main()
