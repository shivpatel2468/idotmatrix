# ADR 0018: Select the panel dialect with `panel`, separate from the radio

- **Status:** Proposed
- **Date:** 2026-12-08

## Context

DeskDot's apps draw a 32×32 frame. `device` chooses how those bytes reach a radio (`ble`, `android`, `web`,
`sim`). The bytes themselves were the iDotMatrix dialect only (`protocol.py`, advertised name `IDM-`).

iPixel Color panels, including the Vaettlo QHYK-3232X, advertise as `LED_BLE_…` and use the same GATT
characteristics (`fa02` / `fa03`). Power, rotation, the clock, and the PNG/GIF framing differ. Sending the
iDotMatrix DIY-mode command to an iPixel panel is unsafe: the only captured command with those bytes is power.

## Decision

Add `panel = "auto" | "idotmatrix" | "ipixel"`. Omitting it stays `idotmatrix`. A `PanelDriver` supplies the
prefix, the characteristics, and the command bytes. `IdotmatrixDriver` delegates to `protocol.py`, so existing
pins in `tests/test_protocol.py` stay the source of truth for that dialect. `ipixel.py` holds the other dialect,
pinned from the published capture, and refuses firmware modes that capture does not describe.

`auto` is not a third byte format. The desktop scan, the Android bridge and the browser chooser accept both
`IDM-` and `LED_BLE_`. The name that is connected selects the driver, before any command is written. When both
kinds are visible and `address` is empty, the iDotMatrix panel is chosen. A pinned address uses that unit's
name even if the other kind is closer. The simulator has no name, so `auto` there stays iDotMatrix.

The scheduler is unchanged: latest frame wins, packets stay paced, GIF chunks still wait for an ack. iPixel
does not send DIY-mode before a frame.

## Consequences

+ One config line points DeskDot at an iPixel / Vaettlo panel without forking the apps.
+ iDotMatrix behaviour stays the default. A config that omits `panel` sends the same bytes as before.
− iPixel pacing (the 30 ms gap, GIF cool-down, ack bytes) is still the iDotMatrix measurement. It needs a
  pass on iPixel hardware before those constants move.
− Scoreboard, countdown, stopwatch, effects and solid-colour firmware modes are iDotMatrix-only until
  someone captures the iPixel versions.
