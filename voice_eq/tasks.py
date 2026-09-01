"""Run blocking audio / Pulse work off the GTK main thread."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from typing import Any, TypeVar

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

T = TypeVar("T")

_Job = tuple[
    Callable[[], Any],
    Callable[[Any], None] | None,
    Callable[[Exception], None] | None,
    bool,
]


class TaskRunner:
    """Single background worker; callbacks always fire on the GTK main loop."""

    def __init__(self) -> None:
        self._queue: queue.Queue[_Job] = queue.Queue()
        self._active = 0
        self._busy_handlers: list[Callable[[bool], None]] = []
        thread = threading.Thread(target=self._loop, name="meetlevel-worker", daemon=True)
        thread.start()

    @property
    def busy(self) -> bool:
        return self._active > 0

    def on_busy_changed(self, handler: Callable[[bool], None]) -> None:
        self._busy_handlers.append(handler)

    def run(
        self,
        fn: Callable[[], T],
        *,
        on_success: Callable[[T], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        block_ui: bool = True,
    ) -> None:
        self._queue.put((fn, on_success, on_error, block_ui))

    def _loop(self) -> None:
        while True:
            fn, on_success, on_error, block_ui = self._queue.get()
            if block_ui:
                GLib.idle_add(self._begin_task)
            try:
                result = fn()
            except Exception as exc:  # noqa: BLE001
                if on_error is not None:
                    GLib.idle_add(self._finish_error, on_error, exc, block_ui)
                elif block_ui:
                    GLib.idle_add(self._finish_task)
            else:
                if on_success is not None:
                    GLib.idle_add(self._finish_success, on_success, result, block_ui)
                elif block_ui:
                    GLib.idle_add(self._finish_task)

    def _begin_task(self) -> bool:
        self._active += 1
        if self._active == 1:
            for handler in self._busy_handlers:
                handler(True)
        return False

    def _finish_task(self) -> bool:
        self._active = max(0, self._active - 1)
        if self._active == 0:
            for handler in self._busy_handlers:
                handler(False)
        return False

    def _finish_success(
        self,
        cb: Callable[[Any], None],
        result: Any,
        block_ui: bool,
    ) -> bool:
        try:
            cb(result)
        finally:
            if block_ui:
                self._finish_task()
        return False

    def _finish_error(
        self,
        cb: Callable[[Exception], None],
        exc: Exception,
        block_ui: bool,
    ) -> bool:
        try:
            cb(exc)
        finally:
            if block_ui:
                self._finish_task()
        return False
