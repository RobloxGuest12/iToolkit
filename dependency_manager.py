
"""iToolkit dependency manager.

Detects system dependencies and manually installed tools.

Expected local tool structure:

bin/
    checkra1n/checkra1n
    futurerestore/futurerestore
    idevicerestore/...
    palera1n/bin/palera1n
    plumesign/plumesign
    TrollRestore/trollrestore.py
    turdus/bin/turdusra1n
    turdus/bin/turdus_m3rula
"""

from __future__ import annotations

import ctypes.util
import importlib.util
import os
import shutil
import sys

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from os_detector import OSInfo
from proc import RunResult, run


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent
BIN_DIR = PROJECT_DIR / "bin"


# ============================================================
# LOCAL TOOL PATHS
# ============================================================

# All paths are relative to the project's bin/ directory.
# Do not flatten nested directories.


TOOL_PATHS: dict[str, str] = {
    "checkra1n": "checkra1n",
    "futurerestore": "futurerestore",
    "idevicerestore": "idevicerestore/src/idevicerestore",
    "palera1n": "palera1n/bin/palera1n",
    "plumesign": "plumesign",
    "turdusra1n": "turdus/bin/turdusra1n",
    "turdus_m3rula": "turdus/bin/turdus_merula",
    "trollrestore": "TrollRestore/trollstore.py",
}

PYTHON_TOOLS = {
    "trollrestore",
}


# ============================================================
# STATES
# ============================================================

class State(str, Enum):
    OK = "ok"
    MISSING = "missing"


# ============================================================
# PLATFORM
# ============================================================

def current_os() -> str:
    if sys.platform == "darwin":
        return "macos"

    if sys.platform.startswith("linux"):
        return "linux"

    return "unknown"


# ============================================================
# TOOL RESOLVER
# ============================================================

def find_tool_path(dep_id: str) -> str | None:
    """Resolve a tool using its explicitly configured local path."""

    relative_path = TOOL_PATHS.get(dep_id)

    if relative_path is None:
        return None

    path = BIN_DIR / relative_path

    if not path.is_file():
        return None

    # Python scripts do not require executable permission.
    if dep_id not in PYTHON_TOOLS:
        if not os.access(path, os.X_OK):
            return None

    return str(path.resolve())


def find_python_script(dep_id: str) -> str | None:
    """Resolve a manually installed Python script."""

    if dep_id not in PYTHON_TOOLS:
        return None

    relative_path = TOOL_PATHS.get(dep_id)

    if relative_path is None:
        return None

    path = BIN_DIR / relative_path

    if path.is_file():
        return str(path.resolve())

    return None


def find_binary(name: str) -> str | None:
    """Find an executable in bin/ or the system PATH."""

    if not name:
        return None

    if BIN_DIR.is_dir():
        try:
            for path in sorted(BIN_DIR.rglob(name)):
                if path.is_file() and os.access(path, os.X_OK):
                    return str(path.resolve())
        except OSError:
            pass

    return shutil.which(name)


def find_dependency(dep_id: str) -> str | None:
    """Resolve a dependency ID to its actual file path."""

    # First: exact configured local path.
    path = find_tool_path(dep_id)

    if path:
        return path

    # Second: Python script.
    path = find_python_script(dep_id)

    if path:
        return path

    # Third: catalogue executable fallback.
    dependency = get(dep_id)

    if dependency is None:
        return None

    for binary in dependency.binaries:
        path = find_binary(binary)

        if path:
            return path

    return None


def command_for(
    dep_id: str,
    *arguments: str,
) -> list[str] | None:
    """Return a command ready to pass to subprocess."""

    executable = find_dependency(dep_id)

    if executable is None:
        return None

    if dep_id in PYTHON_TOOLS:
        return [
            sys.executable,
            executable,
            *arguments,
        ]

    return [
        executable,
        *arguments,
    ]


# ============================================================
# DEPENDENCY MODEL
# ============================================================

@dataclass(frozen=True)
class Dependency:
    id: str
    label: str
    description: str

    binaries: tuple[str, ...] = ()
    python_modules: tuple[str, ...] = ()
    libraries: tuple[str, ...] = ()

    packages: dict[str, dict[str, list[str]]] = field(
        default_factory=dict
    )

    optional: bool = False
    manual: str = ""

    supported_os: tuple[str, ...] = ("linux", "macos")
    require_all_binaries: bool = False

    def is_supported(
        self,
        osinfo: OSInfo | None = None,
    ) -> bool:
        platform = (
            osinfo.os_name
            if osinfo is not None
            else current_os()
        )

        return platform in self.supported_os

    def installed(
        self,
        osinfo: OSInfo | None = None,
    ) -> bool:
        """Check whether the dependency is installed."""

        if not self.is_supported(osinfo):
            return True

        if self.id == "python":
            return sys.version_info >= (3, 10)

        # Explicitly configured standalone tools.
        if self.id in TOOL_PATHS:
            return find_dependency(self.id) is not None

        # Executable checks.
        if self.binaries:
            results = [
                find_binary(binary) is not None
                for binary in self.binaries
            ]

            if self.require_all_binaries:
                if not all(results):
                    return False
            elif not any(results):
                return False

        # Python module checks.
        for module in self.python_modules:
            if importlib.util.find_spec(module) is None:
                return False

        # Shared library checks.
        for library in self.libraries:
            if ctypes.util.find_library(library) is None:
                return False

        return bool(
            self.binaries
            or self.python_modules
            or self.libraries
        )

    def executable(self) -> str | None:
        return find_dependency(self.id)

    def packages_for(self, osinfo: OSInfo) -> list[str]:
        platform_packages = self.packages.get(
            osinfo.os_name,
            {},
        )

        package_manager = osinfo.package_manager or ""

        return list(
            platform_packages.get(package_manager, [])
        )

    def can_install(self, osinfo: OSInfo) -> bool:
        return (
            self.is_supported(osinfo)
            and bool(self.packages_for(osinfo))
            and osinfo.supports_sudo_install
        )


# ============================================================
# DEPENDENCY CATALOGUE
# ============================================================

DEPENDENCIES: list[Dependency] = [

    Dependency(
        id="python",
        label="Python 3.10+",
        description="Python runtime.",
        binaries=("python3",),
    ),

    Dependency(
        id="libimobiledevice",
        label="libimobiledevice",
        description="Communicates with connected Apple devices.",
        binaries=("idevice_id", "ideviceinfo"),
        require_all_binaries=True,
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
        label="libirecovery",
        description="Recovery and DFU communication library.",
        binaries=("irecovery",),
        packages={
            "linux": {
                "apt-get": ["libirecovery-utils"],
                "dnf": ["libirecovery"],
                "yum": ["libirecovery"],
                "pacman": ["libirecovery"],
                "zypper": ["libirecovery"],
                "apk": ["libirecovery"],
                "emerge": ["app-pda/libirecovery"],
            },
            "macos": {
                "brew": ["libirecovery"],
            },
        },
    ),

    Dependency(
        id="usbutils",
        label="USB utilities",
        description="Provides lsusb on Linux.",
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
        },
        supported_os=("linux",),
    ),

    Dependency(
        id="libusb",
        label="libusb",
        description="USB access library.",
        libraries=("usb-1.0",),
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

    # Standalone tools: manually placed in bin/.

    Dependency(
        id="idevicerestore",
        label="idevicerestore",
        description="Apple device restore utility.",
        manual="https://github.com/libimobiledevice/idevicerestore/releases",
    ),

    Dependency(
        id="futurerestore",
        label="FutureRestore",
        description="Firmware restore utility.",
        manual="https://github.com/futurerestore/futurerestore/releases",
    ),

    Dependency(
        id="checkra1n",
        label="checkra1n",
        description="Standalone checkra1n utility.",
        manual="https://checkra.in/releases/",
    ),

    Dependency(
        id="palera1n",
        label="palera1n",
        description="Standalone palera1n utility.",
        manual="https://github.com/palera1n/palera1n/releases",
    ),

    Dependency(
        id="plumesign",
        label="PlumeSign",
        description="Standalone IPA signing utility.",
        manual="https://github.com/claration/impactor/releases",
    ),

    Dependency(
        id="turdusra1n",
        label="turdusra1n",
        description="Standalone turdusra1n utility.",
        manual="https://sep.lol/releases/",
    ),

    Dependency(
        id="turdus_m3rula",
        label="turdus_merula",
        description="Standalone turdus_merula utility.",
        manual="https://sep.lol/releases/",
    ),

    Dependency(
        id="trollrestore",
        label="TrollRestore",
        description="Python-based TrollRestore utility.",
        manual="https://github.com/JJTech0130/TrollRestore/releases",
    ),

    Dependency(
        id="textual",
        label="Textual",
        description="Python TUI framework.",
        python_modules=("textual",),
    ),
]


_BY_ID: dict[str, Dependency] = {
    dependency.id: dependency
    for dependency in DEPENDENCIES
}


# ============================================================
# PUBLIC API
# ============================================================

def get(dep_id: str) -> Dependency | None:
    return _BY_ID.get(dep_id)


def check_all(
    osinfo: OSInfo | None = None,
) -> dict[str, State]:
    return {
        dependency.id: (
            State.OK
            if dependency.installed(osinfo)
            else State.MISSING
        )
        for dependency in DEPENDENCIES
    }


def missing_required(
    osinfo: OSInfo | None = None,
) -> list[Dependency]:
    return [
        dependency
        for dependency in DEPENDENCIES
        if (
            dependency.is_supported(osinfo)
            and not dependency.optional
            and not dependency.installed(osinfo)
        )
    ]


def get_missing_dependencies(
    osinfo: OSInfo | None = None,
) -> list[Dependency]:
    return [
        dependency
        for dependency in DEPENDENCIES
        if (
            dependency.is_supported(osinfo)
            and not dependency.installed(osinfo)
        )
    ]


# ============================================================
# INSTALLATION
# ============================================================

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


def install_argv(
    dep: Dependency,
    osinfo: OSInfo,
) -> list[str]:
    package_manager = osinfo.package_manager

    if not package_manager:
        raise InstallError("No supported package manager found.")

    packages = dep.packages_for(osinfo)

    if not packages:
        raise InstallError(
            f"No package information for {dep.label}."
        )

    needs_root, arguments = _PM_ARGS.get(
        package_manager,
        (True, ["install", "-y"]),
    )

    if needs_root and not osinfo.is_root:
        if not osinfo.has_sudo:
            raise InstallError("sudo is unavailable.")

        return [
            "sudo",
            "-n",
            package_manager,
            *arguments,
            *packages,
        ]

    return [
        package_manager,
        *arguments,
        *packages,
    ]


def install(
    dep: Dependency,
    osinfo: OSInfo,
    on_line,
    password: str | None = None,
) -> RunResult:
    argv = install_argv(dep, osinfo)

    if password is not None and argv[0] == "sudo":
        argv = [
            "sudo",
            "-S",
            "-p",
            "",
            *argv[2:],
        ]

    on_line("$ " + " ".join(argv))
    on_line(f"Installing {dep.label}...")

    result = run(
        argv,
        timeout=900,
        check=False,
        input_text=(
            password + "\n"
            if password is not None and argv[0] == "sudo"
            else None
        ),
    )

    if not result.ok:
        detail = (
            result.stderr or result.stdout
        ).strip()

        raise InstallError(
            f"Could not install {dep.label} "
            f"(exit code {result.returncode}).\n{detail}"
        )

    return result


def install_command(
    dep: Dependency,
    osinfo: OSInfo,
) -> str:
    try:
        return " ".join(install_argv(dep, osinfo))
    except InstallError:
        if dep.manual:
            return f"Manual installation: {dep.manual}"

        return "Install manually."


def brew_available(osinfo: OSInfo) -> bool:
    return (
        osinfo.os_name == "macos"
        and shutil.which("brew") is not None
    )

