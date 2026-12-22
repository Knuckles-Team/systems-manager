"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003: service lifecycle parity by platform.

Drives the served ``sm_service_operations`` surface on each platform with a
recorded command runner: start, stop and restart map to ``systemctl``, the
Windows service cmdlets or ``launchctl`` with one return schema, and an
unsupported action refuses with a typed code running no command. The log read
returns the same list-of-records schema on every platform.
"""

from __future__ import annotations

import json
import sys
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

import systems_manager.systems_manager as module
from systems_manager.mcp_server import get_mcp_instance
from systems_manager.os_provider import (
    DarwinProvider,
    LinuxProvider,
    WindowsProvider,
)
from systems_manager.systems_manager import SystemsManagerBase
from systems_manager.tool_models import LOG_FIELDS
from tests.routed_calls import RoutedServer

# Since FastMCP tool routing can be tested directly with call_tool, the server
# is built once here; the autouse fixture below rebuilds it per test.
args, mcp_server, middlewares = get_mcp_instance()
mcp_server = RoutedServer(mcp_server)

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003")

#: One return schema for every lifecycle action on every platform.
LIFECYCLE_SCHEMA = {"success", "action", "service", "stdout", "stderr"}

SUDO = ["/trusted/sudo", "--non-interactive", "--"]
POWERSHELL = [
    "/trusted/powershell.exe",
    "-NoProfile",
    "-NonInteractive",
    "-Command",
]

#: The exact command the managed runner starts for each action.
EXPECTED_COMMANDS = {
    "Linux": {
        "start": [*SUDO, "/trusted/systemctl", "start", "webapp"],
        "stop": [*SUDO, "/trusted/systemctl", "stop", "webapp"],
        "restart": [*SUDO, "/trusted/systemctl", "restart", "webapp"],
    },
    "Windows": {
        "start": [*POWERSHELL, "Start-Service -Name 'webapp'"],
        "stop": [*POWERSHELL, "Stop-Service -Name 'webapp' -Force"],
        "restart": [*POWERSHELL, "Restart-Service -Name 'webapp' -Force"],
    },
    "Darwin": {
        "start": [*SUDO, "/trusted/launchctl", "start", "webapp"],
        "stop": [*SUDO, "/trusted/launchctl", "stop", "webapp"],
        "restart": [
            *SUDO,
            "/trusted/launchctl",
            "kickstart",
            "-k",
            "system/webapp",
        ],
    },
}

#: Canned log output per platform; each provider parses its own format.
CANNED_LOGS = {
    "Linux": '{"MESSAGE": "one"}\n{"MESSAGE": "two"}\n',
    "Windows": '[{"Id": 1, "LevelDisplayName": "Information"}]',
    "Darwin": '[{"eventMessage": "one", "timestamp": "t", "messageType": "Info"}]',
}

PROVIDERS = {
    "Linux": LinuxProvider,
    "Windows": WindowsProvider,
    "Darwin": DarwinProvider,
}


class _RecordedRunner:
    """A recorded command runner: records every command, returns canned output."""

    def __init__(self, stdout: str = "") -> None:
        self.commands: list[list[str]] = []
        self._stdout = stdout

    def __call__(self, cmd: Any, *_args: Any, **_kwargs: Any) -> SimpleNamespace:
        self.commands.append([str(part) for part in cmd])
        return SimpleNamespace(returncode=0, stdout=self._stdout, stderr="")


def _concrete_manager() -> SystemsManagerBase:
    """A minimal concrete manager: only the lifecycle seam is exercised."""

    class _Manager(SystemsManagerBase):
        def _stub(self, *args: Any, **kwargs: Any) -> dict:
            return {"success": True}

        add_repository = _stub
        clean = _stub
        clean_package_cache = _stub
        get_package_info = _stub
        install_applications = _stub
        install_local_package = _stub
        install_snapd = _stub
        list_installed_packages = _stub
        list_upgradable_packages = _stub
        optimize = _stub
        search_package = _stub
        update = _stub

    return _Manager(silent=True)


@pytest.fixture(autouse=True)
def _enabled_test_policy(monkeypatch):
    """Enable the served mutation surface; the harness owns the approval decision."""
    global mcp_server
    mcp_server = RoutedServer(get_mcp_instance()[1])
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_HOST_MUTATIONS", "true")
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS", "true")

    async def approved(*_args, **_kwargs):
        return None

    async def inline_run_blocking(function, *args, **kwargs):
        return function(*args, **kwargs)

    async def inline_ctx_log(*_args, **_kwargs):
        return None

    monkeypatch.setattr("systems_manager.mcp_server.require_approval", approved)
    monkeypatch.setattr("systems_manager.mcp_server.run_blocking", inline_run_blocking)
    monkeypatch.setattr("systems_manager.mcp_server.ctx_log", inline_ctx_log)


@pytest.fixture
def started(monkeypatch) -> list[list[str]]:
    """The commands the managed runner starts; a harmless process runs instead."""
    commands: list[list[str]] = []
    spawn = module._spawn_managed_process

    def record(argv, env_overrides):
        commands.append(list(argv))
        return spawn([sys.executable, "-c", "print('done')"], env_overrides)

    monkeypatch.setattr(module, "_spawn_managed_process", record)
    monkeypatch.setattr(
        module, "_resolve_trusted_executable", lambda name: f"/trusted/{name}"
    )
    monkeypatch.setattr(module, "_windows_process_is_admin", lambda: True)
    monkeypatch.setattr("os.geteuid", lambda: 1000, raising=False)
    return commands


def _on(system: str):
    """The platform under test; macOS uses the detection the server ships with."""
    stack = ExitStack()
    stack.enter_context(patch("platform.system", return_value=system))
    if system != "Darwin":
        stack.enter_context(
            patch(
                "systems_manager.mcp_server.detect_and_create_manager",
                return_value=_concrete_manager(),
            )
        )
    return stack


@pytest.mark.parametrize("system", ["Linux", "Windows", "Darwin"])
async def test_service_lifecycle_parity_by_platform(
    system: str, started: list[list[str]]
) -> None:
    """The served lifecycle chain reaches parity on all three platforms."""
    provider = PROVIDERS[system]()
    with _on(system):
        for verb in ("start", "stop", "restart"):
            for tool in (f"sm_service_{verb}_service", f"manage_service_{verb}"):
                started.clear()
                res = await mcp_server.call_tool(
                    tool, {"service_name": "webapp", "confirm": True}
                )
                data = json.loads(res.content[0].text)
                data = data.get("result", data)
                assert set(data) == LIFECYCLE_SCHEMA, tool
                assert data["success"] is True
                assert (data["action"], data["service"]) == (verb, "webapp")
                assert data["stdout"].strip() == "done"
                assert started == [EXPECTED_COMMANDS[system][verb]], tool

        # An unsupported action refuses with a typed code and runs no command.
        started.clear()
        refused = provider.manage_service("webapp", "purge")
        assert refused["success"] is False
        assert refused["error_code"] == "UNSUPPORTED_ACTION"
        assert refused["service"] == "webapp"
        assert started == []

    # The log read answers with records of the served log model.
    log_runner = _RecordedRunner(stdout=CANNED_LOGS[system])
    with patch("systems_manager.os_provider.subprocess.run", log_runner):
        entries = provider.query_system_logs(limit=10)
    assert 0 < len(entries) <= 10
    assert all(set(entry) & set(LOG_FIELDS) for entry in entries)


@pytest.mark.parametrize("system", ["Linux", "Windows", "Darwin"])
@pytest.mark.parametrize("name", ["x; Remove-Item y", "a' -Force; b", "--now", ""])
async def test_a_service_name_is_never_a_command(
    system: str, name: str, started: list[list[str]]
) -> None:
    """A name with command text is refused by both tools and starts nothing."""
    with _on(system):
        for tool in ("sm_service_stop_service", "manage_service_stop"):
            res = await mcp_server.call_tool(
                tool, {"service_name": name, "confirm": True}
            )
            data = json.loads(res.content[0].text)
            assert data == {"success": False, "error": "Operation failed"}, tool
    assert started == []


async def test_a_failed_action_is_not_reported_as_success(monkeypatch) -> None:
    """The outer answer carries the outcome of the command."""
    monkeypatch.setattr(
        module, "run_managed_command", lambda *_a, **_k: {"success": False}
    )
    with _on("Linux"):
        res = await mcp_server.call_tool(
            "manage_service_stop", {"service_name": "webapp", "confirm": True}
        )
    data = json.loads(res.content[0].text)
    assert data["success"] is False
    assert data["result"]["action"] == "stop"


async def test_macos_answers_the_other_service_operations() -> None:
    """macOS lists its services and refuses what it does not map."""
    listing = _RecordedRunner("PID\tStatus\tLabel\n41\t0\tcom.a\n-\t0\tcom.b\n")
    with _on("Darwin"), patch("systems_manager.os_provider.subprocess.run", listing):
        res = await mcp_server.call_tool("sm_service_list_services", {})
        assert json.loads(res.content[0].text)["services"] == [
            {"name": "com.a", "active": "active"},
            {"name": "com.b", "active": "inactive"},
        ]
        for tool in ("sm_service_get_service_status", "sm_service_enable_service"):
            res = await mcp_server.call_tool(tool, {"service_name": "com.a"})
            data = json.loads(res.content[0].text)
            assert data["error_code"] == "UNSUPPORTED_ACTION", tool
