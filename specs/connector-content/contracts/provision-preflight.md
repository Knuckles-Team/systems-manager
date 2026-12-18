# Seam: what a host can carry

Provider: systems-manager CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019
Consumer: arbora ARBORA-DEPLOY-R605.6

## Wire shape

The call is `fleet.call` of the tool `sm_system_operations` with `action` `provision_preflight`, the optional `host`, `port_range` and `storage_root`. The result is `PreflightFacts`, schema `provision-preflight/v1`: `cores`, `memory_bytes`, `free_bytes_by_mount`, `runtimes`, `unit_manager`, `ports_in_use`, `storage_root_writable` and `absent`. A fact the host cannot read is absent and listed under `absent`; none is defaulted. The report holds no secret, user name or address.

## Refusal codes

`PREFLIGHT_UNREACHABLE` (the host cannot be read; no part of the report is returned).

## Authoritative types

`PreflightFacts` in `systems_manager/preflight.py` (planned). Its field list is in [../data-model.md](../data-model.md).

## Test vectors

`tests/test_provision_preflight.py` (planned) holds the vectors `preflight_ok.json` (two runtimes, one busy port) and `preflight_no_unit_manager.json`. The arbora tests share them.
