# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Local screen and input control

Owner: systems-manager. Cross-repo IDs: none yet; the axil, meristem and arbora seams are named in the assumptions and in the rows.

## Delivery mapping

Component: SystemsManager
Part: conn.infra.computeruse — computer use

## User Scenarios & Testing

### User Story 1 - A voice and screen agent acts on the local machine (Priority: P1)

A person lets a voice and screen agent act on their own machine. The agent sees changed screen frames, writes commands, and the connector turns each completed command line into OS input events in the user's machine, inside the host client's process, with no server hop per action.

**Acceptance Scenarios**:

1. **Given** an open session in dry-run mode, **When** a completed command line arrives, **Then** the command is recorded and no OS event posts.
2. **Given** an open session in drive mode with the permissions granted, **When** a completed command line arrives, **Then** the OS input events post in order inside the dispatch budget.
3. **Given** the agent is acting, **When** the user touches the mouse or types, **Then** the plane pauses before the next command inside the pause budget.
4. **Given** the agent is acting, **When** the stop arrives (stop operation or escape double tap), **Then** no further input event posts and later commands refuse PLANE_HALTED inside the hard-stop budget.

### Edge Cases

- A frame whose target application is excluded from capture produces no frame, no digest and no observation content (R001.7).
- A command naming an unknown verb or coordinates outside the observation rectangle refuses before any event posts (R001.2).
- A missing OS permission refuses only the commands that need it, and the doctor reports every permission with its grant path (R001.6).
- The frame observation queue is bounded; when full it drops the oldest frame instead of growing (R001.1).

## Requirements

- **FR-001**: The capture plane hands each changed frame to the caller as one typed observation inside the capture-to-submit budget. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.1`.
- **FR-002**: The injection plane posts each completed command line's OS input events in order inside the dispatch budget. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.2`.
- **FR-003**: User input pauses the agent before the next command inside the pause budget, and the hard stop halts the planes inside the hard-stop budget. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.3`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.4`.
- **FR-004**: Dry-run is the default mode, background acts without moving the pointer, drive needs explicit opt-in, and the permissions doctor gates the planes fail-closed. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.5`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.6`.
- **FR-005**: Capture exclusion and frame privacy hold by default, and the planes are served as condensed MCP tools and API operations through the arbora door. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8`.

## Success Criteria

- **SC-001**: The four bench tests over the planes pass on the reference host class and fail the gate above their budgets: capture to submit, command line complete to dispatch, user input to pause, and hard stop. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.1`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.2`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.3`, `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.4`.
- **SC-002**: No frame of an excluded target and no frame outside an explicit retention window is ever persisted. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7`.
- **SC-003**: Every served tool maps onto exactly one plane operation and every plane refusal code reaches the caller unchanged. Rows: `CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8`.

## Assumptions

- The host client bundles this connector and runs the planes in its own process (axil owns the bundling).
- The plan-act loop that pulls observations and submits commands lives in meristem; this connector serves the planes and never plans.
- The agent-facing door for other agents is the arbora door; this connector serves no second MCP door.

## Cross-connector use cases

The planes hold no store: their runtime values become fleet records only through the engine's agent memory (the screen and voice history rows of the medulla vocabulary family). The competency questions below are the contract those memory records make with the fleet's machine catalog and the sessions that ran on it.

### CQ-1 Which computer-use sessions ran on which machines?

- Join keys: the session's machine identity to the machine catalog node the fleet's machine queries read.
- OWL: the session memory record links to core:Machine through the session's machine identity.
- SHACL: every session memory record resolves to a declared machine node.
- UQL: SELECT ?s ?m WHERE { ?s a systems:ComputerUseSession ; systems:onMachine ?m }.

### CQ-2 Which action commands did a session post against which frame observations?

- Join keys: the action command digest to the frame observation digest it named, and the observation to the machine's display set.
- OWL: the action memory record links to the screen observation memory record by digest; the observation belongs to the machine's display set.
- SHACL: every action memory record names exactly one observation of its own session.
- UQL: SELECT ?a WHERE { ?s a systems:ComputerUseSession ; systems:posted ?a }.

### CQ-3 Which permission states gated the planes on a machine?

- Join keys: the permission identity to the machine catalog node it gated.
- OWL: the permission report links to core:Machine through the gated machine.
- SHACL: every permission report resolves to a declared machine node.
- UQL: SELECT ?p WHERE { ?m a core:Machine ; systems:gatedBy ?p }.
