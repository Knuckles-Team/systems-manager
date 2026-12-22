from fastmcp import Context, FastMCP
from fastmcp.utilities.logging import get_logger
from pydantic import Field
from scion_sdk.mcp.context import ctx_log

from systems_manager.confirmation import require_approval
from systems_manager.os_provider import get_os_provider
from systems_manager.routed import call_routed
from systems_manager.tool_models import (
    DISK_FIELDS,
    KERNEL_MODULE_FIELDS,
    LOG_FIELDS,
    MEMORY_FIELDS,
    NETWORK_CONNECTION_FIELDS,
    PROCESS_DETAIL_FIELDS,
    SERVICE_FIELDS,
    SNAPSHOT_FIELDS,
    KernelModulesResult,
    NetworkConnectionsResult,
    ProcessDetailsResult,
    ServicesResult,
    SystemLogsResult,
    SystemSnapshotResult,
    pick_fields,
    pick_rows,
)

logger = get_logger("OSProviderTools")


def register_os_provider_tools(mcp: FastMCP):
    """
    Registers the OSProvider tools onto the MCP server.

    CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
    """

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Get Process Details",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "observability"},
    )
    async def get_process_details(
        pid: int | None = Field(
            default=None,
            description="Optional PID to get details for. If empty, lists all processes.",
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> ProcessDetailsResult:
        """
        Retrieves deep cross-platform process details (threads, modules, memory).

        Value-bearing: the command line of a process can carry secret-capable
        arguments, so the tool is declared destructive and its response is a
        closed allowlist model (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
        """
        await ctx_log(
            ctx,
            f"Fetching process details for PID: {pid}",
            logger=logger,
            level="debug",
        )
        try:
            provider = get_os_provider()
            processes = provider.get_process_details(pid)
            return {
                "success": True,
                "processes": pick_rows(processes, PROCESS_DETAIL_FIELDS),
            }
        except Exception:
            await ctx_log(ctx, "Process discovery failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Get Network Connections",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "observability", "network"},
    )
    async def get_network_connections(
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> NetworkConnectionsResult:
        """
        Maps active TCP/UDP endpoints directly to owning processes.

        The response is a closed allowlist model of fixed fields
        (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
        """
        await ctx_log(ctx, "Fetching network connections", logger=logger, level="debug")
        try:
            provider = get_os_provider()
            connections = provider.get_network_connections()
            return {
                "success": True,
                "connections": pick_rows(connections, NETWORK_CONNECTION_FIELDS),
            }
        except Exception:
            await ctx_log(ctx, "Network discovery failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Capture System Snapshot",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "observability"},
    )
    async def capture_system_snapshot(
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> SystemSnapshotResult:
        """
        Takes a point-in-time snapshot of the system state (CPU, RAM, Processes).

        The response is a closed allowlist model of fixed fields
        (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
        """
        await ctx_log(ctx, "Capturing system snapshot", logger=logger, level="debug")
        try:
            provider = get_os_provider()
            snapshot = pick_fields(provider.capture_system_snapshot(), SNAPSHOT_FIELDS)
            if isinstance(snapshot.get("memory"), dict):
                snapshot["memory"] = pick_fields(snapshot["memory"], MEMORY_FIELDS)
            if isinstance(snapshot.get("disk"), dict):
                snapshot["disk"] = pick_fields(snapshot["disk"], DISK_FIELDS)
            return {"success": True, "snapshot": snapshot}
        except Exception:
            await ctx_log(ctx, "Snapshot capture failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "List Services",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "services"},
    )
    async def list_services(
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> ServicesResult:
        """
        Cross-platform service enumeration (systemctl or Get-Service).

        The response is a closed allowlist model of fixed fields
        (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.package-service-mutation: Package & Service Mutation
        """
        await ctx_log(ctx, "Listing services", logger=logger, level="debug")
        try:
            provider = get_os_provider()
            services = provider.list_services()
            return {"success": True, "services": pick_rows(services, SERVICE_FIELDS)}
        except Exception:
            await ctx_log(ctx, "Service discovery failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    async def _manage_service_routed(
        service_name: str = Field(description="Name of the service"),
        action: str = Field(
            description="Action to perform: start, stop, restart, enable, disable"
        ),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """
        Start/Stop/Restart/Enable/Disable services cross-platform.

        CONCEPT:SM-OS.deployment.package-service-mutation: Package & Service Mutation
        """
        await ctx_log(
            ctx,
            f"Managing service: {service_name} ({action})",
            logger=logger,
            level="debug",
        )

        if (
            refused := await require_approval(
                ctx,
                f"{action.upper()} the service",
                service_name,
                arguments={"service_name": service_name, "action": action},
                confirm=confirm,
            )
        ) is not None:
            return refused

        try:
            provider = get_os_provider()
            result = provider.manage_service(service_name, action)
            return {"success": result["success"], "result": result}
        except Exception:
            await ctx_log(ctx, "Service operation failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        name="manage_service_start",
        description="Start a system service. Asks for confirmation first.",
        tags={"system", "services"},
        annotations={
            "title": "Start Service",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def manage_service_start(
        service_name: str = Field(description="Name of the service"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Start the service."""
        return await call_routed(
            _manage_service_routed,
            "start",
            {"service_name": service_name, "confirm": confirm, "ctx": ctx},
        )

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        name="manage_service_stop",
        description="Stop a system service. Asks for confirmation first.",
        tags={"system", "services"},
        annotations={
            "title": "Stop Service",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def manage_service_stop(
        service_name: str = Field(description="Name of the service"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Stop the service."""
        return await call_routed(
            _manage_service_routed,
            "stop",
            {"service_name": service_name, "confirm": confirm, "ctx": ctx},
        )

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        name="manage_service_restart",
        description="Restart a system service. Asks for confirmation first.",
        tags={"system", "services"},
        annotations={
            "title": "Restart Service",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def manage_service_restart(
        service_name: str = Field(description="Name of the service"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Restart the service."""
        return await call_routed(
            _manage_service_routed,
            "restart",
            {"service_name": service_name, "confirm": confirm, "ctx": ctx},
        )

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        name="manage_service_enable",
        description="Enable at boot a system service. Asks for confirmation first.",
        tags={"system", "services"},
        annotations={
            "title": "Enable at boot Service",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def manage_service_enable(
        service_name: str = Field(description="Name of the service"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Enable at boot the service."""
        return await call_routed(
            _manage_service_routed,
            "enable",
            {"service_name": service_name, "confirm": confirm, "ctx": ctx},
        )

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        name="manage_service_disable",
        description="Disable at boot a system service. Asks for confirmation first.",
        tags={"system", "services"},
        annotations={
            "title": "Disable at boot Service",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def manage_service_disable(
        service_name: str = Field(description="Name of the service"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Disable at boot the service."""
        return await call_routed(
            _manage_service_routed,
            "disable",
            {"service_name": service_name, "confirm": confirm, "ctx": ctx},
        )

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "List Kernel Modules",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "drivers"},
    )
    async def list_kernel_modules(
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> KernelModulesResult:
        """
        List loaded drivers/modules (lsmod or driverquery).

        The response is a closed allowlist model of fixed fields; the OS-defined
        driver columns are allowlisted so a new upstream column cannot leak
        (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
        """
        await ctx_log(ctx, "Listing kernel modules", logger=logger, level="debug")
        try:
            provider = get_os_provider()
            modules = provider.list_kernel_modules()
            return {
                "success": True,
                "modules": pick_rows(modules, KERNEL_MODULE_FIELDS),
            }
        except Exception:
            await ctx_log(
                ctx, "Kernel module discovery failed", logger=logger, level="error"
            )
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Query System Logs",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "logs"},
    )
    async def query_system_logs(
        limit: int = Field(default=50, description="Max number of events to fetch"),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> SystemLogsResult:
        """
        Cross-platform log querying (journalctl or Get-WinEvent).

        Value-bearing: a log message is free-form text that can quote a secret,
        so the tool is declared destructive and its response is a closed
        allowlist model (Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010).

        CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
        """
        await ctx_log(
            ctx, f"Querying system logs (limit: {limit})", logger=logger, level="debug"
        )
        try:
            provider = get_os_provider()
            logs = provider.query_system_logs(limit)
            return {"success": True, "logs": pick_rows(logs, LOG_FIELDS)}
        except Exception:
            await ctx_log(ctx, "System log query failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Start System Trace",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "tracing"},
    )
    async def start_system_trace(
        session_name: str = Field(description="Name of the trace session"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Start a kernel-level event trace (ETW on Windows, or strace on Linux)."""
        await ctx_log(
            ctx, f"Starting system trace: {session_name}", logger=logger, level="debug"
        )

        if (
            refused := await require_approval(
                ctx,
                "START tracing session",
                session_name,
                arguments={"session_name": session_name},
                confirm=confirm,
            )
        ) is not None:
            return refused

        try:
            provider = get_os_provider()
            result = provider.start_system_trace(session_name)
            return {"success": True, "result": result}
        except Exception:
            await ctx_log(ctx, "Trace start failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}

    # Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010
    @mcp.tool(
        annotations={
            "title": "Stop System Trace",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "tracing"},
    )
    async def stop_system_trace(
        session_name: str = Field(description="Name of the trace session"),
        confirm: bool = Field(
            default=False,
            description=(
                "Explicit confirmation. Pass true when the client cannot answer "
                "an approval prompt."
            ),
        ),
        ctx: Context | None = Field(description="MCP context", default=None),
    ) -> dict:
        """Stop a kernel-level event trace."""
        await ctx_log(
            ctx, f"Stopping system trace: {session_name}", logger=logger, level="debug"
        )
        if (
            refused := await require_approval(
                ctx,
                "STOP tracing session",
                session_name,
                arguments={"session_name": session_name},
                confirm=confirm,
            )
        ) is not None:
            return refused
        try:
            provider = get_os_provider()
            result = provider.stop_system_trace(session_name)
            return {"success": True, "result": result}
        except Exception:
            await ctx_log(ctx, "Trace stop failed", logger=logger, level="error")
            return {"success": False, "error": "Operation failed"}
