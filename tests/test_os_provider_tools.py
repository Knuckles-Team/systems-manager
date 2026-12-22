import json
from unittest.mock import MagicMock, patch

import pytest

from systems_manager.mcp_server import get_mcp_instance
from tests.routed_calls import RoutedServer

args, mcp_server, middlewares = get_mcp_instance()
mcp_server = RoutedServer(mcp_server)


@pytest.fixture(autouse=True)
def authorize_provider_tool_contract(monkeypatch):
    """Exercise provider behavior only after explicit deployment authorization."""
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS", "true")
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_HOST_MUTATIONS", "true")


def parse_mcp_result(res):
    text = getattr(res.content[0], "text", "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


@pytest.mark.asyncio
async def test_get_process_details():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.get_process_details.return_value = [{"pid": 123}]

        res = await mcp_server.call_tool("get_process_details", arguments={"pid": 123})
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["processes"] == [{"pid": 123}]
        provider.get_process_details.assert_called_once_with(123)


@pytest.mark.asyncio
async def test_get_process_details_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.get_process_details.side_effect = Exception("failed")

        res = await mcp_server.call_tool("get_process_details", arguments={"pid": 123})
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "failed" in data["error"]


@pytest.mark.asyncio
async def test_get_network_connections():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.get_network_connections.return_value = [{"laddr": "127.0.0.1"}]

        res = await mcp_server.call_tool("get_network_connections")
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["connections"] == [{"laddr": "127.0.0.1"}]
        provider.get_network_connections.assert_called_once()


@pytest.mark.asyncio
async def test_get_network_connections_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.get_network_connections.side_effect = Exception("error")
        res = await mcp_server.call_tool("get_network_connections")
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_capture_system_snapshot():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.capture_system_snapshot.return_value = {
            "cpu_percent": 12.5,
            "memory": {
                "total": 16,
                "available": 8,
                "percent": 50.0,
                "used": 8,
                "free": 4,
                "active": 2,
                "buffers": 1,
                "cached": 1,
                "inactive": 0,
                "shared": 0,
                "slab": 0,
                "vendor_extra": "dropped by the allowlist",
            },
            "disk": {
                "total": 100,
                "used": 40,
                "free": 60,
                "percent": 40.0,
                "vendor_extra": "dropped by the allowlist",
            },
            "processes_count": 7,
            "users": ["operator"],
            "boot_time": 1700000000.0,
            "vendor_extra": "dropped by the allowlist",
        }

        res = await mcp_server.call_tool("capture_system_snapshot")
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["snapshot"] == {
            "cpu_percent": 12.5,
            "memory": {
                "total": 16,
                "available": 8,
                "percent": 50.0,
                "used": 8,
                "free": 4,
                "active": 2,
                "buffers": 1,
                "cached": 1,
                "inactive": 0,
                "shared": 0,
                "slab": 0,
            },
            "disk": {"total": 100, "used": 40, "free": 60, "percent": 40.0},
            "processes_count": 7,
            "users": ["operator"],
            "boot_time": 1700000000.0,
        }


@pytest.mark.asyncio
async def test_capture_system_snapshot_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.capture_system_snapshot.side_effect = Exception("error")
        res = await mcp_server.call_tool("capture_system_snapshot")
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_list_services():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.list_services.return_value = [{"name": "service"}]

        res = await mcp_server.call_tool("list_services")
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["services"] == [{"name": "service"}]


@pytest.mark.asyncio
async def test_list_services_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.list_services.side_effect = Exception("error")
        res = await mcp_server.call_tool("list_services")
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_manage_service():
    with (
        patch("systems_manager.os_provider_tools.get_os_provider") as mock_get,
        patch(
            "scion_sdk.mcp.destructive.ctx_confirm_destructive",
            return_value=True,
        ),
    ):
        provider = MagicMock()
        mock_get.return_value = provider
        provider.manage_service.return_value = {"success": True, "stdout": "ok"}

        res = await mcp_server.call_tool(
            "manage_service_restart", arguments={"service_name": "nginx"}
        )
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["result"] == {"success": True, "stdout": "ok"}
        provider.manage_service.assert_called_once_with("nginx", "restart")


@pytest.mark.asyncio
async def test_manage_service_cancelled():
    with patch("scion_sdk.mcp.destructive.ctx_confirm_destructive", return_value=False):
        res = await mcp_server.call_tool(
            "manage_service_restart", arguments={"service_name": "nginx"}
        )
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert data["error"] == "Operation approval is required"


@pytest.mark.asyncio
async def test_manage_service_exception():
    with (
        patch("systems_manager.os_provider_tools.get_os_provider") as mock_get,
        patch(
            "scion_sdk.mcp.destructive.ctx_confirm_destructive",
            return_value=True,
        ),
    ):
        provider = MagicMock()
        mock_get.return_value = provider
        provider.manage_service.side_effect = Exception("error")
        res = await mcp_server.call_tool(
            "manage_service_restart", arguments={"service_name": "nginx"}
        )
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_list_kernel_modules():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.list_kernel_modules.return_value = [{"name": "mod"}]

        res = await mcp_server.call_tool("list_kernel_modules")
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["modules"] == [{"name": "mod"}]


@pytest.mark.asyncio
async def test_list_kernel_modules_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.list_kernel_modules.side_effect = Exception("error")
        res = await mcp_server.call_tool("list_kernel_modules")
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_query_system_logs():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.query_system_logs.return_value = [
            {
                "MESSAGE": "Started daily timer.",
                "PRIORITY": 6,
                "UNIT": "apt-daily.timer",
                "__REALTIME_TIMESTAMP": "1700000000000000",
                "vendor_extra": "dropped by the allowlist",
            }
        ]

        res = await mcp_server.call_tool("query_system_logs", arguments={"limit": 10})
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["logs"] == [
            {
                "MESSAGE": "Started daily timer.",
                "PRIORITY": 6,
                "UNIT": "apt-daily.timer",
                "__REALTIME_TIMESTAMP": "1700000000000000",
            }
        ]
        provider.query_system_logs.assert_called_once_with(10)


@pytest.mark.asyncio
async def test_query_system_logs_exception():
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        provider.query_system_logs.side_effect = Exception("error")
        res = await mcp_server.call_tool("query_system_logs")
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert "error" in data


@pytest.mark.asyncio
async def test_system_trace():
    with (
        patch("systems_manager.os_provider_tools.get_os_provider") as mock_get,
        patch(
            "scion_sdk.mcp.destructive.ctx_confirm_destructive",
            return_value=True,
        ),
    ):
        provider = MagicMock()
        mock_get.return_value = provider
        provider.start_system_trace.return_value = {"trace": "ok"}
        provider.stop_system_trace.return_value = {"trace": "stopped"}

        # start
        res = await mcp_server.call_tool(
            "start_system_trace", arguments={"session_name": "test_session"}
        )
        data = parse_mcp_result(res)
        assert data["success"] is True
        assert data["result"] == {"trace": "ok"}
        provider.start_system_trace.assert_called_once_with("test_session")

        # stop
        res2 = await mcp_server.call_tool(
            "stop_system_trace", arguments={"session_name": "test_session"}
        )
        data2 = parse_mcp_result(res2)
        assert data2["success"] is True
        assert data2["result"] == {"trace": "stopped"}
        provider.stop_system_trace.assert_called_once_with("test_session")


@pytest.mark.asyncio
async def test_start_system_trace_cancelled():
    with patch("scion_sdk.mcp.destructive.ctx_confirm_destructive", return_value=False):
        res = await mcp_server.call_tool(
            "start_system_trace", arguments={"session_name": "test"}
        )
        data = parse_mcp_result(res)
        assert data["success"] is False
        assert data["error"] == "Operation approval is required"


@pytest.mark.asyncio
async def test_system_trace_exception():
    with (
        patch("systems_manager.os_provider_tools.get_os_provider") as mock_get,
        patch(
            "scion_sdk.mcp.destructive.ctx_confirm_destructive",
            return_value=True,
        ),
    ):
        provider = MagicMock()
        mock_get.return_value = provider
        provider.start_system_trace.side_effect = Exception("error")
        provider.stop_system_trace.side_effect = Exception("error")

        res1 = await mcp_server.call_tool(
            "start_system_trace", arguments={"session_name": "test"}
        )
        data1 = parse_mcp_result(res1)
        assert data1["success"] is False

        res2 = await mcp_server.call_tool(
            "stop_system_trace", arguments={"session_name": "test"}
        )
        data2 = parse_mcp_result(res2)
        assert data2["success"] is False
