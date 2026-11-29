# iToolkit

**All-in-one Apple device management toolkit for Linux and macOS** — a polished
terminal UI (TUI) built with Python and [Textual](https://textual.textualize.io).

```
./iToolkit.sh
```

## Features

| Tool | What it does | Requirements |
|------|--------------|--------------|
| **Restore** | Untethered restore with `idevicerestore` (signed IPSW) | idevicerestore |
| **Update** | Untethered update to a signed iOS version | idevicerestore |
| **Tethered Downgrade** | `turdusra1n` + `turdus_m3rula` (A9/A10-class checkm8 devices, DFU) | turdusra1n, turdus_m3rula |
| **OTA Downgrade** | `futurerestore` with saved OTA SHSH2 blobs | futurerestore |
| **IPA Sideloading** | Sign & install IPAs with PlumeSign (Apple ID) | plumesign |
| **Jailbreak** | `palera1n` (A8–A11, iOS 15+) and `checkra1n` (A7–A11, iOS 12–14) | palera1n / checkra1n |
| **Jailbreak Apps** | Sideload standalone jailbreak helpers (loader apps, …) | plumesign |
| **Recovery Mode** | Enter / exit Recovery Mode | libimobiledevice / libirecovery |
| **DFU Helper** | Guided DFU sequence for your exact device + live USB detection | (none) |
| **TrollStore** | Install TrollStore via TrollRestore (iOS 15.2 – 16.6.1, 16.7 RC, 17.0) | TrollRestore |

iToolkit **does not bundle or download any third-party binaries**. Tools whose
dependencies are missing are shown as *needs setup* with install instructions;
tools that are incompatible with your host OS or connected device are **never
displayed at all**.

## Device support

Connected devices are detected automatically (normal, Recovery and DFU mode)
and refreshed on connect/disconnect:

- **Name** – the device's own name
- **Model** – marketing name (e.g. *iPad (4th gen, Global)*)
- **Hardware identifier** – board config (e.g. `p103ap`)
- **iOS/iPadOS version**
- **Connection mode** – NORMAL / RECOVERY / DFU
- Chip, ECID, UDID, checkm8 capability

The tool list is filtered live: an iPhone 6s (checkm8, A9) offers
palera1n/checkra1n/tethered downgrade, while a modern iPhone only gets
restore/update/sideload/TrollStore-class tools that actually apply to it.

## Platform support

| | Linux | macOS |
|---|---|---|
| Package managers | apt, dnf, yum, pacman, zypper, apk, emerge | Homebrew |
| Architectures | x86_64, arm64 (arm32 best-effort) | Intel, Apple Silicon |
| Dependencies | libimobiledevice, libirecovery, usbutils, idevicerestore | same via `brew` |

The installer (`iToolkit.sh`) detects the OS, architecture and package
manager, lists what is missing, and **asks before installing anything**
(`sudo` is only invoked after consent; passwords are never echoed or logged).

## Quick start

```bash
./iToolkit.sh            # install deps (with permission) + launch
./iToolkit.sh --check    # headless diagnostics: host, deps, devices, tools
./iToolkit.sh --version
```

Manual launch (after `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`):

```bash
.venv/bin/python main.py
```

### Key bindings

`↑↓` select tool · `Enter` open · `r` refresh devices · `d` dependencies ·
`?` help · `q` quit

## Architecture

```
iToolkit/
├── main.py               # entry point + headless diagnostics
├── iToolkit.sh           # cross-platform installer/launcher
├── os_detector.py        # OS, arch, package manager, privileges
├── dependency_manager.py # dependency catalogue, safe installs (sudo -S stdin)
├── device_detector.py    # USB detection: normal / recovery / DFU + hotplug
├── device_db.py          # Apple model database (name, chip, iOS range, checkm8)
├── compatibility.py      # the compatibility engine (never shows unsupported tools)
├── registry.py           # tool specs + parameter definitions
├── context.py            # OpContext handed to feature modules
├── proc.py               # safe subprocess helpers (argv lists, streaming)
├── restore.py            # Restore / Update
├── downgrade.py          # Tethered + OTA downgrade
├── sideload.py           # IPA sideloading + jailbreak apps (IPA validation)
├── jailbreak.py          # palera1n / checkra1n
├── recovery.py           # Recovery mode + DFU helper
├── trollstore.py         # TrollStore via TrollRestore
└── ui/                   # Textual TUI (app, widgets, screens, theme)
```

Every feature module is independent: it owns its `ToolSpec`, its compatibility
rules and its `run_*` entry point, and communicates only through `OpContext`
(log / status / progress callbacks) — so features can be developed and tested
individually.

## Safety rules built into the code

- Never display unsupported tools (hidden by the compatibility engine).
- Never pretend a feature works: every operation runs a real subprocess and
  reports its **actual** exit code and output.
- Verify device + OS compatibility *before* any operation.
- Warn (with explicit confirmation) before anything that erases device data.
- Handle USB disconnections: the log flags a disconnect during a running op.
- Safe subprocess execution: argument lists only, no `shell=True`, timeouts on
  queries, passwords only on stdin.
- Never download or execute unverified binaries — only well-known system
  packages via your package manager; firmware metadata (ipsw.me JSON) is read-only.

## License

MIT
