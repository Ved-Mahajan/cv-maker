"""Run blocking work (LLM calls, Typst compiles) off the GUI thread."""

from __future__ import annotations

import threading
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

_live: set["Task"] = set()


class _Signals(QObject):
    done = Signal(object)
    error = Signal(str, str)
    progress = Signal(str)


class Task(QRunnable):
    """`fn(progress, cancel)` runs in a pool thread; callbacks run on the GUI thread."""

    def __init__(self, fn: Callable[[Callable[[str], None], threading.Event], Any]) -> None:
        super().__init__()
        self.fn = fn
        self.cancel = threading.Event()
        self.signals = _Signals()
        self.setAutoDelete(False)

    def run(self) -> None:
        try:
            out = self.fn(self.signals.progress.emit, self.cancel)
            if not self.cancel.is_set():
                self.signals.done.emit(out)
        except Exception as e:  # noqa: BLE001 - shown to the user
            from ..llm.client import Cancelled

            if isinstance(e, Cancelled) or self.cancel.is_set():
                self.signals.error.emit("cancelled", "")
            else:
                self.signals.error.emit(str(e) or type(e).__name__, traceback.format_exc())
        finally:
            _live.discard(self)


def start(fn, on_done=None, on_error=None, on_progress=None, pool: QThreadPool | None = None) -> Task:
    task = Task(fn)
    if on_done:
        task.signals.done.connect(on_done)
    if on_error:
        task.signals.error.connect(on_error)
    if on_progress:
        task.signals.progress.connect(on_progress)
    _live.add(task)
    (pool or QThreadPool.globalInstance()).start(task)
    return task
