# CONN-SYSTEMS-MANAGER-TEMP-CLEANUP — Research

## Grounding

- Caller: `systems_manager/mcp_server.py:1216` registers `sm_system_clean_temp_files`.
- Entry point: `systems_manager/systems_manager.py:3399` `clean_temp_files` removes every entry of one managed root with no age.
- Data store: none today; `systems_manager/systems_manager.py:3399` keeps no state and the rows add one key file.
- Existing row: `CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY-R003` (mutations take `confirm=true`).
- Cross-repo row: `SCION-CONNECTOR-CONTROL-R944` (approval proof port).
- Contract: `contracts/heal-cleanup.md:1`.

## Assumptions

- A-1: The host declares its temporary roots. Status: decided D-1. Decision: a setting lists them and an empty list refuses every call.
- A-2: An entry's modification time shows its age. Status: resolved-by-fact `systems_manager/systems_manager.py:3408`, which already lists entries per root. Decision: use `st_mtime`.

## Gap sweep

- crud: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002
- consumers: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005
- config: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001
- docs: n/a: the packaged skills document the tool and the content spec owns them
- observability: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005
- security-privacy: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003
- performance: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004
- deploy: n/a: the connector image carries the rows with no new service
- non-goals: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001

## Contradictions

- same-repo: none found against the identity and content specs
- cross-repo-index: none found with `pipelines-hook spec-id-index`
- constitution: none found
- ecosystem-boundaries: none found; the connector owns host file calls and arbora owns the heal decision

## Alternatives

- Keep the unbounded clean and rely on approval. Rejected: an auto-approved class must be narrow by construction, not by caller discipline.
- Delete by size or by name pattern. Rejected: age is the only property that separates stale from live files without a pattern list.

## Review

- Author: the container-manager and systems-manager spec lane
- Reviewer: independent spec red-team, 2026-12-18
- R-1: red-team ruling 3 asked for a declared path allowlist and age. Closed by: CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001
