"""The pack extends only the core ontology (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005)."""

import re
from pathlib import Path

import pytest

ONTOLOGY_DIR = Path(__file__).resolve().parents[1] / "systems_manager" / "ontology"
CORE_TERMS = {
    "NetworkInterface",
    "externalToolId",
    "hasInterface",
    "uptimeSeconds",
}


@pytest.mark.spec("CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005")
def test_pack_declares_no_core_term():
    text = "\n".join(ttl.read_text() for ttl in ONTOLOGY_DIR.glob("*.ttl"))
    declared = set(re.findall(r"^:([A-Za-z0-9_]+)\s+(?:a|rdf:type)\s", text, re.M))
    for term in sorted(declared & CORE_TERMS):
        # A declared term carrying a core term's local name must be a
        # deliberate extension of it (rdfs:subClassOf core:<name>) — R006.1
        # rolls :NetworkInterface up to core:NetworkInterface — and never a
        # redeclaration of the core term itself.
        match = re.search(rf"^:{term} a owl:Class ;(.*?)\.\s*$", text, re.M | re.S)
        assert match, f":{term} is declared without a class block"
        assert f"core:{term}" in match.group(
            1
        ), f":{term} shadows a core term without extending it"
