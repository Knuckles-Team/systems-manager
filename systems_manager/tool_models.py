"""Closed named output models for the served read tools.

Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010

Every read tool that returns configuration or credential-capable data picks an
allowlist of fixed fields from the upstream response into one of these TypedDicts
(:func:`pick_fields` / :func:`pick_rows`). A new upstream field never leaks into
the served response: the served ``output_schema`` is built from the model and
carries ``properties`` with no ``additionalProperties: true``.
"""

from __future__ import annotations

from typing import Any, TypedDict


def pick_fields(row: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    """Pick the allowlisted fields of one upstream row; a non-dict row picks nothing."""
    if not isinstance(row, dict):
        return {}
    return {key: row[key] for key in fields if key in row}


def pick_rows(rows: Any, fields: tuple[str, ...]) -> list[dict[str, Any]]:
    """Pick allowlisted fields from each upstream row; unrepresentable rows drop."""
    if not isinstance(rows, list):
        return []
    return [pick_fields(row, fields) for row in rows if isinstance(row, dict)]


# --- get_network_connections --------------------------------------------------

NETWORK_CONNECTION_FIELDS = ("fd", "family", "type", "laddr", "raddr", "status", "pid")


class NetworkConnection(TypedDict, total=False):
    fd: int | None
    family: str
    type: str
    laddr: str | None
    raddr: str | None
    status: str | None
    pid: int | None


class NetworkConnectionsResult(TypedDict, total=False):
    success: bool
    connections: list[NetworkConnection]
    error: str


# --- capture_system_snapshot --------------------------------------------------

MEMORY_FIELDS = (
    "total",
    "available",
    "percent",
    "used",
    "free",
    "active",
    "buffers",
    "cached",
    "inactive",
    "shared",
    "slab",
)
DISK_FIELDS = ("total", "used", "free", "percent")
SNAPSHOT_FIELDS = (
    "cpu_percent",
    "memory",
    "disk",
    "processes_count",
    "users",
    "boot_time",
)


class MemoryStats(TypedDict, total=False):
    total: int
    available: int
    percent: float
    used: int
    free: int
    active: int
    buffers: int
    cached: int
    inactive: int
    shared: int
    slab: int


class DiskStats(TypedDict, total=False):
    total: int
    used: int
    free: int
    percent: float


class SystemSnapshot(TypedDict, total=False):
    cpu_percent: float
    memory: MemoryStats
    disk: DiskStats
    processes_count: int
    users: list[str]
    boot_time: float


class SystemSnapshotResult(TypedDict, total=False):
    success: bool
    snapshot: SystemSnapshot
    error: str


# --- list_services ------------------------------------------------------------

SERVICE_FIELDS = (
    "name",
    "load",
    "active",
    "sub",
    "description",
    "Name",
    "DisplayName",
    "Status",
    "StartType",
    "error",
)


class ServiceRow(TypedDict, total=False):
    name: str
    load: str
    active: str
    sub: str
    description: str
    Name: str
    DisplayName: str
    Status: str
    StartType: int | str
    error: str


class ServicesResult(TypedDict, total=False):
    success: bool
    services: list[ServiceRow]
    error: str


# --- list_kernel_modules --------------------------------------------------------

KERNEL_MODULE_FIELDS = (
    "name",
    "size",
    "used_by",
    "Module Name",
    "Display Name",
    "Driver Type",
    "Start Mode",
    "State",
    "Status",
    "error",
)

KernelModule = TypedDict(
    "KernelModule",
    {
        "name": str,
        "size": str,
        "used_by": str,
        "Module Name": str,
        "Display Name": str,
        "Driver Type": str,
        "Start Mode": str,
        "State": str,
        "Status": str,
        "error": str,
    },
    total=False,
)


class KernelModulesResult(TypedDict, total=False):
    success: bool
    modules: list[KernelModule]
    error: str


# --- get_process_details ---------------------------------------------------------

PROCESS_DETAIL_FIELDS = (
    "pid",
    "name",
    "username",
    "status",
    "cpu_percent",
    "memory_info",
    "cmdline",
    "create_time",
)


class ProcessDetail(TypedDict, total=False):
    pid: int
    name: str | None
    username: str | None
    status: str | None
    cpu_percent: float | None
    memory_info: list[int] | None
    cmdline: list[str] | None
    create_time: float | None


class ProcessDetailsResult(TypedDict, total=False):
    success: bool
    processes: list[ProcessDetail]
    error: str


# --- query_system_logs --------------------------------------------------------------

LOG_FIELDS = (
    "MESSAGE",
    "Message",
    "PRIORITY",
    "UNIT",
    "__REALTIME_TIMESTAMP",
    "TimeCreated",
    "Id",
    "LevelDisplayName",
    "ProviderName",
    "error",
)


SystemLogRow = TypedDict(
    "SystemLogRow",
    {
        "MESSAGE": str,
        "Message": str,
        "PRIORITY": int,
        "UNIT": str,
        "__REALTIME_TIMESTAMP": str,
        "TimeCreated": str,
        "Id": int,
        "LevelDisplayName": str,
        "ProviderName": str,
        "error": str,
    },
    total=False,
)


class SystemLogsResult(TypedDict, total=False):
    success: bool
    logs: list[SystemLogRow]
    error: str


# --- get_management_capabilities ----------------------------------------------------

MANAGED_ROOT_FIELDS = ("configured", "accessible", "path_disclosed")
POLICY_FIELDS = (
    "host_mutations",
    "filesystem_mutations",
    "sensitive_reads",
    "network_probes",
    "per_operation_approval_required",
    "mutations_serialized",
    "blocking_operation_limit",
)
BOUNDARY_FIELDS = (
    "transport",
    "network_transport",
    "authentication_configured",
    "tls_boundary_configured",
    "ready",
)
CAPABILITY_FIELDS = (
    "success",
    "manager",
    "managed_root",
    "policy",
    "transport_boundary",
)


class ManagedRoot(TypedDict, total=False):
    configured: bool
    accessible: bool
    path_disclosed: bool


class PolicyStatus(TypedDict, total=False):
    host_mutations: bool
    filesystem_mutations: bool
    sensitive_reads: bool
    network_probes: bool
    per_operation_approval_required: bool
    mutations_serialized: bool
    blocking_operation_limit: int


class TransportBoundary(TypedDict, total=False):
    transport: str
    network_transport: bool
    authentication_configured: bool
    tls_boundary_configured: bool
    ready: bool


class HealthStatus(TypedDict):
    """The liveness of the server process."""

    status: str
    uptime_seconds: float


class ManagementCapabilities(TypedDict, total=False):
    success: bool
    manager: str
    managed_root: ManagedRoot
    policy: PolicyStatus
    transport_boundary: TransportBoundary
