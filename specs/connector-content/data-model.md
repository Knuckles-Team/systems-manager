# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Data model

Entities and records that the rows add or declare.

| Row | Entity or record | Definition |
|---|---|---|
| `CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R002` | Declare the host access contract of systems-manager and add the host record tool | Subsystem: connector `systems-manager`. |

Relations follow the row text; the connector adds no table of its own.

## Host preflight

The method `provision_preflight` of `sm_system_operations` (`CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R010`) returns one object `PreflightFacts`, schema name `provision-preflight/v1`, defined in `systems_manager/preflight.py` (planned).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | Always `provision-preflight/v1` |
| `cores` | integer | Logical cores |
| `memory_bytes` | integer | Total memory |
| `free_bytes_by_mount[]` | object | `mount` (string) and `free_bytes` (integer) |
| `runtimes[]` | object | `name` in `docker`, `podman`, `k8s` and `version` (string); present runtimes only |
| `unit_manager` | string | `systemd`, `launchd`, `windows` or `none` |
| `ports_in_use[]` | object | `port` (integer) and `protocol` (`tcp` or `udp`) inside the requested range, sorted ascending |
| `storage_root_writable` | boolean | The caller's own rights on the requested root; absent when no root was asked |
| `absent` | list of string | The facts the host cannot read |

The type holds no secret, user name or address.
