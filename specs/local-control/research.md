# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Research

## Sources

- The reference behaviour for this family is the MIT-licensed open-source macOS app freefall: https://github.com/walidboulanouar/freefall — its README, docs, `src/freefall/clock.py` (the six timing clocks) and `src/freefall/telemetry.py` were read in full. It streams the screen change-gated with timestamps and multi-display, streams voice as partial transcripts, a planner model writes one command per line executed as each line completes, a fast decision model answers bounded typed questions, every command passes a safety gate (rules, risk, confirmation; dry-run by default; escape twice within one second stops everything; touching mouse or keyboard pauses), it records six timing clocks per action with replay and bench, it exposes an MCP surface for other agents, it accepts any model vendor or a local model, it has a live mode with a realtime model, it excludes apps from capture, and it has a background mode that acts without moving the user's pointer. This repo cites it here only; no row names it.
- The reference's own published measurements (single runs, from its docs): five typed judgments at 736 ms through a typed decisions API versus 2,619 ms for first text through a chat responses API; the pointer lane at about 0.95 s per step on a laptop-class ARM host and about 0.13 s per step on a desktop GPU-class target; live mode at about one frame per second while the user talks; the dispatch clock (line complete to OS event posted) measured at 1.1 to 2.4 ms median on its reference OS. Its roadmap says full benchmarks are unpublished, so every budget in this family is a proposal, not a measurement of this ecosystem (D-3).

## Grounding

- Existing row: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001 (this family) and CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY-R001 (the connector's fleet name and MCP identity, the door the served tools ride).
- Caller: the host client session open and the plan-act loop, both cross-repo (axil and meristem); inside this repo the caller is `systems_manager/mcp_server.py:499` (the tool registration entry point) reaching the new package `systems_manager/local_control/` (planned).
- Existing code: `systems_manager/mcp_server.py:499` (the MCP server entry point and tool registration), `systems_manager/connectors/` (the connector package pattern), `systems_manager/confirmation.py:1` (the existing confirmation pattern the arbora confirmation round trip will reuse).
- Cross-repo seams (named on both sides): axil bundles and starts this connector in its host process (AXIL-CLIENT-R024.5), meristem pulls observations and submits command lines (MERISTEM-RUN-R022.1), and arbora serves the tools to other agents through the one door (ARBORA-OPS-R993.3); those rows are filed on this lane's sibling branches and land in the index when their repos merge.

## Assumptions

- A-1: The host client (axil) bundles this connector and runs the planes in its own process; the connector is a library plus MCP server, never a per-action server hop. Status: decided D-2. Decision: The connector ships as a library inside the host client's bundle and serves the same planes as MCP tools; a per-action server hop is rejected because near real time is a hard requirement and only model calls may leave the machine.
- A-2: Every numeric budget in this family (capture to submit p95 120 ms, command line complete to dispatch p95 25 ms, user input to pause p95 100 ms, hard stop p95 250 ms) is a conservative proposal derived from the reference's published measurements. Status: decided D-3. Decision: The proposed numbers are filed as the bench thresholds now and the owner may adjust them by row edit; the bench tests fail the gate above the filed number, with no ratchet.
- A-3: macOS is the first OS adapter; the contract (frame observation, command grammar, modes, permissions, clocks) is OS-neutral so Windows and Linux adapters land later without a row change. Status: decided D-4. Decision: One OS-neutral interface with one adapter per OS; per-OS connector forks are rejected because they would duplicate the grammar, the clocks and the privacy rules.
- A-4: The risk decision, confirmation policy and the agent door are other owners' rows (medulla risk policy, arbora admission); this connector executes a command only after its caller's safety gate passed it. Status: decided D-5. Decision: The connector holds no risk policy and no second door; the risk decision stays in medulla, the confirmation round trip and the session grant stay in arbora, and the connector executes the command its caller passed.

## Decisions

- D-1: The planes are one package `systems_manager/local_control/` with one adapter per OS behind one interface, instead of per-OS connector forks. Decision: one interface, many adapters; the rejected alternative (per-OS connectors) would duplicate the grammar, the clocks and the privacy rules per OS.
- D-2: The connector ships inside the host client's process. Decision: library plus MCP server, no per-action server hop; the rejected alternative (a local plane server) adds a hop the near-real-time budget forbids.
- D-3: The budgets are proposals filed as bench thresholds. Decision: file the proposed p95 numbers now as gate thresholds, mark them for owner review, and let the owner adjust by row edit; the rejected alternatives (no number until measured, or a best-effort note) leave the gate unprovable.
- D-4: macOS first behind an OS-neutral contract. Decision: one interface, the macOS adapter first, Windows and Linux adapters later; the rejected alternative (a macOS-only contract) would force a row rewrite per OS.
- D-5: No risk policy and no second door in the connector. Decision: the connector executes what its caller's safety gate passed; the rejected alternative (a connector-side risk rule) would be a second policy the ecosystem would have to keep in sync.

## Gap sweep

- crud: n/a: the planes hold no store; the only persisted value is the opt-in frame retention window bounded by the knob of CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7.
- consumers: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8 (the served tools and API operations); the in-process consumers axil and meristem are cross-repo seams named in the rows.
- config: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7 (the retention knob with default and bounds); the mode and exclusion values arrive per session from the caller.
- docs: n/a: the quickstart names the proof commands; the row set is the contract.
- observability: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8 (the status operation reports mode, pause and halt); the six clocks are recorded per action by the caller's loop (the meristem seam), not by the planes.
- security-privacy: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.7 (exclusion and in-memory default), CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.5 (dry-run default, drive opt-in), CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.6 (fail-closed permissions).
- performance: CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.1, CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.2, CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.3, CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.4 (the four bench budgets).
- deploy: n/a: the connector ships inside the host client bundle and the remote agent path is the arbora door; both are cross-repo seams named in the rows.
- non-goals: n/a: planning, model calls, the risk decision and the agent door belong to meristem, medulla and arbora; this family serves planes and clocks only.

## Contradictions

- same-repo: none found; the served tools of CONN-SYSTEMS-MANAGER-LOCAL-CONTROL-R001.8 ride the existing MCP identity of CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY-R001 instead of adding a second server.
- cross-repo-index: none found with pipelines-hook spec-id-index; the axil, meristem and arbora rows name this family and this family names them on both sides.
- constitution: none found; the connector owns one external system's calls and MCP tools, and the planes are that system's calls (R-I).
- ecosystem-boundaries: none found; capture and injection stay in the connector, planning stays in meristem, decisions stay in medulla, the door stays in arbora.

## Alternatives

- A second MCP server per plane. Rejected: the ecosystem serves agents through the arbora door only (no second MCP server); the connector's own server registers the tools and arbora routes them.
- Per-action server hop between the host client and the connector. Rejected: near real time is a hard requirement; the planes run in the host client's process and only model calls leave the machine.
- One grammar per OS. Rejected: the command grammar and the coordinate mapping are the contract; only the input adapter is per OS.

## Review

- Author: the voice-screen-specs lane
- Reviewer: independent review lane (spec-review), review before merge
