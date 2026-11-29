"""iToolkit's Textual application — the main TUI."""

from __future__ import annotations

from rich.markup import escape

import compatibility
import dependency_manager
import device_detector
import registry
from context import OpContext
from device_detector import Device
from os_detector import OSInfo, detect_os
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (Footer, Header, Label, ListView, ProgressBar,
                             RichLog, Static)
from ui.screens import DepsScreen, ToolScreen
from ui.widgets import ToolListItem, render_device_panel, render_system_panel

TOOL_LIST_ID = "tool-list"


class IToolkitApp(App):
    """All-in-one Apple device management TUI."""

    CSS_PATH = "theme.tcss"
    TITLE = "iToolkit"
    SUB_TITLE = "Apple device management"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh devices"),
        ("d", "dependencies", "Dependencies"),
        ("?", "help", "Help"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.osinfo: OSInfo = detect_os()
        self.poller = device_detector.DevicePoller()
        self.poller.on_change(self._record_device_events)
        self._pending_events: list[tuple[list, list]] = []
        self._known: dict[str, Device] = {}
        self._primary: Device | None = None
        self._op_running = False
        self._progress_timer = None
        self._visible_count = 0

    # ------------------------------------------------------------------ UI
    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="app-body"):
            with Vertical(id="side"):
                yield Static(render_device_panel(None),
                             id="device-panel", classes="panel")
                yield Static(render_system_panel(self.osinfo, 0),
                             id="system-panel", classes="panel")
            with Vertical(id="tool-pane"):
                yield Label(
                    "[bold]TOOLS[/bold]  [dim]— only tools compatible with the "
                    "connected device are shown[/dim]"
                )
                yield ListView(id=TOOL_LIST_ID)
                yield Static(
                    "[dim]No tools available right now. Connect a compatible "
                    "device, or press [bold]d[/bold] to install missing "
                    "dependencies.[/dim]",
                    id="tool-empty", classes="hidden")
        yield ProgressBar(id="progress-row", classes="hidden",
                          total=100, show_percentage=False, show_eta=False)
        yield RichLog(id="log", markup=True, highlight=False, wrap=True,
                      max_lines=2000)
        yield Static(self._status_text(), id="status-bar")
        yield Footer()

    def on_mount(self) -> None:
        self._progress_timer = self.set_interval(0.12, self._advance_progress)
        self._progress_timer.pause()

        self.append_log("[bold accent]iToolkit[/bold accent] — cross-platform "
                        "Apple device management")
        self.append_log(f"Host: {self.osinfo.os_friendly} · "
                        f"{self.osinfo.arch} · "
                        f"pm={self.osinfo.package_manager or 'none'}")

        missing = dependency_manager.missing_required()
        if missing:
            names = ", ".join(d.label for d in missing)
            self.append_log(f"[warn]Missing dependencies: {escape(names)}[/warn]")
            self.append_log("[dim]Press [bold]d[/bold] to review/install "
                            "them.[/dim]")
        else:
            self.append_log("[ok]All core dependencies are installed.[/ok]")

        self.append_log("[dim]Waiting for devices… connect via USB, then press "
                        "[bold]r[/bold] to refresh.[/dim]")
        self.set_interval(2.0, self._tick_devices)
        self._tick_devices()
        # Keyboard-first UX: start with the tool list focused.
        self.query_one(f"#{TOOL_LIST_ID}", ListView).focus()

    # ------------------------------------------------------------ helpers
    def append_log(self, line: str) -> None:
        self.query_one("#log", RichLog).write(line)

    def _status_text(self) -> str:
        mode = self._primary.mode.upper() if self._primary else "NO DEVICE"
        return (f" {self.osinfo.os_friendly} · {self.osinfo.arch} · "
                f"device: {mode} · tools: {self._visible_count}/"
                f"{len(registry.SPECS)} · "
                f"[dim]q quit · r refresh · d deps · ? help[/dim]")

    def _refresh_status(self) -> None:
        self.query_one("#status-bar", Static).update(self._status_text())

    def _refresh_panels(self, device_count: int) -> None:
        missing = sum(1 for d in dependency_manager.DEPENDENCIES
                      if not d.installed() and not d.optional)
        self.query_one("#device-panel", Static).update(
            render_device_panel(self._primary, device_count))
        self.query_one("#system-panel", Static).update(
            render_system_panel(self.osinfo, missing))
        self._refresh_status()

    # ------------------------------------------------------- device polling
    def _record_device_events(self, connected, disconnected, _current) -> None:
        """Called from the poller inside the polling worker thread."""
        self._pending_events.append((list(connected), list(disconnected)))

    def _tick_devices(self) -> None:
        self._poll_worker()

    @work(thread=True, exclusive=True, group="device-poll")
    def _poll_worker(self) -> None:
        self._pending_events.clear()
        devices = self.poller.poll_once()
        events = list(self._pending_events)
        self._pending_events.clear()
        self._known = {d.udid: d for d in devices}
        self.call_from_thread(self._apply_devices, devices, events)

    def _apply_devices(self, devices: list[Device],
                       events: list[tuple[list, list]]) -> None:
        rank = {"normal": 0, "recovery": 1, "dfu": 2}
        order = sorted(devices, key=lambda d: rank.get(d.mode, 3))
        self._primary = order[0] if order else None

        changed = bool(events)
        for connected, disconnected in events:
            for dev in disconnected:
                self.append_log(
                    f"[warn]Device disconnected:[/warn] "
                    f"{escape(dev.display_name)} ({dev.mode})")
            for dev in connected:
                self.append_log(
                    f"[ok]Device connected:[/ok] "
                    f"{escape(dev.display_name)} "
                    f"[dim]{escape(dev.product_type or dev.mode)}[/dim]")
            if disconnected and self._op_running:
                self.append_log("[error]⚠ USB disconnect while an operation "
                                "is running — it may have been interrupted."
                                "[/error]")

        self._refresh_panels(len(devices))
        if changed:
            self._rebuild_tool_list()

    # ---------------------------------------------------------- tool list
    def _rebuild_tool_list(self) -> None:
        list_view = self.query_one(f"#{TOOL_LIST_ID}", ListView)
        list_view.clear()

        availabilities = compatibility.evaluate_all(
            registry.SPECS, self.osinfo, self._primary)
        visible = [s for s in registry.SPECS if availabilities[s.id].visible]
        self._visible_count = len(visible)

        empty = self.query_one("#tool-empty", Static)
        if visible:
            empty.add_class("hidden")
            for spec in visible:
                list_view.mount(ToolListItem(spec, availabilities[spec.id]))
            if list_view.index is None:
                list_view.index = 0
        else:
            empty.remove_class("hidden")
        self._refresh_status()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if isinstance(item, ToolListItem):
            self.open_tool(item.spec, item.availability)

    # ----------------------------------------------------------- tool flow
    def open_tool(self, spec, avail) -> None:
        if avail.status is compatibility.Status.NEEDS_DEVICE:
            self.notify("Connect a compatible iPhone or iPad first.",
                        severity="warning")
            return
        if avail.status is compatibility.Status.UNSUPPORTED:
            # Defensive: unsupported tools are never offered.
            self.notify("This tool is not supported for the current setup.",
                        severity="error")
            return
        self.push_screen(
            ToolScreen(spec, avail),
            lambda values: self._tool_params_done(spec, values),
        )

    def _tool_params_done(self, spec, values: dict | None) -> None:
        if values:
            self.start_operation(spec, values)

    def start_operation(self, spec, values: dict) -> None:
        if self._op_running:
            self.notify("An operation is already running.", severity="warning")
            return
        device = self._primary
        self._op_running = True

        self.append_log("")
        self.append_log(f"[bold accent]▶ {escape(spec.name)}[/bold accent] "
                        f"[dim]({escape(spec.id)})[/dim]")

        self._show_progress(True)
        self._run_operation(spec, values, device)

    @work(thread=True, exclusive=True, group="operation")
    def _run_operation(self, spec, values: dict, device: Device | None) -> None:
        def log(line: str) -> None:
            self.call_from_thread(self.append_log, line)

        def status(state: str) -> None:
            self.call_from_thread(self._op_status, state)

        def progress(value: float | None) -> None:
            self.call_from_thread(self._op_progress, value)

        ctx = OpContext(
            device=device,
            osinfo=self.osinfo,
            tool_id=spec.id,
            params=dict(values),
            _log=log,
            _status=status,
            _progress=progress,
        )
        try:
            entry = registry.entry_point(spec)
            entry(ctx)
        except Exception as exc:  # noqa: BLE001 - real errors go to the log
            log(f"[error]Unhandled error: {escape(str(exc))}[/error]")
            status("failed")
        finally:
            self.call_from_thread(self._operation_finished)

    def _operation_finished(self) -> None:
        self._op_running = False
        self._show_progress(False)

    # ------------------------------------------------------------ progress
    def _show_progress(self, visible: bool) -> None:
        bar = self.query_one("#progress-row", ProgressBar)
        if visible:
            bar.remove_class("hidden")
            bar.progress = 0
            self._progress_timer.resume()
        else:
            self._progress_timer.pause()
            bar.add_class("hidden")

    def _advance_progress(self) -> None:
        if not self._op_running:
            return
        bar = self.query_one("#progress-row", ProgressBar)
        bar.progress = (bar.progress + 7) % 100

    def _op_progress(self, value: float | None) -> None:
        if value is None:
            self._progress_timer.resume()
        else:
            self._progress_timer.pause()
            bar = self.query_one("#progress-row", ProgressBar)
            bar.progress = max(0, min(100, int(value * 100)))

    def _op_status(self, state: str) -> None:
        icon = {"running": "● running", "done": "✔ finished",
                "failed": "✖ failed"}.get(state, state)
        color = {"running": "accent", "done": "ok", "failed": "err"}.get(
            state, "dim")
        self.append_log(f"[{color}]— {icon} —[/{color}]")

    # ----------------------------------------------------------- actions
    def action_refresh(self) -> None:
        self.append_log("[dim]Refreshing device list…[/dim]")
        self._tick_devices()

    def action_dependencies(self) -> None:
        def after(_result) -> None:
            self._refresh_panels(len(self._known))
            self._rebuild_tool_list()

        self.push_screen(DepsScreen(), after)

    def action_help(self) -> None:
        self.notify(
            "q quit · r refresh devices · d dependencies · "
            "↑↓ select tool · Enter open · ? this help",
            severity="information", timeout=8)
