"""The pack roll-up reaches the core (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006).

Every class ``systems_manager/ontology/systems.ttl`` declares must have its
``rdfs:subClassOf`` chain rooted at a class the engine's core catalog
declares, so the pack import flags no orphan class. ``HardwareNode`` rolls
up to ``core#Machine`` (R006.1); the ``machine`` ontology that declares it
lands on medulla main, so an engine older than that release still will not
link the class until the engine is upgraded.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, RDFS, Namespace

OWL = Namespace("http://www.w3.org/2002/07/owl#")

pytestmark = [
    pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006"),
    pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1"),
]

SYSTEMS = (
    Path(__file__).resolve().parent.parent
    / "systems_manager"
    / "ontology"
    / "systems.ttl"
)

CORE = "https://knuckles-team.github.io/ontology/core#"
INFRA = "https://knuckles-team.github.io/ontology/infrastructure#"
CONNECTOR = "https://knuckles-team.github.io/ontology/connector/host-systems#"

#: The catalog-declared parents the roll-up chain must terminate at.
DECLARED = {
    CORE + "Machine",
    CORE + "NetworkInterface",
    CORE + "StorageContainer",
    CORE + "ConfigurationItem",
    CORE + "SoftwareComponent",
    INFRA + "Volume",
    INFRA + "Service",
}


def test_pack_class_reaches_the_core_machine() -> None:
    graph = Graph()
    graph.parse(data=SYSTEMS.read_text(encoding="utf-8"), format="turtle")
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
    assert supers[CONNECTOR + "HardwareNode"] == {
        CORE + "Machine",
        CORE + "ConfigurationItem",
    }
    parents = {parent for chain in supers.values() for parent in chain}
    assert CORE + "InfrastructureHost" not in parents
    assert INFRA + "Host" not in parents
