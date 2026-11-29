"""TrollStore installation via TrollRestore.

TrollRestore (JJTech0130) installs the TrollStore persistence helper by
restoring a modified backup.  Supported iOS versions (upstream):

    15.2 beta 3 – 16.6.1, 16.7 RC (20H18), 17.0

Anything outside that window is refused by the compatibility engine — we never
offer the tool where it cannot work.
"""

from __future__ import annotations

from compatibility import ToolSpec
from device_detector import Device
from proc import pretty_argv, stream

# --------------------------------------------------------------------------
# Spec
# --------------------------------------------------------------------------

def _rule_trollstore_ios(device: Device) -> str | None:
    if not device.product_version:
        return "iOS version unknown — device must be in normal mode."
    version = device.ios_tuple
    build = device.build_version.upper()

    if version < (15, 2):
        return (f"TrollRestore does not support iOS {device.product_version} "
                "(needs 15.2 or newer).")
    if version == (17, 0):
        return None
    if version > (17, 0):
        return (f"TrollRestore does not support iOS {device.product_version} "
                "(max 17.0).")
    # 15.2 .. 16.6.1 fully supported; 16.7 only its RC build 20H18.
    if version >= (16, 7):  # i.e. (16, 7) — anything above 16.6.1 except 17.0
        if version == (16, 7) and build == "20H18":
            return None
        return (f"iOS {device.product_version} is only supported on the "
                "16.7 RC (20H18); this build is not.")
    return None


TROLLSTORE_SPEC = ToolSpec(
    id="trollstore",
    name="TrollStore",
    category="System",
    description="Install TrollStore using the TrollRestore backup trick.",
    module="trollstore",
    func="run_trollstore",
    os_support=("linux", "macos"),
    requires_deps=("trollrestore",),
    allowed_modes=("normal",),
    device_rules=(_rule_trollstore_ios,),
    min_ios=(15, 2),
    max_ios=(17, 0),
    icon="smile",
)

SPECS: tuple[ToolSpec, ...] = (TROLLSTORE_SPEC,)


# --------------------------------------------------------------------------
# Operation
# --------------------------------------------------------------------------

def run_trollstore(ctx) -> int:
    device = ctx.device
    if device is None or device.mode != "normal":
        ctx.log("[error] TrollRestore needs the device in normal mode, "
                "unlocked and trusted.")
        ctx.status("failed")
        return 2

    ctx.log(f"Device : {device.display_name} ({device.product_type})")
    ctx.log(f"iOS    : {device.product_version} ({device.build_version})")
    ctx.log("")
    ctx.log("[warn] Before continuing on the device:")
    ctx.log("       - Disable 'Find My iPhone' (Settings → Apple ID → iCloud).")
    ctx.log("       - Keep the device unlocked and connected via USB.")
    ctx.log("")
    ctx.log("TrollRestore will restore a modified backup that swaps a system "
            "app (e.g. Tips) for the TrollStore helper.")
    ctx.progress(None)

    # TrollRestore's CLI accepts an optional app name to replace (default Tips).
    app = ctx.params.get("app", "").strip() or "Tips"
    argv = ["TrollRestore", app]
    ctx.log(f"$ {pretty_argv(argv)}")

    rc = stream(argv, ctx.log)
    if rc == 0:
        ctx.log("[ok] TrollRestore completed.")
        ctx.log("     Open the replaced app on the device, tap 'Install "
                "TrollStore', then let it respring.")
        ctx.status("done")
        return 0
    ctx.log(f"[error] TrollRestore failed with exit code {rc}.")
    ctx.log("        If Find My was still enabled, disable it and retry.")
    ctx.status("failed")
    return rc
