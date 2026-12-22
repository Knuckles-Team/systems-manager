# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — The connector serves its packaged content

Owner: systems-manager. Cross-repo IDs: `SCION-CONNECTOR-CONTROL-R071`, `SCION-CONNECTOR-CONTROL-R073`.

## Purpose and user stories

The `systems-manager-mcp` server serves its packaged skills, prompts and ontology to any client, with no wiring of its own.

## Delivery mapping

Component: systems-manager connector
Part: conn.infra.systems-manager — systems-manager

Code: ../../systems_manager/__init__.py

## Why a new spec

Searched `specs/` of `systems-manager` with `git grep` for the terms of this spec. No other spec of this repository owns the capability, so this spec owns it.

## User Scenarios & Testing

### User Story 1 - Default content (Priority: P1)

The fleet operator and the engine rely on this behaviour of `systems-manager`: `pyproject.toml` declares `systems-manager-mcp` as the single `scion_sdk.connector` entry point. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `systems-manager` connector built from the default branch, **When** `tests/test_default_content_surfaces.py::test_default_content_surfaces` runs, **Then** `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt.

### User Story 2 - Declare the host access contract of systems-manager and add the host record tool (Priority: P1)

The fleet operator and the engine rely on this behaviour of `systems-manager`: Subsystem: connector `systems-manager`. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `systems-manager` connector built from the default branch, **When** `tests/test_access_contracts.py::test_competency_contracts_certified` runs, **Then** test: `tests/test_access_contracts.py::test_competency_contracts_certified` (L2) runs the connector ontology certification and validates each recording against its contract.

### User Story 3 - Prove service lifecycle parity across Linux, Windows and macOS (Priority: P1)

The fleet operator and the engine rely on this behaviour of `systems-manager`: Caller: `tools/call` → `systems_manager/mcp_server.py::sm_service_operations` → `systems_manager/os_provider.py::manage_service` and `query_system_logs`. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `systems-manager` connector built from the default branch, **When** `systems_manager/mcp_server.py::sm_service_operations` runs, **Then** test: `tests/test_service_parity_served.py::test_service_lifecycle_parity_by_platform` (L3) with a recorded command runner per platform.

### User Story 4 - Register the workspace reader (Priority: P2)

The fleet operator and the engine rely on this behaviour of `systems-manager`: Subsystem: connector. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `systems-manager` connector built from the default branch, **When** `tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal` runs, **Then** test: `tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal` (L3).

### User Story 5 - The pack extends only the core ontology (Priority: P1)

The fleet operator and the engine rely on this behaviour of ``: its pack adds terms under the core ontology and declares no second copy of a core term. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `` connector built from the default branch, **When** `tests/test_ontology_extends_core.py::test_pack_declares_no_core_term` runs, **Then** the served Turtle declares none of the listed core terms.

### User Story 6 - A host states what it can carry (Priority: P1)

The operator adds software to a host only when the host has the capacity, the runtime and the free ports for it.

**Acceptance Scenarios**:

1. **Given** a host with two runtimes and one busy port, **When** the preflight runs, **Then** the report states both runtimes and the busy port.

### User Story 7 - A sleeping host comes back (Priority: P2)

The operator reaches a computer that sleeps, with no visit to it.

**Acceptance Scenarios**:

1. **Given** a sleeping host and a powered peer on its segment, **When** the operator approves the wake, **Then** the result is `awake` or states that no answer was seen.

### User Story 8 - A host joins a cluster and leaves no token behind (Priority: P1)

An approved run lets the host join. The token is on the disk only while the agent starts.

**Acceptance Scenarios**:

1. **Given** a host with the agent package, **When** the join ends, **Then** the agent runs and the token file is gone.
2. **Given** a host with an agent config of another origin, **When** a join is asked, **Then** it refuses `AGENT_CONFIG_PRESENT` and changes nothing.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.

## Requirements

- **FR-001**: Default content. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001`.
- **FR-002**: Declare the host access contract of systems-manager and add the host record tool. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002`.
- **FR-003**: Prove service lifecycle parity across Linux, Windows and macOS. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003`.
- **FR-004**: Register the workspace reader. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004`.
- **FR-005**: The pack extends only the core ontology. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005`.
- **FR-006**: A host preflight read states what a host can carry. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019`.
- **FR-007**: A sleeping host is woken from a peer on its segment. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020`.
- **FR-008**: The host starts and stops its cluster agent with a referenced token. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021`.

## Success Criteria

- **SC-001**: `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001`.
- **SC-002**: Test: `tests/test_access_contracts.py::test_competency_contracts_certified` (L2) runs the connector ontology certification and validates each recording against its contract. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002`.
- **SC-003**: Test: `tests/test_service_parity_served.py::test_service_lifecycle_parity_by_platform` (L3) with a recorded command runner per platform. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003`.
- **SC-004**: Test: `tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal` (L3). Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004`.
- **SC-005**: The served Turtle declares none of the listed core terms. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005`.
- **SC-006**: `tests/test_provision_preflight.py` (planned) reports capacity, runtimes and busy ports for a fake host and refuses an unreachable one. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019`.
- **SC-007**: 0 results report a wake that the connector did not see. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020`.
- **SC-008**: 0 token files are left after a join or a failed join. Rows: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021`.

## Assumptions

- The `systems-manager` package keeps the entry point and module layout named in the rows.
- The shared SDK supplies the transport, authentication, retry and certification helpers the rows reuse.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001` | plan.md Production caller chain | T-001 | tests/test_default_content_surfaces.py::test_default_content_surfaces |
| FR-002 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002` | plan.md Production caller chain | T-002 | tests/test_access_contracts.py::test_competency_contracts_certified |
| FR-003 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003` | plan.md Production caller chain | T-003 | systems_manager/mcp_server.py::sm_service_operations |
| FR-004 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004` | plan.md Production caller chain | T-004 | tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal |
| FR-005 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005` | plan.md Production caller chain | T-005 | tests/test_ontology_extends_core.py::test_pack_declares_no_core_term |
| FR-006 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019` | plan.md Production caller chain | T-006 | [test-spec.md](test-spec.md) |
| FR-007 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020` | plan.md Production caller chain | T-007 | [test-spec.md](test-spec.md) |
| FR-008 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021` | plan.md Production caller chain | T-008 | [test-spec.md](test-spec.md) |

## Overlap check

- `portainer-agent` and `container-manager-mcp` manage containers and clusters. They do not manage the packages, services or files of a host.
- `ansible-tower-mcp` runs playbooks on many hosts. It holds no live telemetry of one host.
- `tunnel-manager` owns the access to a host over SSH and the file transfer. It wakes no host.
- `container-manager-mcp` opens and closes a cluster join (`CONN-CONTAINER-MANAGER-MCP-R038`). It starts no service of the operating system, so the cluster agent of the host starts here.
- None of them can answer for the host itself, so this connector stays separate and joins them through the machine key.

## Cross-connector use cases

The systems-manager connector's served record classes join with the classes other fleet connectors serve through the identities below. Each competency question joins a class this connector serves with a declared core class the fleet's queries read.

### CQ-1 Which served hardware node records do the fleet's machine queries cover?

- Join keys: the served hardware node identity to the machine catalog it rolls up onto.
- OWL: :HardwareNode rdfs:subClassOf core:Machine.
- SHACL: every served hardware node resolves to its declared core:Machine parent.
- UQL: SELECT ?x WHERE { ?x a systems:HardwareNode }.

### CQ-2 Which served disk volume records do the fleet's storage container queries cover?

- Join keys: the served disk volume identity to the storage container catalog it rolls up onto.
- OWL: :DiskVolume rdfs:subClassOf core:StorageContainer.
- SHACL: every served disk volume resolves to its declared core:StorageContainer parent.
- UQL: SELECT ?x WHERE { ?x a systems:DiskVolume }.

### CQ-3 Which served system service records do the fleet's configuration item queries cover?

- Join keys: the served system service identity to the configuration item catalog it rolls up onto.
- OWL: :SystemService rdfs:subClassOf core:ConfigurationItem.
- SHACL: every served system service resolves to its declared core:ConfigurationItem parent.
- UQL: SELECT ?x WHERE { ?x a systems:SystemService }.
