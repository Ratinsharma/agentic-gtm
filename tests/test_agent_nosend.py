"""The agent package and the MCP server must not gain a send path."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = [ROOT / "orchestrator" / "agent", ROOT / "orchestrator" / "mcp_server.py"]
BANNED_MODULES = {"smtplib", "imaplib", "poplib", "email", "workflows", "integrations"}
BANNED_NAMES = {"sendmail", "send_message", "send_email", "SalesforceSync", "HubSpotSync"}
BANNED_METHODS = {"post", "put", "patch", "delete"}
HTTP_CLIENTS = {"httpx", "requests"}


def _python_files() -> list[Path]:
    files: list[Path] = []
    for item in SCAN:
        if item.is_file():
            files.append(item)
        else:
            files.extend(path for path in item.rglob("*.py") if path.is_file())
    return files


def test_agent_package_has_no_send_or_crm_write():
    assert _python_files(), "expected agent modules to scan"
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    assert root not in BANNED_MODULES, f"{path} imports {alias.name}"
                    assert alias.name not in BANNED_NAMES
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".", 1)[0]
                assert root not in BANNED_MODULES, f"{path} imports {node.module}"
                for alias in node.names:
                    assert alias.name not in BANNED_NAMES, f"{path} imports {alias.name}"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in BANNED_NAMES, f"{path} calls {node.func.attr}"
                if node.func.attr in BANNED_METHODS and _is_http_client(node.func.value):
                    raise AssertionError(f"{path} calls an HTTP write")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in BANNED_NAMES, f"{path} calls {node.func.id}"


def _is_http_client(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id in HTTP_CLIENTS
    if isinstance(node, ast.Attribute):
        return node.attr in HTTP_CLIENTS
    return False
