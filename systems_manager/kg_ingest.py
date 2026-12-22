"""Native medulla ingestion for host telemetry (typed graph nodes).

CONCEPT:AU-KG.ingest.enterprise-source-extractor. The package natively pushes the
infrastructure state it discovers over its manager seam into the medulla knowledge
graph as **typed OWL nodes** (``:HardwareNode``, ``:NetworkInterface``, ``:DiskVolume``) +
links through ``scion_sdk.ingest`` -- the generated ``SourceIngest`` client, not
a local ingestion helper. There is one write path: connectors never access raw engine
transactions and ingestion failures are explicit. Nodes carry provenance via the request's
``IngestBinding`` and match the classes federated by ``systems_manager.ontology``.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import socket
from pathlib import Path
from typing import Any

from scion_sdk.config import setting
from scion_sdk.ingest import (
    ChangeSet,
    ContractSource,
    Entity,
    KnowledgeIngest,
    Relationship,
    current_ingest,
)
from scion_sdk.machine import MachineKeyRefused, observes_machine

logger = logging.getLogger("systems_manager.kg")

#: The local declaration the engine must have accepted: the connector's mappings.
_DECLARATION = Path(__file__).parent / "ontology" / "mappings" / "source.yaml"

#: The contract every binding of this connector runs under; its digest is the
#: SHA-256 of the shipped mapping declaration.
CONTRACT = ContractSource(digest=hashlib.sha256(_DECLARATION.read_bytes()).hexdigest())

_BINDING = CONTRACT.bind("systems-manager-mcp", "systems")

_ENTITY_FIELDS = {
    "HardwareNode": frozenset(
        {
            "id",
            "node_type",
            "osVersion",
            "machineArch",
            "processor",
            "cpuCount",
            "memoryTotal",
            "externalToolId",
        }
    ),
    "NetworkInterface": frozenset(
        {
            "id",
            "node_type",
            "linkSpeed",
            "isUp",
            "mtu",
            "addressFamilyCount",
            "externalToolId",
        }
    ),
    "DiskVolume": frozenset(
        {
            "id",
            "node_type",
            "fstype",
            "capacityBytes",
            "usedBytes",
            "freeBytes",
            "percentUsed",
            "externalToolId",
        }
    ),
}
_RELATIONSHIPS = frozenset({"hasInterface", "hasVolume", "observes"})

#: The machine-key anchor namespace the engine owns (MEDULLA-MACHINE): an
#: ``observes`` link targets it, so its target is not a node of this batch.
_MACHINE_KEY_ANCHOR = "urn:machine-key:"


def _to_entity(record: dict[str, Any]) -> Entity:
    return Entity(
        id=record.get("id"),
        node_type=record.get("node_type"),
        properties={
            key: value
            for key, value in record.items()
            if key not in ("id", "node_type")
        },
    )


def _to_relationship(record: dict[str, Any]) -> Relationship:
    properties = {
        key: value
        for key, value in record.items()
        if key not in ("source", "target", "relationship")
    }
    return Relationship(
        source=record["source"],
        target=record["target"],
        relationship=record["relationship"],
        properties=properties or None,
    )


async def ingest_entities(
    entities: list[dict[str, Any]],
    relationships: list[dict[str, Any]] | None = None,
    *,
    ingest: KnowledgeIngest | None = None,
) -> dict[str, int]:
    """Write typed nodes and edges through the SDK ingest facade.

    ``entities`` use canonical ``node_type`` and relationships use canonical
    ``relationship``. Provenance (connector/stream) comes from ``_BINDING``, not a
    stamped node property.
    """
    sanitized: list[dict[str, Any]] = []
    node_ids: set[str] = set()
    for entity in entities or []:
        if not isinstance(entity, dict):
            raise ValueError("Systems Manager projection contains an invalid node")
        node_type = entity.get("node_type")
        node_id = entity.get("id")
        allowed = _ENTITY_FIELDS.get(node_type)
        if (
            allowed is None
            or not isinstance(node_id, str)
            or not node_id.startswith("systems:")
            or set(entity) - allowed
        ):
            raise ValueError("Systems Manager projection contains an invalid node")
        if node_id not in node_ids:
            node_ids.add(node_id)
            sanitized.append(dict(entity))
    entities = sanitized
    if not entities:
        return {"nodes": 0, "edges": 0}
    sanitized_relationships: list[dict[str, Any]] = []
    for relationship in relationships or []:
        if not isinstance(relationship, dict) or set(relationship) != {
            "source",
            "target",
            "relationship",
        }:
            raise ValueError(
                "Systems Manager projection contains an invalid relationship"
            )
        relationship_source = relationship.get("source")
        relationship_target = relationship.get("target")
        kind = relationship.get("relationship")
        target_ok = (
            relationship_target.startswith(_MACHINE_KEY_ANCHOR)
            if kind == "observes"
            else relationship_target in node_ids
        )
        if (
            not isinstance(relationship_source, str)
            or not isinstance(relationship_target, str)
            or not isinstance(kind, str)
            or relationship_source not in node_ids
            or not target_ok
            or kind not in _RELATIONSHIPS
        ):
            raise ValueError(
                "Systems Manager projection contains an invalid relationship"
            )
        sanitized_relationships.append(dict(relationship))
    change_set = ChangeSet(
        entities=tuple(_to_entity(entity) for entity in entities),
        relationships=tuple(
            _to_relationship(relationship) for relationship in sanitized_relationships
        ),
    )
    service = ingest or current_ingest()
    receipt = await service.submit(_BINDING, change_set)
    return {"nodes": receipt.affected_count, "edges": receipt.relationship_count}


def _opaque_ref(namespace: str, value: str) -> str:
    configured = setting("SYSTEMS_MANAGER_PSEUDONYMIZATION_KEY", "")
    key = str(configured or "").encode()
    if len(key) < 32:
        raise RuntimeError(
            "Systems Manager ingestion requires a deployment pseudonymization key"
        )
    digest = hmac.new(
        key,
        f"systems-manager\x00{namespace}\x00{value}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{namespace}:{digest}"


def _host_ref(host: str | None) -> str:
    """Return a stable opaque host reference without persisting a local name."""
    configured = setting("SYSTEMS_MANAGER_NODE_REF")
    value = host or (configured if isinstance(configured, str) else None)
    value = value or socket.gethostname() or "local"
    return _opaque_ref("host", value)


def _interface_entities(
    host_id: str, host_ref: str, interfaces: Any
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map ``list_network_interfaces`` output → :NetworkInterface nodes + :hasInterface."""
    entities: list[dict[str, Any]] = []
    rels: list[dict[str, Any]] = []
    if not isinstance(interfaces, list):
        return entities, rels
    for info in interfaces:
        info = info if isinstance(info, dict) else {}
        source_ref = info.get("interface_ref")
        if not isinstance(source_ref, str) or not source_ref:
            continue
        interface_ref = _opaque_ref("interface", source_ref)
        nic_id = f"systems:nic:{host_ref}:{interface_ref}"
        entities.append(
            {
                "id": nic_id,
                "node_type": "NetworkInterface",
                "linkSpeed": info.get("speed"),
                "isUp": info.get("is_up"),
                "mtu": info.get("mtu"),
                "addressFamilyCount": len(info.get("address_families") or []),
                "externalToolId": interface_ref,
            }
        )
        rels.append(
            {"source": host_id, "target": nic_id, "relationship": "hasInterface"}
        )
    return entities, rels


def _disk_entities(
    host_id: str, host_ref: str, disks: Any
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map ``list_disks`` output → :DiskVolume nodes + :hasVolume links."""
    entities: list[dict[str, Any]] = []
    rels: list[dict[str, Any]] = []
    if not isinstance(disks, list):
        return entities, rels
    for disk in disks:
        if not isinstance(disk, dict):
            continue
        source_ref = disk.get("disk_ref")
        if not isinstance(source_ref, str) or not source_ref:
            continue
        disk_ref = _opaque_ref("disk", source_ref)
        vol_id = f"systems:disk:{host_ref}:{disk_ref}"
        entities.append(
            {
                "id": vol_id,
                "node_type": "DiskVolume",
                "fstype": disk.get("fstype"),
                "capacityBytes": disk.get("total"),
                "usedBytes": disk.get("used"),
                "freeBytes": disk.get("free"),
                "percentUsed": disk.get("percent"),
                "externalToolId": disk_ref,
            }
        )
        rels.append({"source": host_id, "target": vol_id, "relationship": "hasVolume"})
    return entities, rels


async def ingest_host_inventory(
    report: dict[str, Any],
    *,
    ingest: KnowledgeIngest | None = None,
) -> dict[str, int]:
    """Map a host-telemetry report → :HardwareNode + :NetworkInterface + :DiskVolume.

    ``report`` shape (all keys optional besides being a dict)::

        {
          "host": "opaque-deployment-ref" | None,
          "os": {system, release, version, machine, processor, ...},  # get_os_statistics
          "hardware": {cpu_count, memory: {total, ...}, ...},          # get_hardware_statistics
          "interfaces": [{interface_ref, is_up, speed, mtu, address_families}],
          "disks": [{disk_ref, fstype, total, used, free, percent}],
        }

    Host, interface, and disk identifiers are one-way opaque references. Hostnames,
    addresses, hardware addresses, usernames, and filesystem paths are not persisted.
    A system UUID in the hardware telemetry links the node to the engine-owned
    machine-key anchor (``observes``); the UUID itself is never stored as a
    property. Returns explicit committed node and edge counts.
    """
    if not isinstance(report, dict):
        raise ValueError("Systems Manager host report must be an object")
    host_ref = _host_ref(report.get("host"))
    host_id = f"systems:host:{host_ref}"

    os_info = report.get("os") if isinstance(report.get("os"), dict) else {}
    hw_info = report.get("hardware") if isinstance(report.get("hardware"), dict) else {}
    mem = hw_info.get("memory") if isinstance(hw_info.get("memory"), dict) else {}
    os_parts = [
        os_info.get("system"),
        os_info.get("release"),
        os_info.get("version"),
    ]
    os_version = " ".join(str(p) for p in os_parts if p) or None

    entities: list[dict[str, Any]] = [
        {
            "id": host_id,
            "node_type": "HardwareNode",
            "osVersion": os_version,
            "machineArch": os_info.get("machine"),
            "processor": os_info.get("processor"),
            "cpuCount": hw_info.get("cpu_count"),
            "memoryTotal": mem.get("total"),
            "externalToolId": host_ref,
        }
    ]
    relationships: list[dict[str, Any]] = []

    nic_ents, nic_rels = _interface_entities(
        host_id, host_ref, report.get("interfaces")
    )
    disk_ents, disk_rels = _disk_entities(host_id, host_ref, report.get("disks"))
    entities.extend(nic_ents)
    entities.extend(disk_ents)
    relationships.extend(nic_rels)
    relationships.extend(disk_rels)

    # The system UUID is a hardware key, never an address or a host name, so
    # the privacy rule of this file holds: it links the node to the engine's
    # machine-key anchor and is never stored as a property. A refused key
    # (malformed, placeholder, empty) skips the link; the record is written.
    # The engine derives the anchor. An engine release without that function
    # leaves the link out, with a warning, and the record is still written.
    system_uuid = hw_info.get("system_uuid")
    if isinstance(system_uuid, str) and system_uuid.strip():
        try:
            link = observes_machine(host_id, "uuid", system_uuid)
        except MachineKeyRefused as refused:
            logger.info("The machine key is refused: %s", refused.reason)
        except AttributeError:
            logger.warning("This engine release derives no machine key; link skipped")
        else:
            relationships.append(
                {
                    "source": link.source,
                    "target": link.target,
                    "relationship": "observes",
                }
            )

    return await ingest_entities(entities, relationships, ingest=ingest)
