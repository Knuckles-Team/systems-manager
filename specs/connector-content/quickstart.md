# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Quickstart

## Scenario for CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002

Start `systems-manager-mcp` and call the host record tool. The answer matches the declared access contract.

## Scenario for CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019

Call `sm_system_operations` with the method `provision_preflight` and a port range. The answer lists runtimes and busy ports.

## Scenario for CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020

Call `sm_power_operations` with the method `wake_host` and the record id of a sleeping host. The first call asks for approval. The approved call returns `awake` or `sent_not_seen`.

```text
uv run pytest tests/test_provision_preflight.py tests/test_wake_host.py -q
```

Both test files are planned; the owning change adds them.
