#!/usr/bin/python
import sys
from unittest.mock import Mock

import pytest

# The server parses sys.argv when it is built; pytest's own arguments are not server flags.
sys.argv[1:] = []


@pytest.fixture(autouse=True)
def deployment_pseudonymization_key(monkeypatch):
    """Provide non-production keyed identifiers for provider tests."""

    monkeypatch.setenv("SYSTEMS_MANAGER_PSEUDONYMIZATION_KEY", "test-key-" * 4)


@pytest.fixture(autouse=True)
def private_umask():
    """Managed roots reject group/world-writable dirs; do not depend on the caller's umask."""
    import os

    previous = os.umask(0o022)
    yield
    os.umask(previous)


@pytest.fixture(autouse=True)
def not_a_kubernetes_node(monkeypatch):
    """Keep tests hermetic: the machine running them may itself be a k8s node."""
    monkeypatch.setattr(
        "systems_manager.mcp_server.is_k8s_node", lambda *a, **k: (False, "test")
    )


@pytest.fixture(autouse=True)
def _sdk_approval_verifier(approval_verifier):
    """Install the SDK test verifier, so a destructive served tool can be approved.

    It approves nothing by itself: a call runs only on a reference the test issues
    for that tool, its arguments and the caller (``scion_sdk.testing.approval``).
    """
    return approval_verifier


@pytest.fixture
def mock_logger():
    """Mock logger fixture."""
    return Mock()


@pytest.fixture
def mock_windows_platform(monkeypatch):
    """Mock Windows platform fixture."""
    import platform

    monkeypatch.setattr(platform, "system", lambda: "Windows")
    yield


def _skip_on_windows_interpreter() -> None:
    """Simulating POSIX by patching ``os.name`` breaks pathlib on a real Windows interpreter."""
    if sys.platform == "win32":
        pytest.skip("Linux platform simulation cannot run on a Windows interpreter")


@pytest.fixture
def mock_linux_platform(monkeypatch):
    """Mock Linux platform fixture."""
    import os
    import platform

    _skip_on_windows_interpreter()

    import distro

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(os, "name", "posix")
    # Using a monkeypatch version that works with distro.id as a function or attribute
    try:
        monkeypatch.setattr(distro, "id", lambda: "ubuntu")
    except Exception:
        pass
    yield


@pytest.fixture
def mock_rhel_platform(monkeypatch):
    """Mock RHEL platform fixture."""
    import os
    import platform

    _skip_on_windows_interpreter()

    import distro

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(os, "name", "posix")
    try:
        monkeypatch.setattr(distro, "id", lambda: "rhel")
    except Exception:
        pass
    yield


@pytest.fixture
def mock_arch_platform(monkeypatch):
    """Mock Arch platform fixture."""
    import os
    import platform

    _skip_on_windows_interpreter()

    import distro

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(os, "name", "posix")
    try:
        monkeypatch.setattr(distro, "id", lambda: "arch")
    except Exception:
        pass
    yield


@pytest.fixture
def temp_home(tmp_path, monkeypatch):
    """Mock HOME directory fixture."""
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOMEPATH", str(home))
    monkeypatch.setenv("HOMEDRIVE", "C:")
    return home


@pytest.fixture
def mcp_context_mock():
    """Mock MCP context fixture."""
    mock_ctx = Mock()
    # Add async methods if needed, but for now just a Mock
    return mock_ctx


@pytest.fixture
def mock_requests_get(monkeypatch):
    """Mock requests.get fixture."""
    import requests

    mock_resp = Mock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"assets": []}
    mock_resp.content = b"fake content"
    mock_resp.raise_for_status = Mock()

    monkeypatch.setattr(requests, "get", lambda *args, **_kwargs: mock_resp)
    return mock_resp
