# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan states how `systems-manager` delivers the rows of
`CONN-SYSTEMS-MANAGER-COMPUTER-USE`. The change is specs-only: it files the measurement record
of the computer-use tools available to agents today and the row that binds it. No runtime code
changes; the surface behaviour rows (state ids, stale-observation refusal, per-OS rows) are
future children of this family, and the loop, approval and evidence rows belong to other
repositories.

## Technical Context

- **Language/Version**: no code in this change; the future surface rows are Python >=3.12,<3.15 per the repository stack
- **Primary Dependencies**: none added
- **Storage**: N/A, the record is spec text
- **Testing**: pytest; the row names its proving test as `path::name` (planned; the code change that lands the row adds it)
- **Target Platform**: Linux first; macOS and Windows as separate future rows
- **Project Type**: connector
- **Performance Goals**: the numeric targets recorded in research.md, each a multiple of the measured baseline
- **Constraints**: specs-only lane; no product code; the measurement ran under the host's browser-lock protocol and never reconfigured the model route
- **Scale/Scope**: 2 active row(s) in this spec

## Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The change adds no calls, mappings or tools; the record stays inside this connector's specs.

## Project Structure

- `specs/computer-use/` (new: spec.md, requirements.md, test-spec.md, plan.md, tasks.md, research.md, checklists/requirements.md)
- `specs/README.md` (edited: the family index line)
- `tests/test_computer_use_baseline_record.py` (new, planned: the bound test of the record)

## Phase 0: Research

The unknowns and their resolutions are in [research.md](research.md).

## Phase 1: Design

- **Owner.** systems-manager owns the record and, in future children, the target-machine action surface, observations, state ids and the stale-observation refusal. The loop belongs to meristem, approval gating to arbora and the evidence record to medulla; those rows live in those repositories, not here.
- **Cohesion.** The record and its row change together in this spec directory. The future surface rows change with the served code and stay separate.
- **Dependency direction.** none: the record imports nothing and is read by a test from this spec directory.
- **Interface depth.** none: no abstraction; the record is data read by the bound test.
- **Special cases.** A missing or prose-only number in a class is a failed record, not a partial pass; the bound test checks all four classes and every target.
- **State.** none: the record holds no lifecycle. The observation state machine (state ids and the stale-observation refusal) belongs to a future surface row.
- **Environment.** none: the record needs no configuration.

## Phase 2: Task approach

Tasks follow the rows, producer first.

## Complexity Tracking

none

## Build contract

- `uv run pytest tests` passes, including the bound test of the record once it is added.
- `pre-commit run --all-files` passes.
- The spec gate passes with readiness blocking on: `PIPELINES_READINESS_BLOCKING=1 pipelines-hook spec`.
- The bound test reads `specs/computer-use/research.md` and asserts: four action classes, each with a run count of at least 30, a p50, a p95 and a max, and a numeric target that names its multiple.

## Production caller chain

No served path exists. The bound test (planned) reads the record from
`specs/computer-use/research.md`; the change that files the surface rows reads the targets
from the same record. Effect boundary: none — the change serves nothing and changes no state.

## Cross-repo seams

none in this change. The future surface rows will name their seams: the loop rows belong to
meristem, approval gating to arbora and the evidence record to medulla, each filed in its own
repository with a `Depends:` on the row that owns it.
