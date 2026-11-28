"""CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006: the host telemetry node rolls up to the machine class."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from scion_sdk.ingest import KnowledgeIngest

from systems_manager import connector_sources
from systems_manager.kg_ingest import ingest_host_inventory

rdflib = pytest.importorskip("rdflib")
CORE = "https://knuckles-team.github.io/ontology/core#"
ONTOLOGY = Path(__file__).resolve().parents[1] / "systems_manager" / "ontology" / "systems.ttl"
UUID = "123e4567-e89b-12d3-a456-426614174000"


class _Transport:
    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def source_status(self, connector, stream):
        return SimpleNamespace(connector=connector, stream=stream, accepted_checkpoint=None)

    async def submit(self, request):
        self.requests.append(request)
        return SimpleNamespace(
            affected_count=len(request.records), relationship_count=len(request.relationships)
        )

    async def store_blob(self, data):
        raise AssertionError("no media")


def _graph() -> rdflib.Graph:
    graph = rdflib.Graph()
    graph.parse(ONTOLOGY)
    return graph


def _cls(graph: rdflib.Graph, name: str) -> rdflib.URIRef:
    return next(s for s in graph.subjects(rdflib.RDF.type, rdflib.OWL.Class) if str(s).endswith("#" + name))


def _reaches(graph: rdflib.Graph, start: rdflib.URIRef, goal: str) -> bool:
    seen: set[rdflib.URIRef] = set()
    frontier = [start]
    while frontier:
        node = frontier.pop()
        if node not in seen:
            seen.add(node)
            frontier.extend(o for o in graph.objects(node, rdflib.RDFS.subClassOf) if isinstance(o, rdflib.URIRef))
    return rdflib.URIRef(goal) in seen


def _observes(request: Any) -> list[Any]:
    return [r for r in request.relationships if r.relation_reference.endswith("/observes")]


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1")
async def test_hardware_node_rolls_up_to_machine_and_uuid_observes() -> None:
    graph = _graph()
    assert {str(o) for o in graph.objects(_cls(graph, "HardwareNode"), rdflib.RDFS.subClassOf)} == {CORE + "Machine"}
    assert {str(o) for o in graph.objects(_cls(graph, "NetworkInterface"), rdflib.RDFS.subClassOf)} == {
        CORE + "NetworkInterface"
    }
    resource = next(r for r in connector_sources.RESOURCES if r["name"] == "HardwareNode")
    assert [r["name"] for r in resource["relations"]] == ["observes"]

    transport = _Transport()
    service = KnowledgeIngest(transport, loop=None)
    await ingest_host_inventory({"host": "ref", "system_uuid": UUID}, ingest=service)
    await ingest_host_inventory({"host": "ref"}, ingest=service)
    await ingest_host_inventory({"host": "ref", "system_uuid": "unknown"}, ingest=service)
    with_uuid, without, refused = transport.requests
    (link,) = _observes(with_uuid)
    assert link.target.record_id.startswith("urn:machine-key:uuid:")
    assert link.relation_reference == "connector:systems-manager-mcp#relations/HardwareNode/observes"
    assert UUID not in repr(with_uuid.records)  # the key is never stored as a property
    assert _observes(without) == [] and _observes(refused) == []
    assert refused.records  # a refused key keeps the record


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2")
def test_roll_up_is_wired_into_the_pack_and_ingest() -> None:
    packaged = resources.files("systems_manager") / "ontology" / "systems.ttl"
    assert packaged.read_text(encoding="utf-8") == ONTOLOGY.read_text(encoding="utf-8")


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006")
@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.3")
def test_pack_class_reaches_the_core_machine() -> None:
    graph = _graph()
    assert _reaches(graph, _cls(graph, "HardwareNode"), CORE + "Machine")
