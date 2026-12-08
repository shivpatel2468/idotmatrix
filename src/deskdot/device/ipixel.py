"""iPixel Color wire protocol — pure functions that return bytes.

This is the dialect spoken by panels that advertise as ``LED_BLE_…`` (iPixel Color,
including the Vaettlo QHYK-3232X). The GATT characteristics match the iDotMatrix
(``fa02`` write, ``fa03`` notify). The command bytes do not.

Bytes below follow the published capture in DonKracho's
``IPIXEL_COMMANDS_DEMYSTIFIED.md`` (ESPHome-component-iPixel-ble). They are pinned by
``tests/test_panel_driver.py``. Pacing on a real Vaettlo unit is not yet recorded in
``docs/HARDWARE_PROTOCOL.md``; that document stays the iDotMatrix measurements.

Nothing here performs I/O.
"""

from __future__ import annotations

import struct
import zlib
from datetime import datetime

UUID_WRITE = "0000fa02-0000-1000-8000-00805f9b34fb"
UUID_NOTIFY = "0000fa03-0000-1000-8000-00805f9b34fb"
NAME_PREFIX = "LED_BLE_"
# The firmware wants a fresh command once the payload passes 12 KB. A 32×32 PNG is far smaller.
UPLOAD_CHUNK = 12 * 1024


def _u8(v: int) -> int:
    return int(v) % 256


def screen_on() -> bytes:
    return bytes([5, 0, 4, 1, 1])


def screen_off() -> bytes:
    return bytes([5, 0, 4, 1, 0])


def brightness(percent: int) -> bytes:
    """0..100. The firmware treats 0 as dim, not off."""
    return bytes([5, 0, 4, 128, max(0, min(100, int(percent)))])


def flip(enabled: bool = True) -> bytes:
    """Rotation byte: 0 upright, 2 is 180°. DeskDot's flip switch is that half-turn."""
    return bytes([5, 0, 6, 128, 2 if enabled else 0])


def set_time(now: datetime | None = None) -> bytes:
    """Hour, minute, second, language (0 = English). The panel answers with its model byte."""
    n = now or datetime.now()
    return bytes([8, 0, 1, 128, n.hour, n.minute, n.second, 0])


def pixel(x: int, y: int, r: int, g: int, b: int) -> bytes:
    """One LED. This command does not acknowledge. Origin is the top left."""
    return bytes([10, 0, 5, 1, 0, _u8(r), _u8(g), _u8(b), _u8(x), _u8(y)])


def _upload(payload: bytes, cmd: bytes, kind: int) -> list[bytes]:
    """Length-prefixed commands. The first packet carries the size and CRC of the whole payload.

    ``kind`` is 0 for a PNG (or raw) frame and 2 for a GIF. ``save_slot`` 0 shows the image now.
    ``has_next`` is 2 while another chunk of the same payload follows.
    """
    pieces = [payload[i : i + UPLOAD_CHUNK] for i in range(0, len(payload), UPLOAD_CHUNK)] or [b""]
    size = struct.pack("<I", len(payload))
    crc = struct.pack("<I", zlib.crc32(payload) & 0xFFFFFFFF)
    out: list[bytes] = []
    for i, piece in enumerate(pieces):
        has_next = 2 if i < len(pieces) - 1 else 0
        body = bytes([has_next]) + size + crc + bytes([kind, 0]) + piece
        out.append(struct.pack("<H", 4 + len(body)) + cmd + body)
    return out


def image_upload(png: bytes) -> bytes:
    """One or more PNG commands, concatenated. The transport splits them on the ATT size."""
    return b"".join(_upload(png, b"\x02\x00", 0))


def gif_upload(gif: bytes) -> list[bytes]:
    """One command per 12 KB window. The transport waits for an ack after each."""
    return _upload(gif, b"\x03\x00", 2)


def clock(
    style: int = 0,
    show_date: bool = True,
    hour24: bool = True,
    rgb: tuple[int, int, int] = (255, 255, 255),
    now: datetime | None = None,
) -> bytes:
    """Firmware digital clock. ``style`` is 0..9. The colour is chosen by the firmware.

    Weekday is 1..7 with 7 = Sunday, which is ``date.weekday() + 1``.
    """
    del rgb  # this firmware command has no colour byte; the signature matches the other driver
    if not 0 <= style <= 9:
        raise ValueError("clock style must be 0..9")
    n = now or datetime.now()
    return bytes(
        [
            11,
            0,
            6,
            1,
            style,
            1 if hour24 else 0,
            1 if show_date else 0,
            n.year % 100,
            n.month,
            n.day,
            n.weekday() + 1,
        ]
    )
