"""IPA sideloading tools (PlumeSign).

* **IPA Sideloading**         – sign & install any IPA with the user's Apple ID.
* **Standalone Jailbreak Apps** – same pipeline, with extra validation aimed at
  jailbreak helper IPAs (palera1n loader, Dopamine, …).

IPAs are inspected locally (zip structure + MinimumOSVersion from the app's
Info.plist) so a mismatch with the connected device is caught *before* signing.
"""

from __future__ import annotations

import os
import plistlib
import zipfile
from dataclasses import dataclass

from compatibility import ToolSpec
from device_detector import Device
from proc import pretty_argv, stream

# --------------------------------------------------------------------------
# Specs
# --------------------------------------------------------------------------

SIDELOAD_SPEC = ToolSpec(
    id="sideload",
    name="IPA Sideloading",
    category="Sideloading",
    description="Sign and install an IPA with PlumeSign (Apple ID required).",
    module="sideload",
    func="run_sideload",
    os_support=("linux", "macos"),
    requires_deps=("plumesign",),
    allowed_modes=("normal",),
    min_ios=(9, 0),
    external=True,
    icon="package",
)

JB_APPS_SPEC = ToolSpec(
    id="jailbreak_apps",
    name="Jailbreak Apps",
    category="Sideloading",
    description="Sideload standalone jailbreak apps (loader, bootstrap tools).",
    module="sideload",
    func="run_jailbreak_app",
    os_support=("linux", "macos"),
    requires_deps=("plumesign",),
    allowed_modes=("normal",),
    min_ios=(9, 0),
    external=True,
    icon="box",
)

SPECS: tuple[ToolSpec, ...] = (SIDELOAD_SPEC, JB_APPS_SPEC)


# --------------------------------------------------------------------------
# IPA inspection (pure local validation — nothing is executed)
# --------------------------------------------------------------------------

@dataclass
class IPAInfo:
    path: str
    bundle_name: str = ""
    bundle_id: str = ""
    min_os: tuple[int, int] = (0, 0)
    error: str = ""


def inspect_ipa(path: str) -> IPAInfo:
    """Validate the IPA container and read its MinimumOSVersion."""
    info = IPAInfo(path=path)
    if not path:
        info.error = "No IPA file selected."
        return info
    if not os.path.isfile(path):
        info.error = f"File not found: {path}"
        return info
    if not path.lower().endswith(".ipa"):
        info.error = f"Not an .ipa file: {path}"
        return info
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            app_dirs = {
                n.split("/")[1]
                for n in names
                if n.startswith("Payload/") and "/" in n[len("Payload/"):]
            }
            if not app_dirs:
                info.error = "Invalid IPA: no Payload/*.app inside."
                return info
            app_dir = sorted(app_dirs)[0]
            plist_name = f"Payload/{app_dir}/Info.plist"
            if plist_name not in names:
                info.error = "Invalid IPA: Info.plist missing."
                return info
            raw = zf.read(plist_name)
            try:
                plist = plistlib.loads(raw)
            except Exception as exc:  # noqa: BLE001
                info.error = f"Could not parse Info.plist: {exc}"
                return info
            info.bundle_name = str(plist.get("CFBundleDisplayName")
                                   or plist.get("CFBundleName") or app_dir)
            info.bundle_id = str(plist.get("CFBundleIdentifier") or "")
            min_os = str(plist.get("MinimumOSVersion") or "0")
            info.min_os = _parse_version(min_os)
    except zipfile.BadZipFile:
        info.error = "Not a valid zip/IPA file (corrupt download?)."
    except OSError as exc:
        info.error = f"Could not read IPA: {exc}"
    return info


def _parse_version(text: str) -> tuple[int, int]:
    parts = text.split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return (0, 0)
    return (major, minor)


def _check_ipa_against_device(info: IPAInfo, device: Device, ctx) -> bool:
    if info.error:
        ctx.log(f"[error] {info.error}")
        return False
    ctx.log(f"IPA    : {info.bundle_name} ({info.bundle_id or 'no bundle id'})")
    ctx.log(f"Minimum iOS: {info.min_os[0]}.{info.min_os[1]}")
    if device.product_version:
        if device.ios_tuple < info.min_os:
            ctx.log(f"[error] This app needs iOS {info.min_os[0]}.{info.min_os[1]}+, "
                    f"but the device runs {device.product_version}.")
            return False
        ctx.log(f"Device : {device.display_name}, iOS {device.product_version} — OK")
    else:
        ctx.log(f"Device : {device.display_name} (iOS version unreadable) — "
                "proceeding carefully.")
    return True


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------

def _sign_and_install(ipa: str, apple_id: str, ctx) -> int:
    if not apple_id:
        ctx.log("[error] An Apple ID is required for signing (enter it in the "
                "parameters).")
        return 2

    argv = ["plumesign", "sign", "--apple-id", apple_id, "-p", ipa]
    ctx.log(f"$ {pretty_argv(argv)}")
    ctx.log("Signing and installing — keep the device unlocked and trusted.")
    ctx.progress(None)

    rc = stream(argv, ctx.log)
    if rc == 0:
        ctx.log("[ok] Sideload finished — the app icon should be on the device.")
        ctx.status("done")
        return 0
    ctx.log(f"[error] plumesign exited with code {rc}.")
    ctx.log("        Typical causes: wrong Apple ID password, missing 2FA "
            "approval, or a free-account 7-day limit.")
    ctx.status("failed")
    return rc


def run_sideload(ctx) -> int:
    device = ctx.device
    if device is None or device.mode != "normal":
        ctx.log("[error] Sideload needs a device in normal mode (unlocked, "
                "trusted).")
        ctx.status("failed")
        return 2

    ipa = ctx.params.get("ipa", "")
    info = inspect_ipa(ipa)
    if not _check_ipa_against_device(info, device, ctx):
        ctx.status("failed")
        return 2

    return _sign_and_install(ipa, ctx.params.get("apple_id", "").strip(), ctx)


def run_jailbreak_app(ctx) -> int:
    device = ctx.device
    if device is None or device.mode != "normal":
        ctx.log("[error] Sideload needs a device in normal mode (unlocked, "
                "trusted).")
        ctx.status("failed")
        return 2

    ipa = ctx.params.get("ipa", "")
    info = inspect_ipa(ipa)
    if not _check_ipa_against_device(info, device, ctx):
        ctx.status("failed")
        return 2

    # Soft sanity check: jailbreak helpers are rarely useful below iOS 12.
    if device.product_version and device.ios_tuple < (12, 0):
        ctx.log(f"[warn] iOS {device.product_version} is very old — most modern "
                "jailbreak apps will not run on it.")
        ctx.log("       Make sure the IPA targets this iOS version.")

    ctx.log("Standalone jailbreak app selected — this installs the app only;")
    ctx.log("it does NOT jailbreak the device by itself.")
    return _sign_and_install(ipa, ctx.params.get("apple_id", "").strip(), ctx)
