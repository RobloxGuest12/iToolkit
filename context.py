"""Operation context handed to every feature module.

Feature modules never touch Textual widgets directly — they receive an
:class:`OpContext` whose callbacks are already bound to the UI thread, so they
can be written (and tested) as plain Python.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from device_detector import Device
from os_detector import OSInfo


@dataclass
class OpContext:
    device: Device | None
    osinfo: OSInfo
    tool_id: str
    params: dict = field(default_factory=dict)
    _log: Callable[[str], None] = lambda line: print(line)
    _status: Callable[[str], None] = lambda status: None
    _progress: Callable[[float | None], None] = lambda value: None

    def log(self, line: str) -> None:
        self._log(str(line))

    def status(self, state: str) -> None:
        """state: 'running' | 'done' | 'failed'"""
        self._status(state)

    def progress(self, value: float | None) -> None:
        """0..1 for determinate progress, None for indeterminate activity."""
        self._progress(value)
