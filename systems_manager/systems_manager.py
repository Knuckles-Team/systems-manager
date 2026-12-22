#!/usr/bin/env python
import argparse
import base64
import hashlib
import ipaddress
import json
import logging
import os
import platform
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any, BinaryIO, Literal, NamedTuple
from urllib.parse import urlsplit

import distro
import psutil
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from scion_sdk.config import setting

_MAX_MANAGED_FILE_BYTES = 8 * 1024 * 1024
_MAX_LOCAL_PACKAGE_BYTES = 2 * 1024 * 1024 * 1024
_MAX_FILESYSTEM_RESULTS = 10_000
_MAX_FILESYSTEM_VISITED_ENTRIES = 50_000
_MAX_FILESYSTEM_SCAN_BYTES = 64 * 1024 * 1024
_MAX_FILESYSTEM_RESPONSE_BYTES = 1024 * 1024
_MAX_GREP_LINE_BYTES = 16 * 1024
_MAX_FILESYSTEM_SCAN_SECONDS = 5.0
_MAX_COMMAND_ARGS = 128
_MAX_COMMAND_ARG_BYTES = 4_096
_MAX_COMMAND_BYTES = 32_768
_MAX_COMMAND_OUTPUT_BYTES = 64 * 1024
_DEFAULT_COMMAND_TIMEOUT_SECONDS = 120
_MAX_COMMAND_TIMEOUT_SECONDS = 3_600
_COMMAND_TERMINATION_GRACE_SECONDS = 3
_LONG_RUNNING_EXECUTABLES = frozenset(
    {
        "apt",
        "apt-get",
        "cleanmgr",
        "cleanmgr.exe",
        "dnf",
        "dpkg",
        "pacman",
        "snap",
        "uv",
        "winget",
        "winget.exe",
        "zypper",
    }
)
_MANAGED_EXECUTABLES = frozenset(
    {
        "add-apt-repository",
        "apt",
        "apt-cache",
        "apt-get",
        "bash",
        "cleanmgr",
        "cleanmgr.exe",
        "crontab",
        "dnf",
        "dpkg",
        "fc-cache",
        "firewall-cmd",
        "git",
        "iptables",
        "journalctl",
        "launchctl",
        "ln",
        "netsh",
        "netsh.exe",
        "netstat",
        "pacman",
        "ping",
        "ping.exe",
        "powershell",
        "powershell.exe",
        "python",
        "python.exe",
        "schtasks",
        "schtasks.exe",
        "shutdown.exe",
        "snap",
        "ss",
        "ssh-keygen",
        "systemctl",
        "trash-empty",
        "ufw",
        "uv",
        "winget",
        "winget.exe",
        "zypper",
    }
)
_CHILD_ENV_ALLOWLIST = frozenset(
    {
        "HOME",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "LANG",
        "LC_ALL",
        "NO_PROXY",
        "PATH",
        "REQUESTS_CA_BUNDLE",
        "SSL_CERT_FILE",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "USERPROFILE",
        "UV_NATIVE_TLS",
        "WINDIR",
    }
)


def _validated_timeout_seconds(
    argv: list[str] | tuple[str, ...] | None = None,
    requested: int | None = None,
) -> int:
    """Return a bounded deadline selected for the operation being executed."""
    if requested is not None:
        if isinstance(requested, bool) or not isinstance(requested, int):
            raise ValueError("Managed command timeout must be an integer")
        return max(1, min(requested, _MAX_COMMAND_TIMEOUT_SECONDS))
    executable = Path(argv[0]).name.casefold() if argv else ""
    is_python_install = bool(
        argv
        and executable.startswith("python")
        and list(argv[1:4]) == ["-m", "pip", "install"]
    )
    default = (
        1_800
        if executable in _LONG_RUNNING_EXECUTABLES or is_python_install
        else _DEFAULT_COMMAND_TIMEOUT_SECONDS
    )
    raw = setting("SYSTEMS_MANAGER_COMMAND_TIMEOUT_SECONDS", default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default
    return max(1, min(value, _MAX_COMMAND_TIMEOUT_SECONDS))


_MANAGED_BASH_PROGRAMS = frozenset(
    {
        'source "$1"; nvm install "$2"',
        'source "$1"; nvm use "$2"',
    }
)
_WINDOWS_FEATURE_VERBS = frozenset(
    {"Enable-WindowsOptionalFeature", "Disable-WindowsOptionalFeature"}
)
_FIXED_POWERSHELL_SCRIPTS = frozenset(
    {
        "Get-Service | Select-Object Name,Status,DisplayName | ConvertTo-Json -Depth 3",
        "Get-LocalUser | Select-Object Name,Enabled | ConvertTo-Json -Depth 3",
        "Get-LocalGroup | Select-Object Name | ConvertTo-Json -Depth 3",
        "Get-NetFirewallRule | Select-Object Name,DisplayName,Enabled,Direction,Action | ConvertTo-Json -Depth 3",
        "Get-WindowsOptionalFeature -Online | ConvertTo-Json -Depth 3",
        "Optimize-Volume -DriveLetter C",
        "(Get-CimInstance -ClassName Win32_ComputerSystemProduct).UUID",
        r"Remove-Item -Path $env:LOCALAPPDATA\Packages\Microsoft.DesktopAppInstaller_*\LocalState\DiagOutputDir\* -Recurse -Force -ErrorAction SilentlyContinue",
    }
)
#: Where Linux keeps the hardware key of the machine; only root may read it.
_SYSTEM_UUID_FILE = Path("/sys/class/dmi/id/product_uuid")
_MANAGED_SERVICE_NAME_PATTERN = r"[A-Za-z0-9_.@:-]{1,256}"
_PERMITTED_POWERSHELL_PATTERNS = frozenset(
    {
        rf"Get-Service -Name '{_MANAGED_SERVICE_NAME_PATTERN}' \| Select-Object Name,Status,DisplayName,StartType \| ConvertTo-Json",
        rf"Start-Service -Name '{_MANAGED_SERVICE_NAME_PATTERN}'",
        rf"Stop-Service -Name '{_MANAGED_SERVICE_NAME_PATTERN}' -Force",
        rf"Restart-Service -Name '{_MANAGED_SERVICE_NAME_PATTERN}' -Force",
        rf"Set-Service -Name '{_MANAGED_SERVICE_NAME_PATTERN}' -StartupType (?:Automatic|Disabled)",
        r"Get-EventLog -LogName System -Newest (?:[1-9]\d{0,2}|1000) \| Format-List \| Out-String",
    }
)


def _validated_argv_strings(command: list[str] | tuple[str, ...]) -> list[str]:
    """Validate argv shape plus the per-argument and total byte budgets."""
    if not isinstance(command, (list, tuple)) or not command:
        raise ValueError("A non-empty argument vector is required")
    if len(command) > _MAX_COMMAND_ARGS:
        raise ValueError("Managed command argument limit exceeded")
    argv: list[str] = []
    total = 0
    for argument in command:
        if not isinstance(argument, str) or "\x00" in argument:
            raise ValueError("Managed command contains an invalid argument")
        encoded = argument.encode("utf-8")
        if not encoded or len(encoded) > _MAX_COMMAND_ARG_BYTES:
            raise ValueError("Managed command argument size limit exceeded")
        total += len(encoded)
        argv.append(argument)
    if total > _MAX_COMMAND_BYTES:
        raise ValueError("Managed command size limit exceeded")
    return argv


def _is_current_python(candidate: Path) -> bool:
    """True when `candidate` resolves to the interpreter running this process."""
    try:
        return candidate.resolve(strict=True) == Path(sys.executable).resolve(
            strict=True
        )
    except OSError:
        return False


def _validated_executable_name(argv: list[str]) -> str:
    """Reject caller-supplied paths and executables outside the allowlist."""
    supplied_executable = Path(argv[0])
    executable = supplied_executable.name.casefold()
    python_executable = Path(sys.executable).name.casefold()
    if supplied_executable != Path(supplied_executable.name):
        if not _is_current_python(supplied_executable):
            raise PermissionError("Caller-supplied executable paths are not permitted")
    if executable not in _MANAGED_EXECUTABLES and executable != python_executable:
        if not re.fullmatch(r"python(?:\d+(?:\.\d+)*)?(?:\.exe)?", executable):
            raise PermissionError("Executable is outside the managed allowlist")
    return executable


def _validated_command_argv(command: list[str] | tuple[str, ...]) -> list[str]:
    """Validate a fixed argv vector and reject arbitrary executables."""
    argv = _validated_argv_strings(command)
    _validate_interpreter_policy(argv, _validated_executable_name(argv))
    return argv


def _validate_bash_program(argv: list[str]) -> None:
    """Only the two fixed nvm bootstrap programs may run under bash."""
    if (
        len(argv) != 6
        or argv[1] != "-c"
        or argv[2] not in _MANAGED_BASH_PROGRAMS
        or argv[3] != "nvm"
        or resolve_managed_path(argv[4], must_exist=True).name != "nvm.sh"
    ):
        raise PermissionError("Bash program is outside the managed allowlist")


def _validate_python_program(argv: list[str]) -> None:
    """Only `-m pip install ...` may run under a Python interpreter."""
    if len(argv) < 5 or argv[1:3] != ["-m", "pip"] or argv[3] != "install":
        raise PermissionError("Python program is outside the managed allowlist")


def _is_managed_feature_command(argv: list[str]) -> bool:
    """True for the two fixed Windows optional-feature invocations."""
    if len(argv) != 6 or argv[1] not in _WINDOWS_FEATURE_VERBS:
        return False
    if argv[2] != "-Online" or argv[3] != "-FeatureName" or argv[5] != "-NoRestart":
        return False
    return bool(re.fullmatch(_MANAGED_SERVICE_NAME_PATTERN, argv[4]))


def _validate_powershell_program(argv: list[str]) -> None:
    """Only the fixed scripts and parameterised patterns may run under PowerShell."""
    if _is_managed_feature_command(argv):
        return
    if argv[1:4] != ["-NoProfile", "-NonInteractive", "-Command"] or len(argv) != 5:
        raise PermissionError("PowerShell program is outside the managed allowlist")
    script = argv[4]
    if script in _FIXED_POWERSHELL_SCRIPTS:
        return
    if not any(
        re.fullmatch(pattern, script) for pattern in _PERMITTED_POWERSHELL_PATTERNS
    ):
        raise PermissionError("PowerShell program is outside the managed allowlist")


def _validate_interpreter_policy(argv: list[str], executable: str) -> None:
    """Constrain interpreter-capable executables to fixed internal programs."""
    if executable == "bash":
        _validate_bash_program(argv)
    elif executable.startswith("python"):
        _validate_python_program(argv)
    elif executable in {"powershell", "powershell.exe"}:
        _validate_powershell_program(argv)


def _bounded_stream_reader(stream, output: bytearray, limit: int) -> None:
    """Drain a child stream while retaining only a bounded prefix."""
    try:
        try:
            while True:
                chunk = stream.read(8_192)
                if not chunk:
                    break
                remaining = limit - len(output)
                if remaining > 0:
                    output.extend(chunk[:remaining])
        except (OSError, ValueError):
            return
    finally:
        try:
            stream.close()
        except OSError:
            pass


def filesystem_anchor() -> str:
    """Root of the current volume: ``/`` on POSIX, ``C:\\`` (the cwd drive) on Windows."""
    return Path.cwd().anchor or os.sep


def _trusted_search_directories() -> tuple[Path, ...]:
    """Return administrator-controlled executable directories for this platform."""
    if os.name == "nt":
        windows = Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
        local_app_data = Path(os.environ.get("LOCALAPPDATA", ""))
        directories = (
            windows / "System32",
            windows,
            local_app_data / "Microsoft" / "WindowsApps",
        )
    else:
        directories = tuple(
            Path(path)
            for path in (
                "/usr/local/sbin",
                "/usr/local/bin",
                "/usr/sbin",
                "/usr/bin",
                "/sbin",
                "/bin",
                str(Path(sys.executable).resolve().parent),
            )
        )
    return tuple(dict.fromkeys(directories))


def _windows_path_is_trusted(resolved: Path) -> bool:
    """True when a resolved Windows path sits under an administrator-owned root."""
    attributes = getattr(resolved.stat(), "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if attributes & reparse_flag:
        return False
    windows = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")).resolve()
    program_files = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")).resolve()
    trusted_roots = (windows, program_files / "WindowsApps")
    return any(
        resolved == root or resolved.is_relative_to(root) for root in trusted_roots
    )


def _posix_path_is_trusted(resolved: Path) -> bool:
    """True when the path and every ancestor are owned by root or us, not group-writable."""
    effective_uid = os.geteuid() if hasattr(os, "geteuid") else None
    permitted_owners = {0}
    if effective_uid is not None:
        permitted_owners.add(effective_uid)
    current = resolved
    while True:
        metadata = current.stat()
        if metadata.st_uid not in permitted_owners:
            return False
        if metadata.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return False
        if current.parent == current:
            break
        current = current.parent
    return os.access(resolved, os.X_OK)


def _path_is_trusted_executable(path: Path) -> bool:
    """Check executable type, ownership, and writable ancestors on POSIX."""
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            return False
        if os.name == "nt":
            return _windows_path_is_trusted(resolved)
        return _posix_path_is_trusted(resolved)
    except OSError:
        return False


def _resolve_trusted_executable(executable: str) -> str:
    """Resolve an allowlisted basename without consulting the inherited PATH."""
    supplied = Path(executable)
    if supplied != Path(supplied.name):
        try:
            current_python = Path(sys.executable).resolve(strict=True)
            resolved = supplied.resolve(strict=True)
        except OSError as exc:
            raise PermissionError("Executable path is not trusted") from exc
        if resolved != current_python or not resolved.is_file():
            raise PermissionError("Executable path is not trusted")
        return str(resolved)

    names = [supplied.name]
    if os.name == "nt" and not supplied.suffix:
        names.append(f"{supplied.name}.exe")
    for directory in _trusted_search_directories():
        for name in names:
            candidate = directory / name
            if _path_is_trusted_executable(candidate):
                return str(candidate.resolve(strict=True))
    raise FileNotFoundError("Managed executable is not installed in a trusted location")


def _terminate_posix_group(process: subprocess.Popen, grace_seconds: int) -> int:
    """SIGTERM then SIGKILL the child's whole process group."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        process.terminate()
    try:
        return process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            process.kill()
        return process.wait(timeout=grace_seconds)


def _terminate_windows_tree(process: subprocess.Popen, grace_seconds: int) -> None:
    """Terminate the child and its descendants, then kill whatever survives."""
    try:
        parent = psutil.Process(process.pid)
        descendants = parent.children(recursive=True)
        for child in descendants:
            child.terminate()
        parent.terminate()
        _, alive = psutil.wait_procs([*descendants, parent], timeout=grace_seconds)
        for survivor in alive:
            survivor.kill()
        if alive:
            psutil.wait_procs(alive, timeout=grace_seconds)
    except (psutil.Error, OSError):
        process.terminate()


def _wait_or_kill(process: subprocess.Popen, grace_seconds: int) -> int:
    """Wait for the child, force-killing it if it outlives the grace period."""
    try:
        return process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.wait(timeout=grace_seconds)


def _terminate_process_tree(
    process: subprocess.Popen,
    *,
    grace_seconds: int = _COMMAND_TERMINATION_GRACE_SECONDS,
) -> int:
    """Gracefully terminate a child tree, then force-kill survivors."""
    if process.poll() is not None:
        return int(process.returncode)
    if os.name != "nt":
        return _terminate_posix_group(process, grace_seconds)
    _terminate_windows_tree(process, grace_seconds)
    return _wait_or_kill(process, grace_seconds)


def _windows_process_is_admin() -> bool:
    """True when the hosting Windows process already holds an administrator token."""
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _elevate_argv(argv: list[str]) -> list[str]:
    """Prefix sudo unless the process is already root."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return argv
    return [_resolve_trusted_executable("sudo"), "--non-interactive", "--", *argv]


def _managed_executable_name(
    argv: list[str], command: list[str] | tuple[str, ...], elevated: bool
) -> str:
    """Name of the executable actually being run, seeing through a sudo prefix.

    BUG-CX-081: this used to gate on ``argv[0] == "sudo"`` in addition to
    ``elevated``, but `_elevate_argv` always puts
    `_resolve_trusted_executable("sudo")` -- an ABSOLUTE resolved path, e.g.
    ``/usr/bin/sudo`` -- at argv[0], never the bare string "sudo". That
    condition could never match, so an elevated run's audit-log line always
    named sudo's own basename instead of the wrapped executable. The caller
    already tells us definitively whether elevation was applied via
    ``elevated``; no argv[0] sniffing is needed at all.
    """
    if elevated:
        return Path(argv[-len(command)]).name
    return Path(argv[0]).name


def _spawn_managed_process(
    argv: list[str], env_overrides: dict[str, str] | None
) -> subprocess.Popen:
    """Start an allowlisted argv in its own process group with no inherited stdin."""
    return subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=_minimal_child_environment(env_overrides),
        start_new_session=os.name != "nt",
        creationflags=(
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        ),
    )


def _start_output_readers(
    process: subprocess.Popen,
) -> tuple[list[threading.Thread], bytearray, bytearray]:
    """Start the two bounded reader threads and return them with their buffers."""
    assert process.stdout is not None
    assert process.stderr is not None
    stdout_buffer = bytearray()
    stderr_buffer = bytearray()
    readers = [
        threading.Thread(
            target=_bounded_stream_reader,
            args=(process.stdout, stdout_buffer, _MAX_COMMAND_OUTPUT_BYTES),
            daemon=True,
        ),
        threading.Thread(
            target=_bounded_stream_reader,
            args=(process.stderr, stderr_buffer, _MAX_COMMAND_OUTPUT_BYTES),
            daemon=True,
        ),
    ]
    for reader in readers:
        reader.start()
    return readers, stdout_buffer, stderr_buffer


def _terminate_after_timeout(process: subprocess.Popen) -> int:
    """Kill a timed-out child, falling back to a direct kill if the tree walk fails."""
    try:
        return _terminate_process_tree(process)
    except (OSError, psutil.Error, subprocess.TimeoutExpired):
        process.kill()
        return process.wait(timeout=_COMMAND_TERMINATION_GRACE_SECONDS)


def _join_output_readers(
    process: subprocess.Popen, readers: list[threading.Thread]
) -> bool:
    """Join the reader threads; True when a stream had to be force-closed."""
    cleanup_failed = False
    for reader in readers:
        reader.join(timeout=_COMMAND_TERMINATION_GRACE_SECONDS)
    for reader, stream in zip(readers, (process.stdout, process.stderr), strict=True):
        if reader.is_alive():
            cleanup_failed = True
            stream.close()
            reader.join(timeout=_COMMAND_TERMINATION_GRACE_SECONDS)
    return cleanup_failed


class _CommandRun(NamedTuple):
    """Outcome of waiting on one managed child process."""

    returncode: int
    timed_out: bool
    reader_cleanup_failed: bool


def _await_managed_process(
    process: subprocess.Popen, readers: list[threading.Thread], timeout_seconds: int
) -> _CommandRun:
    """Wait for the child within its timeout, always draining the reader threads."""
    timed_out = False
    try:
        try:
            returncode = process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            returncode = _terminate_after_timeout(process)
    finally:
        reader_cleanup_failed = _join_output_readers(process, readers)
    return _CommandRun(returncode, timed_out, reader_cleanup_failed)


def _managed_command_error(run: _CommandRun) -> str:
    """The redacted error string for a managed command that did not succeed."""
    if run.timed_out:
        return "Managed command timed out"
    if run.reader_cleanup_failed:
        return "Managed command output cleanup failed"
    return "Managed command failed"


def _managed_command_result(
    run: _CommandRun,
    timeout_seconds: int,
    stdout_buffer: bytearray,
    stderr_buffer: bytearray,
    capture_output: bool,
) -> dict[str, Any]:
    """Assemble the public result mapping for one managed command."""
    result: dict[str, Any] = {
        "success": (
            run.returncode == 0 and not run.timed_out and not run.reader_cleanup_failed
        ),
        "returncode": run.returncode,
        "timed_out": run.timed_out,
        "timeout_seconds": timeout_seconds,
        "reader_cleanup_failed": run.reader_cleanup_failed,
        "output_truncated": (
            len(stdout_buffer) >= _MAX_COMMAND_OUTPUT_BYTES
            or len(stderr_buffer) >= _MAX_COMMAND_OUTPUT_BYTES
        ),
    }
    if capture_output:
        result["stdout"] = stdout_buffer.decode("utf-8", errors="replace")
        result["stderr"] = stderr_buffer.decode("utf-8", errors="replace")
    if not result["success"]:
        result["error"] = _managed_command_error(run)
    return result


def _minimal_child_environment(
    overrides: dict[str, str] | None = None,
) -> dict[str, str]:
    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _CHILD_ENV_ALLOWLIST
    }
    environment["PATH"] = os.pathsep.join(
        str(path) for path in _trusted_search_directories()
    )
    for key, value in (overrides or {}).items():
        if key not in {"VIRTUAL_ENV"}:
            raise PermissionError("Child environment override is not permitted")
        if not isinstance(value, str) or "\x00" in value or len(value) > 4_096:
            raise ValueError("Invalid child environment override")
        environment[key] = value
    return environment


def _validated_package_name(value: str) -> str:
    candidate = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+._:@-]{0,255}", candidate):
        raise ValueError("Invalid package identifier")
    return candidate


def _validated_package_names(values: list[str]) -> list[str]:
    if not isinstance(values, list) or not values or len(values) > 64:
        raise ValueError("Package list must contain between 1 and 64 items")
    return [_validated_package_name(value) for value in values]


def _validated_search_query(value: str) -> str:
    candidate = value.strip()
    if (
        not candidate
        or candidate.startswith("-")
        or len(candidate) > 256
        or any(character in candidate for character in ("\x00", "\n", "\r"))
    ):
        raise ValueError("Invalid package search query")
    return candidate


def _is_permitted_package_artifact(candidate: Path, suffixes: tuple[str, ...]) -> bool:
    """True for a real, non-symlink, size-bounded file with an allowed suffix."""
    return (
        candidate.is_file()
        and not candidate.is_symlink()
        and candidate.stat().st_size <= _MAX_LOCAL_PACKAGE_BYTES
        and candidate.name.casefold().endswith(suffixes)
    )


def _local_package_digest_map() -> dict[str, Any]:
    """The deployment-controlled artifact-name to sha256 policy map."""
    raw_digests = str(setting("SYSTEMS_MANAGER_LOCAL_PACKAGE_SHA256_MAP", "")).strip()
    if not raw_digests or len(raw_digests) > 64 * 1024:
        raise PermissionError("A deployment-controlled package digest is required")
    try:
        digest_map = json.loads(raw_digests)
    except json.JSONDecodeError as exc:
        raise ValueError("Local package digest policy is invalid") from exc
    if not isinstance(digest_map, dict) or len(digest_map) > 256:
        raise ValueError("Local package digest policy is invalid")
    return digest_map


def _file_sha256(path: Path) -> str:
    """Streaming SHA-256 of a file, read in 1 MiB chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as package_file:
        for chunk in iter(lambda: package_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validated_local_package(path: str, suffixes: tuple[str, ...]) -> Path:
    candidate = resolve_managed_path(path, must_exist=True)
    if not _is_permitted_package_artifact(candidate, suffixes):
        raise ValueError("Invalid local package artifact")
    expected = _local_package_digest_map().get(managed_display_path(candidate))
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise PermissionError("The local package is not digest-allowlisted")
    if _file_sha256(candidate).casefold() != expected.casefold():
        raise ValueError("Local package digest verification failed")
    return candidate


def _validated_repository_name(value: str | None) -> str:
    candidate = (value or "custom").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", candidate):
        raise ValueError("Invalid repository name")
    return candidate


def _validated_python_requirement(value: str) -> str:
    candidate = value.strip()
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"
        r"(?:\[[A-Za-z0-9_,.-]{1,128}\])?"
        r"(?:(?:===|==|!=|~=|<=|>=|<|>)[A-Za-z0-9.*+!_-]{1,64})?",
        candidate,
    ):
        raise ValueError("Invalid Python package requirement")
    return candidate


def _is_credential_free_https(parsed: Any) -> bool:
    """True for an https URL with a hostname and no credentials, query or fragment."""
    return bool(
        parsed.scheme == "https"
        and parsed.hostname
        and not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment
    )


def _repository_allowlist() -> list[str]:
    """The deployment-controlled list of permitted repository URLs."""
    raw_allowlist = str(
        setting("SYSTEMS_MANAGER_REPOSITORY_ALLOWLIST_JSON", "")
    ).strip()
    if not raw_allowlist or len(raw_allowlist) > 64 * 1024:
        raise PermissionError(
            "A deployment-controlled repository allowlist is required"
        )
    try:
        allowed = json.loads(raw_allowlist)
    except json.JSONDecodeError as exc:
        raise ValueError("Repository allowlist is invalid") from exc
    if (
        not isinstance(allowed, list)
        or len(allowed) > 256
        or not all(isinstance(item, str) for item in allowed)
    ):
        raise ValueError("Repository allowlist is invalid")
    return allowed


def _validated_repository_url(value: str) -> str:
    candidate = value.strip()
    if len(candidate) > 2_048:
        raise ValueError("Repository URL is too long")
    parsed = urlsplit(candidate)
    if not _is_credential_free_https(parsed):
        raise ValueError("Repository URL must be credential-free HTTPS")
    try:
        parsed.hostname.encode("idna")
    except UnicodeError as exc:
        raise ValueError("Invalid repository hostname") from exc
    if candidate not in _repository_allowlist():
        raise PermissionError("Repository URL is not allowlisted")
    return candidate


def _validated_account_name(value: str | None) -> str | None:
    if value in {None, ""}:
        return None
    candidate = value.strip()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", candidate):
        raise ValueError("Invalid account name")
    return candidate


def _validated_host(value: str) -> str:
    candidate = value.strip().rstrip(".")
    if not candidate or len(candidate) > 253 or candidate.startswith("-"):
        raise ValueError("Invalid host")
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        pass
    try:
        encoded = candidate.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Invalid host") from exc
    if any(
        not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
        for label in encoded.split(".")
    ):
        raise ValueError("Invalid host")
    return encoded


class FirewallRuleSpec(BaseModel):
    """A backend-neutral, injection-safe firewall rule."""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$",
        description="Stable rule identifier; the reserved value 'all' is forbidden",
    )
    action: Literal["allow", "deny"] = Field(description="Rule decision")
    direction: Literal["in", "out"] = Field(
        default="in", description="Packet direction"
    )
    protocol: Literal["tcp", "udp"] = Field(description="Transport protocol")
    port: int = Field(ge=1, le=65_535, description="Destination transport port")
    source: str | None = Field(
        default=None, description="Optional canonical source IPv4/IPv6 network"
    )
    destination: str | None = Field(
        default=None, description="Optional canonical destination IPv4/IPv6 network"
    )

    @field_validator("name")
    @classmethod
    def _name_is_not_wildcard(_cls, value: str) -> str:
        if value.casefold() == "all":
            raise ValueError("The wildcard firewall rule name is forbidden")
        return value

    @field_validator("source", "destination")
    @classmethod
    def _canonical_network(_cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            return str(ipaddress.ip_network(value, strict=False))
        except ValueError as exc:
            raise ValueError("Invalid firewall network") from exc

    @model_validator(mode="after")
    def _networks_use_same_address_family(self) -> "FirewallRuleSpec":
        networks = [
            ipaddress.ip_network(value)
            for value in (self.source, self.destination)
            if value is not None
        ]
        if len({network.version for network in networks}) > 1:
            raise ValueError("Firewall networks must use the same address family")
        return self


def _coerce_firewall_rule(
    rule: FirewallRuleSpec | dict[str, Any],
) -> FirewallRuleSpec:
    """Validate a structured rule; command strings are not accepted."""
    if isinstance(rule, FirewallRuleSpec):
        return rule
    if not isinstance(rule, dict):
        raise TypeError("Firewall rules must be structured objects")
    return FirewallRuleSpec.model_validate(rule)


class _FirewallArgs(NamedTuple):
    """Normalised inputs shared by every firewall backend argv builder."""

    spec: FirewallRuleSpec
    port: str
    source: str
    destination: str
    remove: bool


def _firewall_rule_networks(spec: FirewallRuleSpec) -> list[Any]:
    """The rule's declared source/destination networks, in declaration order."""
    return [
        ipaddress.ip_network(value)
        for value in (spec.source, spec.destination)
        if value is not None
    ]


def _ufw_firewall_args(request: _FirewallArgs) -> list[str]:
    spec = request.spec
    return [
        spec.action,
        spec.direction,
        "proto",
        spec.protocol,
        "from",
        request.source,
        "to",
        request.destination,
        "port",
        request.port,
        "comment",
        spec.name,
    ]


def _firewalld_firewall_args(request: _FirewallArgs) -> list[str]:
    spec = request.spec
    if spec.direction != "in":
        raise ValueError("firewalld outbound rules require a separate policy API")
    networks = _firewall_rule_networks(spec)
    family = f' family="ipv{networks[0].version}"' if networks else ""
    source_clause = f' source address="{spec.source}"' if spec.source else ""
    destination_clause = (
        f' destination address="{spec.destination}"' if spec.destination else ""
    )
    verdict = "accept" if spec.action == "allow" else "drop"
    rich_rule = (
        f"rule{family}{source_clause}{destination_clause}"
        f' port port="{request.port}" protocol="{spec.protocol}" {verdict}'
    )
    operation = "--remove-rich-rule=" if request.remove else "--add-rich-rule="
    return [f"{operation}{rich_rule}"]


def _iptables_firewall_args(request: _FirewallArgs) -> list[str]:
    spec = request.spec
    networks = _firewall_rule_networks(spec)
    if any(network.version != 4 for network in networks):
        raise ValueError("IPv6 firewall rules require an ip6tables-specific API")
    arguments = [
        "-D" if request.remove else "-A",
        "INPUT" if spec.direction == "in" else "OUTPUT",
        "-p",
        spec.protocol,
        "-m",
        spec.protocol,
        "--dport",
        request.port,
    ]
    if spec.source:
        arguments.extend(["-s", spec.source])
    if spec.destination:
        arguments.extend(["-d", spec.destination])
    arguments.extend(
        [
            "-m",
            "comment",
            "--comment",
            spec.name,
            "-j",
            "ACCEPT" if spec.action == "allow" else "DROP",
        ]
    )
    return arguments


def _netsh_firewall_args(request: _FirewallArgs) -> list[str]:
    spec = request.spec
    inbound = spec.direction == "in"
    local_ip = request.destination if inbound else request.source
    remote_ip = request.source if inbound else request.destination
    port_field = "localport" if inbound else "remoteport"
    arguments = [
        f"name={spec.name}",
        f"dir={spec.direction}",
        f"protocol={spec.protocol.upper()}",
        f"{port_field}={request.port}",
        f"localip={local_ip}",
        f"remoteip={remote_ip}",
    ]
    if not request.remove:
        arguments.insert(2, f"action={'allow' if spec.action == 'allow' else 'block'}")
    return arguments


_FIREWALL_ARG_BUILDERS: dict[str, Callable[[_FirewallArgs], list[str]]] = {
    "ufw": _ufw_firewall_args,
    "firewalld": _firewalld_firewall_args,
    "iptables": _iptables_firewall_args,
    "netsh": _netsh_firewall_args,
}


def _validated_firewall_args(
    rule: FirewallRuleSpec | dict[str, Any], *, backend: str, remove: bool
) -> list[str]:
    """Generate an exact argv suffix for a supported firewall backend."""
    spec = _coerce_firewall_rule(rule)
    builder = _FIREWALL_ARG_BUILDERS.get(backend)
    if builder is None:
        raise ValueError("Unsupported firewall backend")
    return builder(
        _FirewallArgs(
            spec=spec,
            port=str(spec.port),
            source=spec.source or "any",
            destination=spec.destination or "any",
            remove=remove,
        )
    )


def _count_ufw_rules(stdout: str) -> int:
    return sum(1 for line in stdout.splitlines() if re.match(r"\s*\[\s*\d+\]", line))


def _count_firewalld_rules(stdout: str) -> int:
    return sum(len(line.split()[1:]) for line in stdout.splitlines() if ":" in line)


def _count_iptables_rules(stdout: str) -> int:
    return sum(1 for line in stdout.splitlines() if re.match(r"\s*\d+\s", line))


def _firewall_rule_summary(
    tool: str, result: dict, counter: Callable[[str], int]
) -> dict:
    """Redacted rule-count summary for one firewall backend listing."""
    return {
        "success": result["success"],
        "tool": tool,
        "total": counter(result.get("stdout") or ""),
        "details_redacted": True,
    }


def _windows_firewall_rule_count(result: dict) -> int | None:
    """Rule count from a PowerShell JSON listing, or None when unavailable."""
    if not result["success"]:
        return None
    try:
        rules = json.loads(result.get("stdout", "[]"))
    except json.JSONDecodeError:
        return None
    return len([rules] if isinstance(rules, dict) else rules)


def _opaque_ref(namespace: str, value: str) -> str:
    digest = hashlib.sha256(f"{namespace}\x00{value}".encode()).hexdigest()
    return f"{namespace}:{digest[:16]}"


def _crontab_list_command(user: str | None) -> list[str]:
    """The crontab listing argv, optionally scoped to one account."""
    return ["crontab", "-l", "-u", user] if user else ["crontab", "-l"]


def _parse_crontab_jobs(stdout: str) -> list[dict[str, str]]:
    """Opaque job references and schedules parsed from a crontab listing."""
    jobs: list[dict[str, str]] = []
    for line in stdout.strip().splitlines():
        content = line.strip()
        if not content or content.startswith("#"):
            continue
        fields = content.split(None, 5)
        jobs.append(
            {
                "job_ref": _opaque_ref("cron", content),
                "schedule": " ".join(fields[:5]) if len(fields) >= 6 else "special",
            }
        )
        if len(jobs) >= _MAX_FILESYSTEM_RESULTS:
            break
    return jobs


def _partition_crontab_lines(
    lines: list[str], pattern: str
) -> tuple[list[str], list[str]]:
    """Split crontab lines into (matching the reference, to keep)."""
    removed: list[str] = []
    kept: list[str] = []
    for line in lines:
        target = removed if _opaque_ref("cron", line.strip()) == pattern else kept
        target.append(line)
    return removed, kept


_LOG_PRIORITIES = frozenset(
    {"emerg", "alert", "crit", "err", "warning", "notice", "info", "debug"}
)


def _journalctl_command(
    lines: int, unit: str | None, priority: str | None
) -> list[str]:
    """The journalctl argv for a bounded, optionally filtered log read."""
    command = ["journalctl", "--no-pager", "-n", str(lines)]
    if unit:
        command.extend(["-u", unit])
    if priority:
        command.extend(["-p", priority])
    return command


def _powershell_json_records(result: dict) -> list[Any]:
    """Bounded records from a PowerShell ConvertTo-Json payload."""
    records = json.loads(result.get("stdout", "[]"))
    if isinstance(records, dict):
        records = [records]
    return records[:_MAX_FILESYSTEM_RESULTS]


def _parse_systemctl_units(stdout: str) -> list[dict[str, str]]:
    """Unit records parsed from `systemctl list-units --plain --no-legend`."""
    services: list[dict[str, str]] = []
    for line in stdout.strip().splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4:
            services.append(
                {
                    "name": parts[0],
                    "load": parts[1],
                    "active": parts[2],
                    "sub": parts[3],
                    "description": parts[4] if len(parts) > 4 else "",
                }
            )
    return services


_AUTHORIZED_KEY_TYPES = frozenset(
    {
        "ecdsa-sha2-nistp256",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
        "sk-ecdsa-sha2-nistp256@openssh.com",
        "sk-ssh-ed25519@openssh.com",
        "ssh-ed25519",
        "ssh-rsa",
    }
)


def _validated_public_key(public_key: str) -> str:
    """Validate one OpenSSH public-key line and return its stripped form."""
    candidate = public_key.strip()
    if len(candidate) > 16_384 or any(
        character in candidate for character in ("\x00", "\n", "\r")
    ):
        raise ValueError("Invalid public key")
    fields = candidate.split(None, 2)
    if len(fields) < 2 or fields[0] not in _AUTHORIZED_KEY_TYPES:
        raise ValueError("Unsupported public key type")
    try:
        decoded = base64.b64decode(fields[1], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid public key encoding") from exc
    if not 32 <= len(decoded) <= 16_384:
        raise ValueError("Invalid public key size")
    return candidate


def _prepared_ssh_paths() -> tuple[Path, Path]:
    """Return (~/.ssh, ~/.ssh/authorized_keys), creating the directory at 0700."""
    ssh_dir = Path.home() / ".ssh"
    if ssh_dir.is_symlink():
        raise PermissionError("Symbolic-link SSH directories are not permitted")
    ssh_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    auth_keys = ssh_dir / "authorized_keys"
    if auth_keys.is_symlink():
        raise PermissionError("Symbolic-link key files are not permitted")
    return ssh_dir, auth_keys


def _read_authorized_keys(auth_keys: Path) -> str:
    """Current authorized_keys content, or an empty string when absent."""
    if not auth_keys.exists():
        return ""
    if auth_keys.stat().st_size > _MAX_MANAGED_FILE_BYTES:
        raise ValueError("Authorized key file size limit exceeded")
    return auth_keys.read_text(encoding="utf-8")


def _write_authorized_keys(
    ssh_dir: Path, auth_keys: Path, existing: str, candidate: str
) -> None:
    """Append `candidate` through a 0600 temporary replaced into place."""
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=ssh_dir,
        prefix=".authorized-keys-",
        delete=False,
    ) as handle:
        handle.write(existing.rstrip("\n") + ("\n" if existing else ""))
        handle.write(candidate + "\n")
        handle.flush()
        os.fsync(handle.fileno())
        temporary = Path(handle.name)
    try:
        temporary.chmod(0o600)
        if auth_keys.is_symlink():
            raise PermissionError("Symbolic-link key files are not permitted")
        os.replace(temporary, auth_keys)
    finally:
        temporary.unlink(missing_ok=True)


def _disk_capacity_warnings() -> list[dict[str, Any]]:
    """Opaque records for every mounted filesystem over 90% full."""
    warnings: list[dict[str, Any]] = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            if usage.percent > 90:
                warnings.append(
                    {
                        "disk_ref": _opaque_ref(
                            "disk", f"{part.device}\x00{part.mountpoint}"
                        ),
                        "percent": usage.percent,
                        "free_gb": round(usage.free / (1024**3), 2),
                    }
                )
        except (PermissionError, OSError):
            continue
    return warnings


def _top_memory_processes() -> list[dict[str, Any]]:
    """The ten processes with the largest memory share, as opaque records."""
    ranked = sorted(
        psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]),
        key=lambda p: p.info.get("memory_percent", 0) or 0,
        reverse=True,
    )[:10]
    top: list[dict[str, Any]] = []
    for proc in ranked:
        try:
            info = proc.info
            top.append(
                {
                    "process_ref": _opaque_ref(
                        "process", f"{info['pid']}\x00{info['name']}"
                    ),
                    "cpu_percent": info.get("cpu_percent") or 0,
                    "memory_percent": round(info.get("memory_percent") or 0, 2),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return top


def _resource_warnings(
    cpu_percent: float, memory: Any, swap: Any, disk_warnings: list[dict[str, Any]]
) -> list[str]:
    """Human-readable warnings for CPU, memory, swap and disk pressure."""
    warnings: list[str] = []
    if cpu_percent > 90:
        warnings.append(f"HIGH CPU: {cpu_percent}%")
    if memory.percent > 90:
        warnings.append(f"HIGH MEMORY: {memory.percent}%")
    if swap.percent > 80:
        warnings.append(f"HIGH SWAP: {swap.percent}%")
    for entry in disk_warnings:
        warnings.append(f"DISK CAPACITY HIGH: {entry['percent']}%")
    return warnings


def _listening_connection_record(conn: Any) -> dict[str, Any]:
    """One redacted listening-socket record."""
    address = conn.laddr
    return {
        "local_port": address.port if address else None,
        "listener_ref": _opaque_ref(
            "listener",
            f"{address.ip if address else ''}:"
            f"{address.port if address else ''}:"
            f"{conn.pid or ''}",
        ),
        "status": conn.status,
    }


def _parse_passwd_entries(stream: Iterable[str]) -> list[dict[str, Any]]:
    """Opaque account records parsed from an /etc/passwd stream."""
    users: list[dict[str, Any]] = []
    for line in stream:
        parts = line.strip().split(":")
        if len(parts) >= 7:
            users.append(
                {
                    "user_ref": _opaque_ref("user", parts[0]),
                    "uid": int(parts[2]),
                    "gid": int(parts[3]),
                }
            )
    return users


def _parse_group_entries(stream: Iterable[str]) -> list[dict[str, Any]]:
    """Opaque group records parsed from an /etc/group stream."""
    groups: list[dict[str, Any]] = []
    for line in stream:
        parts = line.strip().split(":")
        if len(parts) >= 4:
            groups.append(
                {
                    "group_ref": _opaque_ref("group", parts[0]),
                    "gid": int(parts[2]),
                    "member_count": len(parts[3].split(",")) if parts[3] else 0,
                }
            )
    return groups


def _parse_package_metadata(output: str) -> dict[str, str]:
    allowed = {
        "architecture",
        "description",
        "license",
        "name",
        "package",
        "summary",
        "version",
    }
    metadata: dict[str, str] = {}
    for line in output.splitlines()[:1_000]:
        key, separator, value = line.partition(":")
        normalized = key.strip().casefold()
        if separator and normalized in allowed and normalized not in metadata:
            metadata[normalized] = value.strip()[:2_048]
    return metadata


def _parse_dnf_installed(stdout: str) -> list[str]:
    """Package names from `dnf list installed`, minus its header lines."""
    packages: list[str] = []
    for line in stdout.strip().splitlines():
        if line.startswith("Installed") or line.startswith("Last"):
            continue
        parts = line.split()
        if not parts:
            continue
        packages.append(parts[0].split(".")[0])
        if len(packages) >= _MAX_FILESYSTEM_RESULTS:
            break
    return packages


def _parse_zypper_search(stdout: str) -> list[dict[str, str]]:
    """Name/description rows from a `zypper search` table."""
    packages: list[dict[str, str]] = []
    for line in stdout.strip().splitlines():
        parts = line.split("|")
        if len(parts) < 3 or parts[0].strip() in ("S", "-", ""):
            continue
        packages.append({"name": parts[1].strip(), "description": parts[2].strip()})
        if len(packages) >= 1_000:
            break
    return packages


def _parse_zypper_updates(stdout: str) -> list[str]:
    """Package names from a `zypper list-updates` table."""
    packages: list[str] = []
    for line in stdout.strip().splitlines():
        parts = line.split("|")
        if len(parts) < 3 or parts[0].strip() in ("S", "-", "", "v"):
            continue
        packages.append(parts[2].strip())
        if len(packages) >= _MAX_FILESYSTEM_RESULTS:
            break
    return packages


def _parse_package_table(output: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in output.splitlines()[:2_000]:
        fields = [field.strip() for field in re.split(r"\s{2,}", line.strip())]
        if (
            len(fields) < 2
            or set(line.strip()) <= {"-", " "}
            or fields[0].casefold() in {"name", "package"}
        ):
            continue
        rows.append(
            {
                "name": fields[0][:256],
                "identifier": fields[1][:256],
                **({"version": fields[2][:128]} if len(fields) > 2 else {}),
            }
        )
        if len(rows) >= 1_000:
            break
    return rows


def _reject_root_link_traversal(candidate: Path) -> None:
    """Refuse a root whose path traverses a symlink or a Windows reparse point."""
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    for component in (candidate, *candidate.parents):
        try:
            component_metadata = component.lstat()
        except OSError:
            continue
        if component.is_symlink() or (
            os.name == "nt"
            and getattr(component_metadata, "st_file_attributes", 0) & reparse_flag
        ):
            raise PermissionError(
                "Managed filesystem root cannot traverse links or reparse points"
            )


def _reject_untrusted_root(metadata: os.stat_result) -> None:
    """Refuse a managed root that is a reparse point or is not privately owned."""
    if os.name == "nt":
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if getattr(metadata, "st_file_attributes", 0) & reparse_flag:
            raise PermissionError("Managed filesystem root cannot be a reparse point")
        return
    effective_uid = os.geteuid() if hasattr(os, "geteuid") else metadata.st_uid
    if metadata.st_uid != effective_uid:
        raise PermissionError("Managed filesystem root has an untrusted owner")
    if metadata.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError("Managed filesystem root cannot be group/world writable")


def managed_filesystem_root() -> Path:
    """Return the administrator-selected root for all MCP filesystem access."""
    configured = str(setting("SYSTEMS_MANAGER_FILESYSTEM_ROOT", "")).strip()
    if not configured:
        raise PermissionError(
            "SYSTEMS_MANAGER_FILESYSTEM_ROOT must explicitly select a data directory"
        )
    candidate = Path(configured).expanduser()
    if not candidate.is_absolute():
        raise ValueError("Managed filesystem root must be an absolute path")
    _reject_root_link_traversal(candidate)
    try:
        root = candidate.resolve(strict=True)
        metadata = root.stat()
    except OSError as exc:
        raise FileNotFoundError("Managed filesystem root does not exist") from exc
    if root == Path(root.anchor):
        raise PermissionError("Managed filesystem root cannot be a volume root")
    if not root.is_dir():
        raise ValueError("Managed filesystem root must be a directory")
    _reject_untrusted_root(metadata)
    return root


def resolve_managed_path(path: str, *, must_exist: bool = False) -> Path:
    """Resolve ``path`` inside the managed root and reject escapes/symlinks.

    Relative paths are interpreted relative to the managed root, never the
    process' ambient working directory. Resolving before the containment check
    also prevents a symlink inside the root from reaching host files outside it.
    """
    root = managed_filesystem_root()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise PermissionError("Path is outside the managed filesystem root") from exc
    if must_exist and not resolved.exists():
        raise FileNotFoundError("Managed path does not exist")
    return resolved


def managed_display_path(path: Path) -> str:
    """Return a portable, non-identifying path relative to the managed root."""
    relative = path.relative_to(managed_filesystem_root())
    return "." if not relative.parts else relative.as_posix()


def _create_exclusive_managed_file(target: Path, payload: str) -> None:
    """Create `target` exclusively at 0600, never following a symlink."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(target, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())


def _replace_managed_file(target: Path, payload: str) -> None:
    """Atomically replace `target` through a 0600 temporary in the same directory."""
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=target.parent,
        prefix=".systems-manager-",
        delete=False,
    ) as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
        temporary = Path(handle.name)
    try:
        temporary.chmod(0o600)
        if target.is_symlink():
            raise PermissionError("Symbolic-link file operations are not permitted")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def atomic_write_managed_text(
    path: Path | str,
    payload: str,
    *,
    create: bool = False,
) -> Path:
    """Write a bounded text file beneath the managed root without following links."""
    if len(payload.encode("utf-8")) > _MAX_MANAGED_FILE_BYTES:
        raise ValueError("Managed file size limit exceeded")
    target = resolve_managed_path(str(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    target = resolve_managed_path(str(target))
    if target.is_symlink():
        raise PermissionError("Symbolic-link file operations are not permitted")
    if create:
        _create_exclusive_managed_file(target, payload)
    else:
        _replace_managed_file(target, payload)
    return target


def setup_logging():
    """Configure metadata-only stderr logging without persistent host data."""
    logger = logging.getLogger(__name__)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.info("Systems manager logging initialized")
    return logger


class _FilesystemScanBudget:
    """Shared global limits for one filesystem request."""

    def __init__(self) -> None:
        self.visited_entries = 0
        self.scanned_bytes = 0
        self.response_bytes = 0
        self.deadline = time.monotonic() + _MAX_FILESYSTEM_SCAN_SECONDS
        self.truncated = False

    def consume_entry(self) -> bool:
        if (
            self.visited_entries >= _MAX_FILESYSTEM_VISITED_ENTRIES
            or time.monotonic() >= self.deadline
        ):
            self.truncated = True
            return False
        self.visited_entries += 1
        return True

    def consume_scan_bytes(self, amount: int) -> bool:
        if amount < 0 or self.scanned_bytes + amount > _MAX_FILESYSTEM_SCAN_BYTES:
            self.truncated = True
            return False
        self.scanned_bytes += amount
        return True

    def consume_response(self, value: str) -> bool:
        size = len(value.encode("utf-8", errors="replace")) + 1
        if self.response_bytes + size > _MAX_FILESYSTEM_RESPONSE_BYTES:
            self.truncated = True
            return False
        self.response_bytes += size
        return True


def _scandir_entries(directory: Path) -> Iterator["os.DirEntry[str]"]:
    """Yield a directory's entries lazily; an unopenable directory yields nothing."""
    try:
        scanner = os.scandir(directory)
    except OSError:
        return
    with scanner:
        yield from scanner


def _scandir_entries_quietly(directory: Path) -> Iterator["os.DirEntry[str]"]:
    """As `_scandir_entries`, but also swallows errors raised mid-iteration."""
    try:
        yield from _scandir_entries(directory)
    except OSError:
        return


def _take_managed_entry(
    entry: "os.DirEntry[str]",
    managed_root: Path,
    recursive: bool,
    pending: list[Path],
) -> Path | None:
    """Queue a managed subdirectory for later, or return a managed file to yield."""
    try:
        if entry.is_symlink():
            return None
        candidate = Path(entry.path).resolve(strict=True)
        candidate.relative_to(managed_root)
        if recursive and entry.is_dir(follow_symlinks=False):
            pending.append(candidate)
        elif entry.is_file(follow_symlinks=False):
            return candidate
    except (OSError, ValueError):
        return None
    return None


def _walk_managed_tree(
    base: Path, budget: _FilesystemScanBudget, recursive: bool
) -> Iterator[Path]:
    """Walk `base` depth-first, bounded by the request-global entry budget."""
    managed_root = managed_filesystem_root()
    pending = [base]
    while pending and not budget.truncated:
        directory = pending.pop()
        for entry in _scandir_entries_quietly(directory):
            if not budget.consume_entry():
                return
            candidate = _take_managed_entry(entry, managed_root, recursive, pending)
            if candidate is not None:
                yield candidate


def _iter_managed_files(
    base: Path, budget: _FilesystemScanBudget, *, recursive: bool = True
) -> Iterator[Path]:
    """Yield files without following links and with a request-global entry budget."""
    if base.is_file() and not base.is_symlink():
        if budget.consume_entry():
            yield base
        return

    yield from _walk_managed_tree(base, budget, recursive)


class _DirectoryListing:
    """Mutable accumulator for one `list_files` request."""

    def __init__(self, recursive: bool, depth: int) -> None:
        self.recursive = recursive
        self.depth = depth
        self.budget = _FilesystemScanBudget()
        self.managed_root = managed_filesystem_root()
        self.items: list[dict[str, str]] = []
        self.pending: list[tuple[Path, int]] = []


def _resolve_listed_entry(
    entry: "os.DirEntry[str]", managed_root: Path
) -> tuple[Path, bool] | None:
    """Resolve a scandir entry to (path, is_directory) inside the managed root."""
    try:
        if entry.is_symlink():
            return None
        entry_path = Path(entry.path).resolve(strict=True)
        entry_path.relative_to(managed_root)
        return entry_path, entry.is_dir(follow_symlinks=False)
    except (OSError, ValueError):
        return None


def _append_listed_item(
    listing: _DirectoryListing,
    entry: "os.DirEntry[str]",
    entry_path: Path,
    is_directory: bool,
) -> bool:
    """Record one entry; False when the response or result budget says stop."""
    item_type = "directory" if is_directory else "file"
    display = managed_display_path(entry_path)
    if not listing.budget.consume_response(f"{entry.name}\x00{item_type}\x00{display}"):
        return False
    listing.items.append({"name": entry.name, "type": item_type, "path": display})
    if len(listing.items) >= _MAX_FILESYSTEM_RESULTS:
        listing.budget.truncated = True
        return False
    return True


def _list_directory_level(
    listing: _DirectoryListing, directory: Path, current_depth: int
) -> None:
    """Append one directory's managed entries, queuing subdirectories to descend."""
    for entry in _scandir_entries(directory):
        if not listing.budget.consume_entry():
            return
        resolved = _resolve_listed_entry(entry, listing.managed_root)
        if resolved is None:
            continue
        entry_path, is_directory = resolved
        if not _append_listed_item(listing, entry, entry_path, is_directory):
            return
        if listing.recursive and is_directory and current_depth + 1 < listing.depth:
            listing.pending.append((entry_path, current_depth + 1))


def _walk_listing(listing: _DirectoryListing, root: Path) -> None:
    """Drive the listing's pending queue until the scan budget is spent."""
    listing.pending.append((root, 0))
    while listing.pending and not listing.budget.truncated:
        directory, current_depth = listing.pending.pop()
        _list_directory_level(listing, directory, current_depth)
        if not listing.recursive:
            break


def _managed_subdirectory(item: "os.DirEntry[str]", managed_root: Path) -> Path | None:
    """Resolve a scandir entry to a managed subdirectory, or None to skip it."""
    try:
        if item.is_symlink() or not item.is_dir(follow_symlinks=False):
            return None
        child = Path(item.path).resolve(strict=True)
        child.relative_to(managed_root)
        return child
    except (OSError, ValueError):
        return None


def _managed_tree_size(child: Path, budget: _FilesystemScanBudget) -> int:
    """Total size of the files under `child`, within the shared scan budget."""
    size = 0
    for candidate in _iter_managed_files(child, budget):
        try:
            size += candidate.stat().st_size
        except OSError:
            continue
    return size


def _disk_usage_entries(
    base: Path, budget: _FilesystemScanBudget, managed_root: Path
) -> list[dict[str, Any]]:
    """Per-subdirectory usage under `base`, stopping when the budget is spent."""
    entries: list[dict[str, Any]] = []
    with os.scandir(base) as children:
        for item in children:
            if not budget.consume_entry():
                break
            child = _managed_subdirectory(item, managed_root)
            if child is None:
                continue
            size = _managed_tree_size(child, budget)
            entries.append(
                {
                    "size_bytes": size,
                    "path": managed_display_path(child),
                    "truncated": budget.truncated,
                }
            )
            if budget.truncated:
                break
    return entries


def _validate_search_pattern(pattern: str, max_length: int) -> None:
    """Reject empty, over-long, or control-character search patterns."""
    if (
        not pattern
        or len(pattern) > max_length
        or any(character in pattern for character in ("\x00", "\n", "\r"))
    ):
        raise ValueError("Invalid search pattern")


class _GrepLine(NamedTuple):
    """Outcome of scanning one logical line of a candidate file."""

    matched: bool
    displayed: bytes
    truncated: bool


def _scan_grep_line(
    handle: BinaryIO, first_fragment: bytes, encoded_pattern: bytes
) -> _GrepLine:
    """Scan one logical line, following continuation reads for over-long lines."""
    displayed = first_fragment[:_MAX_GREP_LINE_BYTES]
    combined_tail = b""
    matched = False
    fragment = first_fragment
    line_truncated = len(first_fragment) > _MAX_GREP_LINE_BYTES
    tail_length = len(encoded_pattern) - 1
    while True:
        searchable = combined_tail + fragment
        match_offset = searchable.find(encoded_pattern)
        if not matched and match_offset >= 0:
            matched = True
            snippet_start = max(0, match_offset - 256)
            displayed = searchable[snippet_start : snippet_start + _MAX_GREP_LINE_BYTES]
        combined_tail = searchable[-tail_length:] if tail_length else b""
        if fragment.endswith(b"\n") or len(fragment) <= _MAX_GREP_LINE_BYTES:
            break
        line_truncated = True
        fragment = handle.readline(_MAX_GREP_LINE_BYTES + 1)
        if not fragment:
            break
    return _GrepLine(matched, displayed, line_truncated)


def _grep_one_file(
    handle: BinaryIO,
    encoded_pattern: bytes,
    display: str,
    budget: "_FilesystemScanBudget",
    matches: list[str],
) -> None:
    """Append `display:line:text` matches from one open file until it is exhausted."""
    line_number = 0
    while True:
        first_fragment = handle.readline(_MAX_GREP_LINE_BYTES + 1)
        if not first_fragment:
            return
        line_number += 1
        scan = _scan_grep_line(handle, first_fragment, encoded_pattern)
        if scan.truncated:
            budget.truncated = True
        if not scan.matched:
            continue
        line = scan.displayed.rstrip(b"\r\n").decode("utf-8", errors="replace")
        match = f"{display}:{line_number}:{line}"
        if not budget.consume_response(match):
            return
        matches.append(match)
        if len(matches) >= _MAX_FILESYSTEM_RESULTS:
            budget.truncated = True
            return


def _grep_candidate_size(
    candidate: Path, budget: "_FilesystemScanBudget"
) -> int | None:
    """Return a scannable candidate's size, or None when it must be skipped."""
    try:
        size = candidate.stat().st_size
    except OSError:
        return None
    if size > _MAX_MANAGED_FILE_BYTES:
        budget.truncated = True
        return None
    return size


def _open_grep_candidate(candidate: Path) -> tuple[str, BinaryIO] | None:
    """Return (display path, open binary handle) or None when unreadable."""
    try:
        display = managed_display_path(candidate.resolve(strict=True))
        return display, candidate.open("rb")
    except (OSError, ValueError):
        return None


def _grep_budget_exhausted(budget: "_FilesystemScanBudget", matches: list[str]) -> bool:
    """True when a truncated request has hit a hard limit and must stop scanning."""
    if not budget.truncated:
        return False
    return (
        len(matches) >= _MAX_FILESYSTEM_RESULTS
        or budget.response_bytes >= _MAX_FILESYSTEM_RESPONSE_BYTES
        or budget.scanned_bytes >= _MAX_FILESYSTEM_SCAN_BYTES
        or time.monotonic() >= budget.deadline
    )


def _grep_candidates(
    candidates: Iterable[Path],
    encoded_pattern: bytes,
    budget: "_FilesystemScanBudget",
    matches: list[str],
) -> None:
    """Scan every candidate file, honouring the request-global scan budget."""
    for candidate in candidates:
        size = _grep_candidate_size(candidate, budget)
        if size is None:
            continue
        if not budget.consume_scan_bytes(size):
            break
        opened = _open_grep_candidate(candidate)
        if opened is None:
            continue
        display, handle = opened
        with handle:
            _grep_one_file(handle, encoded_pattern, display, budget, matches)
        if _grep_budget_exhausted(budget, matches):
            break


class FileSystemManager:
    def __init__(self, manager):
        self.manager = manager
        self.logger = manager.logger

    def list_files(
        self, path: str = ".", recursive: bool = False, depth: int = 1
    ) -> dict:
        try:
            depth = max(1, min(int(depth), 32))
            expanded_path = resolve_managed_path(path, must_exist=True)
            if not expanded_path.is_dir():
                return {"success": False, "error": "Managed path is not a directory"}

            listing = _DirectoryListing(recursive, depth)
            _walk_listing(listing, expanded_path)
            return {
                "success": True,
                "path": managed_display_path(expanded_path),
                "items": listing.items,
                "total": len(listing.items),
                "truncated": listing.budget.truncated,
                "visited_entries": listing.budget.visited_entries,
            }
        except (PermissionError, FileNotFoundError, ValueError):
            return {"success": False, "error": "Operation failed"}
        except Exception as e:
            return {"success": False, "error": type(e).__name__}

    def search_files(self, path: str, pattern: str) -> dict:
        try:
            _validate_search_pattern(pattern, 512)
            expanded_path = resolve_managed_path(path, must_exist=True)
            budget = _FilesystemScanBudget()
            matches: list[str] = []
            for candidate in _iter_managed_files(expanded_path, budget):
                if pattern not in candidate.name:
                    continue
                display = managed_display_path(candidate)
                if not budget.consume_response(display):
                    break
                matches.append(display)
                if len(matches) >= _MAX_FILESYSTEM_RESULTS:
                    budget.truncated = True
                    break
            return {
                "success": True,
                "matches": matches,
                "total": len(matches),
                "truncated": budget.truncated,
                "visited_entries": budget.visited_entries,
            }
        except (PermissionError, FileNotFoundError, ValueError):
            return {"success": False, "error": "Operation failed"}
        except Exception as e:
            return {"success": False, "error": type(e).__name__}

    def grep_files(self, path: str, pattern: str, recursive: bool = False) -> dict:
        try:
            _validate_search_pattern(pattern, 4_096)
            expanded_path = resolve_managed_path(path, must_exist=True)
            budget = _FilesystemScanBudget()
            candidates = _iter_managed_files(expanded_path, budget, recursive=recursive)
            matches: list[str] = []
            _grep_candidates(candidates, pattern.encode("utf-8"), budget, matches)
            return {
                "success": True,
                "matches": "\n".join(matches),
                "path": managed_display_path(expanded_path),
                "truncated": budget.truncated,
                "visited_entries": budget.visited_entries,
                "scanned_bytes": budget.scanned_bytes,
            }
        except (PermissionError, FileNotFoundError, ValueError):
            return {"success": False, "error": "Operation failed"}
        except Exception as e:
            return {"success": False, "error": type(e).__name__}

    @staticmethod
    def _write_managed_file(action: str, expanded_path: Path, content: str | None):
        payload = content or ""
        if len(payload.encode("utf-8")) > _MAX_MANAGED_FILE_BYTES:
            raise ValueError("Managed file size limit exceeded")
        expanded_path.parent.mkdir(parents=True, exist_ok=True)
        # Re-resolve after creating parents to catch a raced symlink -- and,
        # like `atomic_write_managed_text`, actually check the re-resolved
        # result (BUG-CX-082): the comment alone caught nothing.
        target = resolve_managed_path(str(expanded_path))
        if target.is_symlink():
            raise PermissionError("Symbolic-link file operations are not permitted")
        if action == "create":
            _create_exclusive_managed_file(target, payload)
        else:
            _replace_managed_file(target, payload)

    @staticmethod
    def _read_managed_file(expanded_path: Path) -> dict:
        if not expanded_path.is_file():
            return {"success": False, "error": "Managed file not found"}
        if expanded_path.stat().st_size > _MAX_MANAGED_FILE_BYTES:
            raise ValueError("Managed file size limit exceeded")
        with expanded_path.open(encoding="utf-8") as handle:
            return {"success": True, "content": handle.read()}

    def manage_file(self, action: str, path: str, content: str | None = None) -> dict:
        try:
            if action not in {"create", "update", "delete", "read"}:
                return {"success": False, "error": f"Unknown action: {action}"}
            expanded_path = resolve_managed_path(path)
            display_path = managed_display_path(expanded_path)
            if expanded_path.is_symlink():
                raise PermissionError("Symbolic-link file operations are not permitted")
            if action == "read":
                return self._read_managed_file(expanded_path)
            if action == "delete":
                if not expanded_path.is_file():
                    return {"success": False, "error": "Managed file not found"}
                expanded_path.unlink()
                return {"success": True, "message": f"File deleted: {display_path}"}
            self._write_managed_file(action, expanded_path, content)
            return {"success": True, "message": f"File {action}d: {display_path}"}
        except (PermissionError, FileNotFoundError, FileExistsError, ValueError):
            return {"success": False, "error": "Operation failed"}
        except Exception as e:
            return {"success": False, "error": type(e).__name__}


class PythonManager:
    def __init__(self, manager):
        self.manager = manager

    def install_uv(self) -> dict:
        version = str(setting("SYSTEMS_MANAGER_UV_VERSION", "")).strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            return {
                "success": False,
                "error": "SYSTEMS_MANAGER_UV_VERSION must pin an exact release",
            }
        return self.manager.run_command(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-input",
                "--only-binary=:all:",
                "--",
                f"uv=={version}",
            ]
        )

    def create_venv(self, path: str, python_version: str | None = None) -> dict:
        managed_path = resolve_managed_path(path)
        cmd = ["uv", "venv", str(managed_path)]
        if python_version:
            candidate = python_version.strip()
            if not re.fullmatch(r"\d{1,2}(?:\.\d{1,2}){0,2}", candidate):
                raise ValueError("Invalid Python version")
            cmd.extend(["--python", candidate])
        return self.manager.run_command(cmd)

    def install_package(self, package: str, venv_path: str | None = None) -> dict:
        requirement = _validated_python_requirement(package)
        cmd = ["uv", "pip", "install", "--", requirement]
        env_overrides = None
        if venv_path:
            env_overrides = {
                "VIRTUAL_ENV": str(resolve_managed_path(venv_path, must_exist=True))
            }

        return self.manager.run_command(cmd, env_overrides=env_overrides)


class NodeManager:
    def __init__(self, manager):
        self.manager = manager

    def install_nvm(self) -> dict:
        if platform.system() == "Windows":
            return {
                "success": False,
                "error": "NVM for Windows not supported directly via this tool yet. Use nvm-windows installer.",
            }

        revision = str(setting("SYSTEMS_MANAGER_NVM_COMMIT", "")).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            return {
                "success": False,
                "error": "SYSTEMS_MANAGER_NVM_COMMIT must pin an exact commit",
            }
        target = resolve_managed_path(
            setting("SYSTEMS_MANAGER_NVM_DIR", ".agent_data/nvm")
        )
        if target.is_symlink():
            return {"success": False, "error": "NVM target cannot be a symbolic link"}
        target.mkdir(parents=True, exist_ok=True)
        commands = [
            ["git", "-C", str(target), "init", "--quiet"],
            [
                "git",
                "-C",
                str(target),
                "remote",
                "remove",
                "origin",
            ],
            [
                "git",
                "-C",
                str(target),
                "remote",
                "add",
                "origin",
                "https://github.com/nvm-sh/nvm.git",
            ],
            [
                "git",
                "-C",
                str(target),
                "fetch",
                "--depth=1",
                "origin",
                revision,
            ],
            ["git", "-C", str(target), "checkout", "--detach", "FETCH_HEAD"],
        ]
        for index, command in enumerate(commands):
            result = self.manager.run_command(command)
            # Removing a missing origin is expected on first installation.
            if not result.get("success") and index != 1:
                return {"success": False, "error": "Pinned NVM install failed"}
        return {"success": True, "revision": revision}

    @staticmethod
    def _bash_unsupported() -> dict | None:
        """Typed refusal where the nvm bash bootstrap cannot run (Windows)."""
        if platform.system() == "Windows":
            return {
                "success": False,
                "error": "Unsupported on this platform: nvm requires bash; "
                "use nvm-windows or winget on Windows",
                "unsupported_platform": "Windows",
            }
        return None

    def install_node(self, version: str = "--lts") -> dict:
        unsupported = self._bash_unsupported()
        if unsupported:
            return unsupported
        version = self._validated_version(version)
        script = resolve_managed_path(
            os.path.join(
                setting("SYSTEMS_MANAGER_NVM_DIR", ".agent_data/nvm"),
                "nvm.sh",
            ),
            must_exist=True,
        )
        return self.manager.run_command(
            ["bash", "-c", 'source "$1"; nvm install "$2"', "nvm", str(script), version]
        )

    def use_node(self, version: str) -> dict:
        unsupported = self._bash_unsupported()
        if unsupported:
            return unsupported
        version = self._validated_version(version)
        script = resolve_managed_path(
            os.path.join(
                setting("SYSTEMS_MANAGER_NVM_DIR", ".agent_data/nvm"),
                "nvm.sh",
            ),
            must_exist=True,
        )
        return self.manager.run_command(
            ["bash", "-c", 'source "$1"; nvm use "$2"', "nvm", str(script), version]
        )

    @staticmethod
    def _validated_version(version: str) -> str:
        candidate = version.strip()
        if candidate in {"--lts", "node", "stable"} or re.fullmatch(
            r"(?:v?\d+)(?:\.\d+){0,2}|lts/[A-Za-z0-9._-]+", candidate
        ):
            return candidate
        raise ValueError("Invalid Node.js version selector")


def run_managed_command(
    command: list[str] | tuple[str, ...],
    elevated: bool = False,
    *,
    capture_output: bool = False,
    env_overrides: dict[str, str] | None = None,
    timeout_seconds: int | None = None,
    logger: logging.Logger,
) -> dict:
    """Run an allowlisted fixed argv with bounded time and output.

    Shell execution and string commands are intentionally unsupported. On
    Windows, the hosting service must already run with the required token;
    this function never constructs an elevation command string.
    """
    try:
        argv = _validated_command_argv(command)
        operation_argv = list(argv)
        argv[0] = _resolve_trusted_executable(argv[0])
        system = platform.system()
        if elevated and system in {"Linux", "Darwin"}:
            argv = _elevate_argv(argv)
        elif elevated and system == "Windows":
            # The service/process token is the privilege boundary. Never
            # synthesize Start-Process/PowerShell elevation strings.
            if not _windows_process_is_admin():
                return {
                    "success": False,
                    "error": "Operation requires a pre-authorized service account",
                }

        logger.info(
            "Running managed executable=%s",
            _managed_executable_name(argv, command, elevated),
        )
        process = _spawn_managed_process(argv, env_overrides)
        readers, stdout_buffer, stderr_buffer = _start_output_readers(process)
        timeout_seconds = _validated_timeout_seconds(operation_argv, timeout_seconds)
        run = _await_managed_process(process, readers, timeout_seconds)
        result = _managed_command_result(
            run, timeout_seconds, stdout_buffer, stderr_buffer, capture_output
        )
        logger.info("Managed command return code=%s", run.returncode)
        return result
    except Exception as e:
        logger.error("Managed command failed type=%s", type(e).__name__)
        return {"success": False, "error": "Managed command failed"}


class SystemsManagerBase(ABC):
    def __init__(self, silent: bool = False):
        self.silent = silent
        self.logger = setup_logging()
        self.fs_manager = FileSystemManager(self)
        self.python_manager = PythonManager(self)
        self.node_manager = NodeManager(self)

    def log_command(
        self,
        command: list[str] | tuple[str, ...],
        result: subprocess.CompletedProcess | None = None,
        error: Exception | None = None,
    ):
        executable = (
            Path(command[0]).name
            if isinstance(command, (list, tuple)) and command
            else "unknown"
        )
        self.logger.info("Running managed command executable=%s", executable)
        if result:
            self.logger.info("Managed command return code=%s", result.returncode)
        if error:
            self.logger.error("Managed command failed type=%s", type(error).__name__)

    def run_command(
        self,
        command: list[str] | tuple[str, ...],
        elevated: bool = False,
        *,
        capture_output: bool = False,
        env_overrides: dict[str, str] | None = None,
        timeout_seconds: int | None = None,
    ) -> dict:
        """Run one managed command; see :func:`run_managed_command`."""
        return run_managed_command(
            command,
            elevated,
            capture_output=capture_output,
            env_overrides=env_overrides,
            timeout_seconds=timeout_seconds,
            logger=self.logger,
        )

    def reboot(self) -> dict:
        """Reboot the host (the tool layer confirms first)."""
        if platform.system() == "Windows":
            return self.run_command(["shutdown.exe", "/r", "/t", "0"], elevated=True)
        return self.run_command(["systemctl", "reboot"], elevated=True)

    @abstractmethod
    def install_applications(self, apps: list[str]) -> dict:
        pass

    @abstractmethod
    def update(self) -> dict:
        pass

    @abstractmethod
    def clean(self) -> dict:
        pass

    @abstractmethod
    def optimize(self) -> dict:
        pass

    @abstractmethod
    def install_snapd(self) -> dict:
        pass

    @abstractmethod
    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        pass

    @abstractmethod
    def install_local_package(self, file_path: str) -> dict:
        pass

    @abstractmethod
    def search_package(self, query: str) -> dict:
        pass

    @abstractmethod
    def get_package_info(self, package: str) -> dict:
        pass

    @abstractmethod
    def list_installed_packages(self) -> dict:
        pass

    @abstractmethod
    def list_upgradable_packages(self) -> dict:
        pass

    @abstractmethod
    def clean_package_cache(self) -> dict:
        pass

    def install_via_snap(self, app: str) -> dict:
        app = _validated_package_name(app)
        snap_bin = shutil.which("snap")
        if snap_bin is None:
            return {
                "success": False,
                "error": (
                    "Snap prerequisite is unavailable; install and configure "
                    "snapd through an explicitly approved lifecycle operation"
                ),
                "prerequisite": "snapd",
            }
        install_result = self.run_command(["snap", "install", app], elevated=True)
        return {
            "success": install_result["success"],
            "details": install_result,
            "app": app,
        }

    def install_python_modules(self, modules: list[str]) -> dict:
        if not isinstance(modules, list) or not modules or len(modules) > 64:
            return {"success": False, "error": "Invalid Python package list"}
        results: dict[str, Any] = {
            "upgraded_pip": False,
            "installed": [],
            "failed": [],
            "success": True,
        }
        for module in modules:
            try:
                requirement = _validated_python_requirement(module)
            except (TypeError, ValueError):
                results["failed"].append("invalid-requirement")
                results["success"] = False
                continue
            install_cmd = [
                "python",
                "-m",
                "pip",
                "install",
                "--upgrade",
                "--",
                requirement,
            ]
            install_result = self.run_command(install_cmd)
            if install_result["success"]:
                results["installed"].append(requirement)
            else:
                results["failed"].append(requirement)
                results["success"] = False
                self.logger.error("Python package installation failed")
        return results

    def get_os_statistics(self) -> dict:
        return {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "load_avg": os.getloadavg() if hasattr(os, "getloadavg") else "N/A",
        }

    def get_hardware_statistics(self) -> dict:
        return {
            "cpu_percent": psutil.cpu_percent(interval=1),
            "cpu_count": psutil.cpu_count(),
            "memory": psutil.virtual_memory()._asdict(),
            "disk_usage": psutil.disk_usage(filesystem_anchor())._asdict(),
            "network": psutil.net_io_counters()._asdict(),
        }

    def get_system_uuid(self) -> str | None:
        """The hardware UUID of this machine, or None when it cannot be read.

        Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2. Only the graph
        ingestion reads it; no tool returns it.
        """
        if platform.system() == "Windows":
            result = self.run_command(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "(Get-CimInstance -ClassName Win32_ComputerSystemProduct).UUID",
                ],
                capture_output=True,
            )
            value = (result.get("stdout") or "") if result["success"] else ""
        else:
            try:
                value = _SYSTEM_UUID_FILE.read_text(encoding="ascii")
            except (OSError, UnicodeDecodeError):
                self.logger.info("The system UUID is not readable by this process")
                return None
        return value.strip() or None

    def _linux_services(self) -> dict:
        result = self.run_command(
            [
                "systemctl",
                "list-units",
                "--type=service",
                "--all",
                "--no-pager",
                "--plain",
                "--no-legend",
            ],
            capture_output=True,
        )
        if not result["success"]:
            return {"success": False, "error": "Service inventory failed"}
        services = _parse_systemctl_units(result.get("stdout") or "")
        return {"success": True, "services": services, "total": len(services)}

    def _windows_services(self) -> dict:
        result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-Service | Select-Object Name,Status,DisplayName | ConvertTo-Json -Depth 3",
            ],
            capture_output=True,
        )
        if not result["success"]:
            return {"success": False, "error": "Service inventory failed"}
        try:
            services = json.loads(result.get("stdout", "[]"))
        except json.JSONDecodeError:
            return {"success": False, "error": "Failed to parse service list"}
        if isinstance(services, dict):
            services = [services]
        return {"success": True, "services": services, "total": len(services)}

    def list_services(self) -> dict:
        try:
            system = platform.system()
            if system == "Linux":
                return self._linux_services()
            if system == "Windows":
                return self._windows_services()
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_service_status(self, name: str) -> dict:
        try:
            name = self._validated_service_name(name)
            if platform.system() == "Linux":
                result = self.run_command(
                    ["systemctl", "is-active", name], capture_output=True
                )
                state = (result.get("stdout") or "unknown").strip().splitlines()[:1]
                return {
                    "success": result["success"],
                    "service": name,
                    "state": state[0] if state else "unknown",
                    "returncode": result.get("returncode"),
                }
            elif platform.system() == "Windows":
                result = self.run_command(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        f"Get-Service -Name '{name}' | Select-Object Name,Status,DisplayName,StartType | ConvertTo-Json",
                    ],
                    capture_output=True,
                )
                if result["success"]:
                    try:
                        return {
                            "success": True,
                            "service": json.loads(result.get("stdout", "{}")),
                        }
                    except json.JSONDecodeError:
                        pass
                return {
                    "success": result["success"],
                    "service": name,
                    "state": "unknown",
                }
            return {"success": False, "error": f"Unsupported OS: {platform.system()}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _service_lifecycle(self, name: str, action: str) -> dict:
        """Run one lifecycle action through the provider of this platform.

        CONCEPT:SM-OS.deployment.abstracted-os-provider: Abstracted OS Provider
        Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003
        """
        from systems_manager.os_provider import get_os_provider

        return get_os_provider().manage_service(
            self._validated_service_name(name), action, run=self.run_command
        )

    def start_service(self, name: str) -> dict:
        return self._service_lifecycle(name, "start")

    def stop_service(self, name: str) -> dict:
        return self._service_lifecycle(name, "stop")

    def restart_service(self, name: str) -> dict:
        return self._service_lifecycle(name, "restart")

    def enable_service(self, name: str) -> dict:
        name = self._validated_service_name(name)
        if platform.system() == "Linux":
            return self.run_command(["systemctl", "enable", name], elevated=True)
        elif platform.system() == "Windows":
            return self.run_command(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"Set-Service -Name '{name}' -StartupType Automatic",
                ],
                elevated=True,
            )
        return {"success": False, "error": f"Unsupported OS: {platform.system()}"}

    def disable_service(self, name: str) -> dict:
        name = self._validated_service_name(name)
        if platform.system() == "Linux":
            return self.run_command(["systemctl", "disable", name], elevated=True)
        elif platform.system() == "Windows":
            return self.run_command(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"Set-Service -Name '{name}' -StartupType Disabled",
                ],
                elevated=True,
            )
        return {"success": False, "error": f"Unsupported OS: {platform.system()}"}

    @staticmethod
    def _validated_service_name(name: str) -> str:
        candidate = name.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.@:-]{1,256}", candidate):
            raise ValueError("Invalid service name")
        return candidate

    def list_processes(self) -> dict:
        try:
            processes = []
            for proc in psutil.process_iter(
                ["pid", "name", "cpu_percent", "memory_percent", "status"]
            ):
                try:
                    info = proc.info
                    processes.append(
                        {
                            "pid": info["pid"],
                            "process_ref": _opaque_ref(
                                "process", f"{info['pid']}\x00{info['name']}"
                            ),
                            "cpu_percent": info["cpu_percent"],
                            "memory_percent": (
                                round(info["memory_percent"], 2)
                                if info["memory_percent"]
                                else 0
                            ),
                            "status": info["status"],
                        }
                    )
                    if len(processes) >= _MAX_FILESYSTEM_RESULTS:
                        break
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return {"success": True, "processes": processes, "total": len(processes)}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_process_info(self, pid: int) -> dict:
        try:
            if not isinstance(pid, int) or pid <= 0:
                raise ValueError("Invalid process identifier")
            proc = psutil.Process(pid)
            with proc.oneshot():
                info = {
                    "pid": proc.pid,
                    "process_ref": _opaque_ref(
                        "process", f"{proc.pid}\x00{proc.name()}"
                    ),
                    "status": proc.status(),
                    "cpu_percent": proc.cpu_percent(interval=0.1),
                    "memory_percent": round(proc.memory_percent(), 2),
                    "memory_info": proc.memory_info()._asdict(),
                    "create_time": datetime.fromtimestamp(
                        proc.create_time()
                    ).isoformat(),
                    "num_threads": proc.num_threads(),
                }
            return {"success": True, "process": info}
        except psutil.NoSuchProcess:
            return {"success": False, "error": "Process was not found"}
        except psutil.AccessDenied:
            return {"success": False, "error": "Process access was denied"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def kill_process(self, pid: int, signal: int = 15) -> dict:
        try:
            if (
                not isinstance(pid, int)
                or pid in {0, 1, os.getpid(), os.getppid()}
                or pid < 0
                or signal not in {9, 15}
            ):
                raise ValueError("Protected or invalid process target")
            proc = psutil.Process(pid)
            proc.kill() if signal == 9 else proc.terminate()
            return {
                "success": True,
                "message": "Requested process signal was delivered",
            }
        except psutil.NoSuchProcess:
            return {"success": False, "error": "Process was not found"}
        except psutil.AccessDenied:
            return {"success": False, "error": "Process access was denied"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def list_network_interfaces(self) -> dict:
        try:
            interfaces: list[dict[str, Any]] = []
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for iface, addr_list in addrs.items():
                iface_info = {
                    "interface_ref": _opaque_ref("interface", iface),
                    "address_families": [],
                    "is_up": False,
                    "speed": 0,
                }
                if iface in stats:
                    iface_info.update(
                        {
                            "is_up": stats[iface].isup,
                            "speed": stats[iface].speed,
                            "mtu": stats[iface].mtu,
                        }
                    )
                for addr in addr_list:
                    family = str(addr.family)
                    if family not in iface_info["address_families"]:
                        iface_info["address_families"].append(family)
                interfaces.append(iface_info)
            return {"success": True, "interfaces": interfaces}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def list_open_ports(self) -> dict:
        try:
            connections: list[dict[str, Any]] = []
            for conn in psutil.net_connections(kind="inet"):
                if conn.status != "LISTEN":
                    continue
                connections.append(_listening_connection_record(conn))
                if len(connections) >= _MAX_FILESYSTEM_RESULTS:
                    break
            return {"success": True, "ports": connections, "total": len(connections)}
        except psutil.AccessDenied:
            cmd = (
                ["ss", "-tlnp"] if platform.system() == "Linux" else ["netstat", "-an"]
            )
            result = self.run_command(cmd)
            return {
                "success": result["success"],
                "details_redacted": True,
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def ping_host(self, host: str, count: int = 4) -> dict:
        host = _validated_host(host)
        count = max(1, min(int(count), 10))
        flag = "-n" if platform.system() == "Windows" else "-c"
        result = self.run_command(["ping", flag, str(count), host])
        return {
            "success": result["success"],
            "host_ref": _opaque_ref("host", host),
            "returncode": result.get("returncode"),
        }

    def dns_lookup(self, hostname: str) -> dict:
        try:
            hostname = _validated_host(hostname)
            results = socket.getaddrinfo(hostname, None)
            addresses = list(set(addr[4][0] for addr in results))
            return {
                "success": True,
                "hostname_ref": _opaque_ref("host", hostname),
                "address_refs": [_opaque_ref("address", value) for value in addresses],
                "address_count": len(addresses),
            }
        except socket.gaierror:
            return {"success": False, "error": "DNS lookup failed"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def list_disks(self) -> dict:
        try:
            partitions = []
            for part in psutil.disk_partitions(all=False):
                entry = {
                    "disk_ref": _opaque_ref(
                        "disk", f"{part.device}\x00{part.mountpoint}"
                    ),
                    "fstype": part.fstype,
                }
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    entry.update(
                        {
                            "total": usage.total,
                            "used": usage.used,
                            "free": usage.free,
                            "percent": usage.percent,
                        }
                    )
                except (PermissionError, OSError):
                    pass
                partitions.append(entry)
            return {"success": True, "disks": partitions, "total": len(partitions)}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_disk_usage(self, path: str = ".") -> dict:
        try:
            managed_path = resolve_managed_path(path, must_exist=True)
            usage = psutil.disk_usage(managed_path)
            return {
                "success": True,
                "path": managed_display_path(managed_path),
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _windows_local_users(self) -> dict:
        result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-LocalUser | Select-Object Name,Enabled | ConvertTo-Json -Depth 3",
            ],
            capture_output=True,
        )
        if not result["success"]:
            return {"success": False, "error": "User inventory failed"}
        try:
            records = _powershell_json_records(result)
        except json.JSONDecodeError:
            return {"success": False, "error": "Failed to parse user list"}
        users = [
            {
                "user_ref": _opaque_ref("user", str(user.get("Name", "unknown"))),
                "enabled": bool(user.get("Enabled", False)),
            }
            for user in records
        ]
        return {"success": True, "users": users, "total": len(users)}

    def list_users(self) -> dict:
        try:
            system = platform.system()
            if system == "Linux":
                with open("/etc/passwd") as handle:
                    users = _parse_passwd_entries(handle)
                return {"success": True, "users": users, "total": len(users)}
            if system == "Windows":
                return self._windows_local_users()
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _windows_local_groups(self) -> dict:
        result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-LocalGroup | Select-Object Name | ConvertTo-Json -Depth 3",
            ],
            capture_output=True,
        )
        if not result["success"]:
            return {"success": False, "error": "Group inventory failed"}
        try:
            records = _powershell_json_records(result)
        except json.JSONDecodeError:
            return {"success": False, "error": "Failed to parse group list"}
        groups = [
            {"group_ref": _opaque_ref("group", str(group.get("Name", "unknown")))}
            for group in records
        ]
        return {"success": True, "groups": groups, "total": len(groups)}

    def list_groups(self) -> dict:
        try:
            system = platform.system()
            if system == "Linux":
                with open("/etc/group") as handle:
                    groups = _parse_group_entries(handle)
                return {"success": True, "groups": groups, "total": len(groups)}
            if system == "Windows":
                return self._windows_local_groups()
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_system_logs(
        self, unit: str | None = None, lines: int = 100, priority: str | None = None
    ) -> dict:
        try:
            lines = max(1, min(int(lines), 1_000))
            if unit:
                unit = self._validated_service_name(unit)
            if priority and priority not in _LOG_PRIORITIES:
                raise ValueError("Invalid log priority")
            system = platform.system()
            if system == "Linux":
                return self._log_result(
                    _journalctl_command(lines, unit, priority),
                )
            if system == "Windows":
                return self._log_result(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        f"Get-EventLog -LogName System -Newest {lines} | Format-List | Out-String",
                    ],
                )
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _log_result(self, command: list[str]) -> dict:
        """Run a log-reading command and return its stdout only on success."""
        result = self.run_command(command, capture_output=True)
        logs = result.get("stdout", "") if result["success"] else ""
        return {"success": result["success"], "logs": logs}

    def tail_log_file(self, path: str, lines: int = 50) -> dict:
        try:
            managed_path = resolve_managed_path(path, must_exist=True)
            if not managed_path.is_file() or managed_path.is_symlink():
                return {"success": False, "error": "Configured file was not found"}
            if managed_path.stat().st_size > _MAX_MANAGED_FILE_BYTES:
                return {"success": False, "error": "Managed file size limit exceeded"}
            lines = max(1, min(int(lines), 1_000))
            with managed_path.open(errors="replace") as handle:
                tail = deque(handle, maxlen=lines)
            return {
                "success": True,
                "path": managed_display_path(managed_path),
                "lines": len(tail),
                "content": "".join(tail),
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _drive_health_faults(self, warnings: list[str]) -> list[dict[str, Any]]:
        """Optional storage telemetry; never fails the base health endpoint."""
        try:
            from systems_manager.storage_health import drive_health_summary

            drive_summary = drive_health_summary(self)
            warnings.extend(drive_summary.get("warnings", []))
            return drive_summary.get("faults", [])
        except Exception as exc:
            # Storage telemetry is optional and must not make the base
            # health endpoint unavailable on unsupported hosts.
            self.logger.debug(
                "Storage health telemetry unavailable: %s",
                type(exc).__name__,
            )
        return []

    def system_health_check(self) -> dict:
        try:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime = datetime.now() - boot_time
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            swap = psutil.swap_memory()
            disk_warnings = _disk_capacity_warnings()
            top_procs = _top_memory_processes()
            warnings = _resource_warnings(cpu_percent, memory, swap, disk_warnings)
            drive_faults = self._drive_health_faults(warnings)
            load_avg = os.getloadavg() if platform.system() != "Windows" else None
            return {
                "success": True,
                "status": "warning" if warnings else "healthy",
                "warnings": warnings,
                "uptime_seconds": int(uptime.total_seconds()),
                "uptime_human": str(uptime).split(".")[0],
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_available_gb": round(memory.available / (1024**3), 2),
                "swap_percent": swap.percent,
                "disk_warnings": disk_warnings,
                "drive_faults": drive_faults,
                "load_average": load_avg,
                "top_memory_processes": top_procs,
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_uptime(self) -> dict:
        try:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime = datetime.now() - boot_time
            return {
                "success": True,
                "boot_time": boot_time.isoformat(),
                "uptime_seconds": int(uptime.total_seconds()),
                "uptime_human": str(uptime).split(".")[0],
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    @staticmethod
    def _machine_id() -> str | None:
        for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                with open(path, encoding="ascii") as handle:
                    value = handle.read().strip()
            except OSError:
                continue
            if value:
                return value
        if platform.system() == "Windows":
            try:
                import winreg  # type: ignore[import-not-found]

                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Cryptography",
                    0,
                    winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
                ) as key:
                    return str(winreg.QueryValueEx(key, "MachineGuid")[0])
            except OSError:
                return None
        return None

    def get_host_record(self) -> dict:
        """Host record keyed by an opaque host id; carries no hostname."""
        machine_id = self._machine_id()
        if not machine_id:
            return {"success": False, "error": "Host identity unavailable"}
        uptime = self.get_uptime()
        upgradable = self.list_upgradable_packages()
        if not uptime.get("success") or not upgradable.get("success"):
            return {"success": False, "error": "Operation failed"}
        digest = hashlib.sha256(f"systems-manager:host:{machine_id}".encode())
        return {
            "success": True,
            "host_id": digest.hexdigest()[:32],
            "pendingUpdates": int(upgradable["total"]),
            "uptimeSeconds": int(uptime["uptime_seconds"]),
        }

    def _linux_cron_jobs(self, user: str | None) -> dict:
        result = self.run_command(_crontab_list_command(user), capture_output=True)
        jobs = (
            _parse_crontab_jobs(result.get("stdout") or "") if result["success"] else []
        )
        return {"success": True, "jobs": jobs, "total": len(jobs)}

    def _windows_scheduled_tasks(self) -> dict:
        result = self.run_command(
            ["schtasks", "/query", "/fo", "CSV", "/v"],
            capture_output=True,
        )
        return {
            "success": result["success"],
            "total": max(0, len((result.get("stdout") or "").splitlines()) - 1),
            "details_redacted": True,
        }

    def list_cron_jobs(self, user: str | None = None) -> dict:
        try:
            user = _validated_account_name(user)
            system = platform.system()
            if system == "Linux":
                return self._linux_cron_jobs(user)
            if system == "Windows":
                return self._windows_scheduled_tasks()
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def remove_cron_job(self, pattern: str, user: str | None = None) -> dict:
        try:
            if platform.system() != "Linux":
                return {
                    "success": False,
                    "error": "Cron jobs are only supported on Linux",
                }
            user = _validated_account_name(user)
            if not re.fullmatch(r"cron:[0-9a-f]{16}", pattern):
                raise ValueError("An exact cron job reference is required")
            existing = self.run_command(
                _crontab_list_command(user), capture_output=True
            )
            if not existing["success"]:
                return {"success": False, "error": "Failed to read current crontab"}
            lines = (existing.get("stdout") or "").splitlines()
            removed, kept = _partition_crontab_lines(lines, pattern)
            if not removed:
                return {
                    "success": False,
                    "error": "Cron job reference was not found",
                }
            result = self._install_crontab(kept, user)
            return {
                "success": result["success"],
                "message": (
                    f"Removed {len(removed)} cron job(s)"
                    if result["success"]
                    else "Failed"
                ),
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _install_crontab(self, kept: list[str], user: str | None) -> dict:
        """Replace the crontab with `kept` via a 0600 temporary file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".cron", delete=False) as tmp:
            tmp.write("\n".join(kept) + "\n")
            tmp_path = tmp.name
        os.chmod(tmp_path, 0o600)
        try:
            install_cmd = (
                ["crontab", "-u", user, tmp_path] if user else ["crontab", tmp_path]
            )
            return self.run_command(install_cmd, elevated=bool(user))
        finally:
            os.remove(tmp_path)

    def get_firewall_status(self) -> dict:
        try:
            if platform.system() == "Linux":
                if shutil.which("ufw"):
                    r = self.run_command(
                        ["ufw", "status", "verbose"],
                        elevated=True,
                        capture_output=True,
                    )
                    state = (
                        "active"
                        if "status: active" in (r.get("stdout") or "").casefold()
                        else "inactive-or-unknown"
                    )
                    return {
                        "success": r["success"],
                        "tool": "ufw",
                        "state": state,
                    }
                if shutil.which("firewall-cmd"):
                    r = self.run_command(
                        ["firewall-cmd", "--state"],
                        elevated=True,
                        capture_output=True,
                    )
                    return {
                        "success": r["success"],
                        "tool": "firewalld",
                        "state": (
                            (r.get("stdout") or "unknown").strip().splitlines()[:1]
                            or ["unknown"]
                        )[0],
                    }
                r = self.run_command(
                    ["iptables", "-L", "-n", "--line-numbers"], elevated=True
                )
                return {
                    "success": r["success"],
                    "tool": "iptables",
                    "details_redacted": True,
                }
            elif platform.system() == "Windows":
                r = self.run_command(["netsh", "advfirewall", "show", "allprofiles"])
                return {
                    "success": r["success"],
                    "tool": "netsh",
                    "details_redacted": True,
                }
            return {"success": False, "error": f"Unsupported OS: {platform.system()}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def _linux_firewall_rules(self) -> dict:
        if shutil.which("ufw"):
            result = self.run_command(
                ["ufw", "status", "numbered"], elevated=True, capture_output=True
            )
            return _firewall_rule_summary("ufw", result, _count_ufw_rules)
        if shutil.which("firewall-cmd"):
            result = self.run_command(
                ["firewall-cmd", "--list-all"], elevated=True, capture_output=True
            )
            return _firewall_rule_summary("firewalld", result, _count_firewalld_rules)
        result = self.run_command(
            ["iptables", "-L", "-n", "-v", "--line-numbers"],
            elevated=True,
            capture_output=True,
        )
        return _firewall_rule_summary("iptables", result, _count_iptables_rules)

    def _windows_firewall_rules(self) -> dict:
        result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-NetFirewallRule | Select-Object Name,DisplayName,Enabled,Direction,Action "
                "| ConvertTo-Json -Depth 3",
            ],
            capture_output=True,
        )
        total = _windows_firewall_rule_count(result)
        if total is None:
            return {
                "success": result["success"],
                "tool": "netsh",
                "details_redacted": True,
            }
        return {
            "success": True,
            "tool": "netsh",
            "total": total,
            "details_redacted": True,
        }

    def list_firewall_rules(self) -> dict:
        try:
            system = platform.system()
            if system == "Linux":
                return self._linux_firewall_rules()
            if system == "Windows":
                return self._windows_firewall_rules()
            return {"success": False, "error": f"Unsupported OS: {system}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def add_firewall_rule(self, rule: FirewallRuleSpec | dict[str, Any]) -> dict:
        """Add one strongly typed firewall rule using exact backend arguments."""
        try:
            if platform.system() == "Linux":
                if shutil.which("ufw"):
                    arguments = _validated_firewall_args(
                        rule, backend="ufw", remove=False
                    )
                    r = self.run_command(["ufw", *arguments], elevated=True)
                    return {"success": r["success"], "tool": "ufw", "details": r}
                if shutil.which("firewall-cmd"):
                    arguments = _validated_firewall_args(
                        rule, backend="firewalld", remove=False
                    )
                    r = self.run_command(["firewall-cmd", *arguments], elevated=True)
                    return {"success": r["success"], "tool": "firewalld", "details": r}
                arguments = _validated_firewall_args(
                    rule, backend="iptables", remove=False
                )
                r = self.run_command(["iptables", *arguments], elevated=True)
                return {"success": r["success"], "tool": "iptables", "details": r}
            elif platform.system() == "Windows":
                arguments = _validated_firewall_args(
                    rule, backend="netsh", remove=False
                )
                r = self.run_command(
                    ["netsh", "advfirewall", "firewall", "add", "rule", *arguments],
                    elevated=True,
                )
                return {"success": r["success"], "tool": "netsh", "details": r}
            return {"success": False, "error": f"Unsupported OS: {platform.system()}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def remove_firewall_rule(self, rule: FirewallRuleSpec | dict[str, Any]) -> dict:
        """Remove one strongly typed firewall rule using exact backend arguments."""
        try:
            if platform.system() == "Linux":
                if shutil.which("ufw"):
                    arguments = _validated_firewall_args(
                        rule, backend="ufw", remove=True
                    )
                    r = self.run_command(["ufw", "delete", *arguments], elevated=True)
                    return {"success": r["success"], "tool": "ufw", "details": r}
                if shutil.which("firewall-cmd"):
                    arguments = _validated_firewall_args(
                        rule, backend="firewalld", remove=True
                    )
                    r = self.run_command(["firewall-cmd", *arguments], elevated=True)
                    return {"success": r["success"], "tool": "firewalld", "details": r}
                arguments = _validated_firewall_args(
                    rule, backend="iptables", remove=True
                )
                r = self.run_command(["iptables", *arguments], elevated=True)
                return {"success": r["success"], "tool": "iptables", "details": r}
            elif platform.system() == "Windows":
                arguments = _validated_firewall_args(rule, backend="netsh", remove=True)
                r = self.run_command(
                    ["netsh", "advfirewall", "firewall", "delete", "rule"] + arguments,
                    elevated=True,
                )
                return {"success": r["success"], "tool": "netsh", "details": r}
            return {"success": False, "error": f"Unsupported OS: {platform.system()}"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def list_ssh_keys(self) -> dict:
        try:
            ssh_dir = os.path.expanduser("~/.ssh")
            if not os.path.exists(ssh_dir):
                return {
                    "success": True,
                    "keys": [],
                    "message": "No .ssh directory found",
                }
            keys = []
            for filename in os.listdir(ssh_dir):
                filepath = os.path.join(ssh_dir, filename)
                if os.path.isfile(filepath):
                    stat = os.stat(filepath)
                    keys.append(
                        {
                            "key_ref": hashlib.sha256(
                                filename.encode("utf-8")
                            ).hexdigest()[:16],
                            "is_public": filename.endswith(".pub"),
                            "size": stat.st_size,
                            "permissions": oct(stat.st_mode)[-3:],
                        }
                    )
            return {"success": True, "keys": keys, "total": len(keys)}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def generate_ssh_key(
        self,
        key_type: str = "ed25519",
        comment: str = "",
        passphrase: str | None = None,
    ) -> dict:
        try:
            if passphrase:
                return {
                    "success": False,
                    "error": "Secret-bearing key generation requires an external broker",
                }
            key_type = key_type.strip().casefold()
            if key_type not in {"ed25519", "rsa"}:
                raise ValueError("Unsupported SSH key type")
            if len(comment) > 256 or any(
                character in comment for character in ("\x00", "\n", "\r")
            ):
                raise ValueError("Invalid SSH key comment")
            ssh_dir = Path.home() / ".ssh"
            if ssh_dir.is_symlink():
                raise PermissionError("Symbolic-link SSH directories are not permitted")
            ssh_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            key_path = ssh_dir / f"id_{key_type}"
            if key_path.exists() or key_path.is_symlink():
                return {"success": False, "error": "Key already exists"}
            result = self.run_command(
                [
                    "ssh-keygen",
                    "-t",
                    key_type,
                    "-f",
                    str(key_path),
                    "-N",
                    "",
                    "-C",
                    comment,
                ]
            )
            return {
                "success": result["success"],
                "key_ref": _opaque_ref("ssh-key", key_path.name),
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def add_authorized_key(self, public_key: str) -> dict:
        try:
            candidate = _validated_public_key(public_key)
            ssh_dir, auth_keys = _prepared_ssh_paths()
            existing = _read_authorized_keys(auth_keys)
            if candidate in existing.splitlines():
                return {
                    "success": True,
                    "message": "Key already exists in authorized_keys",
                }
            _write_authorized_keys(ssh_dir, auth_keys, existing, candidate)
            return {"success": True, "message": "Public key added to authorized_keys"}
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def list_env_vars(self) -> dict:
        return {
            "success": True,
            "variables": sorted(os.environ),
            "total": len(os.environ),
            "values_redacted": True,
        }

    def get_env_var(self, name: str) -> dict:
        candidate = name.strip()
        allowlist = {
            item.strip()
            for item in str(
                setting("SYSTEMS_MANAGER_ENV_METADATA_ALLOWLIST", "")
            ).split(",")
            if item.strip()
        }
        sensitive = re.search(
            r"(?:KEY|TOKEN|SECRET|PASS|CREDENTIAL|COOKIE|AUTH|USER|HOME|PATH|PWD|HOST|CERT)",
            candidate,
            flags=re.IGNORECASE,
        )
        if candidate not in allowlist or sensitive:
            return {
                "success": False,
                "error": "Environment metadata is not allowlisted",
            }
        value = setting(candidate)
        if value is None:
            return {
                "success": False,
                "error": "Environment variable is not configured",
            }
        return {
            "success": True,
            "name": candidate,
            "configured": True,
        }

    def clean_temp_files(self) -> dict:
        try:
            temp_dir = resolve_managed_path(
                setting("SYSTEMS_MANAGER_TEMP_ROOT", ".agent_data/tmp")
            )
            if temp_dir.is_symlink():
                raise PermissionError("Symbolic-link temp roots are not permitted")
            temp_dir.mkdir(parents=True, exist_ok=True)
            cleaned, errors = 0, 0
            for item_path in list(temp_dir.iterdir())[:_MAX_FILESYSTEM_RESULTS]:
                try:
                    if item_path.is_symlink() or item_path.is_file():
                        item_path.unlink()
                    elif item_path.is_dir():
                        shutil.rmtree(item_path)
                    cleaned += 1
                except (PermissionError, OSError):
                    errors += 1
            return {
                "success": True,
                "cleaned": cleaned,
                "errors": errors,
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}

    def get_disk_space_report(self, path: str = ".", top_n: int = 10) -> dict:
        try:
            base = resolve_managed_path(path, must_exist=True)
            if not base.is_dir():
                return {"success": False, "error": "Base path is not a directory"}
            budget = _FilesystemScanBudget()
            entries = _disk_usage_entries(base, budget, managed_filesystem_root())
            entries.sort(key=lambda item: item["size_bytes"], reverse=True)
            return {
                "success": True,
                "entries": entries[: max(1, min(top_n, 100))],
                "base_path": managed_display_path(base),
                "truncated": budget.truncated,
                "visited_entries": budget.visited_entries,
            }
        except Exception:
            return {"success": False, "error": "Operation failed"}


class AptManager(SystemsManagerBase):
    def __init__(self, silent: bool = False):
        super().__init__(silent)
        self.not_found_msg = "Unable to locate package"

    def install_applications(self, apps: list[str]) -> dict:
        apps = _validated_package_names(apps)
        results = {
            "natively_installed": [],
            "snap_installed": [],
            "failed": [],
            "success": True,
        }
        update_result = self.run_command(["apt", "update"], elevated=True)
        if not update_result["success"]:
            results["success"] = False
            results["update_error"] = update_result.get("error")
            self.logger.error("apt update failed")
        for app in apps:
            install_result = self.run_command(
                ["apt", "install", "-y", "--", app],
                elevated=True,
                capture_output=True,
            )
            if install_result["success"]:
                results["natively_installed"].append(app)
            else:
                if self.not_found_msg in install_result.get("stderr", ""):
                    self.logger.info("Native install failed; trying snap")
                    snap_result = self.install_via_snap(app)
                    if snap_result["success"]:
                        results["snap_installed"].append(app)
                    else:
                        results["failed"].append(app)
                        results["success"] = False
                        self.logger.error("Snap installation failed")
                else:
                    results["failed"].append(app)
                    results["success"] = False
                    self.logger.error("Native installation failed")
        return results

    def update(self) -> dict:
        try:
            update_result = self.run_command(["apt", "update"], elevated=True)
            if not update_result["success"]:
                return {
                    "success": False,
                    "error": "apt update failed",
                    "details": update_result,
                }
            upgrade_result = self.run_command(["apt", "upgrade", "-y"], elevated=True)
            if not upgrade_result["success"]:
                return {
                    "success": False,
                    "error": "apt upgrade failed",
                    "details": upgrade_result,
                }
            return {"success": True, "message": "System and packages updated"}
        except Exception as e:
            self.logger.error(
                "Unexpected error in update: error_type=%s", type(e).__name__
            )
            return {"success": False, "error": "Operation failed"}

    def clean(self) -> dict:
        empty_result = self.run_command(["trash-empty"])
        if empty_result["success"]:
            return {"success": True, "message": "Trash emptied"}
        else:
            return {
                "success": False,
                "error": "Failed to empty trash",
                "details": empty_result,
            }

    def optimize(self) -> dict:
        autoremove_result = self.run_command(["apt", "autoremove", "-y"], elevated=True)
        autoclean_result = self.run_command(["apt", "autoclean"], elevated=True)
        overall_success = autoremove_result["success"] and autoclean_result["success"]
        return {
            "success": overall_success,
            "message": (
                "System optimized" if overall_success else "Partial optimization"
            ),
            "details": {"autoremove": autoremove_result, "autoclean": autoclean_result},
        }

    def install_snapd(self) -> dict:
        result = self.run_command(["apt", "install", "-y", "snapd"], elevated=True)
        return {
            "success": result["success"],
            "details": result,
            "message": (
                "snapd installed" if result["success"] else "Failed to install snapd"
            ),
        }

    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        del name
        repo_url = _validated_repository_url(repo_url)
        add_result = self.run_command(
            ["add-apt-repository", "-y", repo_url], elevated=True
        )
        if add_result["success"]:
            update_result = self.run_command(["apt", "update"], elevated=True)
            return {
                "success": update_result["success"],
                "details": [add_result, update_result],
            }
        return add_result

    def install_local_package(self, file_path: str) -> dict:
        package_path = _validated_local_package(file_path, (".deb",))
        install_result = self.run_command(
            ["dpkg", "-i", str(package_path)], elevated=True
        )
        if install_result["success"]:
            fix_result = self.run_command(["apt", "install", "-f", "-y"], elevated=True)
            return {
                "success": fix_result["success"],
                "details": [install_result, fix_result],
            }
        return install_result

    def search_package(self, query: str):
        query = _validated_search_query(query)
        result = self.run_command(["apt-cache", "search", query], capture_output=True)
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                parts = line.split(" - ", 1)
                if len(parts) == 2:
                    packages.append(
                        {"name": parts[0].strip(), "description": parts[1].strip()}
                    )
                    if len(packages) >= 1_000:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def get_package_info(self, package: str):
        package = _validated_package_name(package)
        result = self.run_command(["apt-cache", "show", package], capture_output=True)
        return {
            "success": result["success"],
            "info": _parse_package_metadata(result.get("stdout", "")),
        }

    def list_installed_packages(self):
        result = self.run_command(["dpkg", "--get-selections"], capture_output=True)
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "install":
                    packages.append(parts[0])
                    if len(packages) >= _MAX_FILESYSTEM_RESULTS:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def list_upgradable_packages(self):
        result = self.run_command(["apt", "list", "--upgradable"], capture_output=True)
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                if "/" in line and "Listing" not in line:
                    packages.append(line.split("/")[0])
                    if len(packages) >= _MAX_FILESYSTEM_RESULTS:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def clean_package_cache(self):
        result = self.run_command(["apt-get", "clean"], elevated=True)
        return {
            "success": result["success"],
            "message": "APT cache cleaned" if result["success"] else "Failed",
        }


class DnfManager(SystemsManagerBase):
    def __init__(self, silent: bool = False):
        super().__init__(silent)
        self.not_found_msg = "Unable to find a match"

    def install_applications(self, apps: list[str]) -> dict:
        apps = _validated_package_names(apps)
        results = {
            "natively_installed": [],
            "snap_installed": [],
            "failed": [],
            "success": True,
        }
        for app in apps:
            install_result = self.run_command(
                ["dnf", "install", "-y", "--", app],
                elevated=True,
                capture_output=True,
            )
            if install_result["success"]:
                results["natively_installed"].append(app)
            else:
                if self.not_found_msg in install_result.get("stderr", ""):
                    self.logger.info("Native install failed; trying snap")
                    snap_result = self.install_via_snap(app)
                    if snap_result["success"]:
                        results["snap_installed"].append(app)
                    else:
                        results["failed"].append(app)
                        results["success"] = False
                else:
                    results["failed"].append(app)
                    results["success"] = False
        return results

    def update(self) -> dict:
        result = self.run_command(["dnf", "update", "-y"], elevated=True)
        return {
            "success": result["success"],
            "message": "System updated" if result["success"] else "Update failed",
            "details": result,
        }

    def clean(self) -> dict:
        result = self.run_command(["dnf", "clean", "all"], elevated=True)
        return {
            "success": result["success"],
            "message": "Cache cleaned" if result["success"] else "Clean failed",
            "details": result,
        }

    def optimize(self) -> dict:
        result = self.run_command(["dnf", "autoremove", "-y"], elevated=True)
        return {
            "success": result["success"],
            "message": "Orphans removed" if result["success"] else "Optimize failed",
            "details": result,
        }

    def install_snapd(self) -> dict:
        result = self.run_command(["dnf", "install", "-y", "snapd"], elevated=True)
        return {
            "success": result["success"],
            "details": result,
            "message": (
                "snapd installed" if result["success"] else "Failed to install snapd"
            ),
        }

    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        del name
        repo_url = _validated_repository_url(repo_url)
        command = ["dnf", "config-manager", "--add-repo", repo_url]
        add_result = self.run_command(command, elevated=True)
        if add_result["success"]:
            update_result = self.run_command(["dnf", "makecache"], elevated=True)
            return {
                "success": update_result["success"],
                "details": [add_result, update_result],
            }
        return add_result

    def install_local_package(self, file_path: str) -> dict:
        package_path = _validated_local_package(file_path, (".rpm",))
        return self.run_command(
            ["dnf", "install", "-y", "--", str(package_path)], elevated=True
        )

    def search_package(self, query: str):
        query = _validated_search_query(query)
        result = self.run_command(["dnf", "search", query], capture_output=True)
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                parts = line.split(" : ", 1)
                if len(parts) == 2 and not line.startswith("="):
                    packages.append(
                        {
                            "name": parts[0].strip().split(".")[0],
                            "description": parts[1].strip(),
                        }
                    )
                    if len(packages) >= 1_000:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def get_package_info(self, package: str):
        package = _validated_package_name(package)
        result = self.run_command(["dnf", "info", package], capture_output=True)
        return {
            "success": result["success"],
            "info": _parse_package_metadata(result.get("stdout", "")),
        }

    def list_installed_packages(self):
        result = self.run_command(["dnf", "list", "installed"], capture_output=True)
        packages = (
            _parse_dnf_installed(result.get("stdout") or "")
            if result["success"]
            else []
        )
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def list_upgradable_packages(self):
        result = self.run_command(["dnf", "check-update"], capture_output=True)
        packages = []
        if result.get("stdout"):
            for line in result["stdout"].strip().splitlines():
                parts = line.split()
                if len(parts) >= 3 and "." in parts[0]:
                    packages.append(parts[0].split(".")[0])
                    if len(packages) >= _MAX_FILESYSTEM_RESULTS:
                        break
        return {"success": True, "packages": packages, "total": len(packages)}

    def clean_package_cache(self):
        result = self.run_command(["dnf", "clean", "all"], elevated=True)
        return {
            "success": result["success"],
            "message": "DNF cache cleaned" if result["success"] else "Failed",
        }


class ZypperManager(SystemsManagerBase):
    def __init__(self, silent: bool = False):
        super().__init__(silent)
        self.not_found_msg = "No provider of"

    def install_applications(self, apps: list[str]) -> dict:
        apps = _validated_package_names(apps)
        results = {
            "natively_installed": [],
            "snap_installed": [],
            "failed": [],
            "success": True,
        }
        for app in apps:
            install_result = self.run_command(
                ["zypper", "install", "-y", "--", app],
                elevated=True,
                capture_output=True,
            )
            if install_result["success"]:
                results["natively_installed"].append(app)
            else:
                if self.not_found_msg in install_result.get("stderr", ""):
                    self.logger.info("Native install failed; trying snap")
                    snap_result = self.install_via_snap(app)
                    if snap_result["success"]:
                        results["snap_installed"].append(app)
                    else:
                        results["failed"].append(app)
                        results["success"] = False
                else:
                    results["failed"].append(app)
                    results["success"] = False
        return results

    def update(self) -> dict:
        result = self.run_command(["zypper", "update", "-y"], elevated=True)
        return {
            "success": result["success"],
            "message": "System updated" if result["success"] else "Update failed",
            "details": result,
        }

    def clean(self) -> dict:
        result = self.run_command(["zypper", "clean", "--all"], elevated=True)
        return {
            "success": result["success"],
            "message": "Cache cleaned" if result["success"] else "Clean failed",
            "details": result,
        }

    def optimize(self) -> dict:
        result = self.run_command(["zypper", "rm", "-u"], elevated=True)
        return {
            "success": result["success"],
            "message": "Unneeded removed" if result["success"] else "Optimize failed",
            "details": result,
        }

    def install_snapd(self) -> dict:
        result = self.run_command(["zypper", "install", "-y", "snapd"], elevated=True)
        return {
            "success": result["success"],
            "details": result,
            "message": (
                "snapd installed" if result["success"] else "Failed to install snapd"
            ),
        }

    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        repo_url = _validated_repository_url(repo_url)
        name = _validated_repository_name(name)
        add_result = self.run_command(
            ["zypper", "addrepo", repo_url, name], elevated=True
        )
        if add_result["success"]:
            refresh_result = self.run_command(["zypper", "refresh"], elevated=True)
            return {
                "success": refresh_result["success"],
                "details": [add_result, refresh_result],
            }
        return add_result

    def install_local_package(self, file_path: str) -> dict:
        package_path = _validated_local_package(file_path, (".rpm",))
        return self.run_command(
            ["zypper", "install", "-y", "--", str(package_path)], elevated=True
        )

    def search_package(self, query: str):
        query = _validated_search_query(query)
        result = self.run_command(["zypper", "search", query], capture_output=True)
        packages = (
            _parse_zypper_search(result.get("stdout") or "")
            if result["success"]
            else []
        )
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def get_package_info(self, package: str):
        package = _validated_package_name(package)
        result = self.run_command(["zypper", "info", package], capture_output=True)
        return {
            "success": result["success"],
            "info": _parse_package_metadata(result.get("stdout", "")),
        }

    def list_installed_packages(self):
        result = self.run_command(
            ["zypper", "search", "--installed-only"], capture_output=True
        )
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                parts = line.split("|")
                if len(parts) >= 2 and parts[0].strip() == "i":
                    packages.append(parts[1].strip())
                    if len(packages) >= _MAX_FILESYSTEM_RESULTS:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def list_upgradable_packages(self):
        result = self.run_command(["zypper", "list-updates"], capture_output=True)
        packages = (
            _parse_zypper_updates(result.get("stdout") or "")
            if result["success"]
            else []
        )
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def clean_package_cache(self):
        result = self.run_command(["zypper", "clean", "--all"], elevated=True)
        return {
            "success": result["success"],
            "message": "Zypper cache cleaned" if result["success"] else "Failed",
        }


class PacmanManager(SystemsManagerBase):
    def __init__(self, silent: bool = False):
        super().__init__(silent)
        self.not_found_msg = "target not found"

    def install_applications(self, apps: list[str]) -> dict:
        apps = _validated_package_names(apps)
        results = {
            "natively_installed": [],
            "snap_installed": [],
            "failed": [],
            "success": True,
        }
        for app in apps:
            install_result = self.run_command(
                ["pacman", "-S", "--noconfirm", "--", app],
                elevated=True,
                capture_output=True,
            )
            if install_result["success"]:
                results["natively_installed"].append(app)
            else:
                if self.not_found_msg in install_result.get("stderr", ""):
                    self.logger.info("Native install failed; trying snap")
                    snap_result = self.install_via_snap(app)
                    if snap_result["success"]:
                        results["snap_installed"].append(app)
                    else:
                        results["failed"].append(app)
                        results["success"] = False
                else:
                    results["failed"].append(app)
                    results["success"] = False
        return results

    def update(self) -> dict:
        result = self.run_command(["pacman", "-Syu", "--noconfirm"], elevated=True)
        return {
            "success": result["success"],
            "message": "System updated" if result["success"] else "Update failed",
            "details": result,
        }

    def clean(self) -> dict:
        result = self.run_command(["pacman", "-Sc", "--noconfirm"], elevated=True)
        return {
            "success": result["success"],
            "message": "Cache cleaned" if result["success"] else "Clean failed",
            "details": result,
        }

    def optimize(self) -> dict:
        query = self.run_command(["pacman", "-Qdtq"], capture_output=True)
        orphans = [
            _validated_package_name(line)
            for line in (query.get("stdout") or "").splitlines()
            if line.strip()
        ][: _MAX_COMMAND_ARGS - 3]
        if not query["success"] or not orphans:
            return {
                "success": query["success"],
                "message": "No removable orphan packages found",
            }
        result = self.run_command(
            ["pacman", "-Rns", "--noconfirm", *orphans], elevated=True
        )
        return {
            "success": result["success"],
            "message": "Orphans removed" if result["success"] else "Optimize failed",
            "details": result,
        }

    def install_snapd(self) -> dict:
        result = self.run_command(
            ["pacman", "-S", "--noconfirm", "snapd"], elevated=True
        )
        return {
            "success": result["success"],
            "details": result,
            "message": (
                "snapd installed" if result["success"] else "Failed to install snapd"
            ),
        }

    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        del repo_url, name
        return {
            "success": False,
            "error": "Pacman repository-file mutation requires external governance",
        }

    def install_local_package(self, file_path: str) -> dict:
        package_path = _validated_local_package(
            file_path, (".pkg.tar.zst", ".pkg.tar.xz")
        )
        return self.run_command(
            ["pacman", "-U", "--noconfirm", "--", str(package_path)],
            elevated=True,
        )

    def search_package(self, query: str):
        query = _validated_search_query(query)
        result = self.run_command(["pacman", "-Ss", query], capture_output=True)
        packages = []
        if result["success"]:
            lines = (result.get("stdout") or "").strip().splitlines()
            for i in range(0, len(lines), 2):
                name_line = lines[i].strip()
                desc = lines[i + 1].strip() if i + 1 < len(lines) else ""
                parts = name_line.split("/", 1)
                if len(parts) == 2:
                    pkg_name = parts[1].split()[0]
                    packages.append({"name": pkg_name, "description": desc})
                    if len(packages) >= 1_000:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def get_package_info(self, package: str):
        package = _validated_package_name(package)
        result = self.run_command(["pacman", "-Si", package], capture_output=True)
        if not result["success"]:
            result = self.run_command(["pacman", "-Qi", package], capture_output=True)
        return {
            "success": result["success"],
            "info": _parse_package_metadata(result.get("stdout", "")),
        }

    def list_installed_packages(self):
        result = self.run_command(["pacman", "-Qq"], capture_output=True)
        packages = []
        if result["success"]:
            packages = [
                p.strip()
                for p in (result.get("stdout") or "").strip().splitlines()
                if p.strip()
            ][:_MAX_FILESYSTEM_RESULTS]
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def list_upgradable_packages(self):
        result = self.run_command(["pacman", "-Qu"], capture_output=True)
        packages = []
        if result["success"]:
            for line in (result.get("stdout") or "").strip().splitlines():
                parts = line.split()
                if parts:
                    packages.append(parts[0])
                    if len(packages) >= _MAX_FILESYSTEM_RESULTS:
                        break
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def clean_package_cache(self):
        result = self.run_command(["pacman", "-Sc", "--noconfirm"], elevated=True)
        return {
            "success": result["success"],
            "message": "Pacman cache cleaned" if result["success"] else "Failed",
        }


class WindowsManager(SystemsManagerBase):
    def __init__(self, silent: bool = False):
        super().__init__(silent)
        self.winget_bin = "winget.exe"

    def install_applications(self, apps: list[str]) -> dict:
        apps = _validated_package_names(apps)
        results = {"installed": [], "failed": [], "success": True}
        for app in apps:
            install_cmd = [
                "winget",
                "install",
                "--id",
                app,
                "--silent",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ]
            install_result = self.run_command(install_cmd)
            if install_result["success"]:
                results["installed"].append(app)
            else:
                results["failed"].append(app)
                results["success"] = False
                self.logger.error("Winget installation failed")
        return results

    def update(self) -> dict:
        winget_result = self.run_command(
            [
                "winget",
                "upgrade",
                "--all",
                "--silent",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ]
        )
        return {
            "success": winget_result["success"],
            "message": "Managed applications updated",
            "os_update": "requires external Windows Update governance",
            "details": {"winget": winget_result},
        }

    def clean(self) -> dict:
        result = self.run_command(["cleanmgr", "/lowdisk"])
        return {
            "success": result["success"],
            "message": "Cleanup initiated" if result["success"] else "Cleanup failed",
            "details": result,
        }

    def optimize(self) -> dict:
        clean_result = self.run_command(["cleanmgr", "/lowdisk"])
        defrag_result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Optimize-Volume -DriveLetter C",
            ],
            elevated=True,
        )
        overall_success = clean_result["success"] and defrag_result["success"]
        return {
            "success": overall_success,
            "message": (
                "System optimized" if overall_success else "Partial optimization"
            ),
            "details": {"cleanup": clean_result, "defrag": defrag_result},
        }

    def list_windows_features(self) -> list[dict]:
        cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-WindowsOptionalFeature -Online | ConvertTo-Json -Depth 3",
        ]
        result = self.run_command(cmd, capture_output=True)
        if result["success"]:
            try:
                features = json.loads(result["stdout"])
                if isinstance(features, list):
                    return features
                else:
                    return [features]
            except json.JSONDecodeError:
                self.logger.error("Failed to parse features JSON")
                return []
        else:
            self.logger.error("Failed to list features")
            return []

    def enable_windows_features(self, features: list[str]) -> dict:
        if not isinstance(features, list) or not 1 <= len(features) <= 64:
            raise ValueError("Invalid Windows feature list")
        results = {"enabled": [], "failed": [], "success": True}
        for feature in features:
            feature = self._validated_service_name(feature)
            cmd = [
                "powershell.exe",
                "Enable-WindowsOptionalFeature",
                "-Online",
                "-FeatureName",
                feature,
                "-NoRestart",
            ]
            enable_result = self.run_command(cmd, elevated=True)
            if enable_result["success"]:
                results["enabled"].append(feature)
            else:
                results["failed"].append(feature)
                results["success"] = False
                self.logger.error("Windows feature enable failed")
        return results

    def disable_windows_features(self, features: list[str]) -> dict:
        if not isinstance(features, list) or not 1 <= len(features) <= 64:
            raise ValueError("Invalid Windows feature list")
        results = {"disabled": [], "failed": [], "success": True}
        for feature in features:
            feature = self._validated_service_name(feature)
            cmd = [
                "powershell.exe",
                "Disable-WindowsOptionalFeature",
                "-Online",
                "-FeatureName",
                feature,
                "-NoRestart",
            ]
            disable_result = self.run_command(cmd, elevated=True)
            if disable_result["success"]:
                results["disabled"].append(feature)
            else:
                results["failed"].append(feature)
                results["success"] = False
                self.logger.error("Windows feature disable failed")
        return results

    def install_snapd(self) -> dict:
        return {"success": False, "error": "Snap not supported on Windows"}

    def add_repository(self, repo_url: str, name: str | None = None) -> dict:
        return {
            "success": False,
            "error": "Repository addition not supported on Windows",
        }

    def install_local_package(self, file_path: str) -> dict:
        return {
            "success": False,
            "error": "Local package installation not supported on Windows",
        }

    def search_package(self, query: str):
        query = _validated_search_query(query)
        result = self.run_command(
            [self.winget_bin, "search", query, "--accept-source-agreements"],
            capture_output=True,
        )
        packages = _parse_package_table(result.get("stdout", ""))
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def get_package_info(self, package: str):
        package = _validated_package_name(package)
        result = self.run_command(
            [self.winget_bin, "show", package, "--accept-source-agreements"],
            capture_output=True,
        )
        return {
            "success": result["success"],
            "info": _parse_package_metadata(result.get("stdout", "")),
        }

    def list_installed_packages(self):
        result = self.run_command(
            [self.winget_bin, "list", "--accept-source-agreements"],
            capture_output=True,
        )
        packages = _parse_package_table(result.get("stdout", ""))
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def list_upgradable_packages(self):
        result = self.run_command(
            [self.winget_bin, "upgrade", "--accept-source-agreements"],
            capture_output=True,
        )
        packages = _parse_package_table(result.get("stdout", ""))
        return {
            "success": result["success"],
            "packages": packages,
            "total": len(packages),
        }

    def clean_package_cache(self):
        result = self.run_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                r"Remove-Item -Path $env:LOCALAPPDATA\Packages\Microsoft.DesktopAppInstaller_*\LocalState\DiagOutputDir\* -Recurse -Force -ErrorAction SilentlyContinue",
            ],
        )
        return {
            "success": result["success"],
            "message": "Windows package cache cleanup completed",
        }


class DarwinServiceManager:
    """The service operations of macOS, where no package manager is managed.

    Row: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003
    """

    def __init__(self) -> None:
        from systems_manager.os_provider import DarwinProvider

        self._provider = DarwinProvider()

    def list_services(self) -> dict:
        services = self._provider.list_services()
        if services and "error" in services[0]:
            return {"success": False, "error": "Service inventory failed"}
        return {"success": True, "services": services, "total": len(services)}

    def start_service(self, name: str) -> dict:
        return self._provider.manage_service(name, "start")

    def stop_service(self, name: str) -> dict:
        return self._provider.manage_service(name, "stop")

    def restart_service(self, name: str) -> dict:
        return self._provider.manage_service(name, "restart")

    def enable_service(self, name: str) -> dict:
        return self._provider.manage_service(name, "enable")

    def disable_service(self, name: str) -> dict:
        return self._provider.manage_service(name, "disable")

    def get_service_status(self, name: str) -> dict:
        return self._provider.unsupported_action(name, "status")


def detect_and_create_manager(silent: bool | None = False) -> SystemsManagerBase:
    """
    Detect the current operating system and return the appropriate SystemsManager instance.
    """
    silent_bool = bool(silent)
    sys_name = platform.system()
    if sys_name == "Windows":
        return WindowsManager(silent_bool)
    elif sys_name == "Linux":
        dist_id = distro.id()
        if dist_id in ["ubuntu", "debian"]:
            return AptManager(silent_bool)
        elif dist_id in ["rhel", "ol", "centos"]:
            return DnfManager(silent_bool)
        elif dist_id == "sles":
            return ZypperManager(silent_bool)
        elif dist_id == "arch":
            return PacmanManager(silent_bool)
        else:
            raise NotImplementedError(f"Unsupported Linux distro: {dist_id}")
    else:
        raise NotImplementedError(f"Unsupported OS: {sys_name}")


def _systems_manager_parser() -> argparse.ArgumentParser:
    """Build the systems-manager command-line parser."""
    parser = argparse.ArgumentParser(
        add_help=False, description="System Manager Utility"
    )
    parser.add_argument(
        "-c", "--clean", action="store_true", help="Clean system resources"
    )
    parser.add_argument(
        "-s", "--silent", action="store_true", help="Run in silent mode"
    )
    parser.add_argument(
        "-u", "--update", action="store_true", help="Update system packages"
    )
    parser.add_argument(
        "-i",
        "--install",
        type=str,
        help="Comma-separated list of applications to install",
    )
    parser.add_argument(
        "-p",
        "--python",
        type=str,
        help="Comma-separated list of Python modules to install",
    )
    parser.add_argument("-o", "--optimize", action="store_true", help="Optimize system")
    parser.add_argument("--os-stats", action="store_true", help="Display OS statistics")
    parser.add_argument(
        "--hw-stats", action="store_true", help="Display hardware statistics"
    )
    parser.add_argument(
        "-e",
        "--enable-features",
        type=str,
        help="Comma-separated list of features to enable (Windows only)",
    )
    parser.add_argument(
        "-d",
        "--disable-features",
        type=str,
        help="Comma-separated list of features to disable (Windows only)",
    )
    parser.add_argument(
        "-l",
        "--list-features",
        action="store_true",
        help="List available features (Windows only)",
    )
    parser.add_argument(
        "--add-repo", type=str, help="Add upstream repository: url[:name] (Linux only)"
    )
    parser.add_argument(
        "--install-local",
        type=str,
        help="Install local package files, comma-separated (Linux only)",
    )

    parser.add_argument("--help", action="store_true", help="Show usage")
    return parser


def _run_package_actions(manager, args: argparse.Namespace) -> None:
    """Apply the package-lifecycle flags in their documented order."""
    if args.update:
        manager.update()
    if args.install:
        manager.install_applications(args.install.split(","))
    if args.python:
        manager.install_python_modules(args.python.split(","))
    if args.clean:
        manager.clean()
    if args.optimize:
        manager.optimize()


def _run_repository_actions(manager, args: argparse.Namespace) -> None:
    """Apply the repository and local-package flags."""
    if args.add_repo:
        parts = args.add_repo.split(":")
        manager.add_repository(parts[0], parts[1] if len(parts) > 1 else None)
    if args.install_local:
        for candidate in args.install_local.split(","):
            manager.install_local_package(candidate.strip())


def _run_statistics_actions(manager, args: argparse.Namespace) -> None:
    """Print the requested statistics reports."""
    if args.os_stats:
        print(json.dumps(manager.get_os_statistics(), indent=2))
    if args.hw_stats:
        print(json.dumps(manager.get_hardware_statistics(), indent=2))


def _windows_features_available(manager, action: str) -> bool:
    """True on a Windows manager; otherwise explain why the flag was ignored."""
    if isinstance(manager, WindowsManager):
        return True
    print(f"Feature {action} is only available on Windows.")
    return False


def _run_feature_actions(manager, args: argparse.Namespace) -> None:
    """Apply the Windows-only feature flags."""
    if args.list_features and _windows_features_available(manager, "listing"):
        print(json.dumps(manager.list_windows_features(), indent=2))
    if args.enable_features and _windows_features_available(manager, "enabling"):
        manager.enable_windows_features(args.enable_features.split(","))
    if args.disable_features and _windows_features_available(manager, "disabling"):
        manager.disable_windows_features(args.disable_features.split(","))


def systems_manager():
    print(f"systems_manager v{package_version('systems-manager')}")
    parser = _systems_manager_parser()
    args = parser.parse_args()

    if hasattr(args, "help") and args.help:
        parser.print_help()
        sys.exit(0)

    manager = detect_and_create_manager(args.silent)

    _run_package_actions(manager, args)
    _run_repository_actions(manager, args)
    _run_statistics_actions(manager, args)
    _run_feature_actions(manager, args)

    print("Done!")


def main() -> None:
    """Run the systems-manager command-line interface."""
    systems_manager()


if __name__ == "__main__":
    main()
