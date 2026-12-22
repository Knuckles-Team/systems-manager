# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Research

## Sources

- The ecosystem spec standard: https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md — the row shape, the readiness sections, the measurement rules and the contract rules this family follows.
- The owner-approved feature text: a target-machine action surface, observations with state ids, the `STALE_OBSERVATION` refusal, effects and approval markers, per-operating-system rows, and the surfaces screen, keyboard and mouse, browser and terminal.
- The baseline phase measurement of the sibling measurement lane: per-phase p50, p95 and max over 30 samples per surface class, the per-action latency of the four action classes observe, decide, act and verify for the tools available to agents today, and the numeric targets of the new surface. Every percentile is computed by the ONE percentile method of the ecosystem, NEAREST-RANK (MEDULLA-FEDERATED-QUERY-R703.100): for N sorted samples, p is the value at rank `ceil(p/100 × N)` (1-based); never linear interpolation or any other method. The numbers are recorded as values in the Measurements section below and in the measurement rows; the raw rows and the source record live outside this repository, and a nearest-rank script beside the raw rows recomputes the summary so every number is checkable.
- This connector's existing served surface: the entry point, the `Connector` object, the registration path and the served annotation pattern, cited by file and line under Grounding.

## Grounding

- The connector entry point: pyproject.toml:32 declares the `scion_sdk.connector` entry point `systems-manager-mcp`; systems_manager/__init__.py:11 builds the `Connector` object with the extra registration.
- The registration path: systems_manager/mcp_server.py:643 `register_connector_tools` registers every tool on the SDK-built server; the family's tools register through it.
- The served read-only annotation pattern: systems_manager/mcp_server.py:542 serves `readOnlyHint: True` with `destructiveHint: False`.
- The served destructive annotation pattern: systems_manager/mcp_server.py:850 serves `readOnlyHint: False` with `destructiveHint: True`.
- The test binding pattern: tests/test_default_content_surfaces.py:15 binds a test to a row with `pytest.mark.spec`.
- The existing families: specs/connector-content/requirements.md and specs/connector-identity/requirements.md own packaged content and fleet identity; CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY-R001 is the fleet identity row; neither owns target-machine behaviour.
- The sibling rows are MERISTEM-RUN-R022 (loop), ARBORA-FLEET-R140 and ARBORA-IDENTITY-R660 (door and approval), MEDULLA-COMPUTER-USE-R001 (evidence) and SCION-COMPUTER-USE-R001 (shared session contract).
- The one approval path of this connector is `require_approval` in systems_manager/confirmation.py:26; the one effect table is `DESTRUCTIVE_TOOLS` in systems_manager/tool_effects.py:25.
- The measurement rows CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011 and CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 take their numbers from the Measurements section below, which records the baseline measurement.

## Measurements

The baseline measurement of the sibling lane, recorded as values: the per-action latency of
the computer-use tools available to agents today — the four action classes observe, decide,
act and verify — against the numeric targets of the new surface. Protocol: N=30 measured runs
per group after 3 warm-up runs per class in the browser phase; the browser phase ran under
the host's browser lock (one lock file serialises browser use), at nice 15, one browser at a
time, with the browser build's garbage collection skipped; the driver is the installed
headless browser driver package and the installed headless browser build is driven by path,
because the driver's pinned browser build is not installed; the decide class ran against the
same local model route the agent lanes use (one HTTP JSON model call), read-only, never
reconfigured, with the route default options and bounded output (64 tokens max, temperature
0); the terminal class measured the login-shell spawn shape an agent exec tool uses, shell
startup included; the capture class measured the two capture tools present on the host
against a lane-local virtual display, because the host's running displays could not be used;
no OS-level accessibility capture tool is present on the host, so the only accessibility
tree capture available to agents there is the browser driver's tree snapshot. The decide
battery adds one labelled reference run (an explicit reasoning-effort option: 6606.9 ms,
output capped at 64 tokens), not part of the battery. Percentiles use NEAREST-RANK
(MEDULLA-FEDERATED-QUERY-R703.100): for N sorted samples, p is the value at rank
`ceil(p/100 × N)` (1-based) — for N=30, p50 is the 15th order statistic and p95 the 29th;
never linear interpolation or any other method. The raw rows are kept beside the summary
outside this repository, and a nearest-rank script beside them recomputes the summary, so
every number below is recomputable from the raw rows. The surface classes are named by
capability: the headless browser driver, the screen dump capture, the video frame grab and
the login shell. The source record lives outside this repository.

| Surface class | Phase | p50 ms | p95 ms | max ms |
|---|---|---|---|---|
| browser driver, accessibility-tree snapshot | observe | 12.5 | 15.0 | 17.0 |
| browser driver, screenshot (1280x720 PNG) | observe | 83.2 | 91.8 | 98.0 |
| browser driver, click on a state-changing control | act | 33.4 | 34.5 | 40.3 |
| browser driver, read state region back | verify | 3.0 | 3.2 | 3.2 |
| model route, observation to next-action call | decide | 6063.1 | 12055.7 | 12200.4 |
| login shell, command spawn floor | act | 176.2 | 179.3 | 179.6 |
| login shell, read state file back | observe | 181.3 | 185.2 | 185.3 |
| login shell, write state file | act | 175.0 | 178.0 | 178.3 |
| login shell, check write effect | verify | 175.3 | 178.8 | 180.6 |
| screen dump capture (1280x1024x24) | observe | 89.1 | 94.3 | 106.0 |
| video frame grab (1280x1024 single frame) | observe | 195.9 | 209.4 | 275.7 |

Observation payload facts from the same measurement: the route exposes no tokenization
endpoint, so observation tokens are derived from the route's own usage counters — a
single-character calibration run fixes the constant prompt overhead (62 tokens: system prompt
plus chat template plus the character), and every run's observation tokens are
`prompt_tokens(run) - 62 + 1`. An accessibility-tree observation is 293 tokens p50 (924
chars) on the reference fixture; the screenshot observation costs 882 image tokens at
1280x720 (29956-byte PNG, calibrated as the difference between one text-only run and one
image run with the same prompt); a terminal observation payload of 11 chars is 5 tokens. The
screenshot path is about 6.6x the tree-snapshot path in latency (83.2 against 12.5 ms p50)
and about 3x in tokens (882 against 293): the tree-first, screenshot-otherwise rule (A-3) is
directly supported by these numbers.

Findings carried from the measurement (the tools available to agents today versus the new
surface):

1. The model call dominates the loop: decide p50 6.1 s against every surface action at
   196 ms or less. The decide distribution is bimodal (p50 6.1 s, p95 12.1 s): shared-route
   load, not a surface cost.
2. In-page browser actions are cheap (3 to 83 ms); crossing to the target is what costs
   (terminal floor ~176 ms per call, capture 89 to 196 ms).
3. The terminal floor is shell startup: a no-op through a login shell costs 176.2 ms p50 —
   the exec path every agent pays per action today; the direct action path replaces it.
4. There is no OS-level accessibility capture on this host; an agent today observes a browser
   page through the driver's tree snapshot or a screenshot, and the desktop through a raw
   screen dump.
5. The screenshot path is about 6.6x the tree-snapshot path in latency and about 3x in
   tokens: the new surface's tree-where-the-operating-system-provides-one, screenshot
   otherwise rule is directly supported by these numbers.

The proposed numeric targets for the new surface, each a multiple of the measured baseline
(3x headroom on the surface phases, 1x no-regression on the decide phase). Target rule: a
target is kept where it still covers its recomputed product (target >= multiple x baseline);
otherwise it is re-derived as the stated multiple rounded up to a clean value — a multiple of
5 below 1000 ms, a multiple of 100 at or above 1000 ms. One target was re-derived (act p50:
the 100 ms draft target sat below its own 3x product of 100.2 ms; it is now 105 ms, still
under the terminal floor it replaces); all others already covered their recomputed products.
The observe targets take the screen dump capture as the "slowest observe baseline": it is the
capture path comparable to the surface's screenshot fallback; the video frame grab measures a
video frame pipeline, not the single-shot screen capture the surface performs.

| Phase | Target | Derivation |
|---|---|---|
| observe p50 | 270 ms | 3x slowest observe baseline p50 (89.1 -> 267.2), kept |
| observe p95 | 300 ms | 3x slowest observe baseline p95 (94.3 -> 282.9), kept |
| observe max | 320 ms | 3x slowest observe baseline max (106.0 -> 318.1), kept |
| act p50 | 105 ms | 3x browser act baseline p50 (33.4 -> 100.2), re-derived to 105; stays under the 176.2 ms shell-spawn floor the direct action path replaces |
| act p95 | 105 ms | 3x browser act baseline p95 (34.5 -> 103.6), kept |
| act max | 125 ms | 3x browser act baseline max (40.3 -> 120.8), kept |
| verify p50 | 10 ms | 3x browser verify baseline p50 (3.0 -> 8.9), kept |
| verify p95 | 10 ms | 3x browser verify baseline p95 (3.2 -> 9.6), kept |
| verify max | 10 ms | 3x browser verify baseline max (3.2 -> 9.7), kept |
| decide p50 | 6200 ms | 1x baseline p50 (6063.1 ms), kept: the model call is the cost; the surface must add no regression, the ceiling is the no-regression value rounded up to a clean 100 ms |
| decide p95 | 12100 ms | 1x baseline p95 (12055.7 ms), kept: same no-regression ceiling on the tail |

Derived note: a full loop (observe, decide, act, verify) at target ceilings is about 6.6 s
p50 (6200 + 270 + 105 + 10 = 6585 ms), of which the surface contributes at most 385 ms (at
most 6 percent); the model call dominates.

The targets are for the Linux-first measurement-host class; macOS and Windows are separate
rows of this family. Honesty notes carried from the measurement: the decide battery shares
the model route with the other agent lanes on the host, so its tail reflects that load; the
reference fixture page is deterministic and small, so real targets' page sizes move the
observation token counts, not the latency targets; the capture tools were measured against a
lane-local virtual display because the host's running displays could not be used; and no
OS-level accessibility capture exists on the host, so the tree-snapshot numbers come from the
browser driver only.

## Assumptions

- A-1: The target machine is reached over the session transport this connector already serves; no new transport is added. Status: resolved-by-fact `systems_manager/__init__.py:11`. Decision: the rows cite the existing `Connector` entry point as the caller chain root.
- A-2: The state id is opaque, session-scoped and kept in in-process memory; the connector adds no store. Status: decided D-1. Decision: the state registry lives in the session object; the connector scope article forbids a store, a policy table and a second authority.
- A-3: The accessibility tree is used where the operating system provides one; a screenshot is used otherwise. Status: decided D-2. Decision: the owner-approved feature text sets the observation order; each operating system row states its own tree source and capture fallback.
- A-4: The measurement numbers are the baseline measurement's per-phase p50, p95 and max over 30 samples per surface class, every percentile computed by the nearest-rank method (MEDULLA-FEDERATED-QUERY-R703.100): for N sorted samples, p is the value at rank `ceil(p/100 × N)` (1-based); never linear interpolation. Status: decided D-3. Decision: the caps in CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011 and CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 are the measured values recorded in the Measurements section; the bound tests enforce them by the same rank rule; the raw rows stay outside the repository and a nearest-rank script beside them recomputes the summary.
- A-5: Approval gating is served through the existing approval state machine in the owning repository; this family states the marker and the refusal only. Status: decided D-4. Decision: the action row serves the approval marker and the action gate refuses `APPROVAL_REQUIRED`; the gating logic stays in the owning repository.
- A-6: The browser surface declares a headless browser driver as a dependency; the rows name the driver by behaviour, not by product. Status: decided D-5. Decision: spec text names no third-party product; the implementation declares the dependency.

## Gap sweep

- crud: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003 (an observation creates and reads a state id; an action consumes it; staleness retires it; nothing else updates or deletes).
- consumers: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005 (the served tools and their annotations are the consumer surface; the plan-act-check loop, the approval door and the evidence store are sibling rows).
- config: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R018 (the host class, off by default, and the exclusion list).
- docs: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001 (the served tool descriptions carry the observe-act discipline to every caller).
- observability: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 (the refusal reason is the served signal; the measurement rows carry the phase timings; the evidence store is a sibling row).
- security-privacy: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R014, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R015, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R016, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R017, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R018.
- performance: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012.
- deploy: n/a: the connector deploys as one package; the family adds no deployment of its own.
- non-goals: n/a: the plan-act-check loop, the target sandbox lifecycle, the approval state machine and the evidence store are owned by sibling repositories and are named as seams, not rows here.

## Contradictions

- same-repo: C-1: the state registry keeps per-session state in process memory while the connector scope article forbids a store. Resolution: decided D-6.
- cross-repo-index: C-2: a disposable-target family cannot serve a person's own computer without consent and takeover. Resolution: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013.
- same-repo: C-3: `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010` declares a read destructive when its payload can carry a secret, and a screen can. Resolution: decided D-7.
- constitution: none found: every article named in the Constitution Check passes; the secret-bearing rule is stated in the terminal row.
- ecosystem-boundaries: none found: the loop, the approval door and the evidence recording stay in their owning repositories; this family states the served surface only.

## Alternatives

- Extend the packaged-content family (connector-content): Rejected: it owns the packaged skill, prompt and ontology content of this connector; it states no target-machine observation, state id or action behaviour, and one capability has one owning spec.
- Extend the fleet-identity family (connector-identity): Rejected: it owns the fleet identity and host record of this connector; it states no input injection or observation.
- Put the staleness check in the caller: Rejected: a client must not compute a decision; the refusal is served by the provider that owns the state.
- Name the browser driver product in the rows: Rejected: spec text names no third-party product; the rows name the driver by behaviour.
- Issue state ids that survive session close: Rejected: a target session is disposable; an id outliving its session would outlive the state it describes.

- Reach every screen over a remote-desktop client only. Rejected: a host with this connector needs no second program, and the native path gives an accessibility tree.
- Approve a whole session once and skip approval for each action. Rejected for a person's or an operator's host: one wrong click there is not reversible. A disposable target runs without a stop for each action, by the policy of the door.

## Decisions

- D-1: The state registry is in-process memory keyed by session; state ids are opaque fixed-length tokens.
- D-2: The accessibility tree is the first observation source where the operating system provides one; a screenshot is the fallback.
- D-3: The measurement caps are the baseline measurement's p50 and p95 values per phase per surface class, recorded in the Measurements section, every percentile by the nearest-rank method (rank `ceil(p/100 × N)` of the sorted samples, 1-based); the bound tests enforce them by the same rank rule.
- D-4: Approval gating stays in the owning repository; this family serves the approval marker and the `APPROVAL_REQUIRED` refusal.
- D-5: The browser surface declares its headless browser driver as a dependency; the rows name it by behaviour only.
- D-7: An observation stays a read, because the approved and consented `cu_session_open` is the destructive call that opens the screen. An approval for each observation would make the loop unusable and would protect nothing more.
- D-8: The host's own setting states its class. The caller's word is never enough to treat a person's computer as disposable.
- D-9: The caps for takeover (100 ms) and stop (250 ms) are the caps of the shared contract.
- D-6: In-process session memory is not a store: it persists nothing, outlives no session and is no second authority.

## Review

- Author: the computer-use systems-manager lane.
- Reviewer: independent review lane (spec-red-team), review before merge.
- R-1: the first draft of the terminal row carried a connector-imposed default command timeout with no measured basis. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010.
- R-2: the first draft named the browser driver product in a row; spec text names no third-party product. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R009.
- R-3: the first draft left the decide-phase budget only to the sibling loop's rows; the task files the numeric budget in this family and states the loop as a seam. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012.
- R-4: the first draft of the Measurements section stated percentiles by linear interpolation between order statistics, which is not the ecosystem's one percentile method. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 — the measurement rows state the nearest-rank method and its rank rule and carry the recomputed numbers; every percentile was recomputed from the raw rows kept beside the summary outside the repository, and the act p50 target was re-derived (100 -> 105 ms).
- R-5: the family let a caller treat any host as disposable. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013.
- R-6: no row named consent, a visible sign or a takeover. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R014, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R015, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R016.
- R-7: the data model kept the observation payload in the state registry. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R018.
