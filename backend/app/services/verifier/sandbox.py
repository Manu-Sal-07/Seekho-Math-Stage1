"""Run verification in a separate process with a hard timeout.

SymPy can run for a very long time on a hostile or unlucky input (huge powers, nasty
solves). A thread cannot be killed; a process can. One long-lived worker avoids paying
SymPy's start-up cost on every request, and is killed and replaced if a job overruns.
Memory limits are not available on Windows; the timeout and the parser's input caps are
the protection (on Linux deployment add resource.setrlimit in the worker).
"""

from __future__ import annotations

import multiprocessing as mp
import threading
from collections.abc import Callable
from typing import Any

START_TIMEOUT_S = 60.0


class SandboxTimeout(Exception):
    """The job did not finish in time; the worker was killed and will be restarted."""


class SandboxError(Exception):
    """The job raised inside the worker."""


def _serve(conn, target: Callable[[Any], Any] | None) -> None:
    if target is None:
        from app.services.verifier.engine import verify_job

        target = verify_job
    conn.send(("ready", None))
    while True:
        try:
            msg = conn.recv()
        except EOFError:
            return
        if msg is None:
            return
        try:
            conn.send(("ok", target(msg)))
        except Exception as exc:  # noqa: BLE001 - report anything back to the parent
            conn.send(("err", f"{type(exc).__name__}: {exc}"))


class Sandbox:
    def __init__(self, target: Callable[[Any], Any] | None = None, timeout_s: float = 10.0):
        self._target = target
        self.timeout_s = timeout_s
        self._ctx = mp.get_context("spawn")
        self._lock = threading.Lock()
        self._proc: mp.Process | None = None
        self._conn = None
        self.restarts = 0

    def _start(self) -> None:
        parent, child = self._ctx.Pipe()
        proc = self._ctx.Process(target=_serve, args=(child, self._target), daemon=True)
        proc.start()
        child.close()
        if not parent.poll(START_TIMEOUT_S):
            proc.kill()
            raise SandboxError("worker did not start")
        parent.recv()  # ("ready", None)
        self._proc, self._conn = proc, parent

    def _kill(self) -> None:
        if self._proc is not None:
            self._proc.kill()
            self._proc.join(2)
        if self._conn is not None:
            self._conn.close()
        self._proc = self._conn = None

    def warm(self) -> None:
        with self._lock:
            if self._proc is None or not self._proc.is_alive():
                self._start()

    def run(self, payload: Any, timeout_s: float | None = None) -> Any:
        limit = timeout_s if timeout_s is not None else self.timeout_s
        with self._lock:
            if self._proc is None or not self._proc.is_alive():
                self._start()
            try:
                self._conn.send(payload)
                if not self._conn.poll(limit):
                    self._kill()
                    self.restarts += 1
                    raise SandboxTimeout(f"job took longer than {limit:g}s")
                status, value = self._conn.recv()
            except (EOFError, BrokenPipeError, OSError) as exc:
                self._kill()
                raise SandboxError(f"worker died: {exc}") from exc
        if status == "err":
            raise SandboxError(value)
        return value

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.send(None)
                except OSError:
                    pass
            self._kill()
