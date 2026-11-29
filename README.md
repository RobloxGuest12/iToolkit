# iToolkit

**A cross-platform toolkit for managing and working with Apple mobile devices, directly from your terminal.**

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

### 1. Clone the repository

Open your terminal and run:

```bash
git clone https://github.com/RobloxGuest12/iToolkit.git
```

### 2. Open the cloned repository

```bash
cd iToolkit
```

### 3. Run the installation script

```bash
./iToolkit.sh
```

The script handles the installation process and prepares the required dependencies.
Follow any instructions displayed in the terminal.

### 4. Launch iToolkit

After installation, follow the launch instructions provided by the installation script.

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
