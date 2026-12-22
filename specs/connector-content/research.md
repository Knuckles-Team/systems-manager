# CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT — Research

This file covers the host preflight (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019) and the wake of a sleeping host (CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020).

## Grounding

- The system tool and its method list are in systems_manager/mcp_server.py:374.
- The one approval path is `require_approval` in systems_manager/confirmation.py:26.
- The one effect table is `DESTRUCTIVE_TOOLS` in systems_manager/tool_effects.py:25.
- No connector of the fleet sends a wake packet; a text search over every connector repository found none on 2026-12-21.
- CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R021: a worker that joined authenticates with its node certificate after its join token ended (distribution decision record on bootstrap tokens, read 2026-12-21), so the token file can go.

## Assumptions

- A-1: A wake packet has 102 bytes: six bytes of FF and the hardware address 16 times. Status: decided D-1. Decision: send this form to the segment broadcast address.
- A-2: A packet to the broadcast address does not leave the segment. Status: decided D-2. Decision: the sender is a powered peer on the same segment.

## Decisions

- D-1: The standard packet with no password field is used. A password in the packet travels in clear text, so the connector offers none.
- D-2: The connector on the peer sends the packet. No router change and no forwarded broadcast is needed.
- D-3: The answer states what was seen. A sent packet proves nothing about the target.

## Gap sweep

- crud: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019, CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020.
- consumers: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019 (the provisioning preflight step), CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020 (a host that a fleet run cannot reach).
- config: n/a: neither row adds a setting.
- docs: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020 (the quickstart shows both calls).
- observability: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020 (the result has three named values; the log holds the record id only).
- security-privacy: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019, CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020.
- performance: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R019 (5 seconds), CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020 (180 seconds).
- deploy: n/a: the methods ship with the connector.
- non-goals: n/a: power-off, firmware power control and a schedule of wakes are outside these rows.

## Contradictions

- same-repo: none found.
- cross-repo-index: none found with the row index of 2026-12-21.
- constitution: none found.
- ecosystem-boundaries: none found; the connector owns calls on its own host and segment.

## Alternatives

- Wake through the remote-desktop client. Rejected: its command line has no such call, and a host without that client also sleeps.
- Wake through the network controller. Rejected: only some networks have one, and a peer is always present on a segment with two hosts.

## Review

- Author: spec writer group hosts.
- Reviewer: independent review lane (spec-red-team), review before merge.
- R-1: The first draft returned success after the packet was sent. Closed by: CONN-SYSTEMS-MANAGER-CONNECTOR-CONTENT-R020.
