![Banner Image](https://u.cubeupload.com/Roblox_Guest12/playstorefeaturegrap.png)
<h3 align="center">A cross-platform toolkit for managing and working with Apple mobile devices, directly from your terminal.</h3>

> [!CAUTION]
> **Beta Software:** This project is currently in active beta. Expect breaking changes, bugs, and incomplete features.
> 

iToolkit is a Python-based Terminal User Interface (TUI) application designed for Linux and macOS. It combines an interactive interface, device detection, compatibility checking, and various device-management tools in one place.

Built with [Textual](https://textual.textualize.io/), iToolkit supports mouse interaction, keyboard navigation, and customizable terminal styling through TCSS.

## Features

- **Cross-platform support** — Designed for Linux and macOS.
- **Interactive TUI** — A terminal interface powered by Textual.
- **Mouse support** — Navigate and interact with the interface using your mouse.
- **Keyboard navigation** — Use your keyboard to control the application.
- **TCSS styling** — A customized interface using Textual CSS.
- **Automatic OS detection** — Detects whether the host system is Linux or macOS.
- **Device detection** — Detects connected compatible Apple devices.
- **Device database** — Identifies supported device models using their hardware identifiers.
- **Compatibility checking** — Evaluates tool compatibility with the connected device and its software version.
- **Dependency management** — Checks required dependencies and provides installation guidance.
- **Tool availability indicators** — Displays whether a tool is ready, needs setup, or requires a connected device.
- **Multiple device utilities** — Includes device-related tools such as:
  - Palera1n
  - TrollStore
  - Recovery utilities
  - Restore utilities
  - Sideloading utilities
  - Device information and detection

*Tool availability and compatibility depend on the device, operating system, software version, and required dependencies.*

## Requirements

### Host computer

- A Linux or macOS computer.
- A compatible terminal emulator.
- Git.
- Python 3.
- An internet connection for cloning the repository and obtaining dependencies.

### Python environment

iToolkit uses Python and the Textual framework.

Its installation script is responsible for preparing the required environment and dependencies.

### Permissions

Some device-management operations may require administrator privileges or additional system permissions.

Only use tools on devices you own or are authorized to manage.

## Computer Compatibility

| Operating System | Compatibility |
|---|---|
| Ubuntu | Supported |
| Debian | Supported |
| Linux Mint | Supported |
| Fedora | Supported |
| Arch Linux | Supported |
| Other Linux distributions | Depends on dependency availability |
| macOS Intel | Supported |
| macOS Apple Silicon | Supported |
| Windows | Not Supported, Read Guide for Windows User below |

**Note:** Linux distributions and macOS versions may have different dependency requirements.

For Windows Users:
We'll run Ubuntu Live USB, You will need a Flash Drive
1. Obtain Ubuntu ISO file from [This Link](https://releases.ubuntu.com/26.04.1/ubuntu-26.04.1-desktop-amd64.iso) (Official Ubuntu Release Website)
2. Get balenaEtcher for Windows from [Official balenaEtcher Website](https://github.com/balena-io/etcher/releases/download/v2.1.9/balenaEtcher-2.1.9.Setup.exe)
3. Open balenaEtcher, Select your Flash Drive, Select your Ubuntu ISO file, Then click "Flash"
4. Wait for it to Flash and Validate
5. Reboot your PC while Spamming the Boot menu keys, It depends on your PC, you can look it up at [This Website](https://www.disk-image.com/faq-bootmenu.htm)
6. Select your Flash Drive with Arrow Keys
7. Wait for Ubuntu to boot, if you enter GRUB menu, choose "Try or Install Ubuntu"
8. Install the Requirements and Follow the normal Linux Installation Steps

## Mobile Device Compatibility

iToolkit is designed to interact with compatible Apple mobile devices connected to a supported host computer.

| Device Family | Compatibility |
|---|---|
| iPhone | Supported device family |
| iPad | Supported device family |
| iPod touch | Not Supported |

### Compatibility information

Actual tool compatibility depends on:

- Device model.
- Hardware identifier.
- iOS or iPadOS version.
- Build number, when relevant.
- Required dependencies.
- Supported connection and device modes.

Not every tool supports every device or software version.
iToolkit checks compatibility before making tools available.

## Installation

### Installing Newest Version (Recommended)

#### 1. Clone the repository

Open your terminal and run:

```bash
git clone https://github.com/RobloxGuest12/iToolkit.git
```

#### 2. Open the cloned repository

```bash
cd iToolkit
```

#### 3. Run the installation script

```bash
./iToolkit.sh
```

The script handles the installation process and prepares the required dependencies.
Follow any instructions displayed in the terminal.

### Installing Legacy Versions
Just download it from the Release page

## Installing Dependencies

iToolkit does not bundle third-party utilities. You must install its external dependencies manually before using features that require them.

### 1. System Dependencies

Install the following dependencies using your Linux package manager or Homebrew on macOS.

| Dependency | Purpose |
|---|---|
| Python 3.10+ | Runs iToolkit |
| libimobiledevice | Communicates with connected Apple devices |
| libirecovery | Recovery and DFU communication |
| libusb | USB access for device utilities |
| usbmuxd | USB device communication service |
| usbutils | Provides `lsusb` (Linux only) |

**Debian / Ubuntu / Linux Mint:**

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip \
    libimobiledevice-utils usbmuxd \
    libirecovery-utils libusb-1.0-0 usbutils
```

**macOS (Homebrew):**

```bash
brew install python libimobiledevice libirecovery \
    libusb usbmuxd
```

### 2. Python Dependencies

iToolkit uses Textual for its terminal interface.

The `iToolkit.sh` launcher automatically creates a virtual environment and installs the Python requirements from `requirements.txt`.

You can also install them manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Third-Party Utilities

iToolkit does not automatically download or bundle these utilities. You must download them separately and place them in their corresponding directories inside `bin/`.

Download the appropriate version for your operating system and CPU architecture.

| Utility | Download / Instructions |
|---|---|
| palera1n | [Official Releases](https://github.com/palera1n/palera1n/releases) |
| checkra1n | [Official Downloads](https://checkra.in/releases/#all-downloads) |
| FutureRestore | [GitHub Actions](https://github.com/futurerestore/futurerestore/actions). The executable goes directly inside `bin/`, not in a subdirectory. `linux_fix.sh` is optional. |
| idevicerestore | [GitHub Repository](https://github.com/libimobiledevice/idevicerestore). Clone the repository using `git`, then run `./autogen.sh` to generate the build configuration before compiling it with `make`. The GitHub Releases page contains outdated versions, so build from source instead. |
| PlumeSign | [v2.7.2 Release](https://github.com/claration/impactor/releases/tag/v2.7.2). Version 2.7.3 only provides an AppImage file. |
| turdusra1n / turdus_merula | [Official Releases](https://sep.lol/releases/) |
| TrollRestore | [Official Releases](https://github.com/JJTech0130/TrollRestore/releases). Version 1.0.0 was the only version released. Its Python script is named `trollstore.py`; keep its dedicated virtual environment inside its directory. |

### 4. Directory Structure

Your `bin/` directory should follow this structure:

```text
iToolkit/
└── bin/
    ├── checkra1n/
    │   └── checkra1n
    ├── futurerestore
    ├── idevicerestore/
    │   └── src/
    │       └── idevicerestore
    ├── palera1n/
    │   └── bin/
    │       └── palera1n
    ├── plumesign/
    │   └── plumesign
    ├── turdus/
    │   ├── bin/
    │   │   ├── turdusra1n
    │   │   └── turdus_merula
    │   ├── block/
    │   ├── image4/
    │   ├── hash.txt
    │   └── ...
    └── TrollRestore/
        ├── trollstore.py
        ├── requirements.txt
        ├── sparserestore/
        └── venv/
```

**Note:** Some tools contain additional files and directories that must remain alongside their executables.

### 5. Executable Permissions

On Linux and macOS, make sure the downloaded standalone executables have permission to run.

For example:

```bash
chmod +x bin/checkra1n/checkra1n
chmod +x bin/futurerestore
chmod +x bin/idevicerestore/src/idevicerestore
chmod +x bin/palera1n/bin/palera1n
chmod +x bin/plumesign/plumesign
chmod +x bin/turdus/bin/turdusra1n
chmod +x bin/turdus/bin/turdus_merula
```

The TrollRestore Python script is launched using its dedicated virtual environment's Python interpreter, so it does not need to be executable.

Once everything is in place, iToolkit can detect the available utilities automatically.
```

**Note:** Some utilities are platform-specific or have limited device compatibility. Installing a dependency does not guarantee that every feature will work with every device.

## Usage

iToolkit provides an interactive terminal interface.

You can navigate using:

- **Mouse:** Click interface elements and select tools.
- **Keyboard:** Navigate and interact using keyboard controls.

Available tools are displayed according to device compatibility and dependency availability.

## Disclaimer

iToolkit is an independent open-source project. It is not affiliated with, endorsed by, or officially associated with Apple Inc.
Use device-management tools responsibly. You are responsible for ensuring that you have authorization to manage the devices you use with iToolkit.

---

**iToolkit — Device management, directly from your terminal.**
