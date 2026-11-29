"""Jailbreak tools: palera1n and checkra1n.

Both are checkm8 jailbreaks, so they only ever appear for A7–A11 devices, and
both need the device in DFU mode.  iToolkit does not bundle or download these
binaries — they must already be installed (see the Dependencies menu).
"""

from __future__ import annotations

import time

from compatibility import ToolSpec
from device_detector import Device, detect_devices
from proc import pretty_argv, stream

# --------------------------------------------------------------------------
# Specs
# --------------------------------------------------------------------------

PALERA1N_SPEC = ToolSpec(
    id="palera1n",
    name="palera1n",
    category="Jailbreak",
    description="Semi-tethered checkm8 jailbreak for A8–A11 devices (iOS 15+).",
    module="jailbreak",
    func="run_palera1n",
    os_support=("linux", "macos"),
    requires_deps=("palera1n",),
    needs_checkm8=True,
    allowed_modes=("recovery", "dfu"),
    min_ios=(15, 0),
    max_ios=(18, 9),
    icon="bug",
)

CHECKRA1N_SPEC = ToolSpec(
    id="checkra1n",
    name="checkra1n",
    category="Jailbreak",
    description="Semi-tethered checkm8 jailbreak for A7–A11 devices (iOS 12–14).",
    module="jailbreak",
    func="run_checkra1n",
    os_support=("linux", "macos"),
    requires_deps=("checkra1n",),
    needs_checkm8=True,
    allowed_modes=("recovery", "dfu"),
    min_ios=(12, 0),
    max_ios=(14, 8),
    icon="bug",
)

SPECS: tuple[ToolSpec, ...] = (PALERA1N_SPEC, CHECKRA1N_SPEC)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _ensure_dfu(device: Device | None, ctx) -> bool:
    """Jailbreaks must run from DFU mode; explain how to get there if not."""
    if device is None:
        ctx.log("[error] No device connected.")
        return False
    if device.mode == "dfu":
        return True
    ctx.log(f"[error] Device is in {device.mode} mode — both jailbreaks need DFU mode.")
    ctx.log("        Use the DFU Helper tool, then start the jailbreak again.")
    return False


def _check_a11_passcode_note(device: Device, ctx) -> None:
    # palera1n on iOS 16 (A9–A11) requires the passcode to be turned off.
    if device.checkm8 and device.product_version.startswith("16") and "palera1n" in ctx.tool_id:
        ctx.log("[warn] palera1n on iOS 16: turn OFF the passcode before continuing.")


def _wait_for_device(mode: str, timeout: float, ctx) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if any(d.mode == mode for d in detect_devices()):
            return True
        time.sleep(1.0)
    return False


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------

def run_palera1n(ctx) -> int:
    device = ctx.device
    if not _ensure_dfu(device, ctx):
        ctx.status("failed")
        return 2

    _check_a11_passcode_note(device, ctx)
    ctx.log(f"Device : {device.display_name} ({device.product_type}), "
            f"iOS {device.product_version or '?'}")
    ctx.log("Mode   : DFU")
    ctx.log("")

    # palera1n flags: -c = rootful fakefs, default = rootless.
    variant = ctx.params.get("variant", "rootless")
    argv = ["palera1n"]
    if variant == "rootful":
        argv += ["-c"]
    argv += ["--semi-tethered"] if ctx.params.get("semi") == "1" else []
    argv.append("-v")

    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Starting palera1n — the device may reboot several times. Keep it "
            "connected.")
    ctx.log("(You may need to re-enter DFU if palera1n asks.)")

    lines_seen: list[str] = []

    def on_line(line: str) -> None:
        lines_seen.append(line)
        ctx.log(line)

    rc = stream(argv, on_line)
    if rc == 0:
        ctx.log("[ok] palera1n finished successfully.")
        ctx.log("     Install your package manager from the loader app on the device.")
        ctx.status("done")
        return 0

    ctx.log(f"[error] palera1n exited with code {rc}.")
    if any("DFU" in line for line in lines_seen):
        ctx.log("        The device left DFU mode — re-enter DFU with the DFU Helper "
                "and retry.")
    ctx.log("        Check the output above for the exact failure.")
    ctx.status("failed")
    return rc


def run_checkra1n(ctx) -> int:
    device = ctx.device
    if not _ensure_dfu(device, ctx):
        ctx.status("failed")
        return 2

    ctx.log(f"Device : {device.display_name} ({device.product_type}), "
            f"iOS {device.product_version or '?'}")
    ctx.log("Mode   : DFU")
    ctx.log("")

    # checkra1n CLI: -c runs the jailbreak without opening the GUI.
    argv = ["checkra1n", "-c"]
    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Starting checkra1n — the device will show a verbose boot. Do not "
            "unplug it.")

    def on_line(line: str) -> None:
        ctx.log(line)

    rc = stream(argv, on_line)
    if rc == 0:
        ctx.log("[ok] checkra1n finished successfully.")
        ctx.log("     Cydia should appear on the home screen after the reboot.")
        ctx.status("done")
        return 0
    ctx.log(f"[error] checkra1n exited with code {rc}.")
    if rc not in (0,):
        ctx.log("        If the device rebooted to the lock screen, DFU entry was "
                "likely detected too late — retry the DFU Helper.")
    ctx.status("failed")
    return rc
