
"""Dependency detection and installation for iToolkit.

External tools are searched in this order:
1. iToolkit/bin/ (including subdirectories)
2. System PATH

System dependencies can still be installed through the detected package
manager, with explicit user permission.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

from os_detector import OSInfo
from proc import RunResult, run


# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent
BIN_DIR = PROJECT_DIR / "bin"


# --------------------------------------------------------------------------
# Dependency state
# --------------------------------------------------------------------------

class State(str, Enum):
    OK = "ok"
    MISSING = "missing"


# --------------------------------------------------------------------------
# Local and system executable detection
# --------------------------------------------------------------------------

def find_binary(name: str) -> str | None:
    """Find an executable locally first, then in the system PATH."""

    if not name:
        return None

    # Search iToolkit/bin recursively.
    if BIN_DIR.is_dir():
        try:
            for path in BIN_DIR.rglob(name):
                if path.is_file() and os.access(path, os.X_OK):
                    return str(path.resolve())
        except OSError:
            pass

    # Fall back to the system PATH.
    return shutil.which(name)


def find_dependency(dep_id: str) -> str | None:
    """Resolve a dependency ID to its executable path."""

    dependency = get(dep_id)

    if dependency is None:
        return None

    for binary in dependency.binaries:
        result = find_binary(binary)
        if result:
            return result

    return None


# --------------------------------------------------------------------------
# Dependency definition
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Dependency:
    id: str
    label: str
    description: str

    binaries: tuple[str, ...] = ()
    python_modules: tuple[str, ...] = ()

    # packages[os_name][package_manager] -> package names
    packages: dict = field(default_factory=dict)

    optional: bool = False
    manual: str = ""

    def installed(self) -> bool:
        """Check local binaries, system binaries, or Python modules."""

        if any(find_binary(binary) for binary in self.binaries):
            return True

        for mod in self.python_modules:
            try:
                __import__(mod)
                return True
            except Exception:
                continue

        return False

    def executable(self) -> str | None:
        """Return the resolved executable path for this dependency."""

        for binary in self.binaries:
            result = find_binary(binary)
            if result:
                return result

        return None

    def packages_for(self, osinfo: OSInfo) -> list[str]:
        by_pm = self.packages.get(osinfo.os_name, {})
        pm = osinfo.package_manager or ""
        return list(by_pm.get(pm, []))

    def can_install(self, osinfo: OSInfo) -> bool:
        return bool(self.packages_for(osinfo)) and osinfo.supports_sudo_install


# --------------------------------------------------------------------------
# Dependency catalogue
# --------------------------------------------------------------------------

DEPENDENCIES: list[Dependency] = [

    Dependency(
        id="python",
        label="Python 3.10+",
        description="Python runtime used by iToolkit itself.",
        binaries=("python3",),
    ),

    Dependency(
        id="libimobiledevice",
        label="libimobiledevice",
        description="USB communication with iPhones/iPads in normal mode.",
        binaries=("idevice_id", "ideviceinfo"),
        packages={
            "linux": {
                "apt-get": ["libimobiledevice-utils", "usbmuxd"],
                "dnf": ["libimobiledevice", "usbmuxd"],
                "yum": ["libimobiledevice", "usbmuxd"],
                "pacman": ["libimobiledevice", "usbmuxd"],
                "zypper": ["libimobiledevice", "usbmuxd"],
                "apk": ["libimobiledevice", "usbmuxd"],
                "emerge": [
                    "app-pda/libimobiledevice",
                    "app-emulation/usbmuxd",
                ],
            },
            "macos": {
                "brew": ["libimobiledevice", "usbmuxd"],
            },
        },
    ),

    Dependency(
        id="libirecovery",
        label="libirecovery (irecovery)",
        description="Communicates with devices in Recovery and DFU mode.",
        binaries=("irecovery",),
        packages={
            "linux": {
                "apt-get": ["libirecovery-utils", "libusb-1.0-0"],
                "dnf": ["libirecovery", "libusb1"],
                "yum": ["libirecovery", "libusb1"],
                "pacman": ["librecovery", "libusb"],
                "zypper": ["libirecovery", "libusb-1_0-0"],
                "apk": ["libirecovery", "libusb"],
                "emerge": [
                    "app-pda/libirecovery",
                    "sys-libs/libusb",
                ],
            },
            "macos": {
                "brew": ["libirecovery"],
            },
        },
    ),

    Dependency(
        id="usbutils",
        label="USB utilities (lsusb)",
        description="Lists USB devices; used to detect DFU devices on Linux.",
        binaries=("lsusb",),
        packages={
            "linux": {
                "apt-get": ["usbutils"],
                "dnf": ["usbutils"],
                "yum": ["usbutils"],
                "pacman": ["usbutils"],
                "zypper": ["usbutils"],
                "apk": ["usbutils"],
                "emerge": ["sys-apps/usbutils"],
            },
            "macos": {"brew": []},
        },
    ),

    Dependency(
        id="idevicerestore",
        label="idevicerestore",
        description="Restores and updates devices using IPSW files.",
        binaries=("idevicerestore",),
        packages={
            "linux": {
                "apt-get": ["idevicerestore"],
                "pacman": ["libimobiledevice-git"],
                "dnf": ["idevicerestore"],
                "zypper": ["idevicerestore"],
                "emerge": ["app-pda/idevicerestore"],
            },
            "macos": {
                "brew": ["idevicerestore"],
            },
        },
    ),

    Dependency(
        id="futurerestore",
        label="futurerestore",
        description="Restores devices using saved SHSH2 blobs.",
        binaries=("futurerestore",),
        packages={
            "linux": {
                "pacman": ["futurerestore-git"],
            },
            "macos": {
                "brew": ["futurerestore"],
            },
        },
        manual="github.com/futurerestore/futurerestore/releases",
    ),

    Dependency(
        id="palera1n",
        label="palera1n",
        description="Checkm8-based jailbreak utility.",
        binaries=("palera1n",),
        packages={
            "linux": {
                "pacman": ["palera1n"],
            },
            "macos": {
                "brew": ["palera1n"],
            },
        },
        manual="github.com/palera1n/palera1n/releases",
    ),

    Dependency(
        id="checkra1n",
        label="checkra1n",
        description="Checkm8-based jailbreak utility.",
        binaries=("checkra1n",),
        manual="checkra.in (official downloads)",
    ),

    Dependency(
        id="plumesign",
        label="PlumeSign",
        description="IPA signing utility.",
        binaries=("plumesign", "PlumeSign"),
        manual="github.com/claration/impactor/releases",
    ),

    Dependency(
        id="turdusra1n",
        label="turdusra1n",
        description="Tethered downgrade utility.",
        binaries=("turdusra1n",),
        manual="https://sep.lol/releases/",
    ),

    Dependency(
        id="turdus_m3rula",
        label="turdus_m3rula",
        description="Tethered downgrade utility.",
        binaries=("turdus_m3rula", "turdus_merula"),
        manual="https://sep.lol/releases/",
    ),

    Dependency(
        id="trollrestore",
        label="TrollRestore",
        description="TrollStore persistence helper installer.",
        binaries=("TrollRestore", "trollrestore"),
        manual="github.com/JJTech0130/TrollRestore/releases",
    ),

    Dependency(
        id="libusb",
        label="libusb",
        description="USB access library required by recovery tooling.",
        packages={
            "linux": {
                "apt-get": ["libusb-1.0-0"],
                "dnf": ["libusb1"],
                "yum": ["libusb1"],
                "pacman": ["libusb"],
                "zypper": ["libusb-1_0-0"],
                "apk": ["libusb"],
                "emerge": ["sys-libs/libusb"],
            },
            "macos": {
                "brew": ["libusb"],
            },
        },
        optional=True,
    ),

    Dependency(
        id="textual",
        label="Textual (Python)",
        description="Terminal UI framework used by iToolkit.",
        python_modules=("textual",),
        optional=False,
    ),
]


_BY_ID = {dependency.id: dependency for dependency in DEPENDENCIES}


# --------------------------------------------------------------------------
# Public dependency API
# --------------------------------------------------------------------------

def get(dep_id: str) -> Dependency | None:
    return _BY_ID.get(dep_id)


def check_all(osinfo: OSInfo | None = None) -> dict[str, State]:
    return {
        dependency.id: (
            State.OK if dependency.installed() else State.MISSING
        )
        for dependency in DEPENDENCIES
    }


def missing_required() -> list[Dependency]:
    return [
        dependency
        for dependency in DEPENDENCIES
        if not dependency.installed() and not dependency.optional
    ]


def get_missing_dependencies() -> list[Dependency]:
    return [
        dependency
        for dependency in DEPENDENCIES
        if not dependency.installed()
    ]


# --------------------------------------------------------------------------
# Installation
# --------------------------------------------------------------------------

class InstallError(RuntimeError):
    pass


_PM_ARGS: dict[str, tuple[bool, list[str]]] = {
    "apt-get": (True, ["install", "-y"]),
    "dnf": (True, ["install", "-y"]),
    "yum": (True, ["install", "-y"]),
    "zypper": (True, ["install", "-y"]),
    "pacman": (True, ["-S", "--noconfirm", "--needed"]),
    "apk": (True, ["add"]),
    "emerge": (True, ["--ask=n"]),
    "brew": (False, ["install"]),
}


def install_argv(dep: Dependency, osinfo: OSInfo) -> list[str]:
    pm = osinfo.package_manager

    if not pm:
        raise InstallError(
            "No supported package manager was found."
        )

    packages = dep.packages_for(osinfo)

    if not packages:
        raise InstallError(
            f"No {osinfo.os_name}/{pm} package is known for "
            f"'{dep.label}'. Install it manually."
        )

    needs_root, args = _PM_ARGS.get(
        pm,
        (True, ["install", "-y"]),
    )

    if needs_root and not osinfo.is_root:
        if not osinfo.has_sudo:
            raise InstallError(
                "sudo is unavailable; cannot install packages."
            )

        return [
            "sudo", "-S", "-p", "",
            pm, *args, *packages,
        ]

    return [pm, *args, *packages]


def install(
    dep: Dependency,
    osinfo: OSInfo,
    on_line: Callable[[str], None],
    password: str | None = None,
) -> RunResult:
    """Install a system dependency after the user approves."""

    argv = install_argv(dep, osinfo)

    on_line(f"$ {' '.join(argv)}")
    on_line(
        f"Installing {dep.label} "
        f"({', '.join(dep.packages_for(osinfo))}) ..."
    )

    use_password = password if password is not None else ""

    result = run(
        argv,
        timeout=900,
        check=False,
        input_text=use_password + "\n",
    )

    if not result.ok:
        detail = (result.stderr or result.stdout).strip()

        raise InstallError(
            f"Installation of {dep.label} failed "
            f"(exit {result.returncode}).\n{detail}"
        )

    return result


def install_command(dep: Dependency, osinfo: OSInfo) -> str:
    """Return a human-readable installation command."""

    try:
        argv = install_argv(dep, osinfo)
    except InstallError:
        argv = []

    if argv:
        display = [
            argument
            for argument in argv
            if argument not in ("-S", "-p", "")
        ]

        return " ".join(display)

    return (
        f"manual: {dep.manual}"
        if dep.manual
        else "(install manually)"
    )


def brew_available(osinfo: OSInfo) -> bool:
    return shutil.which("brew") is not None

