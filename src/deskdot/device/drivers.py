"""Which panel firmware DeskDot is talking to.

``device`` in the config is the radio (desktop BLE, the phone, the browser, the simulator).
``panel`` is the byte format. Both panels use the same GATT characteristics. The commands
differ, so the scheduler asks this object for bytes and never imports a dialect directly.

``idotmatrix`` delegates to ``protocol.py``, whose bytes stay pinned.
``ipixel`` is the ``LED_BLE_`` dialect (iPixel Color, including Vaettlo).
``auto`` is not a driver: the advertised name chooses one of those two, and an
iDotMatrix panel wins when both kinds are visible and no address is pinned.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from . import ipixel
from . import protocol as idot


class PanelDriver(Protocol):
    id: str
    label: str
    name_prefix: str
    uuid_write: str
    uuid_notify: str
    #: iDotMatrix blanks the panel when this is sent, and frames require it. iPixel shows a PNG without it.
    diy_before_frames: bool
    native_features: frozenset[str]
    #: Biggest GIF this firmware accepts as one command. A larger file is split, and the iPixel split is unproven.
    gif_budget: int

    def screen_on(self) -> bytes: ...
    def screen_off(self) -> bytes: ...
    def brightness(self, percent: int) -> bytes: ...
    def flip(self, enabled: bool = True) -> bytes: ...
    def set_time(self, now: datetime | None = None) -> bytes: ...
    def diy_mode(self, mode: int = 1) -> bytes: ...
    def pixel(self, x: int, y: int, r: int, g: int, b: int) -> bytes: ...
    def image_upload(self, png: bytes) -> bytes: ...
    def gif_upload(self, gif: bytes) -> list[bytes]: ...
    def clock(
        self,
        style: int = 0,
        show_date: bool = True,
        hour24: bool = True,
        rgb: tuple[int, int, int] = (255, 255, 255),
        now: datetime | None = None,
    ) -> bytes: ...
    def countdown(self, mode: int, minutes: int, seconds: int) -> bytes: ...
    def chronograph(self, mode: int) -> bytes: ...
    def scoreboard(self, left: int, right: int) -> bytes: ...
    def fullscreen_color(self, r: int, g: int, b: int) -> bytes: ...
    def effect(self, style: int, colors: list[tuple[int, int, int]]) -> bytes: ...


class IdotmatrixDriver:
    """The measured iDotMatrix dialect. Every method is ``protocol.py``, unchanged."""

    id = "idotmatrix"
    label = "iDotMatrix"
    name_prefix = idot.NAME_PREFIX
    uuid_write = idot.UUID_WRITE
    uuid_notify = idot.UUID_NOTIFY
    diy_before_frames = True
    native_features = frozenset({"clock", "effect", "color", "scoreboard", "countdown", "stopwatch"})
    gif_budget = 40 * 1024  # gfx.image.GIF_BUDGET, the measured iDotMatrix limit

    def screen_on(self) -> bytes:
        return idot.screen_on()

    def screen_off(self) -> bytes:
        return idot.screen_off()

    def brightness(self, percent: int) -> bytes:
        return idot.brightness(percent)

    def flip(self, enabled: bool = True) -> bytes:
        return idot.flip(enabled)

    def set_time(self, now: datetime | None = None) -> bytes:
        return idot.set_time(now)

    def diy_mode(self, mode: int = 1) -> bytes:
        return idot.diy_mode(mode)

    def pixel(self, x: int, y: int, r: int, g: int, b: int) -> bytes:
        return idot.pixel(x, y, r, g, b)

    def image_upload(self, png: bytes) -> bytes:
        return idot.image_upload(png)

    def gif_upload(self, gif: bytes) -> list[bytes]:
        return idot.gif_upload(gif)

    def clock(
        self,
        style: int = 0,
        show_date: bool = True,
        hour24: bool = True,
        rgb: tuple[int, int, int] = (255, 255, 255),
        now: datetime | None = None,
    ) -> bytes:
        del now  # the iDotMatrix clock reads the date from set_time, not from this packet
        return idot.clock(style, show_date, hour24, rgb)

    def countdown(self, mode: int, minutes: int, seconds: int) -> bytes:
        return idot.countdown(mode, minutes, seconds)

    def chronograph(self, mode: int) -> bytes:
        return idot.chronograph(mode)

    def scoreboard(self, left: int, right: int) -> bytes:
        return idot.scoreboard(left, right)

    def fullscreen_color(self, r: int, g: int, b: int) -> bytes:
        return idot.fullscreen_color(r, g, b)

    def effect(self, style: int, colors: list[tuple[int, int, int]]) -> bytes:
        return idot.effect(style, colors)


class IpixelDriver:
    """iPixel Color / ``LED_BLE_`` panels. Firmware modes we have no capture for are absent."""

    id = "ipixel"
    label = "iPixel Color"
    name_prefix = ipixel.NAME_PREFIX
    uuid_write = ipixel.UUID_WRITE
    uuid_notify = ipixel.UUID_NOTIFY
    diy_before_frames = False
    native_features = frozenset({"clock"})
    gif_budget = ipixel.UPLOAD_CHUNK  # one command; a second 12 KB piece does not play on this firmware

    def screen_on(self) -> bytes:
        return ipixel.screen_on()

    def screen_off(self) -> bytes:
        return ipixel.screen_off()

    def brightness(self, percent: int) -> bytes:
        return ipixel.brightness(percent)

    def flip(self, enabled: bool = True) -> bytes:
        return ipixel.flip(enabled)

    def set_time(self, now: datetime | None = None) -> bytes:
        return ipixel.set_time(now)

    def diy_mode(self, mode: int = 1) -> bytes:
        """Not sent. The iPixel "fun mode" capture uses the same bytes as power, and is unverified."""
        del mode
        return b""

    def pixel(self, x: int, y: int, r: int, g: int, b: int) -> bytes:
        return ipixel.pixel(x, y, r, g, b)

    def image_upload(self, png: bytes) -> bytes:
        return ipixel.image_upload(png)

    def gif_upload(self, gif: bytes) -> list[bytes]:
        return ipixel.gif_upload(gif)

    def clock(
        self,
        style: int = 0,
        show_date: bool = True,
        hour24: bool = True,
        rgb: tuple[int, int, int] = (255, 255, 255),
        now: datetime | None = None,
    ) -> bytes:
        return ipixel.clock(style, show_date, hour24, rgb, now)

    def countdown(self, mode: int, minutes: int, seconds: int) -> bytes:
        raise ValueError("iPixel Color has no DeskDot countdown command")

    def chronograph(self, mode: int) -> bytes:
        raise ValueError("iPixel Color has no DeskDot stopwatch command")

    def scoreboard(self, left: int, right: int) -> bytes:
        raise ValueError("iPixel Color has no DeskDot scoreboard command")

    def fullscreen_color(self, r: int, g: int, b: int) -> bytes:
        raise ValueError("iPixel Color has no DeskDot solid-colour command")

    def effect(self, style: int, colors: list[tuple[int, int, int]]) -> bytes:
        raise ValueError("iPixel Color has no DeskDot effect command")


_DRIVERS: dict[str, PanelDriver] = {
    "idotmatrix": IdotmatrixDriver(),
    "ipixel": IpixelDriver(),
}


def get_driver(name: str) -> PanelDriver:
    try:
        return _DRIVERS[name]
    except KeyError:
        known = ", ".join(sorted(_DRIVERS))
        raise ValueError(f"unknown panel {name!r}; choose one of: {known}") from None


#: Preference when ``panel = "auto"`` sees both kinds and no address is pinned.
DIALECTS: tuple[str, ...] = ("idotmatrix", "ipixel")


def name_prefixes() -> tuple[str, ...]:
    return tuple(get_driver(name).name_prefix for name in DIALECTS)


def dialect_for_name(name: str) -> str | None:
    """The dialect an advertised name belongs to, or None when it is neither family."""
    for dialect in DIALECTS:
        if name.startswith(get_driver(dialect).name_prefix):
            return dialect
    return None


def choose_dialect(names: list[str]) -> str | None:
    """One dialect for a room full of names. iDotMatrix wins when both kinds are present."""
    found = {dialect_for_name(name) for name in names}
    found.discard(None)
    for dialect in DIALECTS:
        if dialect in found:
            return dialect
    return None


def pick_advertisement(
    found: list[tuple[str, str, int]], address: str | None = None
) -> tuple[str, str, int] | None:
    """Choose ``(address, name, rssi)``. A pinned address wins. Otherwise the strongest
    panel of the preferred dialect."""
    known = [item for item in found if dialect_for_name(item[1])]
    if address:
        want = address.lower()
        hits = [item for item in known if item[0].lower() == want]
        return hits[0] if hits else None
    dialect = choose_dialect([name for _, name, _ in known])
    if dialect is None:
        return None
    group = [item for item in known if dialect_for_name(item[1]) == dialect]
    return max(group, key=lambda item: item[2])


def advertised_prefix(driver: PanelDriver, discover: bool) -> str:
    """The name filter a bridge can scan for. Auto is both prefixes, joined for one string argument."""
    if discover:
        return "|".join(name_prefixes())
    return driver.name_prefix
