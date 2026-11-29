"""Restore & Update tools (untethered).

Both operations use ``idevicerestore`` with an Apple-signed IPSW that the user
provides locally — iToolkit never downloads firmware binaries itself.

The module can query the public ipsw.me API for *metadata* (which iOS
versions are still signed) so the user knows what is installable; this only
ever fetches JSON, never executables.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Callable

import compatibility as compat
from compatibility import ToolSpec
from device_detector import Device
from os_detector import OSInfo
from proc import ToolMissing, pretty_argv, run, which

# --------------------------------------------------------------------------
# Specs
# --------------------------------------------------------------------------

RESTORE_SPEC = ToolSpec(
    id="restore",
    name="Restore",
    category="Restore",
    description="Untethered restore to a signed iOS version using idevicerestore.",
    module="restore",
    func="run_restore",
    requires_deps=("idevicerestore",),
    allowed_modes=("normal", "recovery", "dfu"),
    erases_data=True,
    external=True,
    icon="rotate-ccw",
)

UPDATE_SPEC = ToolSpec(
    id="update",
    name="Update",
    category="Restore",
    description="Untethered update to the latest signed iOS version.",
    module="restore",
    func="run_update",
    requires_deps=("idevicerestore",),
    allowed_modes=("normal", "recovery", "dfu"),
    erases_data=True,
    external=True,
    icon="arrow-up-circle",
)

SPECS: tuple[ToolSpec, ...] = (RESTORE_SPEC, UPDATE_SPEC)


# --------------------------------------------------------------------------
# Signed-firmware metadata (ipsw.me, JSON only)
# --------------------------------------------------------------------------

def fetch_signed_versions(product_type: str, timeout: float = 8.0) -> list[dict]:
    """Return signed iOS builds for *product_type* from ipsw.me.

    Only JSON metadata is fetched; no firmware is downloaded.  On any network
    error an empty list is returned — callers must cope (offline use).
    """
    if not product_type:
        return []
    url = f"https://api.ipsw.me/v4/device/{product_type}?type=ipsw"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []
    out: list[dict] = []
    for fw in data.get("firmwares", []):
        if fw.get("signed"):
            out.append(
                {
                    "version": fw.get("version", "?"),
                    "buildid": fw.get("buildid", "?"),
                    "url": fw.get("url", ""),
                    "filesize": fw.get("filesize", 0),
                }
            )
    return out


def _validate_ipsw(path: str) -> str | None:
    """Return an error string if *path* does not look like an IPSW."""
    if not path:
        return "No IPSW file selected."
    if not os.path.isfile(path):
        return f"File not found: {path}"
    if not path.lower().endswith(".ipsw"):
        return f"Not an .ipsw file: {path}"
    if os.path.getsize(path) < 1024 * 1024:
        return "File is suspiciously small — not a valid IPSW."
    return None


def _check_device_usb(device: Device | None) -> str | None:
    if device is None:
        return "No device connected."
    return None


# --------------------------------------------------------------------------
# Operations (entry points used by the TUI)
# --------------------------------------------------------------------------

def _do_restore(device: Device, ipsw: str, ctx, *, update_only: bool) -> int:
    err = _validate_ipsw(ipsw)
    if err:
        ctx.log(f"[error] {err}")
        ctx.status("failed")
        return 2

    if device is None:
        ctx.log("[error] No device connected.")
        ctx.status("failed")
        return 2

    ctx.log(f"Device : {device.display_name} ({device.product_type or 'unknown model'})")
    ctx.log(f"Mode   : {device.mode}")
    ctx.log(f"IPSW   : {ipsw}")
    if update_only:
        ctx.log("Operation: untethered update (firmware will be re-flashed).")
    else:
        ctx.log("Operation: untethered restore (firmware will be re-flashed).")
    ctx.log("[warn] This ERASES all data on the device. Make sure a backup exists.")
    ctx.progress(None)  # indeterminate: idevicerestore has no machine-readable progress

    argv = ["idevicerestore", "-e", ipsw]
    if update_only:
        # -u updates without an explicit erase request when the device allows it;
        # idevicerestore still re-flashes the OS, so the warning above stands.
        argv = ["idevicerestore", "-u", ipsw]

    ctx.log(f"$ {pretty_argv(argv)}")
    try:
        from proc import stream

        def on_line(line: str) -> None:
            ctx.log(line)

        rc = stream(argv, on_line)
    except ToolMissing as exc:
        ctx.log(f"[error] {exc}")
        ctx.status("failed")
        return 3
    except Exception as exc:  # noqa: BLE001 - surfaced to the log verbatim
        ctx.log(f"[error] {exc}")
        ctx.status("failed")
        return 3

    if rc == 0:
        ctx.log("[ok] Restore finished successfully — the device is rebooting.")
        ctx.status("done")
    else:
        ctx.log(f"[error] idevicerestore failed with exit code {rc}.")
        ctx.log("      If the device is stuck, it may still be in recovery mode;")
        ctx.log("      use 'Exit Recovery' from the Recovery Mode tool.")
        ctx.status("failed")
    return rc


def run_restore(ctx) -> int:
    """Entry point: full untethered restore."""
    return _do_restore(ctx.device, ctx.params.get("ipsw", ""), ctx, update_only=False)


def run_update(ctx) -> int:
    """Entry point: untethered update to a signed version."""
    return _do_restore(ctx.device, ctx.params.get("ipsw", ""), ctx, update_only=True)
