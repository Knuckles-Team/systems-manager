# Seam: the computer-use target surface

Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002
Consumer: meristem MERISTEM-RUN-R022.2
Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003
Consumer: meristem MERISTEM-RUN-R022.3
Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R003
Consumer: arbora ARBORA-FLEET-R140.4
Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R005
Consumer: arbora ARBORA-FLEET-R140.2
Provider: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R016
Consumer: meristem MERISTEM-RUN-R022.11

## Wire shape

An observation answer holds `session_id`, `state_id`, `surface` and the typed payload. An action call holds `session_id`, `state_id`, the operation and its arguments. An action answer holds `status`, and `refusal` when it is refused. The payload is secret-bearing: a consumer keeps it in memory, logs digests only and stores none of it.

## Refusal codes

`STALE_OBSERVATION`, `TARGET_UNAVAILABLE`, `OBSERVATION_FAILED`, `APPROVAL_REQUIRED`, `SESSION_ENDED`, `HUMAN_CONTROL`, `SESSION_SCOPE_EXCEEDED`, `SECURE_FIELD`, `EXCLUDED_WINDOW`, `PROTECTED_AREA` and `ACTION_RATE_EXCEEDED`. A consumer passes each one on unchanged. It retries only `STALE_OBSERVATION`, once, after a new observation.

## Authoritative types

The served models in `systems_manager/computer_use/tools.py` (planned) are authoritative. The effect class is the served annotation from the table in `systems_manager/tool_effects.py`.

## Test vectors

`tests/test_computer_use_staleness.py` and `tests/test_computer_use_takeover.py` (both planned) hold the refusal vectors.
