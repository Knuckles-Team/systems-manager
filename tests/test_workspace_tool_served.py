"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004: the served workspace reader.

The registration is guarded by ``SYSTEMS_MANAGER_WORKSPACE_ROOT``: no key, no
tool. With a key, the SDK reader serves ``workspace_read`` over the configured
root and its traversal refusal answers a path that leaves the root.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004")


def _file(relative_path: str, content: bytes) -> dict[str, Any]:
    return {
        "relative_path": relative_path,
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "format": "text",
        "parser_revision": "1",
    }


def _request(files: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "tenant": "t",
        "root_authority": "systems-manager",
        "files": files,
        "max_tasks": 2,
        "max_file_bytes": 4096,
        "max_expanded_bytes": 40960,
        "max_pages": 2,
        "deadline_seconds": 10,
    }


def _server(monkeypatch, root: Path | None):
    from scion_sdk.connector import build_server

    if root is not None:
        monkeypatch.setenv("SYSTEMS_MANAGER_WORKSPACE_ROOT", str(root))
    else:
        monkeypatch.delenv("SYSTEMS_MANAGER_WORKSPACE_ROOT", raising=False)
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS", "true")
    return build_server("systems_manager", command_args=[])[1]


async def test_tool_reads_root_and_refuses_traversal(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    notes = root / "notes.txt"
    notes.write_text("hello workspace")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside the root")

    mcp = _server(monkeypatch, root)
    async with Client(mcp) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert "workspace_read" in names

        good = await client.call_tool(
            "workspace_read",
            {"request": _request([_file("notes.txt", notes.read_bytes())])},
        )
        outcomes = good.data
        assert len(outcomes) == 1
        assert outcomes[0].outcome == "ok"
        assert outcomes[0].reason is None
        assert outcomes[0].locations, "the read must return its content"

        refused = await client.call_tool(
            "workspace_read",
            {"request": _request([_file("../outside.txt", outside.read_bytes())])},
        )
        assert refused.data[0].outcome == "failed"
        assert refused.data[0].reason == "access_denied"


async def test_without_the_key_no_workspace_tool_is_served(
    tmp_path: Path, monkeypatch
) -> None:
    mcp = _server(monkeypatch, None)
    async with Client(mcp) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "workspace_read" not in names
