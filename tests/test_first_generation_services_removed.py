"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003: the service tools exist once, as the sm_service_* tools."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from systems_manager.mcp_server import get_mcp_instance

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003")

FIRST_GENERATION = ("list_services", *(f"manage_service_{a}" for a in ("start", "stop", "restart", "enable", "disable")))
PACKAGE = Path(__file__).resolve().parents[1] / "systems_manager"


def _served() -> set[str]:
    _args, server, _middlewares = get_mcp_instance()
    tools = asyncio.run(server.list_tools())
    return {tool.name for tool in tools}


def test_the_first_generation_service_tools_are_not_served() -> None:
    served = _served()
    assert not served & set(FIRST_GENERATION)
    assert {"sm_service_list_services", "sm_service_start_service", "sm_service_disable_service"} <= served


def test_no_prompt_or_contract_names_a_first_generation_service_tool() -> None:
    text = (PACKAGE / "connector_contracts.py").read_text(encoding="utf-8")
    for prompt in sorted((PACKAGE / "prompts").glob("*.json")):
        text += json.dumps(json.loads(prompt.read_text(encoding="utf-8")))
    assert [name for name in FIRST_GENERATION if f'"{name}"' in text] == []


def test_every_served_tool_is_in_the_sm_naming_generation() -> None:
    assert sorted(name for name in _served() if not name.startswith("sm_")) == []
