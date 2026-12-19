# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Computer use

Owner: systems-manager. Cross-repo IDs: none.

## Delivery mapping

Component: systems-manager connector
Part: conn.infra.systemsmanager — systems-manager

## User Scenarios & Testing

### User Story 1 - Computer use (Priority: P1)

The ecosystem owner and the reviewers need a measured baseline of the computer-use tools
available to agents today, before the new computer-use surface is built, so that every numeric
target of the new surface is justified against measurement and not against opinion.

**Acceptance Scenarios**:

1. **Given** the baseline record held in this spec, **When** a reviewer or the bound test reads it, **Then** every action class (observe, decide, act, verify) shows its run count, its p50, p95 and max latency on the measured tools, and the numeric target of the new surface as a multiple of the baseline.

### Edge Cases

- An action class with no numbers in the record fails the bound test; the record is complete
  or it fails, nothing serves partially.
- A target written as prose instead of a number fails the bound test.
- A re-measurement that changes the numbers updates the record in the same change; the row and
  its targets stay in step with the record.
- A capture or driver tool newly present on the host is measured into the record by a new
  measurement; the row is not rewritten around it.

## Requirements

- **FR-001**: The record holds the measured per-action latency of the four action classes of the computer-use tools available today and the numeric targets of the new surface, each justified as a multiple of the baseline. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001`, `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1`.

## Success Criteria

- **SC-001**: Every action class in the record holds at least 30 runs with p50, p95 and max, and every target is a number that names the multiple of the baseline it is justified by. Rows: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1`.

## Assumptions

- The tools measured on the measurement host are the computer-use tools available to agents
  today: one headless browser driver, one terminal execution path, two screen-capture tools,
  and one local model route.
- The model route used for the decide class is the route the agent lanes use, called read-only
  and never reconfigured.
- The targets are set for the Linux-first measurement-host class; macOS and Windows are
  separate rows with their own measurements.

## Cross-connector use cases

The computer-use surface this family will serve joins with fleet records through the
identities below. Each competency question joins a class of the future surface with the fleet
record that carries it; the exact classes are filed with the surface rows of this family and
with the evidence rows of the engine repository, and this section is the design contract the
fleet's cross-connector queries are designed against.

### CQ-1 Which observations of which computer-use sessions does the fleet's evidence queries cover?

- Join keys: session identity to the observation records taken under the session.
- OWL: each observation record is recorded against exactly one computer-use session and carries the state id the observation returned.
- SHACL: every observation record resolves to its session, and no observation record exists without a state id.
- UQL: SELECT ?o WHERE { ?o a cu:Observation ; cu:inSession ?s }.

### CQ-2 Which actions does the fleet's approval records cover?

- Join keys: action identity to the approval record gating it.
- OWL: each state-changing action record carries the state id it was based on and the approval that gated it.
- SHACL: every state-changing action resolves to an approval, and an action carrying a stale state id resolves to no execution.
- UQL: SELECT ?a WHERE { ?a a cu:Action ; cu:gatedBy ?p }.

### CQ-3 Which target machines does the fleet's sandbox records cover?

- Join keys: target identity to the disposable sandbox that hosts it.
- OWL: each target machine is hosted by exactly one sandbox, and a sandbox is destroyed with its task.
- SHACL: every observation or action record resolves to a target hosted by a live sandbox.
- UQL: SELECT ?t WHERE { ?t a cu:Target ; cu:hostedBy ?v }.

## Overlap check

The fleet rule is fewest connectors: overlapping sources share one connector. Considered for
computer use, and why none fits:

- The connector-content family of this repository: it owns the packaged skills, prompts and
  ontology content the connector serves; it owns no target-machine action surface. No fit.
- The connector-identity family of this repository: it owns the fleet name and identity
  bindings of the connector. No fit.
- The fleet's other connectors: searched with the terms of this spec; no connector owns a
  target-machine action surface, observations, state ids, the stale-observation refusal or
  per-OS computer-use rows. No fit.
- The loop, the approval gating and the evidence record belong to other repositories, not to
  a connector this repository could absorb; their rows are filed there with a `Depends:` on
  the row that owns each behaviour.

A new family is justified: no existing spec of this repository or of the fleet owns the
computer-use capability.
