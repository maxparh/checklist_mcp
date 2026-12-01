import ast
from pathlib import Path


def test_core_does_not_import_mcp_transport():
    package = Path(__file__).resolve().parents[1] / "src/checklist_llm_mcp"
    tree = ast.parse((package / "core.py").read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert imports.isdisjoint({"fastmcp", "mcp", "server"})
