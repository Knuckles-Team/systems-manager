"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R013: tools the connector retired point to their successors."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R013")

#: Tools served by the previous release (2.2.12) and no longer served, and the served tool that
#: replaces each.
RETIRED_TOOLS = {
    "capture_system_snapshot": "sm_system_capture_system_snapshot",
    "get_management_capabilities": "sm_system_get_management_capabilities",
    "get_network_connections": "sm_network_get_network_connections",
    "get_process_details": "sm_process_get_process_details",
    "health_check": "sm_system_health_check",
    "list_kernel_modules": "sm_system_list_kernel_modules",
    "list_services": "sm_service_list_services",
    "manage_service_disable": "sm_service_disable_service",
    "manage_service_enable": "sm_service_enable_service",
    "manage_service_restart": "sm_service_restart_service",
    "manage_service_start": "sm_service_start_service",
    "manage_service_stop": "sm_service_stop_service",
    "query_system_logs": "sm_logs_query_system_logs",
    "start_system_trace": "sm_trace_start_system_trace",
    "stop_system_trace": "sm_trace_stop_system_trace",
    "systems_ingest_host": "sm_system_ingest_host",
}


async def _served() -> set[str]:
    from systems_manager.mcp_server import get_mcp_instance

    _, mcp, _ = get_mcp_instance()
    return {tool.name for tool in await mcp.local_provider.list_tools()}


async def test_retired_tool_names_point_to_their_successors() -> None:
    """Each retired name is declared retired, no longer served, and its successor is served."""
    from scion_sdk.connector_builder.check_tool_parity import (
        declared_retired_tools,
        lost_tools,
    )

    served = await _served()
    retired = declared_retired_tools(Path(__file__).resolve().parents[1])
    assert set(RETIRED_TOOLS) <= retired
    assert not set(RETIRED_TOOLS) & served
    assert set(RETIRED_TOOLS.values()) <= served
    # The previous release served the old names: none is a lost tool.
    assert lost_tools(set(RETIRED_TOOLS), served, retired) == []
    # Without the declaration the same check names all of them as lost.
    assert lost_tools(set(RETIRED_TOOLS), served, set()) == sorted(RETIRED_TOOLS)
