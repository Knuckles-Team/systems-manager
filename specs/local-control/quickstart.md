# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Quickstart

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Scenario: dry-run end to end (the proof scenario)

1. Open a session in the default dry-run mode with the capture plane open.
2. Submit one command line of the grammar (for example a click at the centre of the latest
   observation).
3. Assert the command is recorded with its mapped coordinates and that no OS event posted.
4. Inject a user input event and assert the plane pauses before the next command.
5. Post the stop operation and assert every later command refuses PLANE_HALTED.

## Proof commands

- Unit proofs: `uv run pytest tests/test_local_control_capture.py tests/test_local_control_inject.py tests/test_local_control_guard.py tests/test_local_control_modes.py tests/test_local_control_permissions.py tests/test_local_control_tools.py -q`
- Budget proofs (the bench gate): `uv run pytest tests/bench/test_local_control_budgets.py -q` — each budget test fails above its proposed p95 (research.md, A-2, pending owner review).

## Served surface

The condensed MCP tools register on the connector's existing server; run the tool-table proof
with `uv run pytest tests/test_local_control_tools.py -q` and the served journey through the
arbora door is the L3 journey of the arbora session rows (the agent door family).
