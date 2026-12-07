"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003: service lifecycle parity by platform.

Drives the served ``sm_service_operations`` surface on each platform with a
recorded command runner: start, stop and restart map to ``systemctl``, the
Windows service cmdlets or ``launchctl`` with one return schema, and an
unsupported action refuses with a typed code running no command. The log read
returns the same list-of-records schema on every platform.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

from systems_manager.mcp_server import get_mcp_instance
from systems_manager.os_provider import (
    DarwinProvider,
    LinuxProvider,
    WindowsProvider,
)
from systems_manager.systems_manager import SystemsManagerBase
from tests.routed_calls import RoutedServer

# Since FastMCP tool routing can be tested directly with call_tool, the server
# is built once here; the autouse fixture below rebuilds it per test.
args, mcp_server, middlewares = get_mcp_instance()
mcp_server = RoutedServer(mcp_server)

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003")

#: One return schema for every lifecycle action on every platform.
LIFECYCLE_SCHEMA = {"success", "action", "service", "stdout", "stderr"}

#: The exact command each platform's provider runs for each lifecycle action.
EXPECTED_COMMANDS = {
    "Linux": {
        "start": ["sudo", "systemctl", "start", "webapp"],
        "stop": ["sudo", "systemctl", "stop", "webapp"],
        "restart": ["sudo", "systemctl", "restart", "webapp"],
    },
    "Windows": {
        "start": ["powershell", "-Command", "Start-Service -Name webapp"],
        "stop": ["powershell", "-Command", "Stop-Service -Name webapp"],
        "restart": ["powershell", "-Command", "Restart-Service -Name webapp"],
    },
    "Darwin": {
        "start": ["launchctl", "start", "webapp"],
        "stop": ["launchctl", "stop", "webapp"],
        "restart": ["launchctl", "kickstart", "-k", "webapp"],
    },
}

#: Canned log output per platform; each provider parses its own format.
CANNED_LOGS = {
    "Linux": '{"MESSAGE": "one"}\n{"MESSAGE": "two"}\n',
    "Windows": '[{"Id": 1, "LevelDisplayName": "Information"}]',
    "Darwin": '[{"eventType": "logEvent"}]',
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


@pytest.mark.parametrize("system", ["Linux", "Windows", "Darwin"])
async def test_service_lifecycle_parity_by_platform(system: str) -> None:
    """The served lifecycle chain reaches parity on all three platforms."""
    # 1. Provider layer: one schema and the platform's tool per action.
    runner = _RecordedRunner()
    provider = PROVIDERS[system]()
    with patch("systems_manager.os_provider.subprocess.run", runner):
        for action in ("start", "stop", "restart"):
            result = provider.manage_service("webapp", action)
            assert set(result) == LIFECYCLE_SCHEMA
            assert result["success"] is True
            assert result["action"] == action
            assert result["service"] == "webapp"

        # An unsupported action refuses with a typed code and runs no command.
        refused = provider.manage_service("webapp", "purge")
        assert refused["success"] is False
        assert refused["error_code"] == "UNSUPPORTED_ACTION"
        assert refused["service"] == "webapp"

        # The log read answers with the same list-of-records schema.
        log_runner = _RecordedRunner(stdout=CANNED_LOGS[system])
        with patch("systems_manager.os_provider.subprocess.run", log_runner):
            entries = provider.query_system_logs(limit=10)
        assert isinstance(entries, list)
        assert all(isinstance(entry, dict) for entry in entries)
        assert 0 < len(entries) <= 10

    assert runner.commands == [
        EXPECTED_COMMANDS[system][action] for action in ("start", "stop", "restart")
    ]

    # 2. Served surface: sm_service_operations reaches the provider layer.
    for action, verb in (
        ("start_service", "start"),
        ("stop_service", "stop"),
        ("restart_service", "restart"),
    ):
        served_runner = _RecordedRunner()
        with (
            patch("platform.system", return_value=system),
            patch("systems_manager.os_provider.subprocess.run", served_runner),
            patch(
                "systems_manager.mcp_server.detect_and_create_manager",
                return_value=_concrete_manager(),
            ),
        ):
            res = await mcp_server.call_tool(
                "sm_service_operations",
                arguments={"action": action, "service_name": "webapp"},
            )
        data = json.loads(res.content[0].text)
        assert set(data) == LIFECYCLE_SCHEMA
        assert data["success"] is True
        assert data["action"] == verb
        assert served_runner.commands == [EXPECTED_COMMANDS[system][verb]]
