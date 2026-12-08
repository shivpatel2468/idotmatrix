# Device spec (`src/deskdot/device/`)

Parent: [root SPEC.md](../../../SPEC.md). How and why: [docs/HARDWARE_PROTOCOL.md](../../../docs/HARDWARE_PROTOCOL.md),
ADRs [0003](../../../docs/adr/0003-own-ble-transport.md), [0004](../../../docs/adr/0004-latest-frame-wins.md),
[0009](../../../docs/adr/0009-paced-writes-and-ack-flow-control.md),
[0013](../../../docs/adr/0013-user-release-of-the-panel.md).

## Purpose

Keep one calm, persistent Bluetooth LE link to the panel and put the newest visual on it as fast as the panel's
physics allow. `protocol.py` = pure byte encoders; `base.Device` = the only writer (scheduler, reconnect supervisor,
replay); backends (`ble.py` desktop, `android.py`, `web.py`, `sim.py`) implement `_connect / _disconnect / _write`.

## Requirements

- **R-DEV-1** Protocol bytes are pinned: every command, PNG frame header and GIF chunk header matches the reference
  library or a hardware capture. Tests: `tests/test_protocol.py::test_short_commands`,
  `tests/test_protocol.py::test_image_upload_header`, `tests/test_protocol.py::test_image_upload_multichunk_flags`,
  `tests/test_protocol.py::test_gif_upload_chunks`, `tests/test_protocol.py::test_validation`.
- **R-DEV-2** Latest frame wins: a newer frame replaces an unsent one (and supersedes a queued GIF); at most one
  un-acked frame is in flight. Tests: `tests/test_engine.py::test_latest_frame_wins`,
  `tests/test_engine.py::test_frame_supersedes_queued_gif`, `tests/test_web_device.py::test_latest_frame_wins`.
- **R-DEV-3** Write priority: commands (FIFO) → GIF → pixels → frame. Tests:
  `tests/test_engine.py::test_commands_jump_the_frame_queue`.
- **R-DEV-4** Packets of one message are paced (`packet_gap_ms`), each GIF chunk waits for its ack, and a GIF upload is
  never abandoned midway. Tests: `tests/test_engine.py::test_gif_upload_is_never_abandoned_midway`,
  `tests/test_web_device.py::test_frames_are_split_into_paced_packets_one_at_a_time`,
  `tests/test_web_device.py::test_gif_chunks_wait_for_their_ack`,
  `tests/test_android_device.py::test_frames_are_split_into_paced_packets_one_at_a_time`.
- **R-DEV-5** On link loss the device reconnects by itself (back-off 1 → 20 s, a hung connect abandoned after 45 s;
  after 10 minutes of failures see R-DEV-12) and replays brightness, power and the last visual. Tests:
  `tests/test_engine.py::test_a_hung_connect_is_abandoned_and_retried`,
  `tests/test_web_device.py::test_link_loss_reconnects_and_replays_the_screen`,
  `tests/test_android_device.py::test_link_loss_reconnects_and_replays_the_screen`.
- **R-DEV-6** Failures are diagnosed in plain words (`reason`, `hint`, next retry); "not found" three times in a row
  means *busy elsewhere*. *Reconnect now* cuts the back-off short without disconnecting a good link.
  Tests: `tests/test_device_connection.py::test_classify`,
  `tests/test_device_connection.py::test_repeated_not_found_means_busy_with_the_other_apps_named`,
  `tests/test_device_connection.py::test_failure_is_published_with_reason_hint_and_retry_time`,
  `tests/test_device_connection.py::test_reconnect_now_cuts_the_back_off_short_without_disconnecting`,
  `tests/test_device_connection.py::test_reconnect_if_down_leaves_a_good_link_alone`.
- **R-DEV-7** Only the user can release the panel; after a release the device stops reconnecting until the user takes
  it back. Tests: `tests/test_device_connection.py::test_release_stops_reconnecting_until_connect`,
  `tests/test_device_connection.py::test_reconnect_takes_a_released_panel_back`.
- **R-DEV-8** `pause_writes()` (tab hand-over, update) finishes the item in flight and then sends nothing.
  Tests: `tests/test_device_connection.py::test_pause_writes_finishes_the_item_in_flight_then_sends_nothing`.
- **R-DEV-9** `/api/health` tells the web app whether this computer's DeskDot holds the panel (CORS + Private Network
  Access for idotmatrix.com only). Tests: `tests/test_device_connection.py::test_health_probe_for_the_web_app`.
- **R-DEV-10** Baked GIFs stay under the 40 KB budget; frames are truecolour PNG (never palette PNG).
  Tests: `tests/test_gfx.py::test_gif_budget_is_a_hard_limit`.
- **R-DEV-11** The Android backend writes packets of at most 244 bytes, each with response (HARDWARE_PROTOCOL.md
  finding 19): full 514-byte packets without response made a phone's stack lose write completions during GIF uploads
  and loop connect → pairing screen → reconnect. Desktop keeps 514-byte packets without response.
  Tests: `tests/test_android_device.py::test_phone_writes_are_small_and_acknowledged`.

- **R-DEV-12** When the panel stays missing for 10 minutes the retry delay grows to ~3 minutes (jittered 2¼–3¾);
  *Reconnect now*, a holder letting go or opening the Android app starts the back-off over at 1 s. Waiting at the
  hand-over gate is not failing. Tests: `tests/test_keepawake.py::test_next_backoff_grows_long_after_ten_minutes`,
  `tests/test_keepawake.py::test_supervisor_backs_off_long_and_reconnect_now_starts_over`.
- **R-DEV-13** `panel` selects the firmware dialect (`idotmatrix` when omitted, `ipixel` for `LED_BLE_` panels
  such as iPixel Color and Vaettlo, `auto` to read the advertised name). `device` stays the radio. An omitted
  `panel` sends the same bytes as before. `auto` binds iDotMatrix for an `IDM-` name and iPixel for `LED_BLE_`;
  when both kinds are visible and no address is pinned, the iDotMatrix panel is the one connected. The
  simulator has no advertisement, so `auto` there stays iDotMatrix. iPixel frames do not send the iDotMatrix
  DIY-mode command (it blanks that panel, and on iPixel the only captured lookalike is the power command).
  An iPixel GIF is encoded to one 12 KB command, because a second piece does not play on that firmware. The
  iDotMatrix budget stays 40 KB.
  Firmware modes with no iPixel capture (scoreboard, countdown, stopwatch, effects, solid colour) are refused. Tests:
  `tests/test_panel_driver.py::test_default_driver_is_idotmatrix_and_bytes_match_protocol`,
  `tests/test_panel_driver.py::test_ipixel_short_commands`,
  `tests/test_panel_driver.py::test_ipixel_image_and_gif_headers`,
  `tests/test_panel_driver.py::test_ipixel_refuses_unverified_firmware_modes`,
  `tests/test_panel_driver.py::test_config_selects_the_panel`,
  `tests/test_panel_driver.py::test_auto_picks_the_dialect_from_the_advertised_name`,
  `tests/test_panel_driver.py::test_ipixel_frames_do_not_send_diy_mode`,
  `tests/test_panel_driver.py::test_ipixel_gif_fits_in_one_command`.

## Invariants

- **I-DEV-1** The engine is the only process that owns the link. `bleak` is imported only in `device/`.
  Tests: `tests/test_boundaries.py::test_bleak_is_imported_only_inside_the_device_package`,
  `tests/test_boundaries.py::test_mcp_server_is_a_thin_http_client`.
- **I-DEV-2** Never disconnect voluntarily (the panel shows a pairing screen). The only exception is the user's
  explicit *Release the panel* (ADR 0013).
- **I-DEV-3** Never queue frames FIFO toward the panel.
- **I-DEV-4** `diy_mode(1)` is sent only when entering DIY from another mode, and only for a dialect that needs it
  (it blanks an iDotMatrix). iPixel frames skip it.
- **I-DEV-5** Link physics (pacing, one frame in flight, chunk acks, GIF cool-down 3 s, the 40 KB budget) are not
  "optimised" without re-testing on the panel and recording it in HARDWARE_PROTOCOL.md.
- **I-DEV-6** Any change to `protocol.py` comes with pinned bytes in `tests/test_protocol.py`. iPixel bytes
  live in `ipixel.py` and are pinned in `tests/test_panel_driver.py`. The iDotMatrix bytes are not a stand-in
  for the other dialect.

## Interfaces

`Device.show_frame / show_gif / command / set_pixels / retry_now / release / pause_writes`; `state.device` (link
stats, `reason`, `hint`, `rssi`); `POST /api/device/link`, `POST /api/device/reconnect`, `GET /api/device/scan`,
`POST /api/device/raw`, `GET /api/health`. Notifications on `fa03`, writes on `fa02`. `panel` in `deskdot.toml`
(`auto` | `idotmatrix` | `ipixel`) chooses `device/drivers.py`; both dialects share those characteristics.
`auto` resolves from the advertised name before the first write.

## Open questions

- Whether `packet_gap_ms` can drop below 30 ms (HARDWARE_PROTOCOL.md § Unverified).

Last verified: 2026-12-08
