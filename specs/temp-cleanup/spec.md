# CONN-SYSTEMS-MANAGER-TEMP-CLEANUP — Age-bound cleanup of declared temporary paths

Part: conn.infra.systems-manager — systems-manager

Owner: systems-manager. Cross-repo IDs: `SCION-CONNECTOR-CONTROL-R944`. Consumer seam: the arbora native-monitoring spec (see [contracts/heal-cleanup.md](contracts/heal-cleanup.md)).

## Purpose and user stories

The connector lets a governed heal clear stale temporary files on a host. Today `clean_temp_files` removes everything under one managed root with no age, no preview and no receipt. The rows add a declared allowlist, an age bound, a preview and an idempotent receipt, so the one heal that a host may auto-approve is narrow by construction.

## Why a new spec

The specs of this repository were read. `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT` owns packaged content and `CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY` owns the fleet name and the confirm rule. None owns the cleanup behaviour, so this spec owns it.

## Scope and interfaces

In scope: the rows of [requirements.md](requirements.md). Out of scope: the decision to auto-approve, which is a governed declaration in the host, and removal of package caches.

## User Scenarios & Testing

### User Story 1 - A heal clears stale temporary files safely (Priority: P1)

The operator wants a full temporary filesystem cleared of old files without risk to data.

**Acceptance Scenarios**:

1. **Given** a declared temporary root with old and new files, **When** the governed action runs with a preview first, **Then** only old files are listed and removed. Planned test: `tests/test_temp_cleanup.py::test_only_entries_older_than_the_age_are_removed`.

### Edge Cases

- A link inside the root that points outside it is removed as a link and its target stays.
- A root on the deny list or on a non-temporary mount is refused before any read.

## Requirements

- **FR-001**: Declared roots. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001`.
- **FR-002**: Age bound. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002`.
- **FR-003**: No escape from the root. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003`.
- **FR-004**: Preview. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004`.
- **FR-005**: Receipt and idempotency. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005`.

## Success Criteria

- **SC-001**: No file outside a declared root, and no file younger than the age, is ever removed. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001`, `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002`, `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003`.
- **SC-002**: A repeated call with one key removes nothing more. Rows: `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005`.

## Assumptions

- The host declares the temporary roots in its settings.
- The shared SDK supplies the approval proof port.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | plan.md Production caller chain | T-001 | tests/test_temp_cleanup.py::test_path_outside_the_allowlist_is_refused |
| FR-002 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002` | plan.md Production caller chain | T-002 | tests/test_temp_cleanup.py::test_only_entries_older_than_the_age_are_removed |
| FR-003 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` | plan.md Production caller chain | T-003 | tests/test_temp_cleanup.py::test_links_and_mounts_are_never_followed |
| FR-004 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` | plan.md Production caller chain | T-004 | tests/test_temp_cleanup.py::test_dry_run_lists_entries_and_bytes_and_removes_nothing |
| FR-005 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | plan.md Production caller chain | T-005 | tests/test_temp_cleanup.py::test_retry_with_the_same_key_returns_the_first_receipt |
