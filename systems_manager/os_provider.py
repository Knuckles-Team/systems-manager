import abc
import json
import logging
import os
import platform
import subprocess
from pathlib import Path
from typing import Any

import psutil

logger = logging.getLogger(__name__)


class OSProvider(abc.ABC):
    """
    Abstract base class for OS-specific system operations.

    CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
    CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
    """

    def get_process_details(self, pid: int | None = None) -> list[dict[str, Any]]:
        """Cross-platform process details using psutil."""
        processes = []
        attrs = [
            "pid",
            "name",
            "username",
            "status",
            "cpu_percent",
            "memory_info",
            "cmdline",
            "create_time",
        ]

        if pid is not None:
            try:
                p = psutil.Process(pid)
                processes.append(p.as_dict(attrs=attrs))
            except psutil.NoSuchProcess:
                pass
        else:
            for p in psutil.process_iter(attrs):
                processes.append(p.info)
        return processes

    def get_network_connections(self) -> list[dict[str, Any]]:
        """Cross-platform network connections mapping to processes."""
        connections = []

        def format_addr(addr):
            if not addr:
                return None
            if isinstance(addr, str):
                return addr
            if hasattr(addr, "ip") and hasattr(addr, "port"):
                return f"{addr.ip}:{addr.port}"
            return str(addr)

        try:
            for conn in psutil.net_connections(kind="all"):
                connections.append(
                    {
                        "fd": conn.fd,
                        "family": (
                            conn.family.name
                            if hasattr(conn.family, "name")
                            else conn.family
                        ),
                        "type": (
                            conn.type.name if hasattr(conn.type, "name") else conn.type
                        ),
                        "laddr": format_addr(conn.laddr),
                        "raddr": format_addr(conn.raddr),
                        "status": conn.status,
                        "pid": conn.pid,
                    }
                )
        except psutil.AccessDenied:
            logger.warning(
                "Access denied when fetching network connections. Try running as admin/root."
            )
        return connections

    def capture_system_snapshot(self) -> dict[str, Any]:
        """Take a point-in-time snapshot of the system state."""
        return {
            "cpu_percent": psutil.cpu_percent(interval=1),
            "memory": psutil.virtual_memory()._asdict(),
            "disk": psutil.disk_usage(Path.cwd().anchor or os.sep)._asdict(),
            "processes_count": len(psutil.pids()),
            "users": [u.name for u in psutil.users()],
            "boot_time": psutil.boot_time(),
        }

    @abc.abstractmethod
    def list_services(self) -> list[dict[str, Any]]:
        pass

    @abc.abstractmethod
    def manage_service(self, service_name: str, action: str) -> dict[str, Any]:
        pass

    @abc.abstractmethod
    def list_kernel_modules(self) -> list[dict[str, Any]]:
        pass

    @abc.abstractmethod
    def query_system_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        pass

    @abc.abstractmethod
    def start_system_trace(self, session_name: str) -> dict[str, Any]:
        pass

    @abc.abstractmethod
    def stop_system_trace(self, session_name: str) -> dict[str, Any]:
        pass

    @staticmethod
    def unsupported_action(service_name: str, action: str) -> dict[str, Any]:
        """Typed refusal of an action this platform does not map.

        CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
        The refusal carries ``error_code`` ``UNSUPPORTED_ACTION`` and no
        command runs for it (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003).
        """
        return {
            "success": False,
            "error_code": "UNSUPPORTED_ACTION",
            "error": f"Service action '{action}' is not supported on this platform",
            "action": action,
            "service": service_name,
        }


class LinuxProvider(OSProvider):
    """
    Linux-specific implementation of the OSProvider.

    CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
    CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
    """

    def list_services(self) -> list[dict[str, Any]]:
        try:
            # list-units is reliable across systemd systems
            cmd = ["systemctl", "list-units", "--type=service", "--all", "--no-pager"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            services = []
            for line in result.stdout.splitlines():
                if ".service" in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        services.append(
                            {
                                "name": parts[0],
                                "load": parts[1],
                                "active": parts[2],
                                "sub": parts[3],
                                "description": " ".join(parts[4:]),
                            }
                        )
            return services
        except Exception as e:
            return [{"error": f"Failed to list services: {e}"}]

    #: The systemctl verbs this provider maps (CONN-...-R003: one schema,
    #: typed refusal outside this set, no command for a refused action).
    _ACTIONS = frozenset({"start", "stop", "restart", "enable", "disable"})

    def manage_service(self, service_name: str, action: str) -> dict[str, Any]:
        action_key = action.lower()
        if action_key not in self._ACTIONS:
            return self.unsupported_action(service_name, action)
        try:
            cmd = ["sudo", "systemctl", action_key, service_name]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "success": result.returncode == 0,
                "action": action_key,
                "service": service_name,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_kernel_modules(self) -> list[dict[str, Any]]:
        try:
            cmd = ["lsmod"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            modules = []
            for line in result.stdout.splitlines()[1:]:  # skip header
                parts = line.split()
                if len(parts) >= 3:
                    modules.append(
                        {"name": parts[0], "size": parts[1], "used_by": parts[2]}
                    )
            return modules
        except Exception as e:
            return [{"error": f"Failed to list kernel modules: {e}"}]

    def query_system_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        try:
            cmd = ["journalctl", "-n", str(limit), "-o", "json"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logs = []
            for line in result.stdout.splitlines():
                if line.strip():
                    logs.append(json.loads(line))
            return logs
        except Exception as e:
            return [{"error": f"Failed to query system logs: {e}"}]

    def start_system_trace(self, session_name: str) -> dict[str, Any]:
        return {
            "success": False,
            "error": "System tracing (eBPF) requires manual tool execution on Linux currently.",
        }

    def stop_system_trace(self, session_name: str) -> dict[str, Any]:
        return {
            "success": False,
            "error": "System tracing (eBPF) requires manual tool execution on Linux currently.",
        }


class WindowsProvider(OSProvider):
    """
    Windows-specific implementation of the OSProvider.

    CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
    CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry
    """

    def _run_powershell_json(self, command: str) -> Any:
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"{command} | ConvertTo-Json -Depth 2",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return json.loads(result.stdout) if result.stdout.strip() else []
        except Exception as e:
            return {"error": str(e)}

    def list_services(self) -> list[dict[str, Any]]:
        command = "Get-Service | Select-Object Name, DisplayName, Status, StartType"
        res = self._run_powershell_json(command)
        if isinstance(res, list):
            return res
        elif isinstance(res, dict) and "error" not in res:
            return [res]  # single item
        return [res]

    #: The service cmdlets this provider maps to the Windows service control
    #: manager (CONN-...-R003: one schema, typed refusal outside this set).
    _ACTIONS = {
        "start": "Start-Service",
        "stop": "Stop-Service",
        "restart": "Restart-Service",
        "suspend": "Suspend-Service",
        "resume": "Resume-Service",
    }

    def manage_service(self, service_name: str, action: str) -> dict[str, Any]:
        # map common systemd actions to powershell
        action_key = action.lower()
        ps_action = self._ACTIONS.get(action_key)
        if ps_action is None:
            return self.unsupported_action(service_name, action)
        try:
            cmd = ["powershell", "-Command", f"{ps_action} -Name {service_name}"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "success": result.returncode == 0,
                "action": action_key,
                "service": service_name,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_kernel_modules(self) -> list[dict[str, Any]]:
        # Using driverquery on Windows
        try:
            cmd = ["driverquery", "/FO", "CSV"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            lines = result.stdout.splitlines()
            if len(lines) < 2:
                return []
            import csv

            reader = csv.DictReader(lines)
            return [row for row in reader]
        except Exception as e:
            return [{"error": f"Failed to list drivers: {e}"}]

    def query_system_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        command = f"Get-WinEvent -LogName System,Security,Application -MaxEvents {limit} -ErrorAction SilentlyContinue | Select-Object TimeCreated, Id, LevelDisplayName, Message, ProviderName"
        res = self._run_powershell_json(command)
        if isinstance(res, list):
            return res
        elif isinstance(res, dict) and "error" not in res:
            return [res]
        return [res]

    def start_system_trace(self, session_name: str) -> dict[str, Any]:
        try:
            # basic logman start
            cmd = [
                "logman",
                "start",
                session_name,
                "-p",
                "Microsoft-Windows-Kernel-Process",
                "-ets",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def stop_system_trace(self, session_name: str) -> dict[str, Any]:
        try:
            cmd = ["logman", "stop", session_name, "-ets"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}


class DarwinProvider(OSProvider):
    """
    macOS-specific implementation of the OSProvider.

    CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
    CONCEPT:SM-OS.deployment.deep-introspection-telemetry: Deep Introspection Telemetry

    Service lifecycle maps to ``launchctl`` and log read to ``log show``,
    with the same return schema as the other providers
    (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003).
    """

    #: The launchctl verbs this provider maps (the lifecycle actions only).
    _ACTIONS = frozenset({"start", "stop", "restart"})

    def _service_command(self, service_name: str, action: str) -> list[str]:
        if action == "restart":
            # launchctl has no restart verb; kickstart -k restarts in place.
            return ["launchctl", "kickstart", "-k", service_name]
        return ["launchctl", action, service_name]

    def list_services(self) -> list[dict[str, Any]]:
        try:
            cmd = ["launchctl", "list"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            services = []
            for line in result.stdout.splitlines()[1:]:  # skip the header
                parts = line.split("\t")
                if len(parts) >= 3:
                    services.append(
                        {
                            "name": parts[2],
                            "state": parts[1] if parts[1] != "-" else "unknown",
                            "pid": parts[0] if parts[0] != "-" else None,
                        }
                    )
            return services
        except Exception as e:
            return [{"error": f"Failed to list services: {e}"}]

    def manage_service(self, service_name: str, action: str) -> dict[str, Any]:
        action_key = action.lower()
        if action_key not in self._ACTIONS:
            return self.unsupported_action(service_name, action)
        try:
            cmd = self._service_command(service_name, action_key)
            result = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "success": result.returncode == 0,
                "action": action_key,
                "service": service_name,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_kernel_modules(self) -> list[dict[str, Any]]:
        try:
            cmd = ["kextstat"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            modules = []
            for line in result.stdout.splitlines():
                parts = line.split()
                # kextstat rows: index refs address size wired name (version) ...
                if len(parts) >= 6 and parts[0].isdigit():
                    modules.append({"name": parts[5], "size": parts[3]})
            return modules
        except Exception as e:
            return [{"error": f"Failed to list kernel extensions: {e}"}]

    def query_system_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        try:
            cmd = ["log", "show", "--style", "json", "--last", "15m"]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            entries = json.loads(result.stdout) if result.stdout.strip() else []
            if isinstance(entries, dict):
                entries = [entries]
            if not isinstance(entries, list):
                return []
            return entries[-limit:]
        except Exception as e:
            return [{"error": f"Failed to query system logs: {e}"}]

    def start_system_trace(self, session_name: str) -> dict[str, Any]:
        return {
            "success": False,
            "error": "System tracing (DTrace) requires manual tool execution on macOS currently.",
        }

    def stop_system_trace(self, session_name: str) -> dict[str, Any]:
        return {
            "success": False,
            "error": "System tracing (DTrace) requires manual tool execution on macOS currently.",
        }


def get_os_provider() -> OSProvider:
    system = platform.system().lower()
    if system == "windows":
        return WindowsProvider()
    if system == "linux":
        return LinuxProvider()
    if system == "darwin":
        return DarwinProvider()
    raise RuntimeError("Unsupported operating-system provider")
