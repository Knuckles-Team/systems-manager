"""A destructive tool runs only on the owner's approval, bound to its call (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R018)."""

from __future__ import annotations

from typing import Any

import pytest
from fastmcp import Client
from scion_sdk.mcp.call_context import APPROVAL_META_KEY
from scion_sdk.testing.approval import issue_approval

from systems_manager.mcp_server import get_mcp_instance

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R018")


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Any:
    for policy in (
        "HOST_MUTATIONS",
        "FILESYSTEM_MUTATIONS",
        "SENSITIVE_READS",
        "NETWORK_PROBES",
    ):
        monkeypatch.setenv(f"SYSTEMS_MANAGER_ALLOW_{policy}", "true")
    return get_mcp_instance()[1]


async def _destructive(client: Client[Any]) -> list[str]:
    return [
        tool.name
        for tool in await client.list_tools()
        if tool.annotations and tool.annotations.destructive_hint
    ]


async def test_every_destructive_tool_refuses_without_approval(server: Any) -> None:
    async with Client(server) as client:
        names = await _destructive(client)
        assert "sm_system_reboot" in names
        for name in names:
            with pytest.raises(Exception, match="approval_required"):
                await client.call_tool(name, {"confirm": True})


async def test_an_approval_is_bound_to_its_call(server: Any) -> None:
    reference = issue_approval("sm_file_manage_file", {"filepath": "a.txt"})
    async with Client(server) as client:
        with pytest.raises(Exception, match="approval_unbound"):
            await client.call_tool(
                "sm_file_manage_file",
                {"filepath": "b.txt", "confirm": True},
                meta={APPROVAL_META_KEY: reference},
            )
