"""The engine's machine key anchor function, for an engine wheel that does not export it yet.

The contract is the one of the machine inventory data model: the anchor id is
``urn:machine-key:<kind>:<first 32 hex of sha256(kind LF value)>``. Once the engine wheel exports
``machine_key_ref`` the tests use it and this reference is not installed.
"""

from __future__ import annotations

import hashlib
import json

import pytest

_PLACEHOLDERS = {"unknown", "none", "n/a", "to be filled by o.e.m."}


def reference_machine_key_ref(kind: str, raw: str) -> str:
    value = raw.strip()
    if not value:
        raise ValueError(f"{kind}:empty")
    if value.lower() in _PLACEHOLDERS:
        raise ValueError(f"{kind}:placeholder")
    digest = hashlib.sha256(f"{kind}\n{value}".encode()).hexdigest()[:32]
    return json.dumps({"iri": f"urn:machine-key:{kind}:{digest}", "key": f"{kind}:{value}"})


def install(monkeypatch: pytest.MonkeyPatch) -> None:
    from medulla import engine

    if not hasattr(engine, "machine_key_ref"):
        monkeypatch.setattr(engine, "machine_key_ref", reference_machine_key_ref, raising=False)
