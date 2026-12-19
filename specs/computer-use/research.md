# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Research

## Grounding

- Existing row: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.` — the rollup this research supports.
- Row: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1` — the measurement record row; this file holds the record.
- Artifact: `specs/computer-use/research.md:1` — the record below is the artifact the bound test reads.
- Source data: the measurement harness and its raw runs stay outside this repository, in the owner's analysis area; the numbers in this file are the sanitized repository-side record. Row: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1`.

## Assumptions

- A-1: the tools measured on the measurement host are the computer-use tools available to agents today: one headless browser driver, one terminal execution path, two screen-capture tools, and one local model route. Status: resolved-by-fact `specs/computer-use/research.md:1`. Decision: the baseline is the host's measured reality; the per-OS rows re-measure on their own hosts.
- A-2: the model route exposes no tokenization endpoint, so observation token counts are derived from the route's own usage counters. Status: resolved-by-fact `specs/computer-use/research.md:1`. Decision: a single-character calibration run fixes the constant prompt overhead; the derived counts are exact per run.
- A-3: the targets are set for the Linux-first measurement-host class. Status: decided D-2. Decision: macOS and Windows are separate rows with their own measurements.

## Decisions

- D-1: the record is filed in the owning spec's research.md, not in a private notes tree. Reason: the spec standard places research grounding in the owning spec; a private location is invisible to the next implementer.
- D-2: every target is a multiple of the measured baseline: 3x for surface actions (headroom for state-id issuance, the single-hop call on the target and the approval check), 1x (no regression) for the model call, whose cost the surface must not add to.

## Gap sweep

- crud: n/a: a record row creates, reads and replaces no data
- consumers: n/a: the record's consumers are the future rows of this family and the reviewer; no served consumer exists yet
- config: n/a: the change adds no knob
- docs: n/a: this record is the documentation the row adds
- observability: n/a: no served path emits metrics; the record is the measurement
- security-privacy: n/a: the record holds no credential material and names no host
- performance: `CONN-SYSTEMS-MANAGER-COMPUTER-USE-R001.1`
- deploy: n/a: a specs-only change deploys no artifact
- non-goals: n/a: the surface behaviour rows (state ids, stale-observation refusal, per-OS rows) are future children of this family; this row records the measurement only

## Contradictions

- same-repo: none found against the rows of this repository
- cross-repo-index: none found with `pipelines-hook spec-id-index`
- constitution: none found
- ecosystem-boundaries: none found

## Alternatives

- Filing the record in a private notes tree outside the repository. Rejected: a private location is invisible to the next implementer; the spec standard puts research grounding in the owning spec's research.md.
- Setting fixed absolute latency budgets with no measurement. Rejected: the numbers would have no basis; every target must be checkable against the measured baseline.

## Review

- Author: lane 36e-oc-cu-baseline (opencode agent lane)
- Reviewer: pending

## Measurement record (2026-12-19)

### Scope and protocol

Measured on one Linux host of the fleet (x86_64); the other host class was never used. Browser
work ran under the host's browser lock (one lock file serialises browser use across lanes), at
nice 15, with the browser build garbage collection skipped, one at a time. The driver is the
installed headless browser driver package; the installed headless browser build is driven by
path, because the driver's pinned browser build is not installed and the installed builds are
newer — no download, no new install. The decide class ran against the same local model route
the agent lanes use (an HTTP JSON model call), read-only, never reconfigured. The terminal
class measured the login-shell spawn shape an agent exec tool uses; shell startup is part of
the per-call cost. The capture class measured the two capture tools present on the host: a
window-system screen-dump utility and a frame grabber. The running displays could not be used
for capture (their auth material is gone or root-only), so the measurement supplied a
lane-local virtual display with a run-time generated cookie; the measured tools are the
host's own. No OS-level accessibility capture tool is present on this host (checked: no
accessibility command-line tool, no scripting-bridge package); the only accessibility tree
capture available to agents here is the browser driver's tree snapshot. N=30 measured runs per
tool and class after 3 warm-up runs per class in the browser phase; the decide battery adds
labelled reference runs, stated below. Percentiles use linear interpolation between order
statistics.

### Results (N=30 per group)

| tool | action class | variant | p50 ms | p95 ms | max ms | observation tokens |
|---|---|---|---|---|---|---|
| browser driver | observe | accessibility-tree snapshot | 12.6 | 15.0 | 17.0 | 293 (p50, text) |
| browser driver | observe | screenshot (1280x720 raster) | 83.2 | 89.5 | 98.0 | 882 (image, calibrated) |
| browser driver | act | click on state-changing control | 33.4 | 34.3 | 40.3 | n/a |
| browser driver | verify | read state region back | 3.0 | 3.2 | 3.2 | n/a |
| model route | decide | observation to next-action call | 6115.9 | 12003.5 | 12200.4 | 293 in (p50) |
| terminal execution | exec spawn | login-shell floor | 176.3 | 179.2 | 179.6 | n/a |
| terminal execution | observe | read state file back | 181.3 | 184.6 | 185.3 | 5 (fixed payload) |
| terminal execution | act | write state file | 175.0 | 177.8 | 178.3 | n/a |
| terminal execution | verify | check write effect | 175.5 | 178.8 | 180.6 | n/a |
| screen-dump utility | observe | root-window dump 1280x1024x24 | 89.1 | 93.7 | 106.0 | n/a (binary, ~3.9 MB) |
| frame grabber | observe | single-frame grab 1280x1024 | 195.9 | 209.1 | 275.7 | n/a (binary) |

### Token accounting

The route has no tokenization endpoint. A calibration run with the single-character observation
`x` (exactly one token under any byte-level encoding) fixes the constant prompt overhead: the
calibration prompt is 62 tokens (system prompt plus chat template plus the character). For
every measured run, observation tokens = prompt_tokens(run) - 62 + 1. The decide battery
consumed the 30 accessibility observations one per run, so the accessibility observation token
counts are the per-run derived values: p50 = 293 tokens for a 924-character snapshot. Image
observations: one text-only run and one image run with the same prompt; the difference is the
image token cost at the captured viewport, 882 tokens for the 29956-byte 1280x720 raster. The
terminal observation payload (11 characters) is 5 tokens by the same method. Reference run, not
part of the battery: one decide run with an explicit reasoning-effort option succeeded (6606.9
ms, output capped at 64 tokens); the measured battery uses the route default options with
bounded output (64 tokens max, temperature 0).

### Findings

1. The model call dominates the loop: decide p50 6.1 s against every surface action at 196 ms
   or less. The decide distribution is bimodal (p50 6.1 s, p95 12.0 s): shared-route load, not
   a surface cost.
2. In-page browser actions are cheap (3 to 83 ms); crossing to the target is what costs
   (terminal floor ~176 ms per call, capture 89 to 196 ms).
3. The terminal floor is shell startup: a no-op through a login shell costs 176.3 ms p50 — the
   exec path every agent pays per action today.
4. There is no OS-level accessibility capture on this host; an agent today observes a browser
   page through the driver's tree snapshot or a screenshot, and the desktop through a raw
   screen dump.
5. The screenshot path is ~6.6x the tree-snapshot path in latency (83.2 against 12.6 ms p50)
   and ~3x in tokens (882 against 293): the new surface's rule of tree where the OS provides
   one, screenshot otherwise, is directly supported by these numbers.

### Proposed numeric targets for the new surface

Each target is justified as a multiple of the measured baseline. The 3x factor is the headroom
the new surface needs on top of a comparable capture or action cost: state-id issuance, the
single-hop call on the target, and the approval check on state-changing actions. 3x the
slowest relevant baseline keeps every path honest, including the screenshot fallback, without
hiding regressions. Targets are for the Linux-first measurement-host class; macOS and Windows
are separate rows (future work, this family).

| action class | target | multiple of baseline | justification |
|---|---|---|---|
| observe p50 | at most 270 ms | 3x slowest observe baseline (screen-dump p50 89.1 ms) | capture is comparable to today's tools; 3x covers state-id issuance, single-hop transport and OS variance; set by the screenshot-fallback path so the target holds on every path (the tree path should land far below it: 12.6 ms) |
| observe p95 | at most 300 ms | 3x slowest observe baseline p95 (93.7 ms) | same headroom on the tail |
| observe max | at most 320 ms | 3x slowest observe baseline max (106.0 ms) | same headroom on the worst run |
| observe payload (text) | at most 293 tokens p50 | 1x baseline (accessibility observation p50, reference page) | the surface must not inflate observation size beyond today's tree capture |
| observe payload (image) | at most 882 tokens at 1280x720 | 1x calibrated image cost | the screenshot fallback may not cost more than today's screenshot at this viewport |
| act p50 | at most 100 ms | 3x browser act baseline p50 (33.4 ms) | single-hop direct call plus approval gate over the in-page action cost; must stay under the 176.3 ms terminal floor it replaces (100 is under 176) |
| act p95 | at most 105 ms | 3x browser act baseline p95 (34.3 ms) | same headroom on the tail |
| act max | at most 125 ms | 3x browser act baseline max (40.3 ms) | same headroom on the worst run |
| verify p50 | at most 10 ms | 3x browser verify baseline p50 (3.0 ms) | state read-back plus state-id freshness check on the target |
| verify p95 | at most 10 ms | 3x browser verify baseline p95 (3.2 ms) | same headroom on the tail |
| verify max | at most 10 ms | 3x browser verify baseline max (3.2 ms) | same headroom on the worst run |
| decide p50 | at most 6.2 s | 1x baseline p50 (6.1 s, rounded up) | the model call is the cost; the surface's contribution must be zero — a 1x no-regression ceiling, any excess is attributable to surface queueing or transport |
| decide p95 | at most 12.1 s | 1x baseline p95 (12.0 s, rounded up) | same no-regression ceiling on the tail (the baseline tail is route load, not surface) |

Derived note: a full loop (observe, decide, act, verify) at target ceilings is about 6.4 s
p50, of which the surface contributes at most 380 ms (at most 6 percent); the model call
dominates.

### Honesty notes

- The decide battery shares the model route with the other agent lanes on this host; its tail
  reflects that load. Re-measure before treating p95 as a surface property.
- The reference page is deterministic and small (one screen, no network); real pages move the
  observation token counts, not the latency targets above (capture cost is viewport-bound,
  payload-bound only for tokens).
- The capture tools were measured against a lane-local virtual display because the host's
  running displays could not be used (auth material gone or root-only); the tool latency is
  the host's own.
- No OS-level accessibility capture exists on this host; the tree-snapshot numbers come from
  the browser driver only.
- The raw runs, the harness and the exact commands stay outside the repository, in the owner's
  analysis area; this record is the sanitized repository-side copy of the same measurement.
