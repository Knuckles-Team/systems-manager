# CONN-SYSTEMS-MANAGER-TEMP-CLEANUP — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [ ] T001 [US1] CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R001 The cleanup roots are a declared allowlist.
- [ ] T002 [US1] CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R002 Only files older than a declared age are removed.
- [ ] T003 [US1] CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R003 The cleanup never leaves its root through a link or a mount.
- [ ] T004 [US1] CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R004 A preview lists what a cleanup would remove.
- [ ] T005 [US1] CONN-SYSTEMS-MANAGER-TEMP-CLEANUP-R005 A cleanup is idempotent, returns a receipt and carries an effect class.
