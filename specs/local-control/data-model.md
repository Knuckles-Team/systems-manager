# CONN-SYSTEMS-MANAGER-LOCAL-CONTROL — Data model

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Typed values (planned)

- `ScreenFrame` (planned): the typed observation of one changed frame — frame id, monotonic
  capture time, display geometry, pixel scale and the pixel digest (first 16 bytes of the
  frame's SHA-256). One frame in, one observation out; no frame persists beyond the session
  unless the retention knob of R001.7 opts in.
- `Command` (planned): one parsed command line — the verb of the closed grammar (move, click,
  double_click, drag, scroll, type_text, key_press, hold, release, wait, inspect, say, done,
  task, note, point), its arguments, and the observation whose scale maps its pixel
  coordinates to screen points.
- `Mode` (planned): the closed enum dry-run, background, drive; dry-run is the default value.
- `PermissionReport` (planned): one entry per OS permission — the permission identity, its
  state (granted or missing) and the OS-specific grant path as text.
- `PlaneState` (planned): the session plane state — mode, pause flag, halted latch and the
  bounded observation queue depth; the status operation of R001.8 reads it.

## Session state

The planes hold no store. The session holds the exclusion list (app identities and pixel
rectangles), the mode, the retention knob (`capture.retention_minutes`, Integer, default 0,
bounds [0, 1440], unit minutes) and the plane state. A session end drops all of it.
