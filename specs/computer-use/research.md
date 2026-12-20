# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Research

## Sources

- The ecosystem spec standard: https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md — the row shape, the readiness sections, the measurement rules and the contract rules this family follows.
- The owner-approved feature text: a target-machine action surface, observations with state ids, the `STALE_OBSERVATION` refusal, effects and approval markers, per-operating-system rows, and the surfaces screen, keyboard and mouse, browser and terminal.
- The baseline phase measurement of the sibling measurement lane: per-phase p50, p95 and max over 30 samples per surface class. The numbers are recorded as values in the Measurements section below and in the measurement rows; the source record itself lives outside this repository.
- This connector's existing served surface: the entry point, the `Connector` object, the registration path and the served annotation pattern, cited by file and line under Grounding.

## Grounding

- The connector entry point: pyproject.toml:32 declares the `scion_sdk.connector` entry point `systems-manager-mcp`; systems_manager/__init__.py:11 builds the `Connector` object with the extra registration.
- The registration path: systems_manager/mcp_server.py:599 `register_connector_tools` registers every tool on the SDK-built server; the family's tools register through it.
- The served read-only annotation pattern: systems_manager/mcp_server.py:509 serves `readOnlyHint: True` with `destructiveHint: False`.
- The served destructive annotation pattern: systems_manager/mcp_server.py:805 serves `readOnlyHint: False` with `destructiveHint: True`.
- The test binding pattern: tests/test_default_content_surfaces.py:15 binds a test to a row with `pytest.mark.spec`.
- The existing families: specs/connector-content/requirements.md and specs/connector-identity/requirements.md own packaged content and fleet identity; CONN-SYSTEMS-MANAGER-CONNECTOR-IDENTITY-R001 is the fleet identity row; neither owns target-machine behaviour.
- The cross-repository index: no computer-use row of meristem, arbora or medulla is indexed yet; the serving rows CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002 and CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003 provide the seams, and the sibling rows land as contracts once they are indexed.
- The measurement rows CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011 and CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 take their numbers from the Measurements section below, which records the baseline measurement.

## Measurements

The baseline measurement of the sibling lane (N=30 per group after 3 warm-up runs per class;
percentiles by linear interpolation between order statistics), recorded as values. The surface
classes are named by capability: the headless browser driver, the screen dump capture, the
video frame grab and the login shell. The source record lives outside this repository.

| Surface class | Phase | p50 ms | p95 ms | max ms |
|---|---|---|---|---|
| browser driver, accessibility-tree snapshot | observe | 12.6 | 15.0 | 17.0 |
| browser driver, screenshot (1280x720 PNG) | observe | 83.2 | 89.5 | 98.0 |
| browser driver, click on a state-changing control | act | 33.4 | 34.3 | 40.3 |
| browser driver, read state region back | verify | 3.0 | 3.2 | 3.2 |
| model route, observation to next-action call | decide | 6115.9 | 12003.5 | 12200.4 |
| login shell, command spawn floor | act | 176.3 | 179.2 | 179.6 |
| login shell, read state file back | observe | 181.3 | 184.6 | 185.3 |
| login shell, write state file | act | 175.0 | 177.8 | 178.3 |
| login shell, check write effect | verify | 175.5 | 178.8 | 180.6 |
| screen dump capture (1280x1024x24) | observe | 89.1 | 93.7 | 106.0 |
| video frame grab (1280x1024 single frame) | observe | 195.9 | 209.1 | 275.7 |

Observation payload facts from the same measurement: an accessibility-tree observation is
293 tokens p50 (924 chars) on the reference fixture; the screenshot observation costs 882
image tokens at 1280x720 (29956-byte PNG); a terminal observation payload of 11 chars is
5 tokens. The screenshot path is about 6.6x the tree-snapshot path in latency and about 3x
in tokens: the tree-first, screenshot-otherwise rule (A-3) is directly supported by these
numbers.

The proposed numeric targets for the new surface, each a multiple of the measured baseline
(3x headroom on the surface phases, 1x no-regression on the decide phase):

| Phase | Target | Derivation |
|---|---|---|
| observe p50 | 270 ms | 3x slowest observe baseline p50 (89.1 -> 267.3), rounded up |
| observe p95 | 300 ms | 3x slowest observe baseline p95 (93.7 -> 281.0), rounded up |
| observe max | 320 ms | 3x slowest observe baseline max (106.0 -> 318.1), rounded up |
| act p50 | 100 ms | 3x browser act baseline p50 (33.4 -> 100.2); stays under the 176.3 ms shell-spawn floor the direct action path replaces |
| act p95 | 105 ms | 3x browser act baseline p95 (34.3 -> 102.8), rounded up |
| act max | 125 ms | 3x browser act baseline max (40.3 -> 120.8), rounded up |
| verify p50 | 10 ms | 3x browser verify baseline p50 (3.0 -> 8.9), rounded up |
| verify p95 | 10 ms | 3x browser verify baseline p95 (3.2 -> 9.5), rounded up |
| verify max | 10 ms | 3x browser verify baseline max (3.2 -> 9.7), rounded up |
| decide p50 | 6200 ms | 1x baseline p50 (6115.9 ms), rounded up: the model call is the cost; the surface must add no regression |
| decide p95 | 12100 ms | 1x baseline p95 (12003.5 ms), rounded up: same no-regression ceiling on the tail |

The targets are for the Linux-first measurement-host class; macOS and Windows are separate
rows of this family. Honesty notes carried from the measurement: the decide battery shares
the model route with the other agent lanes on the host, so its tail reflects that load; the
reference fixture page is deterministic and small, so real targets' page sizes move the
observation token counts, not the latency targets; the capture tools were measured against a
lane-local X server because the host's running displays could not be used; and no OS-level
accessibility capture exists on the host, so the tree-snapshot numbers come from the browser
driver only.

## Assumptions

- A-1: The target machine is reached over the session transport this connector already serves; no new transport is added. Status: resolved-by-fact `systems_manager/__init__.py:11`. Decision: the rows cite the existing `Connector` entry point as the caller chain root.
- A-2: The state id is opaque, session-scoped and kept in in-process memory; the connector adds no store. Status: decided D-1. Decision: the state registry lives in the session object; the connector scope article forbids a store, a policy table and a second authority.
- A-3: The accessibility tree is used where the operating system provides one; a screenshot is used otherwise. Status: decided D-2. Decision: the owner-approved feature text sets the observation order; each operating system row states its own tree source and capture fallback.
- A-4: The measurement numbers are the baseline measurement's per-phase p50, p95 and max over 30 samples per surface class. Status: decided D-3. Decision: the caps in CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011 and CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 are the measured values recorded in the Measurements section; the bound tests enforce them; the source record stays outside the repository.
- A-5: Approval gating is served through the existing approval state machine in the owning repository; this family states the marker and the refusal only. Status: decided D-4. Decision: the action row serves the approval marker and the action gate refuses `APPROVAL_REQUIRED`; the gating logic stays in the owning repository.
- A-6: The browser surface declares a headless browser driver as a dependency; the rows name the driver by behaviour, not by product. Status: decided D-5. Decision: spec text names no third-party product; the implementation declares the dependency.

## Gap sweep

- crud: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003 (an observation creates and reads a state id; an action consumes it; staleness retires it; nothing else updates or deletes).
- consumers: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R004, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005 (the served tools and their annotations are the consumer surface; the plan-act-check loop, the approval door and the evidence store are sibling rows).
- config: n/a: the family adds no configuration of its own; the session transport is existing configuration and the terminal limit travels in the call.
- docs: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001 (the served tool descriptions carry the observe-act discipline to every caller).
- observability: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012 (the refusal reason is the served signal; the measurement rows carry the phase timings; the evidence store is a sibling row).
- security-privacy: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010 (the approval marker gates state changes; the terminal output field is secret-bearing and redacted by default through the shared SDK redaction capability).
- performance: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R011, CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012.
- deploy: n/a: the connector deploys as one package; the family adds no deployment of its own.
- non-goals: n/a: the plan-act-check loop, the target sandbox lifecycle, the approval state machine and the evidence store are owned by sibling repositories and are named as seams, not rows here.

## Contradictions

- same-repo: C-1: the state registry keeps per-session state in process memory while the connector scope article forbids a store. Resolution: decided D-6.
- cross-repo-index: none found: the cross-repository id index holds no computer-use row of meristem, arbora or medulla yet; the seams are stated by behaviour in plan.md and land as contracts once the sibling rows are indexed.
- constitution: none found: every article named in the Constitution Check passes; the secret-bearing rule is stated in the terminal row.
- ecosystem-boundaries: none found: the loop, the approval door and the evidence recording stay in their owning repositories; this family states the served surface only.

## Alternatives

- Extend the packaged-content family (connector-content): Rejected: it owns the packaged skill, prompt and ontology content of this connector; it states no target-machine observation, state id or action behaviour, and one capability has one owning spec.
- Extend the fleet-identity family (connector-identity): Rejected: it owns the fleet identity and host record of this connector; it states no input injection or observation.
- Put the staleness check in the caller: Rejected: a client must not compute a decision; the refusal is served by the provider that owns the state.
- Name the browser driver product in the rows: Rejected: spec text names no third-party product; the rows name the driver by behaviour.
- Issue state ids that survive session close: Rejected: a target session is disposable; an id outliving its session would outlive the state it describes.

## Decisions

- D-1: The state registry is in-process memory keyed by session; state ids are opaque fixed-length tokens.
- D-2: The accessibility tree is the first observation source where the operating system provides one; a screenshot is the fallback.
- D-3: The measurement caps are the baseline measurement's p50 and p95 values per phase per surface class, recorded in the Measurements section; the bound tests enforce them.
- D-4: Approval gating stays in the owning repository; this family serves the approval marker and the `APPROVAL_REQUIRED` refusal.
- D-5: The browser surface declares its headless browser driver as a dependency; the rows name it by behaviour only.
- D-6: In-process session memory is not a store: it persists nothing, outlives no session and is no second authority.

## Review

- Author: the computer-use systems-manager lane.
- Reviewer: independent review lane (spec-red-team), review before merge.
- R-1: the first draft of the terminal row carried a connector-imposed default command timeout with no measured basis. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R010.
- R-2: the first draft named the browser driver product in a row; spec text names no third-party product. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R009.
- R-3: the first draft left the decide-phase budget only to the sibling loop's rows; the task files the numeric budget in this family and states the loop as a seam. Closed by: CONN-SYSTEMS-MANAGER-COMPUTER-USE-R012.
