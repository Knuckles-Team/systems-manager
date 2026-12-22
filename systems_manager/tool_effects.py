"""The explicit effect declaration for every served tool.

Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010

One mechanism: :func:`declare_tool_effects` applies the SDK destructive
declaration (:func:`scion_sdk.mcp.destructive.destructive_operation`) to every
served tool named in :data:`DESTRUCTIVE_TOOLS` at registration time, so the
declaration lives in one table that a regenerated or reordered surface cannot
silently drop, and a table entry that is no longer served refuses startup.
The enumeration test in ``tests/test_tool_effects.py`` asserts this table over
ALL served tools and fails for an undeclared tool.

A tool is destructive when it mutates the host, its filesystem, the graph, or
its payload can carry a secret-capable value (free-form command lines, log
bodies, file contents). Only provably clean reads stay read.
"""

from __future__ import annotations

from typing import Any

from scion_sdk.mcp.destructive import destructive_operation

#: The explicit tool-name-to-effect declaration for the served surface.
DESTRUCTIVE_TOOLS = frozenset(
    {
        # Routed system operations that mutate the host.
        "sm_system_install_applications",
        "sm_system_install_local_package",
        "sm_system_install_python_modules",
        "sm_system_clean",
        "sm_system_clean_package_cache",
        "sm_system_clean_temp_files",
        "sm_system_optimize",
        "sm_system_reboot",
        "sm_system_update",
        "sm_system_add_repository",
        "sm_system_enable_windows_features",
        "sm_system_disable_windows_features",
        # Routed service operations.
        "sm_service_start_service",
        "sm_service_stop_service",
        "sm_service_restart_service",
        "sm_service_enable_service",
        "sm_service_disable_service",
        # Routed process, file, cron and firewall operations.
        "sm_process_kill_process",
        "sm_file_manage_file",
        "sm_file_get_system_logs",
        "sm_file_tail_log_file",
        "sm_file_grep_files",
        "sm_cron_remove_cron_job",
        "sm_firewall_add_firewall_rule",
        "sm_firewall_remove_firewall_rule",
        # Routed advanced operations.
        "sm_advanced_add_authorized_key",
        "sm_advanced_install_uv",
        "sm_advanced_create_venv",
        "sm_advanced_install_package",
        "sm_advanced_install_nvm",
        "sm_advanced_install_node",
        "sm_advanced_use_node",
        # OS provider service mutations and kernel traces.
        "manage_service_start",
        "manage_service_stop",
        "manage_service_restart",
        "manage_service_enable",
        "manage_service_disable",
        "start_system_trace",
        "stop_system_trace",
        # Value-bearing OS provider reads: a process command line and a log
        # message are free-form payloads that can quote a secret.
        "get_process_details",
        "query_system_logs",
        # Graph ingestion writes the telemetry projection.
        "systems_ingest_host",
    }
)


#: Closed reads whose rows no ontology class describes.
TOOL_ONLY_READS = frozenset({"list_kernel_modules", "list_services"})


def tool_only_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """The same schema, not offered to the graph as a data resource.

    The SDK turns every read whose schema describes keyed records into a data
    resource, and refuses the connector pack when no ontology class matches.
    ``allOf`` with one member means the same to a client and keeps the read out
    of that derivation.
    """
    properties = {
        name: {"allOf": [value]} if value.get("type") == "array" else value
        for name, value in schema["properties"].items()
    }
    return {**schema, "properties": properties}


def _tool_components(mcp: Any) -> dict[str, Any]:
    """The served tool components, keyed by their registration key."""
    return {
        str(key): component
        for key, component in mcp.local_provider._components.items()
        if str(key).startswith("tool:") and getattr(component, "name", None)
    }


def declare_tool_effects(mcp: Any) -> None:
    """Declare every destructive tool of the table; refuse a missing one."""
    components = _tool_components(mcp)
    served = {str(component.name) for component in components.values()}
    missing = sorted(DESTRUCTIVE_TOOLS - served)
    if missing:
        raise RuntimeError(
            f"Declared destructive tools are not served: {', '.join(missing)}"
        )
    for component in components.values():
        if str(component.name) in DESTRUCTIVE_TOOLS:
            destructive_operation(component.fn)
        if str(component.name) in TOOL_ONLY_READS:
            component.output_schema = tool_only_schema(component.output_schema)
