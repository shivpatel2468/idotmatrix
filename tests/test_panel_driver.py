"""Panel dialect selection. iDotMatrix bytes stay the ones pinned in test_protocol.py.

iPixel bytes are pinned here against the published capture (device/ipixel.py). A 32×32 PNG is one
command: 15-byte header, command 02 00, CRC of the whole file, slot 0.
"""

from __future__ import annotations

import asyncio
import struct
import zlib
from datetime import datetime
from pathlib import Path

from deskdot.config import load_config
from deskdot.device import protocol as idot
from deskdot.device.drivers import get_driver
from deskdot.device.ipixel import UPLOAD_CHUNK
from deskdot.gfx import Frame


def _png_command(payload: bytes, cmd: bytes, kind: int, has_next: int = 0) -> bytes:
    body = bytes([has_next]) + struct.pack("<II", len(payload), zlib.crc32(payload) & 0xFFFFFFFF)
    body += bytes([kind, 0]) + payload
    return struct.pack("<H", 4 + len(body)) + cmd + body


def test_default_driver_is_idotmatrix_and_bytes_match_protocol() -> None:
    drv = get_driver("idotmatrix")
    assert drv.name_prefix == "IDM-"
    assert drv.diy_before_frames is True
    assert drv.screen_on() == idot.screen_on()
    assert drv.screen_off() == idot.screen_off()
    assert drv.brightness(40) == idot.brightness(40)
    png = b"\x89PNG-test"
    assert drv.image_upload(png) == idot.image_upload(png)
    gif = b"GIF89a-test"
    assert drv.gif_upload(gif) == idot.gif_upload(gif)


def test_ipixel_short_commands() -> None:
    drv = get_driver("ipixel")
    assert drv.name_prefix == "LED_BLE_"
    assert drv.diy_before_frames is False
    assert drv.uuid_write == idot.UUID_WRITE
    assert drv.screen_on() == bytes([5, 0, 4, 1, 1])
    assert drv.screen_off() == bytes([5, 0, 4, 1, 0])
    assert drv.brightness(40) == bytes([5, 0, 4, 128, 40])
    assert drv.flip(True) == bytes([5, 0, 6, 128, 2])
    assert drv.flip(False) == bytes([5, 0, 6, 128, 0])
    when = datetime(2026, 12, 8, 15, 4, 5)
    assert drv.set_time(when) == bytes([8, 0, 1, 128, 15, 4, 5, 0])
    # Tuesday -> weekday 2
    assert drv.clock(3, True, True, (1, 2, 3), now=when) == bytes([11, 0, 6, 1, 3, 1, 1, 26, 12, 8, 2])
    assert drv.pixel(1, 2, 3, 4, 5) == bytes([10, 0, 5, 1, 0, 3, 4, 5, 1, 2])


def test_ipixel_image_and_gif_headers() -> None:
    drv = get_driver("ipixel")
    payload = b"hi"
    assert drv.image_upload(payload) == _png_command(payload, b"\x02\x00", 0)
    assert drv.gif_upload(payload) == [_png_command(payload, b"\x03\x00", 2)]

    big = b"x" * (UPLOAD_CHUNK + 3)
    chunks = drv.gif_upload(big)
    assert len(chunks) == 2
    assert chunks[0][4] == 2  # has_next
    assert chunks[1][4] == 0
    size = struct.unpack_from("<I", chunks[0], 5)[0]
    assert size == len(big)
    assert struct.unpack_from("<I", chunks[1], 5)[0] == len(big)


def test_ipixel_refuses_unverified_firmware_modes() -> None:
    from deskdot.apps.native import Native

    app = Native(None, Native.Settings(feature="scoreboard"))  # type: ignore[arg-type]
    try:
        app.native_command(get_driver("ipixel"))
    except ValueError as e:
        assert "scoreboard" in str(e)
    else:
        raise AssertionError("scoreboard must not be sent to an iPixel panel")
    app.settings.feature = "clock"
    assert app.native_command(get_driver("ipixel"))


def test_config_selects_the_panel(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    missing = tmp_path / "no.toml"
    cfg = load_config(missing, data_dir=tmp_path / "data")
    assert cfg.panel == "idotmatrix"
    path = tmp_path / "deskdot.toml"
    path.write_text('panel = "ipixel"\n', encoding="utf-8")
    assert load_config(path, data_dir=tmp_path / "data2").panel == "ipixel"
    path.write_text('panel = "auto"\n', encoding="utf-8")
    assert load_config(path, data_dir=tmp_path / "data4").panel == "auto"
    monkeypatch.setenv("DESKDOT_PANEL", "idotmatrix")
    assert load_config(path, data_dir=tmp_path / "data3").panel == "idotmatrix"


def test_auto_picks_the_dialect_from_the_advertised_name() -> None:
    from deskdot.device.drivers import choose_dialect, dialect_for_name, pick_advertisement

    assert dialect_for_name("IDM-1234") == "idotmatrix"
    assert dialect_for_name("LED_BLE_3622595D") == "ipixel"
    assert dialect_for_name("Kitchen TV") is None
    assert choose_dialect(["LED_BLE_1"]) == "ipixel"
    assert choose_dialect(["IDM-1", "LED_BLE_1"]) == "idotmatrix"
    assert choose_dialect(["Headphones"]) is None
    room = [("aa", "LED_BLE_near", -40), ("bb", "IDM-far", -80), ("cc", "Other", -20)]
    assert pick_advertisement(room) == ("bb", "IDM-far", -80)
    assert pick_advertisement([("aa", "LED_BLE_near", -40), ("dd", "LED_BLE_far", -90)]) == (
        "aa",
        "LED_BLE_near",
        -40,
    )
    assert pick_advertisement(room, "aa") == ("aa", "LED_BLE_near", -40)
    assert pick_advertisement(room, "cc") is None


def test_ipixel_gif_fits_in_one_command() -> None:
    from deskdot.device import SimDevice
    from deskdot.device.ipixel import UPLOAD_CHUNK
    from deskdot.gfx import Frame
    from deskdot.gfx.image import GIF_BUDGET, encode_gif_budget

    assert get_driver("idotmatrix").gif_budget == GIF_BUDGET
    assert get_driver("ipixel").gif_budget == UPLOAD_CHUNK
    frames = []
    for n in range(24):
        frame = Frame()
        frame.px[:] = (n * 9 % 256, (n * 40) % 256, (n * 17) % 256)
        frames.append(frame)
    gif = encode_gif_budget(frames, [80] * len(frames), 256, get_driver("ipixel").gif_budget)
    assert len(gif) <= UPLOAD_CHUNK
    assert len(get_driver("ipixel").gif_upload(gif)) == 1
    waiting = SimDevice()
    waiting.discover = True
    assert waiting.gif_budget == UPLOAD_CHUNK
    waiting.adopt_advertised_name("IDM-1")
    assert waiting.gif_budget == GIF_BUDGET


def test_auto_adopts_the_named_dialect_and_an_explicit_panel_does_not() -> None:
    from deskdot.device import SimDevice

    dev = SimDevice()
    assert dev.driver.id == "idotmatrix"
    dev.adopt_advertised_name("LED_BLE_1")
    assert dev.driver.id == "idotmatrix"
    dev.discover = True
    dev.adopt_advertised_name("LED_BLE_3622595D")
    assert dev.driver.id == "ipixel"
    dev.adopt_advertised_name("IDM-9")
    assert dev.driver.id == "idotmatrix"


async def test_ipixel_frames_do_not_send_diy_mode() -> None:
    from deskdot.device import SimDevice

    drv = get_driver("ipixel")
    dev = SimDevice(bytes_per_second=50_000, min_frame_interval=0.0, driver=drv)
    await dev.start()
    await asyncio.sleep(0.15)
    dev.show_frame(Frame(fill=(1, 2, 3)).to_png())
    await asyncio.sleep(0.4)
    images = [w for w in dev.writes if len(w) > 4 and w[2:4] == b"\x02\x00"]
    assert images, "a frame goes out as an iPixel PNG command"
    assert dev.writes.count(drv.screen_on()) == 1  # the reconnect replay, not a DIY/power alias
    assert dev.info.mode == "diy"
    await dev.stop()
