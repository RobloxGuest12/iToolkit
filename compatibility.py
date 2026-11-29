"""Compatibility engine for iToolkit.

Central place that answers one question for every tool:

    "Given this host OS, these installed dependencies and this connected
     device, may this tool be used right now — and if not, why?"

The TUI only renders tools whose :class:`Availability` says ``usable`` or
``needs_setup`` (compatible, but a dependency is missing).  Everything else is
hidden, so unsupported tools are never offered.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Iterable

import dependency_manager
from dependency_manager import Dependency
from device_detector import Device
from os_detector import OSInfo


class Status(str, Enum):
    USABLE = "usable"            # everything is ready
    NEEDS_SETUP = "needs_setup"  # compatible, but a dependency must be installed
    NEEDS_MODE = "needs_mode"    # compatible, device must change USB mode first
    UNSUPPORTED = "unsupported"  # never shown in the tool grid
    NEEDS_DEVICE = "needs_device"  # compatible with host, no (suitable) device attached


@dataclass(frozen=True)
class Availability:
    status: Status
    reasons: tuple[str, ...] = ()          # why not usable / not shown
    missing: tuple[str, ...] = ()          # dependency labels to install
    hints: tuple[str, ...] = ()            # actionable advice
    needed_mode: str = ""                  # when status == NEEDS_MODE: "dfu" etc.

    @property
    def usable(self) -> bool:
        return self.status in (Status.USABLE, Status.NEEDS_SETUP)

    @property
    def visible(self) -> bool:
        """Only compatible tools are ever displayed."""
        return self.status != Status.UNSUPPORTED


# Rule callables -------------------------------------------------------------
# A rule returns None when satisfied, or a human-readable reason string.

HostRule = Callable[[OSInfo], str | None]
DeviceRule = Callable[[Device], str | None]


@dataclass(frozen=True)
class ToolSpec:
    id: str
    name: str
    category: str                       # restore | downgrade | sideload | jailbreak | system
    description: str
    module: str                         # python module implementing it
    func: str = "run"                   # entry point inside the module
    os_support: tuple[str, ...] = ("linux", "macos")
    arch_support: tuple[str, ...] = ()   # empty = any ("intel", "arm")
    requires_deps: tuple[str, ...] = ()  # dependency ids (all must be present OR installable)
    host_rules: tuple[HostRule, ...] = ()
    device_rules: tuple[DeviceRule, ...] = ()
    requires_device: bool = True
    allowed_modes: tuple[str, ...] = ("normal",)      # device connection modes accepted
    allowed_generations: tuple[str, ...] = ()        # empty = any generation
    min_ios: tuple[int, int] = (0, 0)
    max_ios: tuple[int, int] = (99, 0)               # inclusive upper bound
    needs_checkm8: bool = False
    erases_data: bool = False
    external: bool = False              # needs a user-supplied file (IPSW/IPA/blob)
    icon: str = "wrench"


# --------------------------------------------------------------------------
# Generic rules
# --------------------------------------------------------------------------

def rule_os(osinfo: OSInfo) -> str | None:
    if osinfo.os_name not in ("linux", "macos"):
        return f"Unsupported operating system: {osinfo.os_friendly}"
    return None


def mode_rule(*modes: str) -> DeviceRule:
    def _rule(device: Device) -> str | None:
        if device.mode in modes:
            return None
        allowed = " / ".join(modes)
        return f"Device is in {device.mode} mode; this tool needs {allowed} mode."
    return _rule


def ios_range_rule(min_ios: tuple[int, int], max_ios: tuple[int, int]) -> DeviceRule:
    def _rule(device: Device) -> str | None:
        if not device.product_version:
            return "iOS version unknown (device not in normal mode)."
        version = device.ios_tuple
        if version < min_ios:
            return (f"Requires iOS {min_ios[0]}.{min_ios[1]}+ "
                    f"(device runs {device.product_version}).")
        if version > max_ios:
            return (f"Supports up to iOS {max_ios[0]}.{max_ios[1]} "
                    f"(device runs {device.product_version}).")
        return None
    return _rule


def generation_rule(*generations: str) -> DeviceRule:
    def _rule(device: Device) -> str | None:
        if not generations:
            return None
        gen = device.generation
        if gen in generations:
            return None
        return (f"Built for {'/'.join(generations)} devices; "
                f"this is a '{gen}' device.")
    return _rule


def checkm8_rule(device: Device) -> str | None:
    if device.checkm8:
        return None
    return "Requires a checkm8-vulnerable device (A7–A11)."


# --------------------------------------------------------------------------
# Evaluation
# --------------------------------------------------------------------------

def evaluate(spec: ToolSpec, osinfo: OSInfo, device: Device | None) -> Availability:
    reasons: list[str] = []
    hints: list[str] = []

    # --- host OS ----------------------------------------------------------
    if osinfo.os_name not in spec.os_support:
        return Availability(
            Status.UNSUPPORTED,
            (f"Not supported on {osinfo.os_friendly} (needs {' / '.join(spec.os_support)}).",),
        )
    if spec.arch_support and osinfo.arch_family not in spec.arch_support:
        return Availability(
            Status.UNSUPPORTED,
            (f"Not supported on {osinfo.arch} architecture.",),
        )
    for rule in spec.host_rules:
        msg = rule(osinfo)
        if msg:
            reasons.append(msg)

    # --- device -----------------------------------------------------------
    if spec.requires_device and device is None:
        return Availability(
            Status.NEEDS_DEVICE,
            tuple(reasons) or ("Connect a compatible iPhone or iPad.",),
            hints=tuple(hints),
        )
    if device is not None:
        # Hard compatibility first (generation, chip, iOS range, custom rules):
        # a device that can never run the tool must be hidden entirely.
        if spec.allowed_generations and device.generation not in spec.allowed_generations:
            return Availability(
                Status.UNSUPPORTED,
                tuple(reasons) + (
                    f"Incompatible device generation ('{device.generation}').",
                ),
            )
        for rule in spec.device_rules:
            msg = rule(device)
            if msg:
                return Availability(Status.UNSUPPORTED, tuple(reasons) + (msg,), hints=tuple(hints))
        if spec.needs_checkm8 and not device.checkm8:
            return Availability(
                Status.UNSUPPORTED,
                tuple(reasons) + ("Requires a checkm8-vulnerable device (A7–A11).",),
            )
        if spec.min_ios != (0, 0) or spec.max_ios != (99, 0):
            msg = ios_range_rule(spec.min_ios, spec.max_ios)(device)
            if msg:
                return Availability(Status.UNSUPPORTED, tuple(reasons) + (msg,), hints=tuple(hints))

        if device.mode not in spec.allowed_modes:
            # Compatible with this device, but the USB mode must change first:
            # shown with a "needs mode" badge instead of being hidden.
            hints.append(
                "Use the Recovery Mode / DFU Helper tools to switch modes, "
                "then start it again."
            )
            return Availability(
                Status.NEEDS_MODE,
                tuple(reasons) + (
                    f"Needs the device in {' / '.join(spec.allowed_modes)} mode "
                    f"(currently {device.mode}).",
                ),
                hints=tuple(hints),
                needed_mode="/".join(spec.allowed_modes),
            )

    if reasons:
        return Availability(Status.UNSUPPORTED, tuple(reasons), hints=tuple(hints))

    # --- dependencies -----------------------------------------------------
    missing: list[str] = []
    hints = list(hints)
    for dep_id in spec.requires_deps:
        dep = dependency_manager.get(dep_id)
        if dep is None:
            continue
        if dep.installed():
            continue
        missing.append(dep.label)
        if not dep.can_install(osinfo) and not dep.optional:
            # Not packaged for this package manager — the tool is still
            # *compatible*; it just needs a manual install (never shown as
            # usable, but honestly reported as needing setup).
            hints.append(
                f"'{dep.label}' has no {osinfo.package_manager or 'package-manager'} "
                f"package — install it manually"
                + (f": {dep.manual}" if dep.manual else " (see Dependencies menu).")
            )

    if missing:
        return Availability(
            Status.NEEDS_SETUP,
            tuple(reasons),
            missing=tuple(missing),
            hints=tuple(hints) + ("Install the missing tools to enable this feature.",),
        )

    return Availability(Status.USABLE, hints=tuple(hints))


def evaluate_all(
    specs: Iterable[ToolSpec], osinfo: OSInfo, device: Device | None
) -> dict[str, Availability]:
    return {spec.id: evaluate(spec, osinfo, device) for spec in specs}
