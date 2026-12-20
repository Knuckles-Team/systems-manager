# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Data model

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Entities

- **ComputerUseSession** (planned): the open session on one target machine. Fields: `session_id` (opaque token, in-process), `target` (the target machine handle), `state_registry` (the in-process map below), `closed` (bool). One session per target; closing a session ends every state id it issued.
- **StateId** (planned): the state id an observation issues. A fixed-length opaque token; meaningless outside its session. The caller reads it and carries it back; nothing else names it.
- **ObservationRecord** (planned): one entry of the session state registry. Fields: `state_id` (StateId), `surface` (enum: screen, keyboard_mouse, browser, terminal), `payload` (the typed observation value for the surface), `state_digest` (the digest of the target state at observation time), `issued_at` (monotonic).
- **Observation** (wire, planned): the served observation response. Fields: `state_id` (StateId), `surface` (enum), `payload` (typed value). No field is secret-bearing except as stated per surface: the terminal payload is secret-bearing (see R010).
- **ActionResult** (wire, planned): the served action response. Fields: `state_id` (the id the call carried), `status` (enum: applied, refused), `refusal` (the refusal code when status is refused), `observation` (the post-action observation when applied).

The registry holds no secret: it holds tokens, enums, digests and typed payloads. A payload that carries secret-bearing material (the terminal output) is redacted by default through the shared SDK redaction capability, as R010 states.

## State machine: state-id

A state id is issued current with its observation and turns stale when the target state changes, when an action carrying it executes, or when the session closes. Stale is terminal: a stale id never returns to current.

| From | Event | To |
|---|---|---|
| current | the target state changes | stale |
| current | an action carrying this id executes | stale |
| current | the session closes | stale |

Initial: current — an id is issued current with its observation.
Terminal: stale.
Refusal: `STALE_OBSERVATION` — an action carrying a stale, missing or unknown id refuses with this code and posts nothing.
Illegal pairs: stale with the target state changes; stale with an action carrying the id; stale with the session closing; current with any event the table does not name.
