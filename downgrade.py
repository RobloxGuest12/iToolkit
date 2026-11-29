"""Downgrade tools.

* **Tethered downgrade** – turdusra1n + turdus_m3rula (checkm8 devices,
  strongest on A9/A10 families; device in pwned DFU).
* **OTA downgrade**      – futurerestore using a saved OTA SHSH2 blob.

iToolkit never downloads these binaries or firmwares itself; the user supplies
the IPSW and SHSH files locally.
"""

from __future__ import annotations

import os

from compatibility import ToolSpec, checkm8_rule
from device_detector import Device
from proc import pretty_argv, stream

# --------------------------------------------------------------------------
# Specs
# --------------------------------------------------------------------------

def _rule_turdus_supported(device: Device) -> str | None:
    """Only claim support the upstream tools actually provide (A9/A10 family)."""
    msg = checkm8_rule(device)
    if msg:
        return msg
    chip = (device.chip or (device.model.chip if device.model else "")).upper()
    if chip.startswith(("A9", "A10")):
        return None
    return (f"turdusra1n/turdus_m3rula target A9/A9X/A10/A10X devices; "
            f"this device has '{chip or 'an unknown chip'}' (support unverified).")


TETHERED_SPEC = ToolSpec(
    id="tethered_downgrade",
    name="Tethered Downgrade",
    category="Downgrade",
    description="Downgrade with turdusra1n + turdus_m3rula (requires SHSH + IPSW).",
    module="downgrade",
    func="run_tethered_downgrade",
    os_support=("linux", "macos"),
    requires_deps=("turdusra1n", "turdus_m3rula"),
    device_rules=(_rule_turdus_supported,),
    allowed_modes=("dfu",),
    erases_data=True,
    external=True,
    icon="arrow-down-circle",
)


def _rule_futurerestore(device: Device) -> str | None:
    msg = checkm8_rule(device)
    if msg:
        return msg
    if device.product_version and device.ios_tuple > (16, 9):
        # futurerestore is not usable on devices running iOS 17+ (A12+ era).
        return f"futurerestore does not support iOS {device.product_version}."
    return None


OTA_SPEC = ToolSpec(
    id="ota_downgrade",
    name="OTA Downgrade",
    category="Downgrade",
    description="Downgrade using saved OTA SHSH2 blobs with futurerestore.",
    module="downgrade",
    func="run_ota_downgrade",
    os_support=("linux", "macos"),
    requires_deps=("futurerestore",),
    device_rules=(_rule_futurerestore,),
    allowed_modes=("normal", "recovery", "dfu"),
    min_ios=(10, 0),
    max_ios=(16, 7),
    erases_data=True,
    external=True,
    icon="cloud-download",
)

SPECS: tuple[ToolSpec, ...] = (TETHERED_SPEC, OTA_SPEC)


# --------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------

def _need_file(path: str, label: str, suffixes: tuple[str, ...], ctx) -> bool:
    if not path:
        ctx.log(f"[error] No {label} selected.")
        return False
    if not os.path.isfile(path):
        ctx.log(f"[error] {label} not found: {path}")
        return False
    if not path.lower().endswith(suffixes):
        ctx.log(f"[error] {label} should be one of {', '.join(suffixes)}: {path}")
        return False
    return True


def _log_device(ctx) -> Device | None:
    device = ctx.device
    if device is None:
        ctx.log("[error] No device connected.")
        ctx.status("failed")
        return None
    ctx.log(f"Device : {device.display_name} ({device.product_type or 'unknown'})")
    ctx.log(f"Mode   : {device.mode}   iOS: {device.product_version or 'unknown'}")
    ctx.log("[warn] This operation REFLASHES the device and erases its data.")
    return device


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------

def run_tethered_downgrade(ctx) -> int:
    device = _log_device(ctx)
    if device is None:
        return 2

    ipsw = ctx.params.get("ipsw", "")
    shsh = ctx.params.get("shsh", "")
    if not _need_file(ipsw, "IPSW", (".ipsw",), ctx):
        ctx.status("failed")
        return 2
    if not _need_file(shsh, "SHSH blob", (".shsh", ".shsh2", ".shsh3"), ctx):
        ctx.status("failed")
        return 2

    ctx.log(f"IPSW   : {ipsw}")
    ctx.log(f"SHSH   : {shsh}")
    ctx.log("")
    ctx.log("The process has two stages:")
    ctx.log("  1) turdusra1n  – pwned DFU + SEPROM block fetch")
    ctx.log("  2) turdus_m3rula – the actual downgrade/restore")
    ctx.log("")
    ctx.log("Keep the device in DFU mode and connected throughout.")
    ctx.progress(None)

    # Stage 1: turdusra1n prepares the device (block dump for this ECID).
    # -D is the documented "prepare/dump blocks" mode; no other flags are
    # invented here on purpose — unknown flags would just make it fail.
    stage1 = ["turdusra1n", "-D"]
    ctx.log(f"$ {pretty_argv(stage1)}")
    rc = stream(stage1, ctx.log)
    if rc != 0:
        ctx.log(f"[error] turdusra1n failed (exit {rc}).")
        ctx.log("        Make sure the device is in DFU mode (see DFU Helper).")
        ctx.status("failed")
        return rc
    ctx.log("[ok] Stage 1 complete.")

    # Stage 2: the restore itself.
    stage2 = ["turdus_m3rula", "--load-shsh", shsh, ipsw]
    ctx.log(f"$ {pretty_argv(stage2)}")
    rc = stream(stage2, ctx.log)
    if rc == 0:
        ctx.log("[ok] Downgrade finished. The device is tethered: it must boot "
                "through turdusra1n each time until made untethered.")
        ctx.status("done")
        return 0
    ctx.log(f"[error] turdus_m3rula failed (exit {rc}).")
    ctx.log("        Check the log above; nothing was faked — this is the real "
            "exit code.")
    ctx.status("failed")
    return rc


def run_ota_downgrade(ctx) -> int:
    device = _log_device(ctx)
    if device is None:
        return 2

    ipsw = ctx.params.get("ipsw", "")
    shsh = ctx.params.get("shsh", "")
    if not _need_file(ipsw, "IPSW", (".ipsw",), ctx):
        ctx.status("failed")
        return 2
    if not _need_file(shsh, "SHSH blob", (".shsh", ".shsh2", ".shsh3"), ctx):
        ctx.status("failed")
        return 2

    cellular = ctx.params.get("cellular", "1") == "1"
    ctx.log(f"IPSW   : {ipsw}")
    ctx.log(f"SHSH   : {shsh}  (OTA blob)")
    ctx.log(f"Baseband: {'latest signed (--latest-baseband)' if cellular else 'none (--no-baseband, Wi-Fi only)'}")
    ctx.progress(None)

    argv = ["futurerestore", "-t", shsh, "--latest-sep"]
    argv.append("--latest-baseband" if cellular else "--no-baseband")
    argv.append(ipsw)
    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Running futurerestore — do not disconnect the device.")

    rc = stream(argv, ctx.log)
    if rc == 0:
        ctx.log("[ok] futurerestore completed successfully.")
        ctx.status("done")
        return 0
    ctx.log(f"[error] futurerestore failed with exit code {rc}.")
    ctx.log("        Common causes: blob for a different ECID, unsigned SEP, "
            "or a USB disconnect.")
    ctx.status("failed")
    return rc
