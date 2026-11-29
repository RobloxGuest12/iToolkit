#!/usr/bin/env python3
"""iToolkit — all-in-one Apple device management TUI for Linux and macOS.

Entry point: run `python3 main.py` (normally launched via ./iToolkit.sh).

    main.py --check     print host/device/compatibility diagnostics and exit
    main.py --version   print version and exit
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

__version__ = "1.0.0"


def _preflight() -> str | None:
    """Return an error string when the TUI cannot start."""
    if sys.version_info < (3, 10):
        return (f"Python 3.10+ is required (found {sys.version.split()[0]}). "
                "Run ./iToolkit.sh to set up the environment.")
    try:
        import textual  # noqa: F401
    except ImportError:
        return ("The 'textual' package is missing. "
                "Run ./iToolkit.sh — it creates a virtual environment and "
                "installs it for you.")
    return None


def run_check() -> int:
    """Headless diagnostics — useful for testing and bug reports."""
    import compatibility
    import dependency_manager
    import device_detector
    import registry
    from os_detector import detect_os

    osinfo = detect_os()
    print(f"iToolkit {__version__} diagnostics")
    print("=" * 60)
    print("HOST")
    for key, value in osinfo.summary.items():
        print(f"  {key:16}: {value}")

    print("\nDEPENDENCIES")
    for dep in dependency_manager.DEPENDENCIES:
        state = "ok " if dep.installed() else "MIS"
        print(f"  [{state}] {dep.label}")
        if not dep.installed() and dep.can_install(osinfo):
            print(f"         install: {dependency_manager.install_command(dep, osinfo)}")

    devices = device_detector.detect_devices()
    print("\nDEVICES")
    if not devices:
        print("  (none connected)")
    for dev in devices:
        print(f"  - {dev.display_name} | {dev.product_type or '?'} | "
              f"{dev.hw_model or '?'} | iOS {dev.product_version or '?'} | "
              f"mode={dev.mode} | checkm8={dev.checkm8}")

    primary = devices[0] if devices else None
    print("\nTOOL AVAILABILITY" + (" (primary device)" if primary else " (no device)"))
    for spec in registry.SPECS:
        avail = compatibility.evaluate(spec, osinfo, primary)
        marker = {
            compatibility.Status.USABLE: "READY",
            compatibility.Status.NEEDS_SETUP: "SETUP",
            compatibility.Status.NEEDS_DEVICE: "DEVICE",
            compatibility.Status.NEEDS_MODE: "MODE",
            compatibility.Status.UNSUPPORTED: "HIDDEN",
        }[avail.status]
        detail = ""
        if avail.missing:
            detail = f" — missing: {', '.join(avail.missing)}"
        elif avail.reasons:
            detail = f" — {'; '.join(avail.reasons)}"
        print(f"  [{marker:6}] {spec.name}{detail}")

    print("\nNOTE: HIDDEN tools are incompatible with the current host/device "
          "and are never shown in the TUI.")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--version" in argv or "-V" in argv:
        print(f"iToolkit {__version__}")
        return 0
    if "--check" in argv or "--diagnose" in argv:
        return run_check()

    err = _preflight()
    if err:
        print(f"iToolkit: {err}", file=sys.stderr)
        return 1

    from ui.app import IToolkitApp

    app = IToolkitApp()
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
