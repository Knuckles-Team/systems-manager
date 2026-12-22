"""Every served tool declares one effect, and modeled reads close their response.

Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010

The explicit table below maps EVERY served tool to its effect. It fails for an
undeclared tool (a new tool that is not in the table, or a table entry that is
no longer served), for a write or value-bearing tool served without the
destructive annotation and the SDK declaration, and for a read served without
the read-only annotation.
"""

import asyncio
import json
import secrets
from unittest.mock import MagicMock, patch

import pytest
from fastmcp import Client
from scion_sdk.connector import build_server
from scion_sdk.mcp.destructive import is_declared_destructive

from systems_manager.mcp_server import get_mcp_instance
from systems_manager.tool_effects import DESTRUCTIVE_TOOLS
from tests.routed_calls import RoutedServer

ROW = "CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010"

#: The explicit tool-name-to-effect table over ALL served tools.
EFFECTS = {
    # Writes and value-bearing payloads: destructive.
    "sm_system_install_applications": "destructive",
    "sm_system_install_local_package": "destructive",
    "sm_system_install_python_modules": "destructive",
    "sm_system_clean": "destructive",
    "sm_system_clean_package_cache": "destructive",
    "sm_system_clean_temp_files": "destructive",
    "sm_system_optimize": "destructive",
    "sm_system_reboot": "destructive",
    "sm_system_update": "destructive",
    "sm_system_add_repository": "destructive",
    "sm_system_enable_windows_features": "destructive",
    "sm_system_disable_windows_features": "destructive",
    "sm_service_start_service": "destructive",
    "sm_service_stop_service": "destructive",
    "sm_service_restart_service": "destructive",
    "sm_service_enable_service": "destructive",
    "sm_service_disable_service": "destructive",
    "sm_process_kill_process": "destructive",
    "sm_file_manage_file": "destructive",
    "sm_file_get_system_logs": "destructive",
    "sm_file_tail_log_file": "destructive",
    "sm_file_grep_files": "destructive",
    "sm_cron_remove_cron_job": "destructive",
    "sm_firewall_add_firewall_rule": "destructive",
    "sm_firewall_remove_firewall_rule": "destructive",
    "sm_advanced_add_authorized_key": "destructive",
    "sm_advanced_install_uv": "destructive",
    "sm_advanced_create_venv": "destructive",
    "sm_advanced_install_package": "destructive",
    "sm_advanced_install_nvm": "destructive",
    "sm_advanced_install_node": "destructive",
    "sm_advanced_use_node": "destructive",
    "manage_service_start": "destructive",
    "manage_service_stop": "destructive",
    "manage_service_restart": "destructive",
    "manage_service_enable": "destructive",
    "manage_service_disable": "destructive",
    "start_system_trace": "destructive",
    "stop_system_trace": "destructive",
    "get_process_details": "destructive",
    "query_system_logs": "destructive",
    "systems_ingest_host": "destructive",
    # Provably clean reads stay read.
    "capture_system_snapshot": "read",
    "get_management_capabilities": "read",
    "get_network_connections": "read",
    "health_check": "read",
    "list_kernel_modules": "read",
    "list_services": "read",
    "sm_cron_list_cron_jobs": "read",
    "sm_disk_get_disk_space_report": "read",
    "sm_disk_get_disk_usage": "read",
    "sm_disk_list_disks": "read",
    "sm_file_list_files": "read",
    "sm_file_search_files": "read",
    "sm_firewall_get_firewall_status": "read",
    "sm_network_dns_lookup": "read",
    "sm_network_list_network_interfaces": "read",
    "sm_network_list_open_ports": "read",
    "sm_network_ping_host": "read",
    "sm_process_get_process_info": "read",
    "sm_process_list_processes": "read",
    "sm_service_get_service_status": "read",
    "sm_service_list_services": "read",
    "sm_storage_health_faults": "read",
    "sm_storage_health_raid": "read",
    "sm_storage_health_report": "read",
    "sm_storage_health_smart": "read",
    "sm_system_get_env_var": "read",
    "sm_system_get_hardware_statistics": "read",
    "sm_system_get_host_record": "read",
    "sm_system_get_os_statistics": "read",
    "sm_system_get_package_info": "read",
    "sm_system_get_uptime": "read",
    "sm_system_list_env_vars": "read",
    "sm_system_list_installed_packages": "read",
    "sm_system_list_upgradable_packages": "read",
    "sm_system_list_windows_features": "read",
    "sm_system_search_package": "read",
    "sm_system_system_health_check": "read",
    "sm_user_list_groups": "read",
    "sm_user_list_users": "read",
}

#: The served read tools whose response is a closed named output model, and
#: the exact top-level field names their served output_schema must declare.
CLOSED_MODELS = {
    "get_network_connections": {"success", "connections", "error"},
    "capture_system_snapshot": {"success", "snapshot", "error"},
    "list_services": {"success", "services", "error"},
    "list_kernel_modules": {"success", "modules", "error"},
    "get_process_details": {"success", "processes", "error"},
    "query_system_logs": {"success", "logs", "error"},
    "health_check": {"status", "uptime_seconds"},
    "get_management_capabilities": {
        "success",
        "manager",
        "managed_root",
        "policy",
        "transport_boundary",
    },
}

FORBIDDEN_FIELD_WORDS = ("secret", "token", "password", "key", "credential")

args, mcp_server, middlewares = get_mcp_instance()
mcp_server = RoutedServer(mcp_server)


@pytest.fixture(autouse=True)
def authorize_sensitive_reads(monkeypatch):
    """Exercise the served reads only after explicit deployment authorization."""
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS", "true")


def parse_mcp_result(res):
    text = getattr(res.content[0], "text", "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _schema_field_names(node):
    """Every field name the served output_schema declares, at any depth."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                found.update(str(name) for name in value)
                for child in value.values():
                    found.update(_schema_field_names(child))
            else:
                found.update(_schema_field_names(value))
    elif isinstance(node, list):
        for item in node:
            found.update(_schema_field_names(item))
    return found


# spec: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
@pytest.mark.asyncio
async def test_every_served_tool_declares_its_effect():
    tools = {tool.name: tool for tool in await mcp_server.list_tools()}
    assert set(tools) == set(EFFECTS), (
        "served surface and the effect table disagree: "
        f"undeclared served tools {sorted(set(tools) - set(EFFECTS))}, "
        f"table entries no longer served {sorted(set(EFFECTS) - set(tools))}"
    )
    for name, effect in sorted(EFFECTS.items()):
        tool = tools[name]
        assert tool.annotations is not None, f"{name}: no declared effect"
        declared = is_declared_destructive(tool.fn)
        if effect == "destructive":
            assert (
                tool.annotations.destructive_hint is True
            ), f"{name}: a write must be served destructive"
            assert declared, f"{name}: no explicit destructive declaration"
        else:
            assert (
                tool.annotations.read_only_hint is True
            ), f"{name}: a read must be served read_only"
            assert not is_declared_destructive(
                tool.fn
            ), f"{name}: a clean read must not carry the destructive declaration"
    table_destructive = {
        name for name, effect in EFFECTS.items() if effect == "destructive"
    }
    assert table_destructive == set(DESTRUCTIVE_TOOLS), (
        "the declaration mechanism and the table disagree: "
        "table-destructive but missing from the mechanism "
        f"{sorted(table_destructive - set(DESTRUCTIVE_TOOLS))}, "
        "destructive in the mechanism but not table-destructive "
        f"{sorted(set(DESTRUCTIVE_TOOLS) - table_destructive)}"
    )


# spec: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
@pytest.mark.asyncio
async def test_closed_output_models_declare_fixed_allowlist_fields():
    tools = {tool.name: tool for tool in await mcp_server.list_tools()}
    for name, expected in sorted(CLOSED_MODELS.items()):
        schema = tools[name].output_schema or {}
        properties = schema.get("properties") or {}
        assert properties, f"{name}: the response is not a named model"
        assert (
            schema.get("additionalProperties") is not True
        ), f"{name}: the response schema is open"
        assert set(properties) == expected, f"{name}: model fields drifted"
        for field in _schema_field_names(schema):
            lowered = field.casefold()
            assert not any(
                word in lowered for word in FORBIDDEN_FIELD_WORDS
            ), f"{name}: secret-capable field name {field!r}"


# spec: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tool_name", "provider_method", "payload_key", "upstream_row"),
    [
        (
            "get_network_connections",
            "get_network_connections",
            "connections",
            {
                "fd": 12,
                "family": "inet",
                "type": "stream",
                "laddr": "127.0.0.1:22",
                "raddr": None,
                "status": "ESTABLISHED",
                "pid": 900,
            },
        ),
        (
            "list_services",
            "list_services",
            "services",
            {
                "name": "ssh.service",
                "load": "loaded",
                "active": "active",
                "sub": "running",
                "description": "OpenBSD Secure Shell server",
            },
        ),
        (
            "list_kernel_modules",
            "list_kernel_modules",
            "modules",
            {"name": "ext4", "size": "704512", "used_by": "1"},
        ),
        (
            "get_process_details",
            "get_process_details",
            "processes",
            {
                "pid": 900,
                "name": "sshd",
                "username": "root",
                "status": "sleeping",
                "cpu_percent": 0.0,
                "memory_info": [4096, 8192],
                "cmdline": ["/usr/sbin/sshd", "-D"],
                "create_time": 1699999999.0,
            },
        ),
        (
            "query_system_logs",
            "query_system_logs",
            "logs",
            {
                "MESSAGE": "Session opened for user.",
                "PRIORITY": 6,
                "UNIT": "ssh.service",
                "__REALTIME_TIMESTAMP": "1700000000000000",
            },
        ),
        (
            "capture_system_snapshot",
            "capture_system_snapshot",
            "snapshot",
            {
                "cpu_percent": 3.0,
                "memory": {
                    "total": 16,
                    "available": 8,
                    "percent": 50.0,
                    "used": 8,
                    "free": 4,
                    "active": 1,
                    "buffers": 1,
                    "cached": 1,
                    "inactive": 0,
                    "shared": 0,
                    "slab": 0,
                },
                "disk": {
                    "total": 100,
                    "used": 40,
                    "free": 60,
                    "percent": 40.0,
                },
                "processes_count": 5,
                "users": [],
                "boot_time": 1700000000.0,
            },
        ),
    ],
)
async def test_modeled_tools_drop_unknown_upstream_fields(
    tool_name, provider_method, payload_key, upstream_row
):
    # The secret-shaped field name and value are minted at run time, never
    # literals: the served response must drop both.
    extra_field = f"upstream_extra_{secrets.token_hex(8)}"
    extra_value = secrets.token_hex(16)
    nested_field = f"upstream_nested_{secrets.token_hex(8)}"
    nested_value = secrets.token_hex(16)
    row = dict(upstream_row)
    row[extra_field] = extra_value
    if isinstance(row.get("memory"), dict):
        row["memory"] = {**row["memory"], nested_field: nested_value}
    with patch("systems_manager.os_provider_tools.get_os_provider") as mock_get:
        provider = MagicMock()
        mock_get.return_value = provider
        getattr(provider, provider_method).return_value = (
            row if payload_key == "snapshot" else [row]
        )

        res = await mcp_server.call_tool(tool_name)
        data = parse_mcp_result(res)
        assert data["success"] is True
        payload = data[payload_key]
        served = json.dumps(payload)
        assert extra_field not in served, f"{tool_name}: an unknown field leaked"
        assert extra_value not in served, f"{tool_name}: an unknown value leaked"
        if nested_field in served or nested_value in served:
            pytest.fail(f"{tool_name}: a nested unknown field leaked")
        expected = upstream_row if payload_key == "snapshot" else [upstream_row]
        assert payload == expected


# spec: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
def test_every_data_resource_has_an_ontology_class():
    """A resource without a class would make the connector pack unbuildable."""

    async def read():
        server = build_server("systems_manager", command_args=[])[1]
        async with Client(server) as client:
            return await client.read_resource("connector://resources")

    document = json.loads(asyncio.run(read())[0].text)
    unmapped = [
        item["name"] for item in document["descriptors"] if not item["ontology_class"]
    ]
    assert unmapped == []
