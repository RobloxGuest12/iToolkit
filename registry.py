"""Registry of every tool iToolkit offers.

Each feature module stays independent: it owns its own :class:`ToolSpec`(s).
This module only aggregates them (in a stable, menu-friendly order) and maps
tool ids to their entry points.
"""

from __future__ import annotations

import importlib
from typing import Callable

from compatibility import ToolSpec

import downgrade
import jailbreak
import recovery
import restore
import sideload
import trollstore

# Order defines the menu order in the TUI.
SPECS: tuple[ToolSpec, ...] = (
    restore.RESTORE_SPEC,
    restore.UPDATE_SPEC,
    downgrade.TETHERED_SPEC,
    downgrade.OTA_SPEC,
    sideload.SIDELOAD_SPEC,
    jailbreak.PALERA1N_SPEC,
    jailbreak.CHECKRA1N_SPEC,
    sideload.JB_APPS_SPEC,
    recovery.ENTER_RECOVERY_SPEC,
    recovery.DFU_HELPER_SPEC,
    recovery.EXIT_RECOVERY_SPEC,
    trollstore.TROLLSTORE_SPEC,
)

_BY_ID: dict[str, ToolSpec] = {s.id: s for s in SPECS}


def get_spec(tool_id: str) -> ToolSpec | None:
    return _BY_ID.get(tool_id)


def entry_point(spec: ToolSpec) -> Callable:
    module = importlib.import_module(spec.module)
    func = getattr(module, spec.func, None)
    if func is None:
        raise AttributeError(f"{spec.module}.{spec.func} is missing")
    return func


# Parameters each tool needs from the user before it may start.
# type: "file" = local file picker, "text"/"password" = input, "check" = toggle
PARAM_SPECS: dict[str, list[dict]] = {
    "restore": [
        {"name": "ipsw", "label": "IPSW file", "type": "file",
         "filter": ("ipsw",), "required": True},
    ],
    "update": [
        {"name": "ipsw", "label": "IPSW file (signed)", "type": "file",
         "filter": ("ipsw",), "required": True},
    ],
    "tethered_downgrade": [
        {"name": "ipsw", "label": "IPSW file", "type": "file",
         "filter": ("ipsw",), "required": True},
        {"name": "shsh", "label": "SHSH blob", "type": "file",
         "filter": ("shsh", "shsh2", "shsh3"), "required": True},
    ],
    "ota_downgrade": [
        {"name": "shsh", "label": "OTA SHSH2 blob", "type": "file",
         "filter": ("shsh", "shsh2", "shsh3"), "required": True},
        {"name": "ipsw", "label": "IPSW file", "type": "file",
         "filter": ("ipsw",), "required": True},
        {"name": "cellular", "label": "Device has a baseband (cellular)",
         "type": "check", "default": "1"},
    ],
    "sideload": [
        {"name": "ipa", "label": "IPA file", "type": "file",
         "filter": ("ipa",), "required": True},
        {"name": "apple_id", "label": "Apple ID", "type": "text", "required": True},
    ],
    "jailbreak_apps": [
        {"name": "ipa", "label": "Jailbreak IPA", "type": "file",
         "filter": ("ipa",), "required": True},
        {"name": "apple_id", "label": "Apple ID", "type": "text", "required": True},
    ],
    "palera1n": [
        {"name": "variant", "label": "Filesystem", "type": "select",
         "options": [("rootless (recommended)", "rootless"),
                     ("rootful fakefs", "rootful")],
         "default": "rootless"},
    ],
    "checkra1n": [],
    "trollstore": [
        {"name": "app", "label": "System app to replace (default: Tips)",
         "type": "text", "default": "Tips"},
    ],
    "enter_recovery": [],
    "exit_recovery": [],
    "dfu_helper": [],
}


def params_for(tool_id: str) -> list[dict]:
    return list(PARAM_SPECS.get(tool_id, []))
