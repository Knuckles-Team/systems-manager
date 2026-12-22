# Seam: the shared computer-use session

Provider: scion-sdk SCION-COMPUTER-USE-R001.1
Consumer: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R013
Provider: scion-sdk SCION-COMPUTER-USE-R001.2
Consumer: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R016
Provider: scion-sdk SCION-COMPUTER-USE-R001.3
Consumer: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R014
Provider: scion-sdk SCION-COMPUTER-USE-R001.4
Consumer: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R002
Provider: scion-sdk SCION-COMPUTER-USE-R001.5
Consumer: systems-manager CONN-SYSTEMS-MANAGER-COMPUTER-USE-R020

## Wire shape

The connector imports `SessionRequest`, `SessionGrant`, `ConsentPort`, `StateRegistry` and `transition` from the SDK. Its answers carry `session_id`, `state`, `scope`, `target_class` and `expires_at`. It adds the codes `COMPUTER_USE_DISABLED`, `TARGET_CLASS_MISMATCH`, `SESSION_BUSY`, `PROTECTED_AREA`, `INDICATOR_LOST`, `ACTION_RATE_EXCEEDED`, `SECURE_FIELD` and `EXCLUDED_WINDOW`.

## Refusal codes

The SDK codes pass through unchanged. The connector adds the codes above and translates none.

## Authoritative types

`scion_sdk/ports/computer_use.py` (new, in the SDK) holds the shared types.

## Test vectors

`tests/test_computer_use_conformance.py` (planned) runs the SDK suite against the served tools.
