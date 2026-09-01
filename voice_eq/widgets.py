"""GTK4 drawing widgets: live spectrum and dual-handle output range selector.

Custom widgets render via Gtk.Widget.do_snapshot + Gsk instead of
Gtk.DrawingArea.set_draw_func, because PyGObject on Ubuntu cannot pass
cairo.Context into Python draw callbacks (TypeError at runtime).
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
from gi.repository import Gdk, Gsk, Graphene, Gtk, Pango  # noqa: E402

from .range_map import (
    SCALE_MAX_DB,
    SCALE_MIN_DB,
    clamp_range,
    shift_range,
)


def _rgb(r: float, g: float, b: float, a: float = 1.0) -> Gdk.RGBA:
    color = Gdk.RGBA()
    color.red = r
    color.green = g
    color.blue = b
    color.alpha = a
    return color


def _hex(value: str, a: float = 1.0) -> Gdk.RGBA:
    color = Gdk.RGBA()
    color.parse(value)
    color.alpha = a
    return color


def _rect(x: float, y: float, w: float, h: float) -> Graphene.Rect:
    return Graphene.Rect().init(x, y, w, h)


def _fill_rect(
    snapshot: Gsk.Snapshot,
    x: float,
    y: float,
    w: float,
    h: float,
    color: Gdk.RGBA,
) -> None:
    if w <= 0 or h <= 0:
        return
    snapshot.append_color(color, _rect(x, y, w, h))


def _rounded_fill(
    snapshot: Gsk.Snapshot,
    x: float,
    y: float,
    w: float,
    h: float,
    _radius: float,
    color: Gdk.RGBA,
) -> None:
    _fill_rect(snapshot, x, y, w, h, color)


def _text(
    snapshot: Gsk.Snapshot,
    widget: Gtk.Widget,
    text: str,
    x: float,
    y: float,
    *,
    size: int = 10,
    color: Gdk.RGBA,
) -> None:
    layout = Pango.Layout.new(widget.get_pango_context())
    layout.set_text(text, -1)
    layout.set_font_description(Pango.FontDescription.from_string(f"Sans {size}"))
    snapshot.save()
    snapshot.translate(Graphene.Point().init(x, y))
    snapshot.append_layout(layout, color)
    snapshot.restore()


class _Hit(Enum):
    NONE = 0
    LOW = 1
    HIGH = 2
    MID = 3


class SpectrumView(Gtk.Widget):
    def __init__(self, *, color: tuple[float, float, float] = (0.36, 0.72, 0.93)) -> None:
        super().__init__()
        self._color = color
        self._mags: list[float] = [-90.0] * 40
        self.set_hexpand(True)
        self.set_vexpand(False)
        self.set_size_request(-1, 72)

    def set_magnitudes(self, mags: list[float]) -> None:
        self._mags = mags or self._mags
        self.queue_draw()

    def clear(self) -> None:
        self._mags = [-90.0] * len(self._mags)
        self.queue_draw()

    def do_snapshot(self, snapshot: Gsk.Snapshot) -> None:
        width = self.get_width()
        height = self.get_height()
        if width < 2 or height < 2:
            return

        _rounded_fill(snapshot, 0, 0, width, height, 8, _rgb(0.10, 0.12, 0.16))

        n = max(1, len(self._mags))
        gap = 2.0
        bar_w = max(1.0, (width - gap * (n + 1)) / n)
        r, g, b = self._color
        for i, mag in enumerate(self._mags):
            t = (mag + 90.0) / 90.0
            t = max(0.04, min(1.0, t))
            t = t**1.1
            bar_h = t * (height - 8)
            x = gap + i * (bar_w + gap)
            y = height - 4 - bar_h
            _rounded_fill(
                snapshot,
                x,
                y,
                bar_w,
                bar_h,
                min(bar_w / 2, 2),
                _rgb(r, g, b, 0.25 + 0.55 * t),
            )


class RangeSelector(Gtk.Widget):
    """Horizontal loudness window: drag edges to resize, drag middle to shift."""

    HEIGHT = 52
    PAD_X = 18
    TRACK_H = 4
    HANDLE_W = 7
    HANDLE_H = 16

    def __init__(
        self,
        floor_db: float,
        ceil_db: float,
        on_change: Callable[[float, float], None],
        on_commit: Callable[[float, float], None],
    ) -> None:
        super().__init__()
        self._floor, self._ceil = clamp_range(floor_db, ceil_db)
        self._on_change = on_change
        self._on_commit = on_commit
        self._hit = _Hit.NONE
        self._drag_start_x = 0.0
        self._drag_floor = self._floor
        self._drag_ceil = self._ceil
        self._input_rms = -90.0
        self._output_rms = -90.0

        self.set_direction(Gtk.TextDirection.LTR)
        self.add_css_class("range-slider")
        self.set_hexpand(True)
        self.set_vexpand(False)
        self.set_size_request(260, self.HEIGHT)

        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)

    @property
    def floor_db(self) -> float:
        return self._floor

    @property
    def ceil_db(self) -> float:
        return self._ceil

    def set_range(self, floor_db: float, ceil_db: float, *, notify: bool = False) -> None:
        self._floor, self._ceil = clamp_range(floor_db, ceil_db)
        self.queue_draw()
        if notify:
            self._on_change(self._floor, self._ceil)

    def set_levels(self, input_rms: float, output_rms: float) -> None:
        self._input_rms = input_rms
        self._output_rms = output_rms
        self.queue_draw()

    def _track_y(self, height: int) -> float:
        return height * 0.52

    def _db_to_x(self, db: float, width: int) -> float:
        inner = max(1.0, width - 2 * self.PAD_X)
        span = SCALE_MAX_DB - SCALE_MIN_DB
        t = (db - SCALE_MIN_DB) / span
        return self.PAD_X + t * inner

    def _x_to_db(self, x: float, width: int) -> float:
        inner = max(1.0, width - 2 * self.PAD_X)
        t = (x - self.PAD_X) / inner
        return SCALE_MIN_DB + t * (SCALE_MAX_DB - SCALE_MIN_DB)

    def _hit_test(self, x: float, width: int) -> _Hit:
        x_lo = self._db_to_x(self._floor, width)
        x_hi = self._db_to_x(self._ceil, width)
        x_mid = (x_lo + x_hi) / 2
        if abs(x - x_lo) <= 12:
            return _Hit.LOW
        if abs(x - x_hi) <= 12:
            return _Hit.HIGH
        if abs(x - x_mid) <= 14 or (x_lo < x < x_hi):
            return _Hit.MID
        return _Hit.NONE

    def _on_drag_begin(self, _g, start_x, _start_y) -> None:
        width = max(self.get_width(), 260)
        self._drag_start_x = start_x
        self._drag_floor = self._floor
        self._drag_ceil = self._ceil
        self._hit = self._hit_test(start_x, width)

    def _on_drag_update(self, _g, offset_x, _offset_y) -> None:
        width = max(self.get_width(), 260)
        x = self._drag_start_x + offset_x
        db = self._x_to_db(x, width)
        start_db = self._x_to_db(self._drag_start_x, width)
        delta = db - start_db
        if self._hit == _Hit.LOW:
            self._floor, self._ceil = clamp_range(db, self._drag_ceil)
        elif self._hit == _Hit.HIGH:
            self._floor, self._ceil = clamp_range(self._drag_floor, db)
        elif self._hit == _Hit.MID:
            self._floor, self._ceil = shift_range(
                self._drag_floor, self._drag_ceil, delta
            )
        else:
            return
        self.queue_draw()
        self._on_change(self._floor, self._ceil)

    def _on_drag_end(self, *_args) -> None:
        if self._hit != _Hit.NONE:
            self._on_commit(self._floor, self._ceil)
        self._hit = _Hit.NONE

    def do_snapshot(self, snapshot: Gsk.Snapshot) -> None:
        width = max(self.get_width(), 260)
        height = max(self.get_height(), self.HEIGHT)
        track_y = self._track_y(height)

        x0 = self._db_to_x(SCALE_MIN_DB, width)
        x1 = self._db_to_x(SCALE_MAX_DB, width)
        _rounded_fill(
            snapshot,
            x0,
            track_y - self.TRACK_H / 2,
            x1 - x0,
            self.TRACK_H,
            self.TRACK_H / 2,
            _hex("#2a3340"),
        )

        x_lo = self._db_to_x(self._floor, width)
        x_hi = self._db_to_x(self._ceil, width)
        _rounded_fill(
            snapshot,
            x_lo,
            track_y - self.TRACK_H / 2,
            max(4.0, x_hi - x_lo),
            self.TRACK_H,
            self.TRACK_H / 2,
            _rgb(0.25, 0.45, 0.92, 0.35),
        )

        self._level_tick(snapshot, width, height, self._input_rms, _hex("#5eb3ff"), -10)
        self._level_tick(snapshot, width, height, self._output_rms, _hex("#5dcea4"), 10)

        self._handle(snapshot, x_lo, track_y, active=self._hit == _Hit.LOW)
        self._handle(snapshot, x_hi, track_y, active=self._hit == _Hit.HIGH)

        x_mid = (x_lo + x_hi) / 2
        grip_w = 14
        _rounded_fill(
            snapshot,
            x_mid - grip_w / 2,
            track_y - 3,
            grip_w,
            6,
            3,
            _rgb(0.55, 0.62, 0.72, 0.55 if self._hit != _Hit.MID else 0.85),
        )

        muted = _hex("#6b7785")
        _text(snapshot, self, f"{SCALE_MIN_DB:.0f}", self.PAD_X - 4, height - 16, size=9, color=muted)
        _text(
            snapshot,
            self,
            f"{SCALE_MAX_DB:.0f}",
            width - self.PAD_X - 10,
            height - 16,
            size=9,
            color=muted,
        )

    def _handle(
        self,
        snapshot: Gsk.Snapshot,
        x: float,
        track_y: float,
        *,
        active: bool,
    ) -> None:
        hx = x - self.HANDLE_W / 2
        hy = track_y - self.HANDLE_H / 2
        fill = _hex("#e8edf3") if active else _hex("#c8d0da")
        _rounded_fill(snapshot, hx, hy, self.HANDLE_W, self.HANDLE_H, 3, fill)
        if active:
            _rounded_fill(
                snapshot,
                hx,
                hy,
                self.HANDLE_W,
                self.HANDLE_H,
                3,
                _rgb(0.25, 0.45, 0.92, 0.18),
            )

    def _level_tick(
        self,
        snapshot: Gsk.Snapshot,
        width: int,
        height: int,
        db: float,
        color: Gdk.RGBA,
        dy: float,
    ) -> None:
        if db < SCALE_MIN_DB - 5:
            return
        db = max(SCALE_MIN_DB, min(SCALE_MAX_DB, db))
        x = self._db_to_x(db, width)
        track_y = self._track_y(height)
        _fill_rect(snapshot, x - 0.75, track_y + dy - 6, 1.5, 8, color)
