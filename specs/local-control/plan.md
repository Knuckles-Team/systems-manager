# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

Two local planes (capture and injection) live in one new package `systems_manager/local_control/` (planned), run in the host client's process, and are served as condensed MCP tools plus plain API operations. The safety trio (pause, hard stop, mode gate) and the privacy rules (exclusion, retention) guard both planes; the permissions doctor fails the planes closed. macOS is the first adapter behind one OS-neutral interface.

## Technical Context

- **Language/Version**: Python 3.11–3.14, per the repository stack.
- **Primary Dependencies**: the connector SDK and the OS capture and input stacks of the target OS; no new third-party runtime dependency.
- **Storage**: none; the planes hold no store, and frames persist only inside the opt-in retention window of R001.7.
- **Testing**: pytest with a scripted frame source, a fake input sink and a stubbed OS probe; the four bench tests carry the budgets.
- **Target Platform**: macOS first (A-3); Windows and Linux adapters land later behind the same interface.
- **Project Type**: connector library plus MCP tool registrations.
- **Performance Goals**: the four proposed p95 budgets of research.md A-2, pending owner review.
- **Constraints**: in-process with the host client; no server hop per action; dry-run is the default.
- **Scale/Scope**: one session per user session; one display set; one command stream.

## Constitution Check

- R-I connector scope: pass. The planes are this connector's calls to the local machine and its MCP tools; the package adds no store, no policy table and no second client of another connector. The risk policy stays in medulla, the agent door in arbora and the plan-act loop in meristem.
- Organization spec standard: pass. One owning spec per capability, computed states, `Spec:` trailers.
- Organization ecosystem boundaries: pass. Capture and injection stay in the connector; the seams name one provider per capability (`contracts/`).
- Organization wording standard: pass. Rows use `must`, `should` and `may` per the ecosystem wording standard.

## Project Structure

- `systems_manager/local_control/` (planned): the capture plane, the injection plane, the guard, the modes, the permissions doctor and the data model of [data-model.md](data-model.md).
- `systems_manager/mcp_server.py`: the existing MCP server registers the condensed tool table (planned registrations).
- `tests/test_local_control_*.py` (planned) and `tests/bench/test_local_control_budgets.py` (planned): the bound tests of the rows.
- `specs/local-control/`: this family; `specs/README.md` indexes it.

## Phase 0: Research

The unknowns and their resolutions are in [research.md](research.md).

## Phase 1: Design

- **Owner.** This connector owns the planes; axil owns bundling and the session UI, meristem owns the plan-act loop, arbora owns the agent door, medulla owns the risk decision.
- **Cohesion.** One package, one interface per plane, one adapter per OS behind it.
- **Dependency direction.** The connector depends on the SDK only; the host client depends on the connector; nothing else depends on the connector's internals.
- **Interface depth.** The plane API is seven verbs; the served surface is one tool per verb; no UI element becomes a tool.
- **Special cases.** Excluded targets produce no frame; a missing permission refuses only the commands that need it; a halted plane refuses every later command.
- **State.** Session state only (mode, pause, halt, exclusions, retention); the served surface adds no state.
- **Environment.** The planes run inside the host client's process; only the host client's model calls leave the machine, and they leave through arbora.

## Phase 2: Task approach

Tasks follow the rows, producer first: the capture plane, then the injection plane, then the safety trio, then privacy, then the served surface, then the four bench tests.

### Served surface properties (constitution Article XXXIV)

- The served surface of R001.8 is stateless per call: it adds no state between calls, and the
  session state lives in the plane, not in the door (the status operation reads it consistently
  within one session; a caller reads its own pause and halt writes immediately).
- Every plane call is bounded: the four bench budgets are the call limits, and a bounded queue
  drops instead of growing (R001.1). An injection posts once per completed command line; a
  resubmitted command never double-posts (R001.2).
- Per-principal rate limiting, the circuit breaker, cache policy and data placement belong to
  the arbora door and its stores, which this family never touches (`contracts/agent-door.md`);
  the connector adds no cache and no split data.

## Complexity Tracking

none

## Build contract

- `uvx pre-commit run --all-files` must pass before push (the repository contract).
- `PIPELINES_SPEC_ID_INDEX=<index> pipelines-hook spec` must pass (the spec gate).
- `uv run pytest tests/ -q` must pass; the bench tests fail the gate above their budgets (no ratchets).

## Production caller chain

- Entry: the host client session open (the axil desktop client) and the connector MCP server (`systems_manager/mcp_server.py:499`, the existing tool registration entry point).
- Effect boundary: the OS input stack and the OS frame source; the connector posts events and captures frames only inside an open session, and the hard stop and the pause guard bound every effect.

## Cross-repo seams

none yet: the axil bundling seam (the host client starts and drives this connector in its process), the meristem plan-act seam (the run loop pulls observations and submits command lines) and the arbora door seam (other agents reach the tools through the one door) are named on both sides in the sibling repos' rows and in the lane REPORT; their row-level contracts land once those rows are indexed.
