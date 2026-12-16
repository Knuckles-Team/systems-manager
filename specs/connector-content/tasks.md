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
- [x] T010 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R007 Serve the scion-sdk 0.16 line: move the pin, relock, and bind the test.
- [ ] T011 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R008 Fire the held re-pin when medulla 3.3.6 lands on PyPI: re-lock within the declared ranges (no source change), commit the re-locked `uv.lock`, and add `tests/test_dependency_repin.py::test_lock_records_the_released_versions` (planned); the row refuses the re-pin until the trigger release exists.
- [ ] T012 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R009 Serve the surface through the package aggregator: keep the declaration module as the re-export, keep the served surface byte-identical and bind the differential test.
- [ ] T013 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010 Commit the narration source (docs/video/script.json + scene.json) and the scene content digest record.
- [ ] T014 [US1] CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R011 Bind the contract test, embed the video by release asset URL in README.md and keep the digest record in step with the sources.
