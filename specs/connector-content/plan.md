# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan states how `systems-manager` delivers the rows of `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT`. The live caller is the `systems-manager` console script. The owner is the `systems_manager` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

## Technical Context

- **Language/Version**: Python >=3.12,<3.15
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.5,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.5,<0.7.0, pydantic>=2.14.1, psutil>=7.2.2, distro>=1.9.0, requests>=2.34.2)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 5 active row(s) in this spec

## Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

## Project Structure

- `pyproject.toml` (existing)
- `systems_manager/__init__.py` (existing)
- `tests/test_default_content_surfaces.py` (existing)
- `systems_manager/mcp_server.py` (existing)
- `systems_manager/os_provider.py` (existing)
- `tests/test_access_contracts.py` (new, planned)
- `tests/test_service_parity_served.py` (new, planned)
- `tests/test_workspace_tool_served.py` (new, planned)

## Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

## Phase 1: Design

### Machine roll-up design

1. **Owner.** systems-manager owns its telemetry classes and ingest. Medulla owns the machine class.
2. **Cohesion.** The class parents and the optional link change together in the host ingest.
3. **Dependency direction.** The connector imports `scion_sdk.machine`, which imports the engine client. Nothing points upward.
4. **Interface depth.** none. The row adds no abstraction. It reuses the SDK helper.
5. **Special cases.** A report with no system UUID emits no link, which keeps the privacy rule of the file.
6. **State.** none. The connector holds no lifecycle. The lifecycle machine belongs to medulla.
7. **Environment.** none. The roll-up and the link need no configuration.

### Summary

This plan states how `systems-manager` delivers the rows of `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT`. The live caller is the `systems-manager` console script. The owner is the `systems_manager` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12,<3.15
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.5,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.5,<0.7.0, pydantic>=2.14.1, psutil>=7.2.2, distro>=1.9.0, requests>=2.34.2)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 5 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `pyproject.toml` (existing)
- `systems_manager/__init__.py` (existing)
- `tests/test_default_content_surfaces.py` (existing)
- `systems_manager/mcp_server.py` (existing)
- `systems_manager/os_provider.py` (existing)
- `tests/test_access_contracts.py` (new, planned)
- `tests/test_service_parity_served.py` (new, planned)
- `tests/test_workspace_tool_served.py` (new, planned)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Summary

This plan states how `systems-manager` delivers the rows of `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT`. The live caller is the `systems-manager` console script. The owner is the `systems_manager` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12,<3.15
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.5,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.5,<0.7.0, pydantic>=2.14.1, psutil>=7.2.2, distro>=1.9.0, requests>=2.34.2)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 5 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `pyproject.toml` (existing)
- `systems_manager/__init__.py` (existing)
- `tests/test_default_content_surfaces.py` (existing)
- `systems_manager/mcp_server.py` (existing)
- `systems_manager/os_provider.py` (existing)
- `tests/test_access_contracts.py` (new, planned)
- `tests/test_service_parity_served.py` (new, planned)
- `tests/test_workspace_tool_served.py` (new, planned)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Architecture

`pyproject.toml` declares `systems-manager-mcp` as the connector identity. `create_mcp_server` resolves the packaged content of `systems_manager` from it.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001`: `systems-manager` in `pyproject.toml` runs `systems_manager.systems_manager:main`, which builds the server from the `scion_sdk.connector` entry point `systems_manager:connector` (`systems_manager/__init__.py:11`); the SDK `Connector` then lists the packaged skills, ontology and prompts.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002`: arbora `fleet.call` reaches the new read tool `sm_system_get_host_record` of `systems_manager/mcp_server.py` (hostnames stay excluded by the ontology privacy policy), whose result is validated against the `ac:AccessContract` declared in `systems_manager/ontology/access_contracts.ttl`; consumer MEDULLA-CQ-CONN-R001.2.

### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001`: `systems-manager` in `pyproject.toml` runs `systems_manager.systems_manager:main`, which builds the server from the `scion_sdk.connector` entry point `systems_manager:connector` (`systems_manager/__init__.py:11`); the SDK `Connector` then lists the packaged skills, ontology and prompts.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002`: arbora `fleet.call` reaches the new read tool `sm_system_get_host_record` of `systems_manager/mcp_server.py` (hostnames stay excluded by the ontology privacy policy), whose result is validated against the `ac:AccessContract` declared in `systems_manager/ontology/access_contracts.ttl`; consumer MEDULLA-CQ-CONN-R001.2.

### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

## Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

## Complexity Tracking

None. The constitution check passed.

## Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

## Production caller chain

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001`: `systems-manager` in `pyproject.toml` runs `systems_manager.systems_manager:main`, which builds the server from the `scion_sdk.connector` entry point `systems_manager:connector` (`systems_manager/__init__.py:11`); the SDK `Connector` then lists the packaged skills, ontology and prompts.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002`: arbora `fleet.call` reaches the new read tool `sm_system_get_host_record` of `systems_manager/mcp_server.py` (hostnames stay excluded by the ontology privacy policy), whose result is validated against the `ac:AccessContract` declared in `systems_manager/ontology/access_contracts.ttl`; consumer MEDULLA-CQ-CONN-R001.2.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003`: an MCP client calls `sm_service_operations` (systems_manager/mcp_server.py:752), which calls `manage_service` and `query_system_logs` of `systems_manager/os_provider.py` (systems_manager/os_provider.py:102).
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004`: process start runs `systems_manager/mcp_server.py`, which calls `register_workspace_tool(server, WorkspaceReader(root=..))` when `SYSTEMS_MANAGER_WORKSPACE_ROOT` is set.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005`: the ontology loader reads `systems_manager/ontology/` at server start; the engine imports the served pack and finds no redeclared core term.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019`: `fleet.call` reaches `sm_system_operations` with the method `provision_preflight`, which calls `collect_preflight` of `systems_manager/preflight.py` (new).
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020`: `fleet.call` reaches `sm_power_operations` (new), which calls `require_approval` and then `wake_host` of `systems_manager/power.py` (new).
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021`: `fleet.call` reaches `sm_cluster_agent_operations` (new), which calls `require_approval` and then `join_agent` of `systems_manager/cluster_agent.py` (new).

## Cross-repo seams

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1` consumes the observer helper of `SCION-CENTRALIZED-CAPABILITIES-R057.1`. Contract: `contracts/machine-observer.md`.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019` provides the host preflight that `ARBORA-DEPLOY-R605.6` consumes. Contract: `contracts/provision-preflight.md`.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021` consumes `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` and is consumed by `ARBORA-DEPLOY-R612.3`. Contract: [contracts/cluster-agent.md](contracts/cluster-agent.md).
