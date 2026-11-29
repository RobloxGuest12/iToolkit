"""Operating system, architecture and package-manager detection for iToolkit.

Detects whether we run on Linux or macOS, the OS version, CPU architecture,
which package manager is usable and whether we have (or can get) root access.
"""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass, field

# Package managers probed per OS, in order of preference.
_LINUX_PMS = (
    ("apt-get", "apt-get"),
    ("dnf", "dnf"),
    ("yum", "yum"),
    ("pacman", "pacman"),
    ("zypper", "zypper"),
    ("apk", "apk"),
    ("emerge", "emerge"),
)
_MACOS_PMS = (
    ("brew", "brew"),
)


@dataclass(frozen=True)
class OSInfo:
    os_name: str                # "linux" | "macos" | "unknown"
    os_friendly: str            # "Linux Mint 22.3" / "macOS 15.1"
    os_version: str             # kernel / OS version string
    distro: str                 # linux distro id ("mint", "ubuntu"...) or "macos"
    arch: str                   # raw machine string, e.g. "x86_64", "arm64"
    arch_family: str            # "intel" | "arm" | "other"
    package_manager: str | None  # e.g. "apt-get", "dnf", "pacman", "brew"
    package_manager_path: str | None
    is_root: bool
    has_sudo: bool
    summary: dict = field(default_factory=dict)

    @property
    def is_linux(self) -> bool:
        return self.os_name == "linux"

    @property
    def is_macos(self) -> bool:
        return self.os_name == "macos"

    @property
    def supports_sudo_install(self) -> bool:
        return bool(self.package_manager) and (self.is_root or self.has_sudo)


def _read_os_release() -> dict[str, str]:
    data: dict[str, str] = {}
    for path in ("/etc/os-release", "/usr/lib/os-release"):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    data[key] = value.strip().strip('"')
            break
        except OSError:
            continue
    return data


def _detect_package_manager(os_name: str) -> tuple[str | None, str | None]:
    candidates = _MACOS_PMS if os_name == "macos" else _LINUX_PMS
    for name, _pkg in candidates:
        path = shutil.which(name)
        if path:
            return name, path
        # Common non-PATH locations on macOS.
        if name == "brew":
            for extra in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew"):
                if os.path.exists(extra):
                    return name, extra
    return None, None


def _arch_family(machine: str) -> str:
    m = machine.lower()
    if m in ("x86_64", "amd64", "i386", "i686", "x86"):
        return "intel"
    if m in ("arm64", "aarch64", "armv8l", "armv7l", "arm64e"):
        return "arm"
    return "other"


def detect_os() -> OSInfo:
    system = platform.system().lower()
    machine = platform.machine()
    arch_family = _arch_family(machine)

    if system == "darwin":
        os_name = "macos"
        version = platform.mac_ver()[0] or platform.release()
        distro = "macos"
        friendly = f"macOS {version}"
    elif system == "linux":
        os_name = "linux"
        version = platform.release()
        info = _read_os_release()
        distro = info.get("ID", "linux").lower()
        pretty = info.get("PRETTY_NAME") or f"{distro} {version}"
        friendly = pretty
    else:
        os_name = "unknown"
        version = platform.release()
        distro = system
        friendly = f"{platform.system()} {version}"

    pm_name, pm_path = _detect_package_manager(os_name)
    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    has_sudo = shutil.which("sudo") is not None

    return OSInfo(
        os_name=os_name,
        os_friendly=friendly,
        os_version=version,
        distro=distro,
        arch=machine,
        arch_family=arch_family,
        package_manager=pm_name,
        package_manager_path=pm_path,
        is_root=is_root,
        has_sudo=has_sudo,
        summary={
            "OS": friendly,
            "Kernel": version,
            "Architecture": machine,
            "Arch family": arch_family,
            "Package manager": pm_name or "none found",
            "Privileges": "root" if is_root else ("sudo" if has_sudo else "none"),
        },
    )


def supports_current_os(os_name: str) -> bool:
    """iToolkit officially supports Linux and macOS only."""
    return os_name in ("linux", "macos")


if __name__ == "__main__":  # quick manual check
    info = detect_os()
    for key, value in info.summary.items():
        print(f"{key:16}: {value}")
