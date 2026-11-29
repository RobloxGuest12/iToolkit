"""Dependency detection and installation for iToolkit.

Every external utility iToolkit relies on is described by a :class:`Dependency`
with per-OS, per-package-manager package names.  Nothing is ever installed
without explicit user permission, and password input is passed to ``sudo`` on
stdin only (never on the command line).
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Iterable

from os_detector import OSInfo
from proc import RunResult, run, which


class State(str, Enum):
    OK = "ok"
    MISSING = "missing"


@dataclass(frozen=True)
class Dependency:
    id: str
    label: str
    description: str
    # Any one of these binaries present == satisfied (PATH lookup).
    binaries: tuple[str, ...] = ()
    # Python modules that can satisfy it as an alternative to the binaries.
    python_modules: tuple[str, ...] = ()
    # packages[os_name][package_manager] -> list of package names
    packages: dict = field(default_factory=dict)
    optional: bool = False
    manual: str = ""            # where to get it when no package exists

    def installed(self) -> bool:
        if any(which(b) for b in self.binaries):
            return True
        for mod in self.python_modules:
            try:
                __import__(mod)
                return True
            except Exception:
                continue
        return False

    def packages_for(self, osinfo: OSInfo) -> list[str]:
        by_pm = self.packages.get(osinfo.os_name, {})
        pm = osinfo.package_manager or ""
        # Exact package-manager match only — never pretend a package exists
        # for a manager that upstream does not ship it on.
        return list(by_pm.get(pm, []))

    def can_install(self, osinfo: OSInfo) -> bool:
        return bool(self.packages_for(osinfo)) and osinfo.supports_sudo_install


# --------------------------------------------------------------------------
# The dependency catalogue.
# --------------------------------------------------------------------------

DEPENDENCIES: list[Dependency] = [
    Dependency(
        id="python",
        label="Python 3.10+",
        description="Python runtime used by iToolkit itself.",
        binaries=("python3",),
        packages={},
    ),
    Dependency(
        id="libimobiledevice",
        label="libimobiledevice",
        description="USB communication with iPhones/iPads in normal mode "
                    "(idevice_id, ideviceinfo, ideviceenterrecovery).",
        binaries=("idevice_id", "ideviceinfo"),
        packages={
            "linux": {
                "apt-get": ["libimobiledevice-utils", "usbmuxd"],
                "dnf": ["libimobiledevice", "usbmuxd"],
                "yum": ["libimobiledevice", "usbmuxd"],
                "pacman": ["libimobiledevice", "usbmuxd"],
                "zypper": ["libimobiledevice", "usbmuxd"],
                "apk": ["libimobiledevice", "usbmuxd"],
                "emerge": ["app-pda/libimobiledevice", "app-emulation/usbmuxd"],
            },
            "macos": {"brew": ["libimobiledevice", "usbmuxd"]},
        },
    ),
    Dependency(
        id="libirecovery",
        label="libirecovery (irecovery)",
        description="Talks to devices in Recovery and DFU mode.",
        binaries=("irecovery",),
        packages={
            "linux": {
                "apt-get": ["libirecovery-utils", "libusb-1.0-0"],
                "dnf": ["libirecovery", "libusb1"],
                "yum": ["libirecovery", "libusb1"],
                "pacman": ["librecovery", "libusb"],
                "zypper": ["libirecovery", "libusb-1_0-0"],
                "apk": ["libirecovery", "libusb"],
                "emerge": ["app-pda/libirecovery", "sys-libs/libusb"],
            },
            "macos": {"brew": ["libirecovery"]},
        },
    ),
    Dependency(
        id="usbutils",
        label="USB utilities (lsusb)",
        description="Lists USB devices; used to spot Apple devices in DFU mode on Linux.",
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
            "macos": {"brew": []},  # not needed on macOS (system_profiler is built in)
        },
    ),
    Dependency(
        id="idevicerestore",
        label="idevicerestore",
        description="Restores and updates devices with Apple-signed IPSW files.",
        binaries=("idevicerestore",),
        packages={
            "linux": {
                "apt-get": ["idevicerestore"],
                "pacman": ["libimobiledevice-git"],
                "dnf": ["idevicerestore"],
                "zypper": ["idevicerestore"],
                "emerge": ["app-pda/idevicerestore"],
            },
            "macos": {"brew": ["idevicerestore"]},
        },
    ),
    Dependency(
        id="futurerestore",
        label="futurerestore",
        description="Downgrades/restores using saved SHSH2 blobs (OTA blobs included).",
        binaries=("futurerestore",),
        packages={
            "linux": {"pacman": ["futurerestore-git"]},
            "macos": {"brew": ["futurerestore"]},
        },
        manual="github.com/tihmstar/futurerestore releases",
    ),
    Dependency(
        id="palera1n",
        label="palera1n",
        description="Checkm8-based jailbreak for A8-A11 devices (iOS 15+).",
        binaries=("palera1n",),
        packages={
            "linux": {"pacman": ["palera1n"]},
            "macos": {"brew": ["palera1n"]},
        },
        manual="github.com/palera1n/palera1n releases",
    ),
    Dependency(
        id="checkra1n",
        label="checkra1n",
        description="Checkm8-based jailbreak for A7-A11 devices (iOS 12-15).",
        binaries=("checkra1n",),
        packages={"linux": {}, "macos": {}},  # distributed by the checkra1n team only
        manual="checkra.in (official downloads; not packaged anywhere)",
    ),
    Dependency(
        id="plumesign",
        label="PlumeSign",
        description="IPA signing / sideloading utility used by iToolkit.",
        binaries=("plumesign", "PlumeSign"),
        packages={"linux": {}, "macos": {}},  # user-provided binary, see Dependencies menu
        manual="github.com/kcrysalis/PlumeImpactor releases (binary: plumesign)",
    ),
    Dependency(
        id="turdusra1n",
        label="turdusra1n",
        description="Tethered downgrade helper (used together with turdus_m3rula).",
        binaries=("turdusra1n",),
        packages={"linux": {}, "macos": {}},
        manual="turdus merula release bundles (sep.lol)",
    ),
    Dependency(
        id="turdus_m3rula",
        label="turdus_m3rula",
        description="Tethered downgrade helper (used together with turdusra1n).",
        binaries=("turdus_m3rula", "turdus_merula"),  # upstream ships both names
        packages={"linux": {}, "macos": {}},
        manual="turdus merula release bundles (sep.lol)",
    ),
    Dependency(
        id="trollrestore",
        label="TrollRestore",
        description="Installs the TrollStore persistence helper.",
        binaries=("TrollRestore", "trollrestore"),
        packages={"linux": {}, "macos": {}},
        manual="github.com/JJTech0130/TrollRestore releases",
    ),
    Dependency(
        id="libusb",
        label="libusb",
        description="USB access library required by DFU/recovery tooling.",
        binaries=(),
        packages={
            "linux": {
                "apt-get": ["libusb-1.0-0"],
                "dnf": ["libusb1"],
                "pacman": ["libusb"],
                "zypper": ["libusb-1_0-0"],
                "apk": ["libusb"],
            },
            "macos": {"brew": ["libusb"]},
        },
        optional=True,
    ),
    Dependency(
        id="textual",
        label="Textual (Python)",
        description="Terminal UI framework used by iToolkit.",
        python_modules=("textual",),
        packages={"linux": {}, "macos": {}},  # installed into the venv by iToolkit.sh
    ),
]

_BY_ID = {d.id: d for d in DEPENDENCIES}


def get(dep_id: str) -> Dependency | None:
    return _BY_ID.get(dep_id)


def check_all(osinfo: OSInfo | None = None) -> dict[str, State]:
    return {d.id: (State.OK if d.installed() else State.MISSING) for d in DEPENDENCIES}


def missing_required() -> list[Dependency]:
    """Dependencies without which iToolkit cannot run its core features."""
    return [d for d in DEPENDENCIES if not d.installed() and not d.optional]


class InstallError(RuntimeError):
    pass


# Per-package-manager install syntax: (needs_root, argv-prefix for non-root path)
# argv is built as: [pm, *prefix, *packages] and wrapped with sudo when needed.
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
        raise InstallError("No supported package manager was found on this system.")
    packages = dep.packages_for(osinfo)
    if not packages:
        raise InstallError(
            f"No {osinfo.os_name}/{pm} package is known for "
            f"'{dep.label}'. Install it manually and re-check."
        )
    needs_root, args = _PM_ARGS.get(pm, (True, ["install", "-y"]))
    if needs_root and not osinfo.is_root:
        if not osinfo.has_sudo:
            raise InstallError("sudo is unavailable; cannot install packages unprivileged.")
        return ["sudo", "-S", "-p", "", pm, *args, *packages]
    return [pm, *args, *packages]


def install(
    dep: Dependency,
    osinfo: OSInfo,
    on_line: Callable[[str], None],
    password: str | None = None,
) -> RunResult:
    """Install *dep* using the detected package manager.

    Requires prior user permission (the UI asks).  ``password`` is delivered to
    ``sudo`` on stdin with ``-S``; it never appears in the process argv.
    """
    argv = install_argv(dep, osinfo)
    on_line(f"$ {' '.join(argv)}")
    on_line(f"Installing {dep.label} ({', '.join(dep.packages_for(osinfo))}) ...")
    use_pw = password if password is not None else ""
    result = run(argv, timeout=900, check=False, input_text=use_pw + "\n")
    if not result.ok:
        detail = (result.stderr or result.stdout).strip()
        raise InstallError(
            f"Installation of {dep.label} failed (exit {result.returncode}).\n{detail}"
        )
    return result


def install_command(dep: Dependency, osinfo: OSInfo) -> str:
    """Human-readable command the user could run themselves (display form)."""
    try:
        argv = install_argv(dep, osinfo)
    except InstallError:
        argv = []
    if argv:
        # Strip the sudo password-reading flags for display: the user typing
        # this command interactively just needs `sudo <pm> install ...`.
        display = [a for a in argv if a not in ("-S", "-p", "")]
        return " ".join(display)
    return f"manual: {dep.manual}" if dep.manual else "(install manually)"


def brew_available(osinfo: OSInfo) -> bool:
    return shutil.which("brew") is not None
