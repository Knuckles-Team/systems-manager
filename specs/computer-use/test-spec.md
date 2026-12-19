# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Test specification

Governing spec: [spec.md](spec.md).

## Row test entries

- `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1`: `tests/test_computer_use_baseline_record.py::test_baseline_record_holds_latency_and_targets` (planned) — reads the record in research.md and observes that every action class (observe, decide, act, verify) holds a run count of at least 30, a p50, a p95, a max, and a numeric target for the new surface, and that every target names the multiple of the baseline it is justified by.

## Negative and boundary cases

The bound test fails when a class holds no numbers, when a number is prose instead of a value, or when a target carries no multiple. The record is complete or the test fails it; nothing serves partially.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the change that lands the row.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1` | n/a: a record row takes no input | n/a: the record cites measurements; no runtime dependency feeds it | n/a: reading a record is read-only | n/a: the record is complete or the bound test fails it; nothing serves partially | n/a: reading is idempotent; no retry exists | n/a: no call is made | n/a: no served path; the record holds no credential material | n/a: a newer measurement replaces the record by a new commit; no migration exists |
