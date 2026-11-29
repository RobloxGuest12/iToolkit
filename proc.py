"""Safe subprocess helpers for iToolkit.

All external utilities are executed through this module:

* argument lists only (no shell=True),
* no command strings built from untrusted data,
* timeouts on short-lived queries,
* streaming output for long operations,
* clear, typed errors.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable, Sequence


class ToolMissing(RuntimeError):
    """Raised when a required external executable is not on PATH."""


class CommandFailed(RuntimeError):
    """Raised when a command exits non-zero (short-lived query)."""

    def __init__(self, argv: Sequence[str], returncode: int, stderr: str = ""):
        self.argv = list(argv)
        self.returncode = returncode
        self.stderr = stderr.strip()
        msg = f"`{argv[0]}` exited with code {returncode}"
        if self.stderr:
            msg += f": {self.stderr[:400]}"
        super().__init__(msg)


class CommandTimeout(RuntimeError):
    """Raised when a command exceeds its timeout."""


def which(binary: str) -> str | None:
    """Resolve a binary on PATH (also accepts absolute paths)."""
    if "/" in binary:
        import os

        return binary if os.path.isfile(binary) and os.access(binary, os.X_OK) else None
    return shutil.which(binary)


def require(binary: str) -> str:
    path = which(binary)
    if not path:
        raise ToolMissing(
            f"'{binary}' was not found on PATH. Install it via the Dependencies menu."
        )
    return path


@dataclass
class RunResult:
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def run(
    argv: Sequence[str],
    timeout: float = 30.0,
    check: bool = True,
    input_text: str | None = None,
    env: dict | None = None,
) -> RunResult:
    """Run a short-lived command and capture output."""
    require(argv[0])
    try:
        proc = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_text,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CommandTimeout(f"`{argv[0]}` timed out after {timeout}s") from exc
    except OSError as exc:
        raise RuntimeError(f"failed to execute {argv[0]}: {exc}") from exc

    result = RunResult(list(argv), proc.returncode, proc.stdout or "", proc.stderr or "")
    if check and not result.ok:
        raise CommandFailed(argv, proc.returncode, result.stderr or result.stdout)
    return result


def stream(
    argv: Sequence[str],
    on_line: Callable[[str], None],
    *,
    timeout: float | None = None,
    on_exit: Callable[[int], None] | None = None,
) -> int:
    """Run a long operation, forwarding each output line to ``on_line``.

    Blocks the calling thread; run it from a worker thread. stdout and stderr
    are merged so the log reads chronologically.
    """
    require(argv[0])
    proc = subprocess.Popen(
        list(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        bufsize=1,
        errors="replace",
    )
    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            if line:
                on_line(line)
        returncode = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        on_line(f"[error] {argv[0]} timed out after {timeout}s")
        returncode = -1
    finally:
        if proc.poll() is None:
            proc.kill()
    if on_exit is not None:
        on_exit(returncode)
    return returncode


def pretty_argv(argv: Sequence[str]) -> str:
    return " ".join(str(a) for a in argv)
