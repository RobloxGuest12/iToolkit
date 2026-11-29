"""Recovery Mode and DFU Helper tools.

* ``enter recovery``   – asks a normal-mode device to reboot into recovery
                         (``ideviceenterrecovery`` from libimobiledevice).
* ``exit recovery``    – leaves recovery mode and boots normally
                         (``irecovery -n``).
* ``DFU helper``       – walks the user through the DFU button sequence for
                         their exact device and watches USB until DFU shows up.
"""

from __future__ import annotations

import time

from compatibility import ToolSpec
from device_detector import Device, detect_devices
from proc import pretty_argv, stream, which

# --------------------------------------------------------------------------
# Specs
# --------------------------------------------------------------------------

ENTER_RECOVERY_SPEC = ToolSpec(
    id="enter_recovery",
    name="Enter Recovery Mode",
    category="System",
    description="Reboot the connected device into Recovery Mode.",
    module="recovery",
    func="run_enter_recovery",
    requires_deps=("libimobiledevice",),
    allowed_modes=("normal",),
    icon="life-buoy",
)

EXIT_RECOVERY_SPEC = ToolSpec(
    id="exit_recovery",
    name="Exit Recovery Mode",
    category="System",
    description="Leave Recovery Mode and boot the device normally.",
    module="recovery",
    func="run_exit_recovery",
    requires_deps=("libirecovery",),
    allowed_modes=("recovery",),
    icon="power",
)

DFU_HELPER_SPEC = ToolSpec(
    id="dfu_helper",
    name="DFU Helper",
    category="System",
    description="Step-by-step guide to enter DFU Mode, with live detection.",
    module="recovery",
    func="run_dfu_helper",
    requires_deps=(),
    allowed_modes=("normal", "recovery"),
    icon="hand",
)

SPECS: tuple[ToolSpec, ...] = (ENTER_RECOVERY_SPEC, EXIT_RECOVERY_SPEC, DFU_HELPER_SPEC)


# --------------------------------------------------------------------------
# Device-specific button guidance
# --------------------------------------------------------------------------

# iPhones without a Home button (Face ID / gesture bar), incl. iPhone X.
_NO_HOME_IPHONES = {
    "iPhone10,3", "iPhone10,6",          # iPhone X
    # iPhone XS onward (iPhone11,*) … current, EXCEPT the SE models:
    # iPhone12,8 = SE 2nd gen, iPhone14,6 = SE 3rd gen (both have Home buttons).
}
_NO_HOME_IPHONE_PREFIXES = ("iPhone11,", "iPhone13,", "iPhone15,", "iPhone16,",
                            "iPhone17,", "iPhone18,", "iPhone19,")
_HOME_IPHONES_EXTRA = {"iPhone12,8", "iPhone14,6"}  # SE 2nd/3rd gen


def has_home_button(product_type: str) -> bool:
    if not product_type:
        return True  # safe default: give the classic instructions
    if product_type in _HOME_IPHONES_EXTRA:
        return True
    if product_type in _NO_HOME_IPHONES:
        return False
    if product_type.startswith(_NO_HOME_IPHONE_PREFIXES):
        return False
    if product_type.startswith("iPhone"):
        try:
            major = int(product_type.split(",")[0].replace("iPhone", ""))
        except ValueError:
            return True
        return major <= 9          # iPhone 6s/7/8/SE(1) … and earlier
    # iPads: models known to lack a Home button.
    if product_type.startswith("iPad"):
        no_home = (
            product_type.startswith(("iPad8,", "iPad14,", "iPad15,", "iPad16,",
                                     "iPad17,", "iPad18,", "iPad19,"))
            or product_type.startswith(("iPad13,1", "iPad13,2", "iPad13,4",
                                        "iPad13,5", "iPad13,6", "iPad13,7",
                                        "iPad13,16", "iPad13,17", "iPad13,18",
                                        "iPad13,19"))
        )
        return not no_home
    return True


def uses_usbc(product_type: str) -> bool:
    """USB-C (vs Lightning) — affects only the cable wording in the guide."""
    if not product_type:
        return False
    if product_type.startswith("iPhone"):
        try:
            major = int(product_type.split(",")[0].replace("iPhone", ""))
        except ValueError:
            return False
        return major >= 15                     # iPhone 15 / 16 / 17 are USB-C
    if product_type.startswith("iPad"):
        no_home = not has_home_button(product_type)
        # iPad 10 (13,18/13,19) is USB-C too; Home-button iPads are Lightning
        # except all Pro/Air/mini models from 2018 on (already no-home).
        return no_home or product_type.startswith(("iPad7,11", "iPad7,12"))
    return False


def dfu_steps(device: Device | None) -> list[str]:
    """The exact DFU sequence for this device."""
    pt = device.product_type if device else ""
    cable = "USB-C" if uses_usbc(pt) else "Lightning"
    home = has_home_button(pt)

    common = [
        f"1. Connect the device to this computer with a {cable} cable.",
        "2. Make sure the device is powered on (or in Recovery Mode).",
    ]
    if home:
        return common + [
            "3. Press and HOLD the Top (or Side) power button and the Home "
            "button together for exactly 10 seconds.",
            "4. Release the power button but KEEP HOLDING the Home button "
            "for another 5 seconds.",
            "5. The screen stays black — that is DFU Mode. Do not let go early.",
        ]
    return common + [
        "3. Press and HOLD the Side power button and the Volume Down button "
        "together for exactly 10 seconds.",
        "4. Release the Side button but KEEP HOLDING Volume Down for another "
        "5 seconds.",
        "5. The screen stays black — that is DFU Mode. Do not let go early.",
    ]


def _dfu_detected() -> Device | None:
    for dev in detect_devices():
        if dev.mode == "dfu":
            return dev
    return None


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------

def run_enter_recovery(ctx) -> int:
    device = ctx.device
    if device is None or device.mode != "normal":
        ctx.log("[error] This tool needs a device in normal (unlocked) mode.")
        ctx.status("failed")
        return 2
    argv = ["ideviceenterrecovery", device.udid]
    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Asking the device to reboot into Recovery Mode ...")
    rc = stream(argv, lambda line: ctx.log(line))
    if rc != 0:
        ctx.log(f"[error] ideviceenterrecovery failed (exit {rc}).")
        ctx.log("        Unlock the device and accept the trust prompt, then retry.")
        ctx.status("failed")
        return rc

    # Give the device a moment to re-enumerate, then confirm.
    for _ in range(15):
        time.sleep(1.0)
        modes = {d.mode for d in detect_devices()}
        if "recovery" in modes or "dfu" in modes:
            ctx.log("[ok] Device is now in Recovery Mode.")
            ctx.status("done")
            return 0
    ctx.log("[warn] Command sent, but the device has not appeared in recovery yet.")
    ctx.log("       It may still be rebooting — check again in a few seconds.")
    ctx.status("done")
    return 0


def run_exit_recovery(ctx) -> int:
    device = ctx.device
    if device is None or device.mode not in ("recovery", "dfu"):
        ctx.log("[error] This tool needs a device in Recovery or DFU mode.")
        ctx.status("failed")
        return 2
    argv = ["irecovery", "-n"]
    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Telling the device to boot normally ...")
    rc = stream(argv, lambda line: ctx.log(line))
    if rc != 0:
        ctx.log(f"[error] irecovery failed (exit {rc}).")
        ctx.status("failed")
        return rc
    for _ in range(20):
        time.sleep(1.0)
        if any(d.mode == "normal" for d in detect_devices()):
            ctx.log("[ok] Device booted into normal mode.")
            ctx.status("done")
            return 0
    ctx.log("[warn] Exit command sent; the device is still booting.")
    ctx.log("       If it loops in recovery, reconnect the cable and retry.")
    ctx.status("done")
    return 0


def run_dfu_helper(ctx) -> int:
    device = ctx.device
    if device is None:
        ctx.log("[error] No device connected.")
        ctx.status("failed")
        return 2

    existing = _dfu_detected()
    if existing is not None:
        ctx.log(f"[ok] Device is already in DFU Mode ({existing.hw_model or 'DFU'}).")
        ctx.status("done")
        return 0

    ctx.log(f"Target device: {device.display_name} ({device.product_type or 'unknown'})")
    ctx.log("Get ready — starting the DFU sequence in 3 seconds.")
    ctx.log("")
    for line in dfu_steps(device):
        ctx.log(f"   {line}")
    ctx.log("")
    ctx.log("Watching USB for DFU entry (60 s timeout) ...")
    ctx.log("(Press Ctrl+C / Stop to abort the watch.)")

    deadline = time.time() + 60
    tick = 0
    while time.time() < deadline:
        time.sleep(1.0)
        tick += 1
        found = _dfu_detected()
        if found is not None:
            ctx.log("[ok] DFU Mode detected! The screen should be black.")
            ctx.log(f"     ECID: {found.ecid or 'n/a'}   CPID: {hex(found.cpid) if found.cpid else 'n/a'}")
            ctx.status("done")
            return 0
        if tick % 10 == 0:
            ctx.log(f"... still waiting for DFU ({int(deadline - time.time())}s left)")

    ctx.log("[error] DFU Mode was not detected within 60 seconds.")
    ctx.log("        Tips: use a direct USB-A port (no hubs/docks), a data cable,")
    ctx.log("        and try the timing again — the 10s/5s counts are strict.")
    ctx.status("failed")
    return 1
