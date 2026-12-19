# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001` | `tests/test_default_content_surfaces.py::test_default_content_surfaces` | `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. |
| T-002 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002` | `tests/test_access_contracts.py::test_competency_contracts_certified` | Test: `tests/test_access_contracts.py::test_competency_contracts_certified` (L2) runs the connector ontology certification and validates each recording against its contract. |
| T-003 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003` | `systems_manager/mcp_server.py::sm_service_operations` | Test: `tests/test_service_parity_served.py::test_service_lifecycle_parity_by_platform` (L3) with a recorded command runner per platform. |
| T-004 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004` | `tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal` (planned) | Test: `tests/test_workspace_tool_served.py::test_tool_reads_root_and_refuses_traversal` (L3). |
| T-005 | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005` | `tests/test_ontology_extends_core.py::test_pack_declares_no_core_term` | The served Turtle declares none of the listed core terms. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.

## Machine roll-up proofs

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006`: `tests/test_machine_rollup.py::test_pack_class_reaches_the_core_machine` (planned; the owning change adds the test)
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1`: `tests/test_machine_rollup.py::test_hardware_node_rolls_up_to_machine_and_uuid_observes` (planned; the owning change adds the test)
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2`: `tests/test_machine_rollup.py::test_roll_up_is_wired_into_the_pack_and_ingest` (planned; the owning change adds the test)
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.3`: `tests/test_machine_rollup.py::test_pack_class_reaches_the_core_machine` (planned; the owning change adds the test)

## Row test entries

- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007`: `tests/test_scion_0_16.py::test_the_scion_sdk_0_16_line_is_served` — parses pyproject.toml, asserts every scion-sdk requirement holds >=0.16.0,<0.17, reads uv.lock for a resolved 0.16.x scion-sdk, and imports the SDK RefusalError the served refusals ride on.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008`: `tests/test_dependency_repin.py::test_lock_records_the_released_versions` (planned; the re-pin change adds the test): the committed lock resolves medulla 3.3.6 or later within the declared ranges, and `uv lock --upgrade` resolves without source changes.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009`: `tests/test_surface_aggregator.py::test_the_served_surface_is_byte_identical` (planned): the served surface reads byte-identical through the declaration module alone and through the aggregator's reachable modules.
- `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010`: `tests/test_tool_effects.py::test_every_served_tool_declares_its_effect` — enumerates every served tool against the explicit tool-name-to-effect table, asserts the served annotation and the explicit destructive declaration per effect, and fails for an undeclared served tool; the module's `test_closed_output_models_declare_fixed_allowlist_fields` pins every served output_schema to its exact allowlist field names and forbids secret/token/password/key/credential field names, and `test_modeled_tools_drop_unknown_upstream_fields` feeds a fake upstream row carrying an extra secret-shaped field (value minted at run time) and asserts the served response dropped it.


## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007` | n/a: the row reads a manifest and a lock, it takes no input | n/a: the dependency set is fixed by pyproject.toml | n/a: resolution is single-threaded at build time | n/a: the manifest and the lock resolve whole or not at all | n/a: reading them is a pure read | n/a: no I/O beyond the local files | n/a: the row holds no credential | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007` (the bound test fails when a pin leaves the 0.16 line or the lock resolves another line) |
| `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008` | n/a: the re-lock validates the declared ranges before it changes the lock | n/a: the trigger release on PyPI is the dependency; until it lands the row refuses the re-pin | n/a: the re-lock is a single build-time pass; no runtime state | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008` (a lock that does not resolve is never committed; the pass is all-or-nothing and the suite must stay green) | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008` (the re-lock is deterministic: same indexes, same result) | n/a: no runtime limit; the re-lock budget is set by the resolver, not the served surface | n/a: the lock is build-time state; upstream auth stays with the existing handling | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008` (a later release supersedes the trigger: the row re-proves against the next released medulla) |
| `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009` | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009` (a malformed aggregator re-export refuses at the reader, naming the module and the line). | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009` (the reader follows the aggregator's in-package imports; without the reachable modules it reads nothing rather than a partial surface). | n/a: the audit reads the package offline and holds no shared state. | n/a: the audit reads every reachable module in one run and reports all gaps at once. | n/a: the read is deterministic over the package content. | n/a: the read sets no limit and walks the package only. | n/a: the audit reads the package and holds no credentials. | n/a: the re-export is a module shape inside the package; a rollback restores the single-module declaration file. |
| `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010` | n/a: the row declares effects and closes responses; it takes no new client input beyond each tool's existing arguments | n/a: the declaration table and the models are module-level; a declared tool that is no longer served refuses startup | n/a: the declarations are applied once at registration; each call builds its response from one upstream read | `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010` (an unrepresentable upstream row drops from the picked list rather than serving a partial row; the drop test asserts the allowlist pick) | n/a: the reads are deterministic over the upstream response; the writes keep their own confirmation gate | n/a: the served surface sets no limit beyond each tool's own argument bounds | n/a: the row declares effects; authorization stays with the gateway approval gate, which checks destructive_hint first | n/a: the models are additive TypedDicts and the annotations are served values; a rollback restores the previous annotations |
