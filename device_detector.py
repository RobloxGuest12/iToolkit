"""USB device detection for iToolkit.

Finds connected iPhones/iPads in every mode iToolkit cares about:

* **normal**   – via usbmuxd (``idevice_id`` / ``ideviceinfo``)
* **recovery** – via ``irecovery -q``
* **dfu**      – via ``irecovery -q`` (and USB enumeration as a fallback)

A poller compares successive snapshots so the UI can react to connect and
disconnect events automatically.
"""

from __future__ import annotations

import platform
import re
import time
from dataclasses import dataclass, field, replace
from typing import Callable, Iterable

import device_db
from proc import RunResult, ToolMissing, run, which

# Apple USB product ids we care about (fallback detection without libirecovery).
_APPLE_VENDOR = "05ac"
_USB_PRODUCT_DFU = {"1227"}          # DFU mode
_USB_PRODUCT_RECOVERY = {"1281", "1280", "1222", "1223"}  # Recovery mode

_MODE_NORMAL = "normal"
_MODE_RECOVERY = "recovery"
_MODE_DFU = "dfu"


@dataclass(frozen=True)
class Device:
    """Snapshot of one connected Apple mobile device."""

    udid: str
    mode: str                                  # normal | recovery | dfu
    name: str = ""
    product_type: str = ""                     # e.g. iPhone9,1
    product_version: str = ""                  # e.g. 15.7.9
    build_version: str = ""
    hw_model: str = ""                         # e.g. d10ap
    serial: str = ""
    ecid: str = ""
    chip: str = ""
    arch: str = ""
    cpid: int = 0
    raw: dict = field(default_factory=dict)

    # -- derived helpers ---------------------------------------------------
    @property
    def model(self) -> device_db.DeviceModel | None:
        return device_db.lookup(self.product_type) if self.product_type else None

    @property
    def display_name(self) -> str:
        return self.name or (self.model.name if self.model else self.product_type or "Unknown device")

    @property
    def marketing_name(self) -> str:
        if self.model:
            return self.model.name
        return self.product_type or self.hw_model or "Unknown model"

    @property
    def hardware_id(self) -> str:
        return self.hw_model or (self.model and "") or ""

    @property
    def ios_version(self) -> str:
        return self.product_version or "unknown (not in normal mode)"

    @property
    def checkm8(self) -> bool:
        if self.model:
            return self.model.checkm8
        if self.cpid:
            return device_db.is_checkm8(self.cpid)
        return False

    @property
    def generation(self) -> str:
        if self.model:
            return self.model.generation
        return "unknown"

    @property
    def ios_tuple(self) -> tuple[int, int]:
        return device_db.parse_version(self.product_version)

    @property
    def is_iphone(self) -> bool:
        return self.product_type.startswith("iPhone") if self.product_type else False

    @property
    def summary(self) -> dict:
        return {
            "Name": self.display_name,
            "Model": self.marketing_name,
            "Hardware ID": self.hw_model or "—",
            "Product type": self.product_type or "—",
            "iOS/iPadOS": self.ios_version,
            "Connection": self.mode,
            "Chip": self.chip or "—",
            "ECID": self.ecid or "—",
            "UDID": self.udid or "—",
        }


# --------------------------------------------------------------------------
# normal mode
# --------------------------------------------------------------------------

def _list_normal_udids() -> list[str]:
    if not which("idevice_id"):
        return []
    try:
        res = run(["idevice_id", "-l"], timeout=8, check=False)
    except (ToolMissing, RuntimeError):
        return []
    if not res.ok:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


_INFO_KEYS = {
    "DeviceName": "name",
    "ProductType": "product_type",
    "ProductVersion": "product_version",
    "BuildVersion": "build_version",
    "HardwareModel": "hw_model",
    "SerialNumber": "serial",
    "UniqueChipID": "ecid",
    "CPUArchitecture": "arch",
}


def _device_info(udid: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not which("ideviceinfo"):
        return out
    for key, attr in _INFO_KEYS.items():
        try:
            res = run(["ideviceinfo", "-u", udid, "-k", key], timeout=8, check=False)
        except (ToolMissing, RuntimeError):
            break
        if res.ok:
            value = res.stdout.strip()
            if value and not value.startswith("ERROR"):
                out[attr] = value
    return out


def _normal_devices() -> list[Device]:
    devices: list[Device] = []
    for udid in _list_normal_udids():
        info = _device_info(udid)
        model = device_db.lookup(info.get("product_type", ""))
        devices.append(
            Device(
                udid=udid,
                mode=_MODE_NORMAL,
                name=info.get("name", ""),
                product_type=info.get("product_type", ""),
                product_version=info.get("product_version", ""),
                build_version=info.get("build_version", ""),
                hw_model=info.get("hw_model", ""),
                serial=info.get("serial", ""),
                ecid=info.get("ecid", ""),
                chip=model.chip if model else "",
                arch=info.get("arch", model.arch if model else ""),
                raw=info,
            )
        )
    return devices


# --------------------------------------------------------------------------
# recovery / DFU mode
# --------------------------------------------------------------------------

def _parse_irecovery_query(text: str) -> dict[str, str]:
    info: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        info[key.strip().upper()] = value.strip()
    return info


def _recovery_devices() -> list[Device]:
    if not which("irecovery"):
        return _usb_fallback_devices()
    try:
        res = run(["irecovery", "-q"], timeout=10, check=False)
    except (ToolMissing, RuntimeError):
        return _usb_fallback_devices()
    if not res.ok:
        return _usb_fallback_devices()

    info = _parse_irecovery_query(res.stdout)
    if not info:
        return _usb_fallback_devices()

    product_type = info.get("PRODUCT", "")
    model = device_db.lookup(product_type)
    mode_raw = info.get("MODE", "").upper()
    if "DFU" in mode_raw:
        mode = _MODE_DFU
    else:
        mode = _MODE_RECOVERY
    cpid = 0
    try:
        cpid = int(info.get("CPID", "0"), 0)
    except ValueError:
        cpid = 0
    ecid = info.get("ECID", "")
    if ecid and not ecid.startswith("0x"):
        try:
            ecid = hex(int(ecid, 0))
        except ValueError:
            pass

    udid = f"recovery-{ecid or info.get('SRNM', 'unknown')}"
    return [
        Device(
            udid=udid,
            mode=mode,
            name=info.get("NAME", ""),
            product_type=product_type,
            product_version="",
            hw_model=info.get("MODEL", ""),
            serial=info.get("SRNM", ""),
            ecid=ecid,
            chip=model.chip if model else device_db.cpid_to_chip(cpid),
            arch=model.arch if model else "",
            cpid=cpid,
            raw=info,
        )
    ]


def _usb_fallback_devices() -> list[Device]:
    """Last-resort detection: enumerate Apple USB devices directly."""
    entries: list[tuple[str, str]] = []  # (product_id, serial-ish)
    if platform.system() == "Linux" and which("lsusb"):
        try:
            res = run(["lsusb"], timeout=8, check=False)
        except (ToolMissing, RuntimeError):
            res = None
        if res and res.ok:
            for line in res.stdout.splitlines():
                m = re.search(rf"ID {_APPLE_VENDOR}:([0-9a-f]{{4}})", line)
                if not m:
                    continue
                pid = m.group(1).lower()
                if pid in _USB_PRODUCT_DFU:
                    entries.append((_MODE_DFU, line.strip()))
                elif pid in _USB_PRODUCT_RECOVERY:
                    entries.append((_MODE_RECOVERY, line.strip()))
    elif platform.system() == "Darwin":
        # system_profiler is slow; use it only as a fallback.
        if which("system_profiler"):
            try:
                res = run(
                    ["system_profiler", "SPUSBDataType", "-detailLevel", "mini"],
                    timeout=20,
                    check=False,
                )
            except (ToolMissing, RuntimeError):
                res = None
            if res and res.ok:
                blocks = res.stdout.split("\n\n")
                for block in blocks:
                    if "Apple" not in block:
                        continue
                    if "iPhone" not in block and "iPad" not in block and "iPod" not in block:
                        continue
                    low = block.lower()
                    if "dfu" in low:
                        entries.append((_MODE_DFU, "dfu"))
                    elif "recovery" in low:
                        entries.append((_MODE_RECOVERY, "recovery"))

    devices: list[Device] = []
    for idx, (mode, label) in enumerate(entries):
        devices.append(
            Device(
                udid=f"usb-{mode}-{idx}",
                mode=mode,
                name="Apple device (USB)",
                raw={"usb_label": label},
            )
        )
    return devices


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def detect_devices() -> list[Device]:
    """Return every currently connected Apple mobile device (any mode)."""
    seen: dict[str, Device] = {}
    for dev in _recovery_devices():
        seen[dev.udid] = dev
    for dev in _normal_devices():
        # A device visible to usbmuxd is in normal mode; prefer that richer info.
        seen[dev.udid] = dev
    return list(seen.values())


def detect_primary_device() -> Device | None:
    devices = detect_devices()
    if not devices:
        return None
    # Prefer a normal-mode device (richest info).
    devices.sort(key=lambda d: 0 if d.mode == _MODE_NORMAL else 1)
    return devices[0]


class DevicePoller:
    """Polls for device changes and fires callbacks on connect/disconnect."""

    def __init__(self, interval: float = 2.0):
        self.interval = interval
        self._known: dict[str, Device] = {}
        self._on_change: list[Callable[[list[Device], list[Device], list[Device]], None]] = []
        self._running = False

    def on_change(self, callback: Callable[[list[Device], list[Device], list[Device]], None]) -> None:
        """callback(connected, disconnected, current)"""
        self._on_change.append(callback)

    def poll_once(self) -> list[Device]:
        current = {d.udid: d for d in detect_devices()}
        connected = [d for k, d in current.items() if k not in self._known]
        disconnected = [d for k, d in self._known.items() if k not in current]
        # Devices that stayed but changed (e.g. normal -> recovery) count as updates.
        updated = [
            d for k, d in current.items()
            if k in self._known and self._known[k] != d
        ]
        changed = bool(connected or disconnected or updated)
        self._known = current
        if changed:
            for cb in self._on_change:
                cb(connected + updated, disconnected, list(current.values()))
        return list(current.values())

    @property
    def known(self) -> list[Device]:
        return list(self._known.values())
