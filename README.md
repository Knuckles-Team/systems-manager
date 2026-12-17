# Systems Manager

[Pages](https://knuckles-team.github.io/systems-manager/) | [Canopy](https://knuckles-team.github.io/architecture/#repo=systems-manager) | [Organization](https://knuckles-team.github.io/)

[![PyPI](https://img.shields.io/pypi/v/systems-manager)](https://pypi.org/project/systems-manager/) [![License](https://img.shields.io/pypi/l/systems-manager)](LICENSE) [![CI](https://github.com/Knuckles-Team/systems-manager/actions/workflows/connector.yml/badge.svg)](https://github.com/Knuckles-Team/systems-manager/actions/workflows/connector.yml)

Inspect and manage the machine it runs on, Linux or Windows: packages, services, processes, disks, network, files, firewall and logs.

## What you can ask

- How long has this host been up, and which disks are nearly full?
- Which service is failing on this machine, and what do its last log lines say?
- List the packages that can be upgraded, then update them after I confirm.

## Use it through Arbora

```bash
arbora plugin install --harness <harness>
```

`<harness>` is one of `claude-code`, `opencode`, `codex`, `grok`. Then ask your harness to find the tools: `find(intent="Systems Manager tools")`. Arbora serves this connector as the fleet server `systems-manager`.

If `find` does not list the tools, the connector is not enabled in your Arbora yet. Ask the operator of your Arbora to enable `systems-manager`, or start it yourself as below.

Without Arbora, install the package and start the server yourself:

```bash
pip install systems-manager
systems-manager --transport stdio
```

## Example

Returns how long the host has been running; nothing on the host changes.

```python
act(
    op="fleet.call",
    params={
        "server": "systems-manager",
        "tool": "sm_system_get_uptime",
        "arguments": {},
    },
)
```

## Tools by purpose

75 tools; 43 only read and change nothing. The last column names every tool that changes or removes data.

| Purpose | What you can do | Tools that change or remove data |
|---|---|---|
| Host facts | Read the uptime, operating system, hardware, environment variables and a snapshot of the machine, and run a health check. | none |
| Packages and updates | Search, install, update and clean packages, add repositories, toggle Windows features and reboot. | `sm_system_add_repository`, `sm_system_clean`, `sm_system_clean_package_cache`, `sm_system_clean_temp_files`, `sm_system_disable_windows_features`, `sm_system_enable_windows_features`, `sm_system_install_applications`, `sm_system_install_local_package`, `sm_system_install_python_modules`, `sm_system_optimize`, `sm_system_reboot`, `sm_system_update` |
| Services | List services, read their status and start, stop, restart, enable or disable them. | `sm_service_disable_service`, `sm_service_enable_service`, `sm_service_restart_service`, `sm_service_start_service`, `sm_service_stop_service` |
| Processes | List processes, read one in depth and kill one. | `sm_process_kill_process` |
| Disks and storage health | Read disk usage and space, SMART data, RAID state and drive faults. | none |
| Network | List interfaces, open ports and connections, ping a host and look up DNS. | none |
| Files and logs | List, search and grep files, tail and query logs, and manage a file. | `sm_file_manage_file` |
| Users, cron and firewall | List users and groups, manage cron jobs and read or change firewall rules. | `sm_cron_remove_cron_job`, `sm_firewall_add_firewall_rule`, `sm_firewall_remove_firewall_rule` |
| Tracing | Start and stop a kernel-level event trace. | `sm_trace_start_system_trace`, `sm_trace_stop_system_trace` |
| Developer tooling | Add an authorized SSH key and install uv, Node or Python packages and virtual environments. | `sm_advanced_add_authorized_key`, `sm_advanced_create_venv`, `sm_advanced_install_node`, `sm_advanced_install_nvm`, `sm_advanced_install_package`, `sm_advanced_install_uv`, `sm_advanced_use_node` |
| Knowledge graph | Load the host's hardware, network and disk facts into the knowledge graph. | `sm_system_ingest_host` |

## Settings

| Setting | Required | What it does |
|---|---|---|
| `SYSTEMS_MANAGER_ALLOW_HOST_MUTATIONS` | no | Set to true to let tools change the host (services, packages, reboot); off by default. |
| `SYSTEMS_MANAGER_ALLOW_FILESYSTEM_MUTATIONS` | no | Set to true to let tools change files under the filesystem root; off by default. |
| `SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS` | no | Set to true to allow reads of process, network and log details. |
| `SYSTEMS_MANAGER_ALLOW_NETWORK_PROBES` | no | Set to true to allow ping and DNS probes. |
| `SYSTEMS_MANAGER_FILESYSTEM_ROOT` | no | The directory file tools may reach. |
| `SYSTEMS_MANAGER_COMMAND_TIMEOUT_SECONDS` | no | How long a host command may run before it is stopped. |

Transport, port, TLS profile and telemetry settings that every connector shares come from the SDK (`SCION_*` and `MCP_*`; see the scion-sdk documentation). Secrets are never written to logs.

## Development

```bash
scripts/bootstrap.sh
uv run pytest
```

Architecture and the full environment-variable reference are in [`docs/`](docs/).

## License

MIT. See [LICENSE](LICENSE).
