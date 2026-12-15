# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

- [ ] T001 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.1 build the capture plane: the frame-source interface, the macOS adapter, the change gate, the typed observation and the bounded queue; add CAPTURE_UNAVAILABLE and DISPLAY_UNAVAILABLE.
- [ ] T002 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.2 build the injection plane: the command grammar table, the pixel-to-point mapping and the OS input adapter; add MALFORMED_COMMAND, COORDINATES_OUT_OF_BOUNDS and PLANE_HALTED.
- [ ] T003 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.3 build the pause guard: the OS input watcher, the atomic pause flag and the never-auto-resume rule.
- [ ] T004 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.4 build the hard stop: the stop operation, the escape double-tap latch and the halted plane state.
- [ ] T005 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.5 build the mode gate: dry-run, background and drive with the opt-in rule; add MODE_UNKNOWN.
- [ ] T006 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.6 build the permissions doctor: the per-OS probes, the fail-closed refusal and the grant-path report.
- [ ] T007 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7 build capture exclusion and frame privacy: the exclusion check before capture and the bounded retention knob; add EXCLUDED_TARGET.
- [ ] T008 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8 register the condensed MCP tools and the API operations on the existing server; add TOOL_UNKNOWN.
- [ ] T009 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.1 write the capture-to-submit bench test and fail the gate above p95 120 ms (A-2, pending owner review).
- [ ] T010 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.2 write the dispatch bench test and fail the gate above p95 25 ms (A-2, pending owner review).
- [ ] T011 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.3 write the pause bench test and fail the gate above p95 100 ms (A-2, pending owner review).
- [ ] T012 [US1] CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.4 write the hard-stop bench test and fail the gate above p95 250 ms (A-2, pending owner review).
