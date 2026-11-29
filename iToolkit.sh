#!/usr/bin/env bash
# ============================================================================
#  iToolkit.sh — installer & launcher for iToolkit
#
#  1. Detects Linux / macOS (and refuses anything else, gracefully)
#  2. Detects CPU architecture
#  3. Checks required system dependencies
#  4. Installs missing ones WITH YOUR PERMISSION (apt/dnf/yum/pacman/zypper/
#     apk/emerge on Linux, Homebrew on macOS)
#  5. Sets up an isolated Python virtual environment
#  6. Launches iToolkit
#
#  Linux and macOS do NOT use the same commands — every path below is chosen
#  per operating system and per package manager.
# ============================================================================
set -uo pipefail

ITK_VERSION="1.0.0"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
REQ_FILE="$SCRIPT_DIR/requirements.txt"
LOG_FILE="${TMPDIR:-/tmp}/itk-install-$$.$RANDOM.log"

# ---------------------------------------------------------------- output ---
if [ -t 1 ]; then
    C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
    C_RED=$'\033[31m'; C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'
    C_CYAN=$'\033[36m'
else
    C_RESET=""; C_BOLD=""; C_DIM=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_CYAN=""
fi

info()  { printf '%s\n' "${C_DIM}==>${C_RESET} $*"; }
ok()    { printf '%s\n' "${C_GREEN}✔${C_RESET} $*"; }
warn()  { printf '%s\n' "${C_YELLOW}!${C_RESET} $*" >&2; }
err()   { printf '%s\n' "${C_RED}✖${C_RESET} $*" >&2; }
die()   { err "$*"; exit 1; }

on_error() {
    err "Something went wrong at line $1 (exit $2)."
    [ -f "$LOG_FILE" ] && err "Install log: $LOG_FILE"
    exit 2
}
trap 'on_error $LINENO $?' ERR

ask_yn() {
    # $1 = question; returns 0 on yes
    local reply
    printf '%s [y/N] ' "$1"
    read -r reply || return 1
    case "$reply" in
        y|Y|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

# --------------------------------------------------------- 1. OS detect ----
OS_NAME="$(uname -s)"
case "$OS_NAME" in
    Darwin)
        OS_KIND="macos"
        OS_VERSION="$(sw_vers -productVersion 2>/dev/null || uname -r)"
        ;;
    Linux)
        OS_KIND="linux"
        if [ -r /etc/os-release ]; then
            # shellcheck disable=SC1091
            . /etc/os-release
            OS_VERSION="${PRETTY_NAME:-$(uname -r)}"
        else
            OS_VERSION="$(uname -r)"
        fi
        ;;
    *)
        err "Unsupported operating system: $OS_NAME"
        err "iToolkit supports Linux and macOS only."
        exit 3
        ;;
esac

# -------------------------------------------------- 2. CPU architecture ----
RAW_ARCH="$(uname -m)"
case "$RAW_ARCH" in
    x86_64|amd64)   ARCH="intel";  ARCH_PKG="x86_64" ;;
    aarch64|arm64)  ARCH="arm";    ARCH_PKG="arm64" ;;
    armv7l|armv6l)  ARCH="arm32";  ARCH_PKG="$RAW_ARCH" ;;
    *)              ARCH="other";  ARCH_PKG="$RAW_ARCH" ;;
esac

printf '\n%s iToolkit %s installer %s\n' "$C_BOLD$C_CYAN" "$ITK_VERSION" "$C_RESET"
info "OS          : $OS_KIND ($OS_VERSION)"
info "Architecture: $RAW_ARCH ($ARCH)"

if [ "$ARCH" = "other" ]; then
    warn "Unrecognized CPU architecture '$RAW_ARCH'."
    warn "Continuing, but some third-party tools may not have builds for it."
fi

# ------------------------------------------------- package manager detect --
PM=""
PM_PATH=""
detect_pm() {
    if [ "$OS_KIND" = "macos" ]; then
        for candidate in /opt/homebrew/bin/brew /usr/local/bin/brew brew; do
            if command -v "$candidate" >/dev/null 2>&1; then
                PM="brew"; PM_PATH="$(command -v "$candidate" 2>/dev/null || echo "$candidate")"
                return 0
            fi
        done
        return 1
    fi
    for candidate in apt-get dnf yum pacman zypper apk emerge; do
        if command -v "$candidate" >/dev/null 2>&1; then
            PM="$candidate"; PM_PATH="$(command -v "$candidate")"
            return 0
        fi
    done
    return 1
}

if detect_pm; then
    info "Package mgr : $PM ($PM_PATH)"
else
    if [ "$OS_KIND" = "macos" ]; then
        warn "Homebrew was not found."
        warn "Install it first:  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
        warn "Then re-run ./iToolkit.sh"
    else
        warn "No supported package manager found (looked for apt/dnf/yum/pacman/zypper/apk/emerge)."
        warn "Install dependencies manually, then re-run ./iToolkit.sh"
    fi
fi

# ---------------------------------------------- 3. dependency catalogue ----
# Each entry: id|label|apt|dnf|pacman|zypper|apk|brew   ("-" = not packaged)
# Not every package exists on every manager; empty means "skip silently".
MISSING_IDS=()
MISSING_LABELS=()
MISSING_PKGS=()

add_missing() { # id label pkg_for_current_pm
    MISSING_IDS+=("$1"); MISSING_LABELS+=("$2"); MISSING_PKGS+=("$3")
}

have() { command -v "$1" >/dev/null 2>&1; }

# -- python3 (>= 3.10) -------------------------------------------------------
PYTHON_OK=0
if have python3; then
    if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
        PYTHON_OK=1
    else
        warn "python3 found but it is older than 3.10 ($(python3 -V 2>&1))"
    fi
fi
if [ "$PYTHON_OK" -eq 0 ]; then
    case "$PM" in
        apt-get) add_missing python "Python 3.10+" "python3 python3-venv python3-pip" ;;
        dnf|yum) add_missing python "Python 3.10+" "python3 python3-pip" ;;
        pacman)  add_missing python "Python 3.10+" "python python-pip" ;;
        zypper)  add_missing python "Python 3.10+" "python3 python3-pip python3-venv" ;;
        apk)     add_missing python "Python 3.10+" "python3 py3-pip" ;;
        emerge)  add_missing python "Python 3.10+" "dev-lang/python" ;;
        brew)    add_missing python "Python 3.10+" "python@3.12" ;;
        *)       add_missing python "Python 3.10+" "-" ;;
    esac
fi

# -- libimobiledevice (normal-mode USB) -------------------------------------
if ! have idevice_id || ! have ideviceinfo; then
    case "$PM" in
        apt-get) add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice-utils usbmuxd" ;;
        dnf|yum) add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice usbmuxd" ;;
        pacman)  add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice usbmuxd" ;;
        zypper)  add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice usbmuxd" ;;
        apk)     add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice usbmuxd" ;;
        emerge)  add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "app-pda/libimobiledevice app-emulation/usbmuxd" ;;
        brew)    add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "libimobiledevice usbmuxd" ;;
        *)       add_missing libimobiledevice "libimobiledevice (USB, normal mode)" "-" ;;
    esac
fi

# -- libirecovery (recovery/DFU mode) ---------------------------------------
if ! have irecovery; then
    case "$PM" in
        apt-get) add_missing libirecovery "libirecovery (recovery/DFU)" "libirecovery-utils libusb-1.0-0" ;;
        dnf|yum) add_missing libirecovery "libirecovery (recovery/DFU)" "libirecovery libusb1" ;;
        pacman)  add_missing libirecovery "libirecovery (recovery/DFU)" "librecovery libusb" ;;
        zypper)  add_missing libirecovery "libirecovery (recovery/DFU)" "libirecovery libusb-1_0-0" ;;
        apk)     add_missing libirecovery "libirecovery (recovery/DFU)" "libirecovery libusb" ;;
        emerge)  add_missing libirecovery "libirecovery (recovery/DFU)" "app-pda/libirecovery sys-libs/libusb" ;;
        brew)    add_missing libirecovery "libirecovery (recovery/DFU)" "libirecovery" ;;
        *)       add_missing libirecovery "libirecovery (recovery/DFU)" "-" ;;
    esac
fi

# -- usbutils: Linux-only (macOS has system_profiler built in) --------------
if [ "$OS_KIND" = "linux" ] && ! have lsusb; then
    case "$PM" in
        apt-get) add_missing usbutils "usbutils (lsusb)" "usbutils" ;;
        dnf|yum) add_missing usbutils "usbutils (lsusb)" "usbutils" ;;
        pacman)  add_missing usbutils "usbutils (lsusb)" "usbutils" ;;
        zypper)  add_missing usbutils "usbutils (lsusb)" "usbutils" ;;
        apk)     add_missing usbutils "usbutils (lsusb)" "usbutils" ;;
        emerge)  add_missing usbutils "usbutils (lsusb)" "sys-apps/usbutils" ;;
        *)       add_missing usbutils "usbutils (lsusb)" "-" ;;
    esac
fi

# -- idevicerestore (restore/update) ----------------------------------------
if ! have idevicerestore; then
    case "$PM" in
        apt-get) add_missing idevicerestore "idevicerestore (restore/update)" "idevicerestore" ;;
        pacman)  add_missing idevicerestore "idevicerestore (restore/update)" "libimobiledevice-git" ;;
        dnf|zypper) add_missing idevicerestore "idevicerestore (restore/update)" "idevicerestore" ;;
        emerge)  add_missing idevicerestore "idevicerestore (restore/update)" "app-pda/idevicerestore" ;;
        brew)    add_missing idevicerestore "idevicerestore (restore/update)" "idevicerestore" ;;
        *)       add_missing idevicerestore "idevicerestore (restore/update)" "-" ;;
    esac
fi

# --------------------------------------------- 4. install (with consent) ---
if [ "${#MISSING_IDS[@]}" -gt 0 ]; then
    printf '\n%sRequired dependencies:%s\n' "$C_BOLD" "$C_RESET"
    for i in "${!MISSING_IDS[@]}"; do
        pkg="${MISSING_PKGS[$i]}"
        if [ "$pkg" = "-" ] || [ -z "$pkg" ]; then
            printf '  %s- %s%s %s(no package for %s — install manually)%s\n' \
                "$C_YELLOW" "${MISSING_LABELS[$i]}" "$C_RESET" "$C_DIM" "$PM" "$C_RESET"
        else
            printf '  %s- %s%s %s→ %s%s\n' "$C_YELLOW" "${MISSING_LABELS[$i]}" \
                "$C_RESET" "$C_DIM" "$pkg" "$C_RESET"
        fi
    done
    printf '\n'

    INSTALLABLE=0
    for pkg in "${MISSING_PKGS[@]}"; do
        if [ -n "$pkg" ] && [ "$pkg" != "-" ]; then INSTALLABLE=1; fi
    done

    if [ "$INSTALLABLE" -eq 1 ] && [ -n "$PM" ]; then
        if ask_yn "Install the missing packages now?"; then
            for i in "${!MISSING_IDS[@]}"; do
                pkg="${MISSING_PKGS[$i]}"
                [ -z "$pkg" ] || [ "$pkg" = "-" ] && continue
                # shellcheck disable=SC2206
                pkgs=($pkg)
                info "Installing ${MISSING_LABELS[$i]} ..."
                case "$PM" in
                    brew)
                        "$PM_PATH" install "${pkgs[@]}" || warn "brew install failed for ${MISSING_LABELS[$i]}"
                        ;;
                    apt-get)
                        if [ "$(id -u)" -eq 0 ]; then
                            DEBIAN_FRONTEND=noninteractive "$PM_PATH" install -y "${pkgs[@]}" \
                                || warn "apt install failed for ${MISSING_LABELS[$i]}"
                        else
                            sudo "$PM_PATH" install -y "${pkgs[@]}" \
                                || warn "sudo apt install failed for ${MISSING_LABELS[$i]}"
                        fi
                        ;;
                    dnf|yum)
                        if [ "$(id -u)" -eq 0 ]; then
                            "$PM_PATH" install -y "${pkgs[@]}" || warn "$PM install failed"
                        else
                            sudo "$PM_PATH" install -y "${pkgs[@]}" || warn "sudo $PM install failed"
                        fi
                        ;;
                    pacman)
                        if [ "$(id -u)" -eq 0 ]; then
                            "$PM_PATH" -S --noconfirm --needed "${pkgs[@]}" || warn "pacman failed"
                        else
                            sudo "$PM_PATH" -S --noconfirm --needed "${pkgs[@]}" || warn "sudo pacman failed"
                        fi
                        ;;
                    zypper)
                        if [ "$(id -u)" -eq 0 ]; then
                            "$PM_PATH" --non-interactive install "${pkgs[@]}" || warn "zypper failed"
                        else
                            sudo "$PM_PATH" --non-interactive install "${pkgs[@]}" || warn "sudo zypper failed"
                        fi
                        ;;
                    apk)
                        if [ "$(id -u)" -eq 0 ]; then
                            "$PM_PATH" add "${pkgs[@]}" || warn "apk failed"
                        else
                            sudo "$PM_PATH" add "${pkgs[@]}" || warn "sudo apk failed"
                        fi
                        ;;
                    emerge)
                        if [ "$(id -u)" -eq 0 ]; then
                            "$PM_PATH" --ask=n "${pkgs[@]}" || warn "emerge failed"
                        else
                            sudo "$PM_PATH" --ask=n "${pkgs[@]}" || warn "sudo emerge failed"
                        fi
                        ;;
                esac
            done
        else
            warn "Skipping package installation."
            warn "iToolkit will still run, but some tools will show as unavailable."
        fi
    elif [ "$INSTALLABLE" -eq 0 ]; then
        warn "Some dependencies have no package for '$PM'."
        warn "iToolkit will run, but the affected tools will be hidden until you"
        warn "install them manually (see the Dependencies menu inside iToolkit)."
    fi
else
    ok "All system dependencies are present."
fi

# ------------------------------------------- 5. Python virtual environment --
setup_venv() {
    if [ ! -x "$VENV_DIR/bin/python" ]; then
        info "Creating virtual environment in $VENV_DIR ..."
        if ! python3 -m venv "$VENV_DIR" >>"$LOG_FILE" 2>&1; then
            # Debian/Ubuntu often split venv into python3-venv
            if [ "$PM" = "apt-get" ] && ask_yn "python3-venv seems missing. Install it now?"; then
                if [ "$(id -u)" -eq 0 ]; then
                    DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv >>"$LOG_FILE" 2>&1
                else
                    sudo apt-get install -y python3-venv >>"$LOG_FILE" 2>&1
                fi
                python3 -m venv "$VENV_DIR" >>"$LOG_FILE" 2>&1 \
                    || die "Could not create a virtual environment. See $LOG_FILE"
            else
                die "Could not create a virtual environment (python3 -m venv failed). See $LOG_FILE"
            fi
        fi
    fi

    if ! "$VENV_DIR/bin/python" -c "import textual" >/dev/null 2>&1; then
        info "Installing Python dependencies (textual) ..."
        "$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip >>"$LOG_FILE" 2>&1 \
            || warn "pip upgrade failed (continuing)"
        if [ -f "$REQ_FILE" ]; then
            "$VENV_DIR/bin/python" -m pip install --quiet -r "$REQ_FILE" >>"$LOG_FILE" 2>&1 \
                || die "pip install failed. See $LOG_FILE"
        else
            "$VENV_DIR/bin/python" -m pip install --quiet textual >>"$LOG_FILE" 2>&1 \
                || die "pip install failed. See $LOG_FILE"
        fi
    fi

    if ! "$VENV_DIR/bin/python" -c "import textual" >/dev/null 2>&1; then
        die "'textual' is still missing after install. See $LOG_FILE"
    fi
    ok "Python environment ready."
}

setup_venv

# ------------------------------------------------------------- 6. launch ---
printf '\n'
ok "Starting iToolkit — press Ctrl+C to stop."
exec "$VENV_DIR/bin/python" "$SCRIPT_DIR/main.py" "$@"
