# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [x] T001 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001 Default content.
- [x] T002 [US2] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002 Declare the host access contract and add the host record tool.
- [x] T003 [US3] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003 Prove service lifecycle parity across Linux, Windows and macOS.
- [ ] T004 [US4] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004 Register the workspace reader.
- [x] T005 [US5] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005 The pack extends only the core ontology.
- [x] T006 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006 Machine roll-up (rollup).
- [x] T007 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1 Class rolls up to the machine class.
- [x] T008 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2 Wiring.
- [x] T009 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.3 Hot-path proof: the pack roll-up reaches the core.
- [x] T010 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007 Serve the scion-sdk 0.16 line: move the pin, relock, and bind the test.
- [ ] T011 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008 Fire the held re-pin when medulla 3.3.6 lands on PyPI: re-lock within the declared ranges (no source change), commit the re-locked `uv.lock`, and add `tests/test_dependency_repin.py::test_lock_records_the_released_versions` (planned); the row refuses the re-pin until the trigger release exists.
- [ ] T012 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009 Serve the surface through the package aggregator: keep the declaration module as the re-export, keep the served surface byte-identical and bind the differential test.
- [x] T013 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010 Close every configuration or credential-capable served read with a named allowlist output model, declare every write and value-bearing tool destructive through one mechanism, and bind the enumeration test over the whole served surface.
- [ ] T014 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019 A host preflight read states what a host can carry: add the read method `provision_preflight` to `sm_system_operations`, `PreflightFacts` in `systems_manager/preflight.py` and `tests/test_provision_preflight.py` (planned).
- [ ] T015 [US7] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020 add `wake_host` in `systems_manager/power.py`; bind `tests/test_wake_host.py::test_wake_uses_the_record_address_and_reports_no_success_it_cannot_see` (planned).
- [ ] T016 [US8] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021 add the cluster agent join and leave; bind `tests/test_cluster_agent.py::test_join_leaves_no_token_and_leave_removes_only_its_files` (planned).
