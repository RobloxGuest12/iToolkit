"""Modal screens: tool parameters, confirmations, file picker, dependencies."""

from __future__ import annotations

import os
from typing import Callable

import dependency_manager
from compatibility import Status
from os_detector import OSInfo
from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (Button, Checkbox, Input, Label, ListItem, ListView,
                             Static)

# --------------------------------------------------------------------------
# Confirmation (dangerous / data-erasing operations)
# --------------------------------------------------------------------------


class ConfirmScreen(ModalScreen[bool]):
    def __init__(self, title: str, message: str,
                 confirm_label: str = "Continue") -> None:
        super().__init__()
        self._title = title
        self._message = message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal"):
            yield Label(f"[modal-title]{self._title}[/modal-title]")
            yield Static(self._message, classes="warn-text")
            with Horizontal(classes="row"):
                yield Button(self._confirm_label, id="confirm", variant="error")
                yield Button("Cancel", id="cancel", variant="default")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm")

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(False)


# --------------------------------------------------------------------------
# Password prompt (sudo; passed to stdin, never logged)
# --------------------------------------------------------------------------


class PasswordScreen(ModalScreen[str | None]):
    def __init__(self, reason: str) -> None:
        super().__init__()
        self._reason = reason

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal"):
            yield Label("[modal-title]Administrator password required[/modal-title]")
            yield Static(self._reason, classes="dim")
            yield Input(placeholder="sudo password", id="pw", password=True)
            with Horizontal(classes="row"):
                yield Button("Authenticate", id="ok", variant="primary")
                yield Button("Cancel", id="cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            self.dismiss(self.query_one("#pw", Input).value)
        else:
            self.dismiss(None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)
        elif event.key == "enter":
            self.dismiss(self.query_one("#pw", Input).value)


# --------------------------------------------------------------------------
# File picker (filtered)
# --------------------------------------------------------------------------


class FileItem(ListItem):
    def __init__(self, label: str, path: str, is_dir: bool) -> None:
        super().__init__()
        self.path = path
        self.is_dir = is_dir
        self._label = label

    def compose(self) -> ComposeResult:
        yield Label(self._label)


class FilePickerScreen(ModalScreen[str | None]):
    def __init__(self, start_dir: str | None = None,
                 suffixes: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.suffixes = tuple(s.lower() for s in suffixes)
        home = os.path.expanduser("~")
        start = start_dir if start_dir and os.path.isdir(start_dir) else home
        self.cwd = start
        self._start_dir = start

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal"):
            yield Label("[modal-title]Select a file[/modal-title]")
            if self.suffixes:
                yield Static(f"[dim]Only .{', .'.join(self.suffixes)} files are "
                             f"shown[/dim]")
            yield Label(self.cwd, classes="path-label", id="path")
            with VerticalScroll(id="file-list"):
                yield ListView(id="files")
            with Horizontal(classes="row"):
                yield Button("Up one folder", id="up")
                yield Button("Cancel", id="cancel")

    def on_mount(self) -> None:
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.query_one("#path", Label).update(self.cwd)
        list_view = self.query_one("#files", ListView)
        list_view.clear()
        entries: list[tuple[str, str, bool]] = []
        try:
            with os.scandir(self.cwd) as it:
                for entry in it:
                    if entry.name.startswith("."):
                        continue
                    if entry.is_dir():
                        entries.append((f"📁 {entry.name}/", entry.path, True))
                    elif self._matches(entry.name):
                        entries.append((f"📄 {entry.name}", entry.path, False))
        except PermissionError:
            entries = [("⚠ Permission denied", "", False)]
        entries.sort(key=lambda e: (not e[2], e[0].lower()))
        for label, path, is_dir in entries:
            list_view.mount(FileItem(label, path, is_dir))

    def _matches(self, name: str) -> bool:
        if not self.suffixes:
            return True
        low = name.lower()
        return any(low.endswith("." + s) for s in self.suffixes)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if not isinstance(item, FileItem) or not item.path:
            return
        if item.is_dir:
            self.cwd = item.path
            self._refresh_list()
        else:
            self.dismiss(item.path)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
        elif event.button.id == "up":
            self._go_up()

    def _go_up(self) -> None:
        parent = os.path.dirname(self.cwd.rstrip("/")) or "/"
        if parent != self.cwd:
            self.cwd = parent
            self._refresh_list()

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)
        elif event.key == "backspace":
            self._go_up()


# --------------------------------------------------------------------------
# Tool parameter form
# --------------------------------------------------------------------------


class ToolScreen(ModalScreen[dict | None]):
    """Shows tool details, collects parameters, confirms dangerous ops."""

    def __init__(self, spec, availability) -> None:
        super().__init__()
        self.spec = spec
        self.availability = availability

    def compose(self) -> ComposeResult:
        from registry import params_for

        with Vertical(classes="modal"):
            yield Label(f"[modal-title]{self.spec.name}[/modal-title]")
            yield Static(f"[dim]{self.spec.category}[/dim]  {self.spec.description}")
            if self.spec.erases_data:
                yield Static(
                    "[warn-text]⚠ This operation ERASES all data on the device. "
                    "A backup is strongly recommended.[/warn-text]",
                    classes="row",
                )
            if self.availability.status is Status.NEEDS_SETUP:
                yield Static(
                    "[warn-text]Missing: "
                    + ", ".join(self.availability.missing)
                    + " — install them from the Dependencies menu first.[/warn-text]",
                    classes="row",
                )
            for hint in self.availability.hints:
                yield Static(f"[dim]{hint}[/dim]")
            for reason in self.availability.reasons:
                yield Static(f"[err-text]{reason}[/err-text]")

            params = params_for(self.spec.id)
            if params:
                with VerticalScroll(classes="row"):
                    for p in params:
                        yield from self._param_widgets(p)

            with Horizontal(classes="row"):
                yield Button(
                    "Start", id="start",
                    variant="error" if self.spec.erases_data else "primary",
                    disabled=self.availability.status is not Status.USABLE,
                )
                yield Button("Cancel", id="cancel")
            if self.availability.status is Status.NEEDS_MODE:
                yield Static(
                    "[dim]Start is disabled until the device is in the "
                    "required mode.[/dim]",
                    classes="row",
                )

    # -- widget builders ---------------------------------------------------
    def _param_widgets(self, p: dict):
        ptype = p["type"]
        pid = f"param_{p['name']}"
        yield Label(f"[dim]{p['label']}[/dim]")
        if ptype == "file":
            with Horizontal():
                yield Input(value=p.get("default", ""), placeholder="path…",
                            id=pid)
                yield Button("Browse…", id=f"{pid}_browse", classes="small")
        elif ptype == "check":
            yield Checkbox(p["label"], value=p.get("default") == "1", id=pid)
        elif ptype == "select":
            from textual.widgets import Select

            options = [(label, value) for label, value in p["options"]]
            yield Select(options, value=p.get("default"), id=pid, allow_blank=False)
        else:
            yield Input(value=p.get("default", ""),
                        placeholder=p.get("placeholder", ""),
                        password=(ptype == "password"), id=pid)

    # -- interactions ------------------------------------------------------
    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "cancel":
            self.dismiss(None)
            return
        if bid and bid.endswith("_browse"):
            self._browse(bid[:-len("_browse")])
            return
        if bid == "start":
            self._start()

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)

    def _browse(self, input_id: str) -> None:
        from registry import params_for

        params = {p["name"]: p for p in params_for(self.spec.id)}
        name = input_id.replace("param_", "")
        spec = params.get(name, {})
        suffixes = tuple(spec.get("filter", ()))

        def set_path(path: str | None) -> None:
            if path:
                self.query_one(f"#{input_id}", Input).value = path

        self.app.push_screen(FilePickerScreen(suffixes=suffixes), set_path)

    def _start(self) -> None:
        from registry import params_for

        values: dict[str, str] = {}
        for p in params_for(self.spec.id):
            pid = f"param_{p['name']}"
            if p["type"] == "check":
                values[p["name"]] = "1" if self.query_one(f"#{pid}", Checkbox).value else "0"
            elif p["type"] == "select":
                values[p["name"]] = str(self.query_one(f"#{pid}").value)
            else:
                values[p["name"]] = self.query_one(f"#{pid}", Input).value.strip()

            if p.get("required") and not values[p["name"]]:
                self.notify(f"'{p['label']}' is required.", severity="error")
                return
            if p["type"] == "file" and values[p["name"]] \
                    and not os.path.isfile(values[p["name"]]):
                self.notify(f"File not found: {values[p['name']]}",
                            severity="error")
                return

        if self.spec.erases_data:
            def after(confirm: bool) -> None:
                if confirm:
                    self.dismiss(values)

            self.app.push_screen(
                ConfirmScreen(
                    f"Confirm: {self.spec.name}",
                    "The connected device will be REFLASHED and ALL DATA ON IT "
                    "WILL BE DELETED.\n\n"
                    "Make sure you have a backup before continuing.\n"
                    "Do you want to proceed?",
                    confirm_label="Yes — erase and continue",
                ),
                after,
            )
        else:
            self.dismiss(values)


# --------------------------------------------------------------------------
# Dependencies manager screen
# --------------------------------------------------------------------------


class DepsScreen(ModalScreen[None]):
    def compose(self) -> ComposeResult:
        osinfo: OSInfo = self.app.osinfo
        with Vertical(classes="modal"):
            yield Label("[modal-title]Dependencies[/modal-title]")
            yield Static(
                "[dim]Packages are installed with your permission using "
                f"{osinfo.package_manager or 'no detected package manager'}. "
                "Manual commands are shown when automatic install is not "
                "possible.[/dim]"
            )
            with VerticalScroll(classes="row", id="deps-scroll"):
                for dep in dependency_manager.DEPENDENCIES:
                    yield self._row_widget(dep, osinfo)
            with Horizontal(classes="row"):
                yield Button("Close", id="close", variant="primary")

    def _row_children(self, dep, osinfo: OSInfo) -> list:
        installed = dep.installed()
        status = ("[dep-status-ok]✔ installed[/dep-status-ok]" if installed
                  else "[dep-status-missing]✖ missing[/dep-status-missing]")
        children = [
            Label(f"[bold]{dep.label}[/bold]  {status}  "
                  f"[dim]{dep.description}[/dim]")
        ]
        if not installed:
            if dep.can_install(osinfo):
                children.append(
                    Button("Install", id=f"install_{dep.id}", variant="primary")
                )
            else:
                children.append(
                    Label(f"[dim]{dependency_manager.install_command(dep, osinfo)}"
                          f"[/dim]")
                )
        return children

    def _row_widget(self, dep, osinfo: OSInfo) -> Horizontal:
        return Horizontal(*self._row_children(dep, osinfo),
                          classes="deps-row", id=f"dep_{dep.id}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close":
            self.dismiss(None)
            return
        if bid := (event.button.id or ""):
            if bid.startswith("install_"):
                dep = dependency_manager.get(bid[len("install_"):])
                if dep is None:
                    return
                self._ask_permission(dep)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)

    # -- install flow ------------------------------------------------------
    def _ask_permission(self, dep) -> None:
        osinfo: OSInfo = self.app.osinfo
        needs_sudo = (not osinfo.is_root) and osinfo.package_manager != "brew"
        cmd = dependency_manager.install_command(dep, osinfo)

        def after(confirm: bool) -> None:
            if not confirm:
                return
            if needs_sudo and osinfo.has_sudo:
                def after_pw(pw: str | None) -> None:
                    if pw is None:
                        return
                    self._install(dep, pw)

                self.app.push_screen(
                    PasswordScreen(f"Install '{dep.label}' via: {cmd}"),
                    after_pw,
                )
            else:
                self._install(dep, None)

        self.app.push_screen(
            ConfirmScreen(
                "Install dependency",
                f"iToolkit wants to install:\n\n  [bold]{dep.label}[/bold]\n"
                f"  [dim]{cmd}[/dim]\n\nAllow this?",
                confirm_label="Install",
            ),
            after,
        )

    @work(thread=True, exclusive=True, group="install")
    def _install(self, dep, password: str | None) -> None:
        osinfo: OSInfo = self.app.osinfo

        def log(line: str) -> None:
            self.app.call_from_thread(self.app.append_log, line)

        log(f"[dim]Installing {dep.label} …[/dim]")
        try:
            dependency_manager.install(dep, osinfo, log, password=password)
            log(f"[ok] {dep.label} installed.")
        except dependency_manager.InstallError as exc:
            log(f"[error] {exc}")
        except Exception as exc:  # noqa: BLE001 - surfaced verbatim
            log(f"[error] Install failed: {exc}")
        finally:
            self.app.call_from_thread(self._refresh_row, dep.id)

    def _refresh_row(self, dep_id: str) -> None:
        dep = dependency_manager.get(dep_id)
        if dep is None:
            return
        try:
            row = self.query_one(f"#dep_{dep_id}", Horizontal)
        except Exception:
            return
        row.remove_children()
        row.mount(*self._row_children(dep, self.app.osinfo))
