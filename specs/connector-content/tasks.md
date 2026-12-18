# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [x] T001 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R001 Default content.
- [x] T002 [US2] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002 Declare the host access contract and add the host record tool.
- [ ] T003 [US3] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R003 Prove service lifecycle parity across Linux, Windows and macOS.
- [ ] T004 [US4] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R004 Register the workspace reader.
- [x] T005 [US5] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R005 The pack extends only the core ontology.
- [ ] T006 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006 Machine roll-up (rollup).
- [ ] T007 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.1 Class rolls up to the machine class.
- [ ] T008 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.2 Wiring.
- [ ] T009 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R006.3 Hot-path proof: the pack roll-up reaches the core.
- [x] T010 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007 Run on the scion-sdk the connector declares: bind the installed-version test.
- [ ] T011 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008 Fire the held re-pin when medulla 3.3.6 lands on PyPI: re-lock within the declared ranges (no source change), commit the re-locked `uv.lock`, and add `tests/test_dependency_repin.py::test_lock_records_the_released_versions` (planned); the row refuses the re-pin until the trigger release exists.
- [ ] T012 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009 Serve the surface through the package aggregator: keep the declaration module as the re-export, keep the served surface byte-identical and bind the differential test.
- [ ] T013 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010 Host administrator agent.
- [ ] T014 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R011 Host observer agent.
- [ ] T015 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R012 Systems manager operator agent.
- [ ] T016 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R013 The connector declares what it provides to the core.
- [ ] T017 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R017 Every hand-written tool states its effect: read, write or destructive.
- [ ] T018 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R018 A destructive tool runs only on the owner's approval, bound to its call.
