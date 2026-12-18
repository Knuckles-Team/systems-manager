# CONN-SYSTEMS-MANAGER-TEMP-CLEANUP — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `tests/test_temp_cleanup.py::test_path_outside_the_allowlist_is_refused` (planned) | A path outside the declared roots, or a root on the deny list or on a non-temporary mount, refuses before any file is read. |
| T-002 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002` | `tests/test_temp_cleanup.py::test_only_entries_older_than_the_age_are_removed` (planned) | Newer entries stay; entries older than the age go; an age under the floor refuses. |
| T-003 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` | `tests/test_temp_cleanup.py::test_links_and_mounts_are_never_followed` (planned) | A link to a directory outside the root is removed as a link and its target is untouched. |
| T-004 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` | `tests/test_temp_cleanup.py::test_dry_run_lists_entries_and_bytes_and_removes_nothing` (planned) | The call returns the list, the byte total and a digest, and the files are still present. |
| T-005 | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `tests/test_temp_cleanup.py::test_retry_with_the_same_key_returns_the_first_receipt` (planned) | The second call removes nothing and returns the stored receipt; a different path set under the same key refuses. |

## Row test entries

- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001`: `tests/test_temp_cleanup.py::test_path_outside_the_allowlist_is_refused` (planned; the owning change adds the test): A path outside the declared roots, or a root on the deny list or on a non-temporary mount, refuses before any file is read.
- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002`: `tests/test_temp_cleanup.py::test_only_entries_older_than_the_age_are_removed` (planned; the owning change adds the test): Newer entries stay; entries older than the age go; an age under the floor refuses.
- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003`: `tests/test_temp_cleanup.py::test_links_and_mounts_are_never_followed` (planned; the owning change adds the test): A link to a directory outside the root is removed as a link and its target is untouched.
- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004`: `tests/test_temp_cleanup.py::test_dry_run_lists_entries_and_bytes_and_removes_nothing` (planned; the owning change adds the test): The call returns the list, the byte total and a digest, and the files are still present.
- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005`: `tests/test_temp_cleanup.py::test_retry_with_the_same_key_returns_the_first_receipt` (planned; the owning change adds the test): The second call removes nothing and returns the stored receipt; a different path set under the same key refuses.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` (PATH_NOT_ALLOWED, INVALID_ARGUMENT) | n/a: the setting is read at start and an empty list refuses every call | n/a: the call reads the setting once | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` (a root that fails the check refuses the whole call before any removal) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | n/a: the check reads no files | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | n/a: the old single root stays the first declared root |
| `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002` (AGE_BELOW_FLOOR) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` (an entry changed after the check is re-tested before removal) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (the receipt counts errors) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` (the walk stops at the preview bound) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` |
| `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` (PATH_NOT_ALLOWED) | n/a: the walk needs only the file system | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003` (a link swapped in during the walk is removed as a link) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (the receipt counts errors) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | n/a: no stored state changes |
| `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` (INVALID_ARGUMENT) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (the digest is recomputed at removal time) | n/a: the preview removes nothing | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` (the list is cut and says so) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | n/a: the preview adds fields and removes none |
| `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (IDEMPOTENCY_KEY_CONFLICT) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (the key file is written before the removal and create-exclusive) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (a replayed receipt reports the state reached) | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004` | `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005` (APPROVAL_REQUIRED) | n/a: a call without a key keeps the old confirm rule |

## Negative and boundary cases

Each proving test above includes the refusal case that its row names. An unreadable root returns the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.

- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002` boundary: an age of 0.99 hours refuses with AGE_BELOW_FLOOR and an age of exactly 1 hour is accepted (`tests/test_temp_cleanup.py::test_only_entries_older_than_the_age_are_removed`, planned).
- `CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003`: an entry swapped for a link between the check and the removal is skipped and counted as an error (`tests/test_temp_cleanup.py::test_links_and_mounts_are_never_followed`, planned).
