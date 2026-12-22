# Seam: governed temporary cleanup

Provider: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001
Provider: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002
Provider: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003
Provider: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004
Provider: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R996
Consumer: systems-manager CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005

## Wire shape

The caller sends `sm_system_operations` with `action` `clean_temp_files`, `paths` (a subset of the declared roots), `min_age_hours`, `dry_run`, `heal_key` and, when the declaration does not auto-approve, an approval proof. A preview returns entries, sizes, a byte total and a digest. A removal returns a receipt with the count, the bytes, the error count, the key and the preview digest.

## Refusal codes

`PATH_NOT_ALLOWED`, `AGE_BELOW_FLOOR`, `IDEMPOTENCY_KEY_CONFLICT`, `APPROVAL_REQUIRED`, `INVALID_ARGUMENT`.

## Authoritative types

The receipt and selection types in `systems_manager/temp_cleanup.py` (planned). The auto-approve declaration is a governed record in medulla; the connector enforces only its own allowlist and floor.

## Test vectors

`tests/test_temp_cleanup.py` (planned): one case per row.
