# CONN-SYSTEMS-MANAGER-COMPUTER-USE — Quickstart

The shortest path that shows the feature working, on an isolated disposable target:

1. Set the host class to `disposable`, then open a session with `cu_session_open`. A host with the default class refuses `COMPUTER_USE_DISABLED`.
2. Call an observation tool. The response carries one typed observation and one state id.
3. Call an action tool carrying that state id. The action executes on the target and returns the post-action observation.
4. Call an action tool carrying the same state id again. The call refuses with `STALE_OBSERVATION`; the first action turned the id stale.
5. Call an action tool with no state id. The call refuses with `STALE_OBSERVATION`; nothing posts.

The served proof runs through the bound tests of the family:

```text
pytest tests/test_computer_use_surface.py tests/test_computer_use_state_ids.py tests/test_computer_use_staleness.py tests/test_computer_use_annotations.py
```

Those paths are planned; the family is specification-only until its implementation lands. The measurement rows prove the phase caps:

```text
pytest tests/test_computer_use_phase_caps.py tests/test_computer_use_decide_budget.py
```
