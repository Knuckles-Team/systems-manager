# CONN-SYSTEMS-MANAGER-TEMP-CLEANUP — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

`clean_temp_files` gains a declared allowlist, an age bound, a link-safe walk, a preview and an idempotent receipt.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: scion-sdk, fastmcp
- **Storage**: a small key file under the first declared root
- **Testing**: pytest; the proof level each row names
- **Target Platform**: Linux, macOS and Windows hosts
- **Project Type**: connector (MCP server)
- **Performance Goals**: a preview of 1000 entries answers within the 20 s tool timeout
- **Constraints**: the existing confirm rule stays; shared capabilities come from the SDK
- **Scale/Scope**: 5 rows

## Constitution Check

- One owner per concept: pass. The connector owns host file calls; the auto-approve decision belongs to the host's governed record.
- Connectors depend on the SDK and are called through arbora: pass.
- No ratchets: pass.

## Project Structure

```text
systems_manager/systems_manager.py  existing
systems_manager/temp_cleanup.py  new
systems_manager/mcp_server.py  existing
```

## Phase 0: Research

See [research.md](research.md).

## Phase 1: Design

- **Owner:** systems-manager owns host file calls by the ecosystem boundaries table.
- **Cohesion:** selection, walk and receipt change together and live in one new module.
- **Dependency direction:** the tool calls the manager, the manager calls the module; the module imports no tool.
- **Interface depth:** one public function `select_entries` and one `clean`; the walk is private.
- **Special cases:** preview and removal share one selection, so no mode carries its own branch.
- **State:** one key file per receipt.
- **Environment:** the roots and knobs are settings.

## Phase 2: Task approach

`tasks.md` holds one task line per row, producer first.

## Complexity Tracking

None. The constitution check passed.

## Build contract

The repository pre-commit hooks apply. Each row names its proving test. No suppression and no duplicate implementation.

## Production caller chain

1. `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001`: `sm_system_operations` action `clean_temp_files` (`systems_manager/mcp_server.py:1216`) -> `_sm_system_operations_routed` -> `SystemsManager.clean_temp_files` (`systems_manager/systems_manager.py:3399`); the allowlist reader `temp_roots()` is the new code.
2. `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002`: `sm_system_operations` action `clean_temp_files` (`systems_manager/mcp_server.py:1216`) -> `_sm_system_operations_routed` -> `SystemsManager.clean_temp_files` (`systems_manager/systems_manager.py:3399`); the mtime test `entry_age_hours` is the new code.
3. `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003`: `sm_system_operations` action `clean_temp_files` (`systems_manager/mcp_server.py:1216`) -> `_sm_system_operations_routed` -> `SystemsManager.clean_temp_files` (`systems_manager/systems_manager.py:3399`); the `st_dev` walk is the new code.
4. `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004`: `sm_system_operations` action `clean_temp_files` (`systems_manager/mcp_server.py:1216`) -> `_sm_system_operations_routed` -> `SystemsManager.clean_temp_files` (`systems_manager/systems_manager.py:3399`); `select_entries` in preview mode is the new code.
5. `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005`: `sm_system_operations` action `clean_temp_files` (`systems_manager/mcp_server.py:1216`) -> `_sm_system_operations_routed` -> `SystemsManager.clean_temp_files` (`systems_manager/systems_manager.py:3399`); the receipt and key file is the new code.

## Cross-repo seams

- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` to `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` and the arbora governed heal rows: [contracts/heal-cleanup.md](contracts/heal-cleanup.md).
