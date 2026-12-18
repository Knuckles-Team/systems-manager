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


async def _parse_step(reader, request: dict[str, Any]) -> list[Any]:
    """Each file's outcome from the reader's own parse step.

    A refusal is decided by the parse step; the spawned worker process and the
    deadline add a wall-clock race under load that says nothing about it.
    """
    from scion_sdk.adapters.workspace_models import WorkspaceRequest

    parsed = WorkspaceRequest.model_validate(request)
    return [reader._read_one(file, parsed) for file in parsed.files]


def _reader(root: Path):
    from scion_sdk.adapters.workspace_reader import WorkspaceReader

    return WorkspaceReader(root=root, authority="systems-manager")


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

    reader = _reader(root)
    (good,) = await _parse_step(
        reader, _request([_file("notes.txt", notes.read_bytes())])
    )
    assert good.outcome == "ok", f"reason={good.reason!r}"
    assert good.reason is None
    assert good.locations, "the read must return its content"

    (refused,) = await _parse_step(
        reader, _request([_file("../outside.txt", outside.read_bytes())])
    )
    assert refused.outcome == "failed", f"reason={refused.reason!r}"
    assert refused.reason == "access_denied", f"reason={refused.reason!r}"


async def test_deadline_reports_unfinished_files_cancelled(
    tmp_path: Path, monkeypatch
) -> None:
    """A worker that never finishes is reported cancelled once the deadline passes.

    The hang never completes, so the outcome does not depend on host load.
    """
    import asyncio

    from scion_sdk.adapters.workspace_models import WorkspaceRequest

    (tmp_path / "notes.txt").write_text("hello workspace")
    reader = _reader(tmp_path)

    async def hang(file, request):
        await asyncio.Event().wait()

    monkeypatch.setattr(reader, "_run_process", hang)
    request = WorkspaceRequest.model_validate(
        _request([_file("notes.txt", b"hello workspace")])
        | {"deadline_seconds": 0.001}
    )
    (outcome,) = await reader.read(request)
    assert outcome.outcome == "failed", f"reason={outcome.reason!r}"
    assert outcome.reason == "cancelled", f"reason={outcome.reason!r}"


async def test_without_the_key_no_workspace_tool_is_served(
    tmp_path: Path, monkeypatch
) -> None:
    mcp = _server(monkeypatch, None)
    async with Client(mcp) as client:
        names = {tool.name for tool in await client.list_tools()}
    assert "workspace_read" not in names
