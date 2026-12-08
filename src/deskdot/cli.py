"""`deskdot` command line.

deskdot serve [--sim] [--address MAC] [--port N]   run engine + studio
deskdot scan                                      list nearby panels
deskdot doctor [--address MAC]                    connect and draw a test pattern
deskdot preview APP [--out file.png]              render an app without hardware
deskdot launcher [--show|--hide|--quit]           system-wide command bar (docs/LAUNCHERS.md)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import ClassVar

from . import __version__


def _serve(a: argparse.Namespace) -> None:
    import uvicorn

    from .config import load_config
    from .server import create_app

    cfg = load_config(
        Path(a.config) if a.config else None,
        device="sim" if a.sim else None,
        address=a.address,
        port=a.port,
        host=a.host,
        panel=a.panel,
    )
    logging.basicConfig(
        level=cfg.log_level, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S"
    )
    uvicorn.run(create_app(cfg), host=cfg.host, port=cfg.port, log_level="warning", ws_ping_interval=20)


def _scan(a: argparse.Namespace) -> None:
    from .config import load_config
    from .device.ble import scan
    from .device.drivers import get_driver, name_prefixes

    cfg = load_config(Path(a.config) if a.config else None, panel=a.panel)
    if cfg.panel == "auto":
        found = asyncio.run(scan(prefixes=name_prefixes()))
        looking = "IDM-* or LED_BLE_*"
    else:
        driver = get_driver(cfg.panel)
        found = asyncio.run(scan(prefix=driver.name_prefix))
        looking = f"{driver.name_prefix}*"
    if not found:
        print(f"No {looking} panels found. Is it powered, and disconnected from the phone app?")
    for d in found:
        name = str(d["name"])
        kind = str(d.get("panel") or "")
        print(f"{d['address']}  {name:<22} {kind:<10} rssi {d['rssi']}")


def _doctor(a: argparse.Namespace) -> None:
    """Connect, draw corner markers + a colour ramp, report link stats."""
    from .config import load_config
    from .device.ble import BleDevice
    from .device.drivers import get_driver
    from .gfx import Frame, hsv

    cfg = load_config(Path(a.config) if getattr(a, "config", None) else None, panel=a.panel)
    discover = cfg.panel == "auto"
    driver = get_driver("idotmatrix" if discover else cfg.panel)
    address = a.address or cfg.address

    async def run() -> None:
        dev = BleDevice(address, discover=discover, driver=driver)
        await dev.start()
        for _ in range(60):
            if dev.connected:
                break
            await asyncio.sleep(0.5)
        if not dev.connected:
            print(f"FAIL: could not connect ({dev.info.last_error})")
            await dev.stop()
            sys.exit(1)
        print(
            f"connected to {dev.info.name} {dev.info.address}, protocol {dev.driver.id}, write chunk {dev.info.mtu} B"
        )
        f = Frame()
        for x in range(32):
            f.vline(x, 12, 8, hsv(x / 32))
        for cx, cy in ((0, 0), (31, 0), (0, 31), (31, 31)):
            f.set(cx, cy, (255, 255, 255))
        f.rect(0, 0, 32, 32, (40, 40, 60), fill=False)
        f.text_center(3, "DESKDOT", (255, 72, 24))
        f.text_center(24, "OK", (0, 255, 120))
        dev.command(dev.driver.brightness(50))
        dev.show_frame(f.to_png())
        await asyncio.sleep(3)
        print(
            f"frames {dev.info.frames_sent}, bytes {dev.info.bytes_sent}, last write {dev.info.last_write_ms} ms"
        )
        print("You should see a rainbow band, white corners and 'OK'. Leaving it connected for 5 s…")
        await asyncio.sleep(5)
        await dev.stop()

    asyncio.run(run())


def _preview(a: argparse.Namespace) -> None:
    import json

    from . import apps  # noqa: F401 — registers built-ins
    from .engine import REGISTRY
    from .engine.app import themed_settings
    from .gfx import Frame
    from .gfx.themes import LEGACY, PAGE_THEMES

    cls = REGISTRY[a.app]
    if a.theme and LEGACY.get(a.theme, a.theme) not in PAGE_THEMES:
        raise SystemExit(f"unknown theme {a.theme!r}; one of: {', '.join(PAGE_THEMES)}")
    theme = PAGE_THEMES[LEGACY.get(a.theme, a.theme)] if a.theme else None  # none: the app's own colours

    class _Ctx:
        data: ClassVar[dict] = {}  # type: ignore[type-arg]
        library = None
        page_theme = theme

        def provider(self, _n: str):  # type: ignore[no-untyped-def]
            class _P:
                value = None
                error = None
                art = None
                art_id = None
                position = 0.0

                def want(self, *_: object) -> None: ...
                def get(self, *_: object) -> None: ...

            return _P()

        def save(self) -> None: ...
        def invalidate(self) -> None: ...
        def notify(self, **_: object) -> None: ...

    settings = themed_settings(cls, cls.Settings.model_validate(json.loads(a.settings)), theme)
    app = cls(_Ctx(), settings)  # type: ignore[arg-type]
    f = Frame()
    app.render(f, a.t)
    Path(a.out).write_bytes(f.to_png(a.scale))
    print(f"wrote {a.out}")


def _launcher(a: argparse.Namespace) -> None:
    from .launcher import main as launcher_main

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S"
    )
    code = launcher_main(
        a.config, show=a.show, hide=a.hide, quit_=a.quit, background=a.background, autostart=a.autostart
    )
    if code:
        sys.exit(code)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(
        prog="deskdot", description=f"DeskDot {__version__} — iDotMatrix 32x32 engine"
    )
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="run the engine and the studio (default)")
    s.add_argument("--sim", action="store_true", help="use the simulated panel")
    s.add_argument("--address", help="panel MAC address (overrides config)")
    s.add_argument("--port", type=int)
    s.add_argument("--host")
    s.add_argument(
        "--panel", choices=["auto", "idotmatrix", "ipixel"], help="panel firmware (default: deskdot.toml)"
    )
    s.add_argument("--config", help="path to deskdot.toml")
    s.set_defaults(fn=_serve)
    sc = sub.add_parser("scan", help="find nearby panels")
    sc.add_argument(
        "--panel", choices=["auto", "idotmatrix", "ipixel"], help="which advertised name to look for"
    )
    sc.add_argument("--config", help="path to deskdot.toml")
    sc.set_defaults(fn=_scan)
    d = sub.add_parser("doctor", help="connect and draw a test pattern")
    d.add_argument(
        "--address", default=None, help="panel id (default: deskdot.toml, else the first matching panel)"
    )
    d.add_argument(
        "--panel", choices=["auto", "idotmatrix", "ipixel"], help="panel firmware (default: deskdot.toml)"
    )
    d.add_argument("--config", help="path to deskdot.toml")
    d.set_defaults(fn=_doctor)
    pv = sub.add_parser("preview", help="render one app frame to PNG (no hardware)")
    pv.add_argument("app")
    pv.add_argument("--settings", default="{}")
    pv.add_argument("--t", type=float, default=0.0)
    pv.add_argument("--scale", type=int, default=10)
    pv.add_argument("--out", default="preview.png")
    pv.add_argument(
        "--theme",
        default="",
        help="page theme id (docs/STUDIO_UI.md § Page themes); default: the app's own colours",
    )
    pv.set_defaults(fn=_preview)
    ln = sub.add_parser(
        "launcher", help="system-wide command bar with a global hotkey (needs --extra launcher)"
    )
    ln.add_argument("--config", help="path to deskdot.toml (launcher_hotkey, launcher_autostart, port)")
    ln.add_argument("--show", action="store_true", help="show the running launcher (bind this to a shortcut)")
    ln.add_argument("--hide", action="store_true", help="hide the running launcher")
    ln.add_argument("--quit", action="store_true", help="quit the running launcher")
    ln.add_argument("--background", action="store_true", help="start hidden (used by start-with-login)")
    ln.add_argument("--autostart", choices=["on", "off"], help="turn start-with-login on or off, then exit")
    ln.set_defaults(fn=_launcher)
    a = p.parse_args(argv)
    if not getattr(a, "fn", None):
        a = p.parse_args(["serve", *(argv or sys.argv[1:])])
    a.fn(a)


if __name__ == "__main__":
    main()
