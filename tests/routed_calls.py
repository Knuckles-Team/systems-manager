"""Call an operation by its routing group and action, as the one tool per action it now is."""

from typing import Any

from fastmcp import Client
from scion_sdk.mcp.call_context import APPROVAL_META_KEY, ToolContextMiddleware

#: routing group -> tool prefix
PREFIXES = {
    "sm_system_operations": "sm_system",
    "sm_service_operations": "sm_service",
    "sm_process_operations": "sm_process",
    "sm_network_operations": "sm_network",
    "sm_disk_operations": "sm_disk",
    "sm_user_operations": "sm_user",
    "sm_file_operations": "sm_file",
    "sm_cron_operations": "sm_cron",
    "sm_firewall_operations": "sm_firewall",
    "sm_advanced_operations": "sm_advanced",
}


def tool_for(name: str, arguments: dict[str, Any] | None) -> tuple[str, dict[str, Any]]:
    """Map ``(group, {"action": a, ...})`` to ``(<prefix>_<a>, {...})``."""
    arguments = dict(arguments or {})
    if name in PREFIXES and "action" in arguments:
        return f"{PREFIXES[name]}_{arguments.pop('action')}", arguments
    return name, arguments


class RoutedServer:
    """Wrap a FastMCP server or client so ``call_tool`` accepts the old group-and-action form."""

    def __init__(self, target: Any) -> None:
        self._target = target

    async def call_tool(
        self, name: str, arguments: Any = None, *args: Any, **kwargs: Any
    ):
        name, arguments = tool_for(name, arguments)
        middleware = getattr(self._target, "middleware", None)
        if middleware is None:
            return await self._target.call_tool(name, arguments, *args, **kwargs)
        # A served call runs inside an MCP session, where the SDK's tool context
        # reads the request id. Each call opens a fresh session whose request ids
        # restart, so the per-session replay ledger starts empty; the platform
        # door's approval reference rides along for destructive tools.
        for layer in middleware:
            if isinstance(layer, ToolContextMiddleware):
                layer._ledger.clear()
        kwargs.setdefault("meta", {APPROVAL_META_KEY: "approval:test"})
        async with Client(self._target) as client:
            return await client.call_tool(name, arguments, *args, **kwargs)

    def __getattr__(self, item: str) -> Any:
        return getattr(self._target, item)
