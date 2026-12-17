"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006/.1/.2/.3: the machine roll-up.

The host-telemetry classes roll up to the medulla core classes, the pack
declares and writes the ``observes`` link to the engine-owned machine-key
anchor, and the production caller (the ``sm_system_ingest_host`` MCP tool) feeds
the ingest function that builds it. The pack never imports the core ontology.
"""

from __future__ import annotations

import hashlib
import json
import re
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from medulla import engine as _real_engine
from medulla.generated.source_ingestion import SourceIngestionRequest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, RDFS, Namespace
from scion_sdk.ingest import AcceptedContract, KnowledgeIngest
from scion_sdk.machine import OBSERVES_RELATION
from scion_sdk.manifest.sources import ResourceSpec

import systems_manager.kg_ingest as kg
from systems_manager.connector_sources import RESOURCES
from systems_manager.mcp_server import get_mcp_instance
from tests.routed_calls import RoutedServer

pytestmark = pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006")

ONTOLOGY = (
    Path(__file__).resolve().parents[1] / "systems_manager" / "ontology" / "systems.ttl"
)

CORE = "https://knuckles-team.github.io/ontology/core#"
PACK = "https://knuckles-team.github.io/ontology/connector/host-systems#"
SUBCLASS = "http://www.w3.org/2000/01/rdf-schema#subClassOf"
OWL_IMPORTS = "http://www.w3.org/2002/07/owl#imports"

#: A real system UUID from the machine inventory data model's key vectors.
SYSTEM_UUID = "123e4567-e89b-12d3-a456-426614174000"


# --- the served surface, rebuilt per test like the routing tests do ----------

args, mcp_server, middlewares = get_mcp_instance()
mcp_server = RoutedServer(mcp_server)


@pytest.fixture(autouse=True)
def _enabled_test_policy(monkeypatch):
    """Enable the served ingest surface; the harness owns the approval decision."""
    global mcp_server
    mcp_server = RoutedServer(get_mcp_instance()[1])
    monkeypatch.setenv("SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS", "true")

    async def inline_run_blocking(function, *args, **kwargs):
        return function(*args, **kwargs)

    async def inline_ctx_log(*_args, **_kwargs):
        return None

    monkeypatch.setattr("systems_manager.mcp_server.run_blocking", inline_run_blocking)
    monkeypatch.setattr("systems_manager.mcp_server.ctx_log", inline_ctx_log)


# --- the engine anchor contract, pinned like the SDK's own test does ---------


def _reference_ref(kind: str, raw: str) -> str:
    """The engine function's contract, for a wheel that does not export it yet."""
    value = raw.strip()
    if not value:
        raise ValueError(f"{kind}:empty")
    if value.lower() in {"unknown", "none", "n/a", "to be filled by o.e.m."}:
        raise ValueError(f"{kind}:placeholder")
    digest = hashlib.sha256(f"{kind}\n{value}".encode()).hexdigest()[:32]
    return json.dumps(
        {"iri": f"urn:machine-key:{kind}:{digest}", "key": f"{kind}:{value}"}
    )


@pytest.fixture(autouse=True)
def _engine(monkeypatch: pytest.MonkeyPatch) -> None:
    """The anchor derivation lives in the engine wheel; pin its contract when absent."""
    if not hasattr(_real_engine, "machine_key_ref"):
        monkeypatch.setattr(
            _real_engine, "machine_key_ref", _reference_ref, raising=False
        )


# --- the governed ingest transport, the same fake the ingest tests use -------


class _FakeTransport:
    """Records every submitted request; no medulla engine required."""

    def __init__(self) -> None:
        self.requests: list[SourceIngestionRequest] = []

    async def accepted_contract(self, _connector: str) -> AcceptedContract:
        return AcceptedContract(kg.CONTRACT.digest)

    async def source_status(self, _connector: str, _stream: str) -> Any:
        return SimpleNamespace(
            connector=_connector, stream=_stream, accepted_checkpoint=None
        )

    async def submit(self, request: SourceIngestionRequest) -> Any:
        self.requests.append(request)
        return SimpleNamespace(
            affected_count=len(request.records),
            relationship_count=len(request.relationships),
        )

    async def store_blob(self, _data: bytes) -> str:
        raise AssertionError("systems-manager host telemetry carries no media")


@pytest.fixture
def ingest() -> tuple[KnowledgeIngest, _FakeTransport]:
    transport = _FakeTransport()
    return KnowledgeIngest(transport, loop=None), transport


def _report(**hardware: Any) -> dict:
    return {
        "host": "deployment-local-name",
        "os": {
            "system": "Linux",
            "release": "6.0.0",
            "version": "generic-build",
            "machine": "x86_64",
            "processor": "generic-processor",
        },
        "hardware": {"cpu_count": 4, "memory": {"total": 17179869184}, **hardware},
        "interfaces": [],
        "disks": [],
    }


# --- the pack graph, parsed from the packaged ontology ----------------------


def _triples(text: str) -> list[tuple[str, str, str]]:
    """IRI triples of the pack: prefixes expanded, literals and comments gone.

    IRIs are masked first so the ``#`` of a core-namespace IRI is never read
    as a comment, and the ``.`` inside an IRI never splits a statement.
    """
    prefixes = {
        m.group(1).rstrip(":"): m.group(2)
        for m in re.finditer(r"@prefix\s+(\S*)\s+<([^>]+)>", text)
    }

    iris: list[str] = []

    def keep(match: re.Match[str]) -> str:
        iris.append(match.group(1))
        return f" \x00{len(iris)}\x00 "

    def restore(token: str) -> str:
        marker = re.fullmatch("\x00(\\d+)\x00", token)
        return f"<{iris[int(marker.group(1)) - 1]}>" if marker else token

    masked = re.sub(r"<([^>]+)>", keep, text)
    masked = re.sub(r'"""[^"]*"""', ' "" ', masked)
    masked = re.sub(r'"[^"]*"', ' "" ', masked)
    masked = re.sub(r"(?m)#[^\n]*$", "", masked)

    def expand(token: str) -> str | None:
        token = restore(token)
        if token.startswith("<") and token.endswith(">"):
            return token[1:-1]
        prefix, sep, local = token.partition(":")
        if sep and prefix in prefixes:
            return prefixes[prefix] + local
        if token == "a":
            return "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
        return None

    out: list[tuple[str, str, str]] = []
    for statement in re.split(r"\s\.\s|\s\.$", masked):
        tokens = statement.replace(";", " ; ").replace(",", " , ").split()
        subject: str | None = None
        predicate: str | None = None
        for token in tokens:
            if token == ";":
                predicate = None
                continue
            if token == ",":
                continue
            iri = expand(token)
            if iri is None:
                continue
            if subject is None:
                subject = iri
            elif predicate is None:
                predicate = iri
            else:
                out.append((subject, predicate, iri))
    return out


def _supers(triples: list[tuple[str, str, str]]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for subject, predicate, obj in triples:
        if predicate == SUBCLASS:
            out.setdefault(subject, set()).add(obj)
    return out


def _reaches(supers: dict[str, set[str]], start: str, target: str) -> bool:
    seen = {start}
    stack = [start]
    while stack:
        current = stack.pop()
        for parent in supers.get(current, ()):
            if parent == target:
                return True
            if parent not in seen:
                seen.add(parent)
                stack.append(parent)
    return False


# --- the bound tests ----------------------------------------------------------


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1")
async def test_hardware_node_rolls_up_to_machine_and_uuid_observes(
    ingest,
) -> None:
    service, transport = ingest

    # The pack's classes roll up to the medulla core classes ...
    text = ONTOLOGY.read_text()
    supers = _supers(_triples(text))
    assert CORE + "Machine" in supers[PACK + "HardwareNode"]
    assert CORE + "NetworkInterface" in supers[PACK + "NetworkInterface"]
    # ... and the pack never imports the core ontology.
    assert not any(predicate == OWL_IMPORTS for _, predicate, _ in _triples(text))

    # The HardwareNode resource declares the observes relation.
    hardware = next(entry for entry in RESOURCES if entry["name"] == "HardwareNode")
    assert OBSERVES_RELATION in hardware["relations"]
    spec = ResourceSpec.model_validate(hardware)
    assert {("observes", "MachineKey")} >= {
        (relation.name, relation.target) for relation in spec.relations
    }

    # A report carrying a system UUID links the node to the engine-owned key
    # anchor; the UUID itself is never stored as a property.
    result = await kg.ingest_host_inventory(
        _report(system_uuid=SYSTEM_UUID), ingest=service
    )
    assert result == {"nodes": 1, "edges": 1}
    request = transport.requests[0]
    host_id = request.records[0].record_id
    observes = [
        relation
        for relation in request.relationships
        if relation.relation_reference.endswith("relations/HardwareNode/observes")
    ]
    assert len(observes) == 1
    assert observes[0].source.record_id == host_id
    expected_anchor = (
        "urn:machine-key:uuid:"
        + hashlib.sha256(f"uuid\n{SYSTEM_UUID}".encode()).hexdigest()[:32]
    )
    assert observes[0].target.record_id == expected_anchor
    assert re.fullmatch(
        r"urn:machine-key:[a-z]+:[0-9a-f]{32}", observes[0].target.record_id
    )
    assert SYSTEM_UUID not in request.model_dump_json()

    # A refused key (placeholder) skips the link; the record is still written.
    result = await kg.ingest_host_inventory(
        _report(system_uuid="unknown"), ingest=service
    )
    assert result == {"nodes": 1, "edges": 0}
    assert transport.requests[-1].relationships == []


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2")
async def test_roll_up_is_wired_into_the_pack_and_ingest() -> None:
    # The packaged ontology — what the connector pack loads — carries the roll-up.
    packaged = files("systems_manager").joinpath("ontology/systems.ttl")
    assert "core:Machine" in packaged.read_text()
    assert CORE + "NetworkInterface" in {
        o for _, pred, o in _triples(packaged.read_text()) if pred == SUBCLASS
    }

    # The production caller: the systems_ingest_host MCP tool calls
    # ingest_host_inventory with the telemetry report it gathered.
    manager = MagicMock()
    manager.get_os_statistics.return_value = {
        "system": "Linux",
        "release": "6.0.0",
        "version": "generic-build",
        "machine": "x86_64",
        "processor": "generic-processor",
    }
    manager.get_hardware_statistics.return_value = {
        "cpu_count": 4,
        "memory": {"total": 17179869184},
        "system_uuid": SYSTEM_UUID,
    }
    manager.list_network_interfaces.return_value = {"interfaces": []}
    manager.list_disks.return_value = {"disks": []}

    ingest_host = AsyncMock(return_value={"nodes": 1, "edges": 1})
    with (
        patch(
            "systems_manager.mcp_server.detect_and_create_manager",
            return_value=manager,
        ),
        patch("systems_manager.kg_ingest.ingest_host_inventory", ingest_host),
    ):
        res = await mcp_server.call_tool("sm_system_ingest_host", arguments={})

    data = json.loads(res.content[0].text)
    assert data == {
        "target": "local",
        "success": True,
        "ingested": {"nodes": 1, "edges": 1},
    }
    ingest_host.assert_awaited_once()
    report = ingest_host.await_args.args[0]
    assert report["hardware"]["system_uuid"] == SYSTEM_UUID


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.3")
def test_pack_class_reaches_the_core_machine() -> None:
    """The ontology roll-up check finds the subclass path from the pack to the core."""
    text = ONTOLOGY.read_text()
    triples = _triples(text)
    supers = _supers(triples)

    # A subclass path from the pack's classes to the medulla core classes.
    assert _reaches(supers, PACK + "HardwareNode", CORE + "Machine")
    assert _reaches(supers, PACK + "NetworkInterface", CORE + "NetworkInterface")

    # The core side: both roll-up targets are classes of medulla's machine
    # ontology (machine-v1.ttl), the authoritative type source the repo's
    # contract pins. The released engine wheel does not bundle that ontology
    # yet (the same transition the SDK's own observer test handles by pinning
    # the engine contract), so the check asserts the contract pin here.
    contract = (
        Path(__file__).resolve().parents[1]
        / "specs"
        / "connector-content"
        / "contracts"
        / "machine-observer.md"
    ).read_text()
    assert "machine-v1.ttl" in contract
    core_targets = {
        obj
        for _, predicate, obj in triples
        if predicate == SUBCLASS and obj.startswith(CORE)
    }
    assert CORE + "Machine" in core_targets
    assert CORE + "NetworkInterface" in core_targets


#: The catalog-declared parents the roll-up chain must terminate at.
_INFRA = "https://knuckles-team.github.io/ontology/infrastructure#"
DECLARED = {
    CORE + "Machine",
    CORE + "NetworkInterface",
    CORE + "StorageContainer",
    CORE + "ConfigurationItem",
    CORE + "SoftwareComponent",
    _INFRA + "Volume",
    _INFRA + "Service",
}
OWL = Namespace("http://www.w3.org/2002/07/owl#")


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1")
def test_every_pack_class_roots_in_a_catalog_class() -> None:
    graph = Graph()
    graph.parse(data=ONTOLOGY.read_text(encoding="utf-8"), format="turtle")
    classes = {str(s) for s in graph.subjects(RDF.type, OWL.Class)}
    assert classes, "the packaged ontology declares no classes"

    supers: dict[str, set[str]] = {}
    for sub, sup in graph.subject_objects(RDFS.subClassOf):
        if isinstance(sub, URIRef) and isinstance(sup, URIRef):
            supers.setdefault(str(sub), set()).add(str(sup))

    def rolls_up(cls: str) -> bool:
        seen: set[str] = set()
        frontier = [cls]
        while frontier:
            nxt = frontier.pop()
            if nxt in DECLARED:
                return True
            if nxt not in seen:
                seen.add(nxt)
                frontier.extend(supers.get(nxt, ()))
        return False

    # The engine's orphan rule: every declared class links through a
    # catalog-declared ancestor.
    assert sorted(c for c in classes if not rolls_up(c)) == []
    # The host class rolls up to the canonical machine class (R006.1), and
    # no declared parent is a class no catalog version declares.
    # The configuration item parent roots the class in the 3.3.5 catalog,
    # which does not declare the machine class yet.
    assert supers[PACK + "HardwareNode"] == {
        CORE + "Machine",
        CORE + "ConfigurationItem",
    }
    parents = {parent for chain in supers.values() for parent in chain}
    assert CORE + "InfrastructureHost" not in parents
    assert "https://knuckles-team.github.io/ontology/infrastructure#Host" not in parents
