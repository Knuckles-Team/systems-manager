# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan states how `systems-manager` delivers the rows of `CONN-SYSTEMS-MANAGER-COMPUTER-USE`: a target-machine computer-use surface served through the connector's existing registration path. The live caller is the `systems-manager` console script and the `scion_sdk.connector` entry point; the owner is the `systems_manager` package. The session rules (consent, sign, takeover, limits, privacy) use the shared SDK contract. The rows add one new package, `systems_manager/computer_use/` (planned), with observation and action dispatchers, a per-operating-system backend interface, browser and terminal surface modules, and a served annotation pass. The plan changes no runtime code and adds no store.

## Technical Context

- **Language/Version**: Python >=3.12,<3.15
- **Primary Dependencies**: scion-sdk[mcp]>=0.16.0,<0.17; pydantic>=2.14.4; psutil>=7.2.2; distro>=1.9.0; requests>=2.34.2 (pins in `pyproject.toml`); a headless browser driver (planned dependency of the browser surface, named by behaviour in the rows, not by product)
- **Storage**: N/A — the state registry is in-process memory keyed by session; the connector adds no store
- **Testing**: pytest; each row names the proving test as `path::name`; bound tests carry `@pytest.mark.spec("<row ID>")`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients; target machines Linux first, with macOS and Windows rows
- **Project Type**: connector
- **Performance Goals**: the p50 and p95 caps of the observe, act and verify phases and the decide-phase budget, stated as numbers in rows R011 and R012 and taken from the baseline measurement recorded in [research.md](research.md); every percentile is computed by the nearest-rank method (the ecosystem's one percentile method): for N sorted samples, p is the value at rank `ceil(p/100 × N)`, 1-based
- **Constraints**: the connector scope article forbids a store, a policy table and a second client of another connector; spec text names no third-party product; a target is disposable, attended or unattended, and the host's own setting says which; approval gating, the plan-act-check loop and evidence recording belong to the sibling repositories named under Cross-repo seams
- **Scale/Scope**: one session per target machine; one observation per decide step; the measurement run covers the served surface classes at 30 samples per phase

## Constitution Check

- R-I connector scope: pass. The family adds this connector's tools and in-process session memory; it adds no store, no policy table and no second client of another connector. The approval door, the plan-act-check loop and the evidence store stay in their owning repositories.
- Organization spec standard: pass. One owning spec per capability, computed states, `Spec:` trailers on every commit.
- Organization ecosystem boundaries: pass. The served target-machine surface stays in this connector; the loop, the approval door and the evidence recording are named as seams, each with one provider.
- Organization wording standard: pass. Rows state observable behaviour with named actors; `must`, `should` and `may` carry the obligation.
- Organization constitution Article XX (secret-bearing data): pass. Row R010 states its secret-bearing field and the default redaction through the shared SDK redaction capability; no row, test vector or evidence file holds a secret value.
- Organization constitution Article XX, screens: pass. Row R018 treats every observation and every typed text as secret-bearing content that is never logged or stored.
- Organization constitution Article XXXIII (ontology IRI): pass. The family declares no ontology module and mints no IRI; the competency-question OWL lines state class relations in prose.

## Project Structure

```text
systems_manager/
  __init__.py                        existing: the Connector object (line 11)
  mcp_server.py                      existing: register_connector_tools (line 620)
  computer_use/                     planned: the new package
    __init__.py                     planned
    tools.py                        planned: served tool registration and annotations
    observations.py                  planned: observation dispatch and the state registry
    actions.py                       planned: action dispatch, staleness and approval checks
    session.py                       planned: the one session holder and its limits
    consent.py                       planned: the prompt and the standing consent
    indicator.py                     planned: the visible sign
    takeover.py                      planned: the input monitor, release and stop
    privacy.py                       planned: masks, secure fields, no content in records
    capabilities.py                  planned: the capability probes
    surfaces/
      __init__.py                    planned
      browser.py                    planned: the browser surface module
      terminal.py                   planned: the terminal surface module
    backends/
      __init__.py                    planned: the backend interface
      linux.py                      planned: the Linux backend
      macos.py                       planned: the macOS backend
      windows.py                     planned: the Windows backend
tests/
  test_computer_use_surface.py      planned
  test_computer_use_state_ids.py    planned
  test_computer_use_staleness.py   planned
  test_computer_use_annotations.py planned
  test_computer_use_linux.py       planned
  test_computer_use_macos.py       planned
  test_computer_use_windows.py    planned
  test_computer_use_browser.py    planned
  test_computer_use_terminal.py   planned
  test_computer_use_phase_caps.py planned
  test_computer_use_decide_budget.py planned
  test_computer_use_session.py     planned
  test_computer_use_consent.py     planned
  test_computer_use_indicator.py   planned
  test_computer_use_takeover.py    planned
  test_computer_use_privacy.py     planned
  test_computer_use_capabilities.py planned
  test_computer_use_conformance.py planned
specs/computer-use/                 this family
```

## Phase 0: Research

The unknowns and their resolutions are in [research.md](research.md).

## Phase 1: Design

The observation call and the action call share one shape: an observation returns one typed payload and one state id; an action carries the state id it was based on and the dispatcher verifies it before any input posts. The per-operating-system difference lives behind one backend interface; the browser and terminal surfaces are payload producers over the same dispatchers. The served annotations follow the pattern the connector already serves.

- **Owner.** This connector owns the target-machine action surface, the observations, the state ids, the staleness refusal, the effects and approval markers and the per-operating-system rows. The plan-act-check loop is meristem's, the approval gating is arbora's, the evidence recording is medulla's; each seam names one provider.
- **Cohesion.** The dispatchers, the state registry and the backend interface change together with the served tools and stay in one package. The annotation pattern stays where the connector already serves annotations. The approval state machine, the loop and the evidence store change for another reason and stay apart.
- **Dependency direction.** Every new import points toward code that changes less: the tools import the dispatchers, the dispatchers import the backend interface, the backends import the operating system APIs. The connector imports scion-sdk for the served surface; scion-sdk does not import this connector.
- **Interface depth.** One new abstraction: the backend interface (planned `systems_manager/computer_use/backends/__init__.py`), with its two call sites: the observation dispatcher (planned `systems_manager/computer_use/observations.py`) and the action dispatcher (planned `systems_manager/computer_use/actions.py`). The state registry is concrete code with one call site per dispatcher and no abstraction of its own.
- **Special cases.** The locked-desktop case is treated uniformly: every backend answers `TARGET_UNAVAILABLE` through the same check, so no branch patches one operating system. A failed observation issues no state id, so the staleness rule has no partial case.
- **State.** The state id lifecycle is an explicit state machine with named states, events and legal transitions; see `## State machine: state-id` in [data-model.md](data-model.md). It is never a flag or a nullable timestamp. The session uses the machine of `SCION-COMPUTER-USE-R001.2`; this connector defines no second one.
- **Environment.** The family adds no deployment environment of its own; the session transport is existing configuration. Two settings are new: `SYSTEMS_MANAGER_COMPUTER_USE_CLASS` (default `off`) and `SYSTEMS_MANAGER_COMPUTER_USE_EXCLUDE`. The headless browser driver is a declared dependency of the package, not an environment script.

## Phase 2: Task approach

[tasks.md](tasks.md) holds one task per row, producer first: the served surface (R001), then the observations and state ids (R002), the action gate (R003), the served annotations (R004, R005), the three operating system rows (R006, R007, R008), the browser and terminal surfaces (R009, R010), the session rules (R013 to R019) before any attended host is served, the two measurement rows (R011, R012), whose numbers come from the baseline measurement, and last the served proof (R020). The operating system rows and the two surface modules are independent of each other and can be delivered in parallel once R002 and R003 land.

## Complexity Tracking

none — every constitution check above passes.

## Build contract

- Pre-commit stage: `pre-commit run --hook-stage pre-commit --from-ref origin/main --to-ref HEAD` exits 0 (connector-standard, secrets, dependency-readiness and the file hooks).
- Pre-push stage: `pre-commit run --hook-stage pre-push --from-ref origin/main --to-ref HEAD` exits 0 (connector-standard, secrets, the spec group: spec-standard, plan-conformance, contract-coverage, spec-decomposition, spec-status, spec-graph-laws, spec-trailers, and tests-fast).
- Full suite: `uv run pytest -q -n 2` passes; the bound tests of this family are part of it.
- Bound tests carry `@pytest.mark.spec("<row ID>")`; every measurement test fails above the cap of its row, the cap computed by the nearest-rank rank rule (value at rank `ceil(p/100 × N)` of the sorted samples, 1-based).
- No gate suppression of any kind is used; no test is weakened.

## Production caller chain

Entry point: the `systems-manager-mcp` console script and the `scion_sdk.connector` entry point (`pyproject.toml:32`). The entry point builds the `Connector` object (`systems_manager/__init__.py:11`), whose extra registration `register_connector_tools` (`systems_manager/mcp_server.py:643`) registers every tool on the SDK-built server. The planned `systems_manager/computer_use/tools.py` registers the family's tools there; the observation dispatcher (`systems_manager/computer_use/observations.py`, planned) and the action dispatcher (`systems_manager/computer_use/actions.py`, planned) serve them through the backend interface (`systems_manager/computer_use/backends/`, planned) to the target machine. The effect boundary is the input backend: no input event posts before the staleness and approval checks pass. No obsolete path is deleted: the family adds a surface.

## Cross-repo seams

- `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013` to `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R017` consume the shared session contract `SCION-COMPUTER-USE-R001.1`. Contract: [contracts/computer-use-session.md](contracts/computer-use-session.md).
- `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002` and `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003` serve the plan-act-check loop `MERISTEM-RUN-R022.3` and the door `ARBORA-FLEET-R140.4`. Contract: [contracts/computer-use-target.md](contracts/computer-use-target.md).
