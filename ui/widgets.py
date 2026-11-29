"""Reusable TUI widgets for iToolkit."""

from __future__ import annotations

from rich.markup import escape

import device_detector
from compatibility import Availability, Status, ToolSpec
from device_detector import Device
from os_detector import OSInfo
from textual.widgets import Label, ListItem, Static


# --------------------------------------------------------------------------
# Device panel
# --------------------------------------------------------------------------

def render_device_panel(device: Device | None, count: int = 0) -> str:
    if device is None:
        body = (
            "[dim]No Apple device detected.[/dim]\n"
            "[dim]Connect an iPhone or iPad via USB.[/dim]\n\n"
            "[dim]Tips: unlock the device and accept the \"Trust this "
            "computer\" prompt.[/dim]"
        )
        return f"[panel-title]DEVICE[/panel-title]\n{body}"

    mode_badge = {
        "normal": "[badge-ok]NORMAL[/badge-ok]",
        "recovery": "[badge-setup]RECOVERY[/badge-setup]",
        "dfu": "[badge-mode]DFU[/badge-mode]",
    }.get(device.mode, f"[badge-setup]{escape(device.mode.upper())}[/badge-setup]")

    rows: list[str] = []
    summary = device.summary
    order = ["Name", "Model", "Hardware ID", "Product type", "iOS/iPadOS",
             "Chip", "ECID", "UDID"]
    for key in order:
        value = summary.get(key, "—")
        if key == "Connection":
            continue
        rows.append(f"[dim]{key:14}[/dim] {escape(str(value))}")

    extra = ""
    if count > 1:
        extra = f"\n[dim]{count} devices connected — showing the primary.[/dim]"

    return (
        f"[panel-title]DEVICE[/panel-title]  {mode_badge}\n"
        + "\n".join(rows)
        + extra
    )


# --------------------------------------------------------------------------
# System panel
# --------------------------------------------------------------------------

def render_system_panel(osinfo: OSInfo, missing_count: int) -> str:
    lines = []
    for key, value in osinfo.summary.items():
        lines.append(f"[dim]{key:14}[/dim] {escape(str(value))}")
    dep_line = (
        "[ok-text]All dependencies installed[/ok-text]"
        if missing_count == 0
        else f"[warn]{missing_count} dependency missing[/warn] — press [bold]d[/bold]"
    )
    return (
        "[panel-title]SYSTEM[/panel-title]\n"
        + "\n".join(lines)
        + f"\n\n{dep_line}"
    )


# --------------------------------------------------------------------------
# Tool list item
# --------------------------------------------------------------------------

class ToolListItem(ListItem):
    """One tool entry in the sidebar list (only compatible tools appear)."""

    def __init__(self, spec: ToolSpec, availability: Availability) -> None:
        super().__init__()
        self.spec = spec
        self.availability = availability

    def compose(self):
        spec, avail = self.spec, self.availability
        if avail.status is Status.USABLE:
            badge = "[badge-ok]READY[/badge-ok]"
        elif avail.status is Status.NEEDS_SETUP:
            missing = ", ".join(avail.missing)
            badge = f"[badge-setup]NEEDS {escape(missing.upper())}[/badge-setup]"
        elif avail.status is Status.NEEDS_MODE:
            mode = (avail.needed_mode or "device mode").upper()
            badge = f"[badge-mode]NEEDS {escape(mode)}[/badge-mode]"
        else:  # NEEDS_DEVICE — compatible with host, waiting for a device
            badge = "[badge-mode]CONNECT DEVICE[/badge-mode]"
        yield Label(f"[tool-name]{escape(spec.name)}[/tool-name]  "
                    f"[dim]{escape(spec.category)}[/dim]  {badge}",
                    classes="tool-title")
        yield Static(f"[tool-desc]{escape(spec.description)}[/tool-desc]",
                     classes="tool-desc")

    @property
    def display_status(self) -> str:
        return {
            Status.USABLE: "ready",
            Status.NEEDS_SETUP: "needs setup",
            Status.NEEDS_MODE: "needs mode change",
            Status.NEEDS_DEVICE: "needs device",
        }.get(self.availability.status, "unavailable")
