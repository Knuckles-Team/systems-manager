# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Native computer use on a target machine

Owner: systems-manager. Cross-repo rows: the plan-act-check loop and sandbox lifecycle belong to meristem, approval gating belongs to arbora, evidence recording belongs to medulla; this spec names each seam by row id in `plan.md`.

## Delivery mapping

Component: systems-manager connector
Part: conn.infra.systems-manager — systems-manager

## Why a new spec

A search of this repository's `specs/` (`git grep -n` over the terms computer, target machine, observation, state id, stale, screenshot, keyboard, mouse, terminal, accessibility) finds no row that owns operating a target machine: `connector-content` owns the packaged skill, prompt and ontology content of this connector, and `connector-identity` owns the fleet identity and host record of this connector. Neither owns target-machine input, observation or action. The behaviour is a capability of this connector's served surface, so it gets its own family: `CONN-SYSTEMS-MANAGER-COMPUTER-USE` under `specs/computer-use/`.

## User Scenarios & Testing

### User Story 1 - An agent observes the target machine and acts on what it sees (Priority: P1)

A caller asks this connector to operate a target machine. Each observation call returns a typed observation with a state id. Each action call carries the state id it was based on. An action whose state id no longer matches the current state is refused with the named error `STALE_OBSERVATION`, and no input event posts.

**Acceptance Scenarios**:

1. **Given** an open session on a target, **When** a caller requests an observation, **Then** the response carries one observation value and the state id of the state the observation describes.
2. **Given** an observation with state id `s1`, **When** an action call carries `s1` and the state has not changed, **Then** the action executes on the target.
3. **Given** an observation with state id `s1`, **When** the target state changes after `s1` was returned, **Then** an action call carrying `s1` is refused with `STALE_OBSERVATION` and the response states that a fresh observation is required.
4. **Given** an action call with no state id, **When** the call arrives, **Then** it is refused with `STALE_OBSERVATION` before any input event posts.
5. **Given** an action call carrying a state id that was never issued, **When** the call arrives, **Then** it is refused with `STALE_OBSERVATION`.

### User Story 2 - The served surface declares its effects and approval markers (Priority: P1)

A caller reads the served annotations of the computer-use tools. Observation tools are served read-only. State-changing action tools are served destructive and carry the approval marker, so the approval door in the owning repository can gate them before they reach the target.

**Acceptance Scenarios**:

1. **Given** the served tool list of a connected session, **When** a caller reads the annotations, **Then** every observation tool is served read-only and every state-changing action tool is served destructive with the approval marker.
2. **Given** an action tool call arriving without an approval record where one is required, **When** the connector receives it, **Then** the call is refused with `APPROVAL_REQUIRED` and no input event posts.

### User Story 3 - The action surface covers each operating system row (Priority: P1)

The same call shape works on Linux, macOS and Windows. Each operating system row states its own backend: the accessibility tree where the operating system provides one, screen capture otherwise, and the input injection path of that operating system.

**Acceptance Scenarios**:

1. **Given** a target running Linux, **When** an observation is requested, **Then** the accessibility tree is returned where the desktop provides one, and a screenshot otherwise.
2. **Given** a target running macOS or Windows, **When** the same call shape arrives, **Then** the row's backend answers it without a different call shape.
3. **Given** a target whose desktop session is locked or unavailable, **When** any observation or action arrives, **Then** the call is refused with `TARGET_UNAVAILABLE`.

### User Story 4 - Surfaces: screen, keyboard and mouse, browser, terminal (Priority: P2)

A caller drives each surface through the same observe-act discipline: screen observation, keyboard and mouse injection, browser navigation and reading through the headless browser driver, and terminal command execution on the target.

**Acceptance Scenarios**:

1. **Given** an open session, **When** a keyboard or mouse action arrives with a current state id, **Then** the input event posts on the target inside the action budget.
2. **Given** an open session, **When** a browser navigation or read arrives with a current state id, **Then** the headless browser driver performs it and the result returns as an observation.
3. **Given** an open session, **When** a terminal command arrives with a current state id, **Then** the command runs on the target and its output returns as an observation.

### Edge Cases

- An observation request during a target reboot returns `TARGET_UNAVAILABLE`, never a partial frame.
- A state id from a closed session is refused with `STALE_OBSERVATION`; state ids never survive session close.
- Two action calls carrying the same state id arrive in the same tick: the first executes, the second is refused with `STALE_OBSERVATION` because the first action changed the state.
- A screenshot whose encode fails returns `OBSERVATION_FAILED`; no state id is issued for a failed observation.
- A terminal command that exceeds its time limit is stopped by the connector and reported as a timed-out observation, not as a successful one.

## Requirements

Rows: [requirements.md](requirements.md). Each row names its bound test in [test-spec.md](test-spec.md).

- **FR-001**: observations carry state ids; actions carry the state id they were based on; a stale id is refused with `STALE_OBSERVATION`. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003`.
- **FR-002**: the accessibility tree is used where the operating system provides one; a screenshot is used otherwise. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008`.
- **FR-003**: reads are served read-only; state-changing actions are served destructive and approval-gated. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005`.
- **FR-004**: per-operating-system rows state their backend and refusal behaviour. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008`.
- **FR-005**: the served surfaces are screen, keyboard and mouse, browser and terminal. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R009`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010`.
- **FR-006**: per-phase latency targets are numeric, taken from the baseline measurement. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012`.

## Success Criteria

- **SC-001**: a stale state id never reaches input injection; the refusal is `STALE_OBSERVATION` and is recorded as the refusal reason. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003`.
- **SC-002**: every state-changing tool is served destructive with the approval marker; no state-changing tool is served read-only. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005`.
- **SC-003**: each operating system row answers the same call shape inside its own budget. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008`.
- **SC-004**: the p50 and p95 latency of each phase (observe, decide, act, verify), computed by the nearest-rank method (the value at rank `ceil(p/100 × N)` of the sorted samples, 1-based), stays at or below the numeric target of its measurement row. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012`.

## Assumptions

- The target machine is reached over the session transport this connector already serves; no new transport is added.
- The browser surface declares its headless browser driver as a dependency; the rows name the driver's behaviour, not a product.
- Approval gating is served through the existing approval state machine in the owning repository; this spec states the marker and the refusal only.
- The baseline measurement of the sibling lane is the source of every number in the measurement rows.

## Traceability

| Label | Rows |
|---|---|
| FR-001 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003` |
| FR-002 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008` |
| FR-003 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005` |
| FR-004 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008` |
| FR-005 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R009`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010` |
| FR-006 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012` |
| SC-001 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003` |
| SC-002 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005` |
| SC-003 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R006`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R007`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R008` |
| SC-004 | `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012` |

## Cross-connector use cases

The served computer-use classes join with the fleet's session and evidence classes through the identities below. Each competency question joins a class this connector serves with the fleet query that reads it.

### CQ-1 Which served operations does the fleet's computer-use traffic pass through?

Every observation and action of the fleet's computer-use traffic is served by this connector's tools (R001): observation tools return observations with state ids (R002), action tools carry the state id they were based on (R003), and the served annotations declare reads and destructive writes (R004, R005).

- Join keys: the served computer-use operation identity to the target session it operates on.
- OWL: :ComputerUseObservation rdfs:subClassOf core:Event; :ComputerUseAction rdfs:subClassOf core:Event.
- SHACL: every served computer-use operation resolves to its target session and carries its state id.
- UQL: SELECT ?x WHERE { ?x a systems:ComputerUseObservation }.

### CQ-2 How does the fleet know an action was based on a current observation?

The state id is the single answer: each observation issues one state id (R002), each action carries one (R003), and a mismatch refuses with `STALE_OBSERVATION` (R003). The approval record is produced by the approval state machine of the owning repository, gated through the served approval marker (R005).

- Join keys: the state id of the observation an action was based on, to the approval record of that action.
- OWL: :ComputerUseAction core:basedOnObservation :ComputerUseObservation.
- SHACL: every served action carries exactly one state id and one approval marker state.
- UQL: SELECT ?a WHERE { ?a a systems:ComputerUseAction; systems:basedOn ?o }.

### CQ-3 Which operating systems can the fleet operate, and with what backend?

The fleet operates Linux (R006), macOS (R007) and Windows (R008). Each row states its accessibility backend, its capture fallback, its injection path and its refusals; the call shape is one (R001).

- Join keys: the target machine identity to the operating system row that serves it.
- OWL: :TargetMachine core:runsOperatingSystem :OperatingSystemRow.
- SHACL: every target machine resolves to exactly one operating system row of this connector.
- UQL: SELECT ?t WHERE { ?t a systems:TargetMachine }.

## Overlap check

Connectors considered for this capability, and why none fits:

- This repository's `connector-content` family: it owns the packaged skill, prompt and ontology content of this connector. It states no target-machine observation, state id or action behaviour. Not a fit.
- This repository's `connector-identity` family: it owns the fleet identity and the host record of this connector. It states no input injection or observation. Not a fit.
- A served browser surface exists in the ecosystem as a connector of its own; it serves one browser to a caller, not a target machine under an observe-act discipline with state ids. Not a fit for the target-machine action surface.
- The voice and screen control family on an unmerged branch of this repository (local screen capture and input injection on the host machine): it acts on the host running the connector, not on an isolated disposable target machine, and it owns no state id or staleness refusal. Not a fit; the two families stay separate and this spec cites no row of it.

No existing spec owns operating a target machine, so this family is new.
