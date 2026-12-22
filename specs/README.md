# systems-manager specifications

These specs follow the ecosystem [spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): one owning spec per capability, extend an existing spec before creating one, audits and reviews land in the owning spec, one ID and title form, one file set. The `spec-standard` gate enforces it.

## Owner

This repository owns the specs with the ID prefix `CONN-SYSTEMS-MANAGER`. The connector contract, certification, and transport rules belong to [scion-sdk](https://github.com/Knuckles-Team/scion-sdk/tree/main/specs). The spec-delivery page rules belong to [pipelines](https://github.com/Knuckles-Team/pipelines/tree/main/specs).

## Add a spec

Read the existing specs first. Extend the spec that owns the behavior. Create a spec only for a capability that no spec owns. Copy the files of `.specify/templates/` to `specs/<area>/`, set the ID to `CONN-SYSTEMS-MANAGER` or `CONN-SYSTEMS-MANAGER-<AREA>`, and add one index line below.

## Local specifications

This repository has no local spec yet.

- [Connector identity](connector-identity/spec.md) — the connector's fleet name and identity bindings.
- [Connector content](connector-content/spec.md) — packaged skills, prompts and ontology served by the connector.
- [Computer use](computer-use/spec.md) — the target-machine action surface: observations with state ids, the stale-observation refusal, consent, the visible sign and human takeover, effects and approval markers, per-operating-system rows and the measurement rows.
- [Temp cleanup](temp-cleanup/spec.md) — age-bound cleanup of declared temporary paths for governed heals.
