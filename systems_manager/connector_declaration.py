"""What Systems Manager provides to the core (SCION-CONNECTOR-CONTROL-R075.9).

Declared in typed code; the served ``connector://resources`` is derived from it.
The ``PROFILE`` block is what the README and the connector page are rendered from.
"""

from __future__ import annotations

from scion_sdk.manifest.connector_declaration import (
    ConnectorDeclaration,
)
from scion_sdk.manifest.connector_profile import (
    ConnectorProfile,
    ProfileExample,
    ProfilePurpose,
    ProfileSetting,
)

PROFILE = ConnectorProfile(
    sentence=(
        "Inspect and manage the machine it runs on, Linux or Windows: packages, "
        "services, processes, disks, network, files, firewall and logs."
    ),
    asks=(
        "How long has this host been up, and which disks are nearly full?",
        "Which service is failing on this machine, and what do its last log lines say?",
        "List the packages that can be upgraded, then update them after I confirm.",
    ),
    example=ProfileExample(
        tool="sm_system_get_uptime",
        arguments={},
        text="Returns how long the host has been running; nothing on the host changes.",
    ),
    purposes=(
        ProfilePurpose(
            purpose="Host facts",
            can_do="Read the uptime, operating system, hardware, environment variables and a snapshot of the machine, and run a health check.",
            tools=(
                "sm_system_get_*",
                "sm_system_list_env_vars",
                "sm_system_list_kernel_modules",
                "sm_system_capture_system_snapshot",
                "sm_system_health_check",
                "sm_system_system_health_check",
            ),
        ),
        ProfilePurpose(
            purpose="Packages and updates",
            can_do="Search, install, update and clean packages, add repositories, toggle Windows features and reboot.",
            tools=(
                "sm_system_install_*",
                "sm_system_update",
                "sm_system_reboot",
                "sm_system_clean*",
                "sm_system_optimize",
                "sm_system_search_package",
                "sm_system_list_installed_packages",
                "sm_system_list_upgradable_packages",
                "sm_system_add_repository",
                "sm_system_*_windows_features",
            ),
        ),
        ProfilePurpose(
            purpose="Services",
            can_do="List services, read their status and start, stop, restart, enable or disable them.",
            tools=("sm_service_*",),
        ),
        ProfilePurpose(
            purpose="Processes",
            can_do="List processes, read one in depth and kill one.",
            tools=("sm_process_*",),
        ),
        ProfilePurpose(
            purpose="Disks and storage health",
            can_do="Read disk usage and space, SMART data, RAID state and drive faults.",
            tools=("sm_disk_*", "sm_storage_health_*"),
        ),
        ProfilePurpose(
            purpose="Network",
            can_do="List interfaces, open ports and connections, ping a host and look up DNS.",
            tools=("sm_network_*",),
        ),
        ProfilePurpose(
            purpose="Files and logs",
            can_do="List, search and grep files, tail and query logs, and manage a file.",
            tools=("sm_file_*", "sm_logs_*"),
        ),
        ProfilePurpose(
            purpose="Users, cron and firewall",
            can_do="List users and groups, manage cron jobs and read or change firewall rules.",
            tools=("sm_user_*", "sm_cron_*", "sm_firewall_*"),
        ),
        ProfilePurpose(
            purpose="Tracing",
            can_do="Start and stop a kernel-level event trace.",
            tools=("sm_trace_*",),
        ),
        ProfilePurpose(
            purpose="Developer tooling",
            can_do="Add an authorized SSH key and install uv, Node or Python packages and virtual environments.",
            tools=("sm_advanced_*",),
        ),
        ProfilePurpose(
            purpose="Knowledge graph",
            can_do="Load the host's hardware, network and disk facts into the knowledge graph.",
            tools=("sm_system_ingest_host",),
        ),
    ),
    settings=(
        ProfileSetting(
            name="SYSTEMS_MANAGER_ALLOW_HOST_MUTATIONS",
            required=False,
            meaning="Set to true to let tools change the host (services, packages, reboot); off by default.",
        ),
        ProfileSetting(
            name="SYSTEMS_MANAGER_ALLOW_FILESYSTEM_MUTATIONS",
            required=False,
            meaning="Set to true to let tools change files under the filesystem root; off by default.",
        ),
        ProfileSetting(
            name="SYSTEMS_MANAGER_ALLOW_SENSITIVE_READS",
            required=False,
            meaning="Set to true to allow reads of process, network and log details.",
        ),
        ProfileSetting(
            name="SYSTEMS_MANAGER_ALLOW_NETWORK_PROBES",
            required=False,
            meaning="Set to true to allow ping and DNS probes.",
        ),
        ProfileSetting(
            name="SYSTEMS_MANAGER_FILESYSTEM_ROOT",
            required=False,
            meaning="The directory file tools may reach.",
        ),
        ProfileSetting(
            name="SYSTEMS_MANAGER_COMMAND_TIMEOUT_SECONDS",
            required=False,
            meaning="How long a host command may run before it is stopped.",
        ),
    ),
)

DECLARATION = ConnectorDeclaration.provides_nothing(
    title="Systems Manager",
    profile=PROFILE,
)
