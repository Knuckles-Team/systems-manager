# Seam: the cluster agent of a host

Provider: systems-manager CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021
Consumer: arbora ARBORA-DEPLOY-R612.3
Provider: openbao-mcp CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2
Consumer: systems-manager CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021

## Wire shape

`join` takes `profile`, `node_name`, `server`, `ca_hash` and `join_ref`. `leave` takes `profile`. The answer is `{running, files_removed}`. The secret behind `join_ref` is one generated value: its characters 1 to 6 are the token id, and its characters 7 to 22 are the token secret.

## Refusal codes

`AGENT_PROFILE_UNKNOWN`, `AGENT_NOT_INSTALLED`, `JOIN_REF_INVALID` and `AGENT_CONFIG_PRESENT`.

## Authoritative types

The profile table and the two answers are in `systems_manager/cluster_agent.py` (new).

## Test vectors

`tests/test_cluster_agent.py` (planned) holds a good join, a failed start and a foreign config.
