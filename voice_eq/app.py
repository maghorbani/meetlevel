"""GTK4 UI for MeetLevel."""

from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Pango", "1.0")
from gi.repository import Adw, GLib, Gtk, Pango  # noqa: E402

from . import i18n
from .audio import AudioEngine, SinkInput
from .presets import PRESETS, preset_description, preset_label, preset_or_default
from .range_map import PRESET_RANGES
from .spectrum import SpectrumTap
from .tasks import TaskRunner
from .widgets import RangeSelector, SpectrumView

APP_ID = "io.meetlevel.MeetLevel"


class MeetLevelWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, engine: AudioEngine) -> None:
        super().__init__(application=app)
        self.engine = engine
        self.set_default_size(720, 900)
        self._input_tap: SpectrumTap | None = None
        self._output_tap: SpectrumTap | None = None
        self._meters_on = False
        self._updating_preset = False
        self._last_in_rms = -90.0
        self._last_out_rms = -90.0
        self._running = False
        self._tasks = TaskRunner()
        self._tasks.on_busy_changed(self._on_busy_changed)
        self._refresh_source_id = 0
        self._range_commit_source = 0
        self._spectrum_timer = 0
        self._pending_in_mags: list[float] | None = None
        self._pending_out_mags: list[float] | None = None
        self._pending_range: tuple[float, float] | None = None
        self._streams_cache_key = ""
        self._tick_source_id = 0
        self._tick_count = 0
        self._stream_buttons: list[Gtk.Button] = []
        self._ui_blocked = False
        self._closing = False

        css = Gtk.CssProvider()
        css.load_from_data(
            b"""
            window { background: #12161c; }
            .hero-title {
              font-size: 22px;
              font-weight: 700;
              color: #f2f5f8;
            }
            .hero-sub { font-size: 13px; color: #9aa7b5; }
            .card {
              background: #1a212b;
              border-radius: 14px;
              padding: 14px;
              border: 1px solid #2a3442;
            }
            .status-on { color: #5dcea4; font-weight: 600; }
            .status-off { color: #e2a06a; font-weight: 600; }
            .stream-row {
              padding: 8px 4px;
              border-bottom: 1px solid #243041;
            }
            .muted { color: #7f8b99; font-size: 12px; }
            button.toggle-on {
              background: #2f6fed;
              color: white;
              border-radius: 10px;
              font-weight: 600;
            }
            button.danger {
              background: #4a3030;
              color: #ffb4b4;
              border-radius: 10px;
            }
            .range-slider {
              min-height: 52px;
              margin-top: 2px;
            }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(),
            css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(18)
        root.set_margin_bottom(18)
        root.set_margin_start(18)
        root.set_margin_end(18)
        self.set_child(root)

        lang_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lang_card.add_css_class("card")
        self.lang_label = Gtk.Label(xalign=0, hexpand=True)
        lang_model = Gtk.StringList.new([i18n.t("lang_en"), i18n.t("lang_fa")])
        self.lang_dropdown = Gtk.DropDown(model=lang_model)
        self.lang_dropdown.set_selected(1 if engine.locale == "fa" else 0)
        self.lang_dropdown.connect("notify::selected", self.on_language_changed)
        lang_card.append(self.lang_label)
        lang_card.append(self.lang_dropdown)
        root.append(lang_card)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.title_label = Gtk.Label(label="MeetLevel", xalign=0)
        self.title_label.add_css_class("hero-title")
        self.subtitle_label = Gtk.Label(xalign=0, wrap=True)
        self.subtitle_label.add_css_class("hero-sub")
        header.append(self.title_label)
        header.append(self.subtitle_label)
        root.append(header)

        power_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        power_card.add_css_class("card")
        power_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.status_label = Gtk.Label(xalign=0, hexpand=True)
        self.power_btn = Gtk.Button()
        self.power_btn.connect("clicked", self.on_toggle_power)
        power_row.append(self.status_label)
        power_row.append(self.power_btn)
        power_card.append(power_row)
        self.power_hint = Gtk.Label(xalign=0, wrap=True)
        self.power_hint.add_css_class("muted")
        power_card.append(self.power_hint)
        root.append(power_card)

        spec_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        spec_card.add_css_class("card")
        self.spec_title = Gtk.Label(xalign=0)
        spec_card.append(self.spec_title)
        spec_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        spec_row.set_direction(Gtk.TextDirection.LTR)
        in_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        self.spec_in_label = Gtk.Label(xalign=0)
        self.spec_in_label.add_css_class("muted")
        self.spec_in = SpectrumView(color=(0.36, 0.72, 0.93))
        in_box.append(self.spec_in_label)
        in_box.append(self.spec_in)
        out_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        self.spec_out_label = Gtk.Label(xalign=0)
        self.spec_out_label.add_css_class("muted")
        self.spec_out = SpectrumView(color=(0.36, 0.81, 0.64))
        out_box.append(self.spec_out_label)
        out_box.append(self.spec_out)
        spec_row.append(in_box)
        spec_row.append(out_box)
        spec_card.append(spec_row)
        self.range_title = Gtk.Label(xalign=0)
        spec_card.append(self.range_title)
        self.range_selector = RangeSelector(
            engine.range_floor,
            engine.range_ceil,
            on_change=self._on_range_live,
            on_commit=self._on_range_commit,
        )
        spec_card.append(self.range_selector)
        self.range_value = Gtk.Label(xalign=0)
        self.range_hint = Gtk.Label(xalign=0, wrap=True)
        self.range_hint.add_css_class("muted")
        spec_card.append(self.range_value)
        spec_card.append(self.range_hint)
        root.append(spec_card)

        preset_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preset_card.add_css_class("card")
        self.preset_title = Gtk.Label(xalign=0)
        preset_card.append(self.preset_title)
        preset_strings = Gtk.StringList.new(
            [preset_label(p, engine.locale) for p in PRESETS]
        )
        self.preset_dropdown = Gtk.DropDown(model=preset_strings)
        keys = [p.key for p in PRESETS]
        try:
            self.preset_dropdown.set_selected(keys.index(engine.preset_key))
        except ValueError:
            self.preset_dropdown.set_selected(1)
        self.preset_dropdown.connect("notify::selected", self.on_preset_changed)
        preset_card.append(self.preset_dropdown)
        self.preset_desc = Gtk.Label(xalign=0, wrap=True)
        self.preset_desc.add_css_class("muted")
        preset_card.append(self.preset_desc)
        root.append(preset_card)

        auto_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        auto_card.add_css_class("card")
        self.auto_label = Gtk.Label(xalign=0, hexpand=True)
        self.auto_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.auto_switch.set_active(engine.auto_route)
        self.auto_switch.connect("state-set", self.on_auto_toggled)
        auto_card.append(self.auto_label)
        auto_card.append(self.auto_switch)
        root.append(auto_card)

        denoise_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        denoise_card.add_css_class("card")
        denoise_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.denoise_label = Gtk.Label(xalign=0, hexpand=True)
        self.denoise_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.denoise_switch.set_active(engine.denoise and engine.denoise_available)
        self.denoise_switch.set_sensitive(engine.denoise_available)
        self.denoise_switch.connect("state-set", self.on_denoise_toggled)
        denoise_row.append(self.denoise_label)
        denoise_row.append(self.denoise_switch)
        denoise_card.append(denoise_row)
        self.denoise_hint = Gtk.Label(xalign=0, wrap=True)
        self.denoise_hint.add_css_class("muted")
        denoise_card.append(self.denoise_hint)
        root.append(denoise_card)

        streams_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        streams_card.add_css_class("card")
        streams_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.streams_title = Gtk.Label(xalign=0, hexpand=True)
        self.refresh_btn = Gtk.Button()
        self.refresh_btn.connect("clicked", lambda *_: self.refresh_streams())
        streams_header.append(self.streams_title)
        streams_header.append(self.refresh_btn)
        streams_card.append(streams_header)

        scrolled = Gtk.ScrolledWindow(
            vexpand=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
        )
        self.streams_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scrolled.set_child(self.streams_box)
        streams_card.append(scrolled)
        root.append(streams_card)

        self._apply_locale()
        self.connect("close-request", self._on_close)
        self._tick_source_id = GLib.timeout_add_seconds(5, self._tick)
        self._tasks.run(
            self.engine.is_running,
            on_success=self._set_running,
            block_ui=False,
        )
        GLib.idle_add(self._sync_meters)

    def _on_busy_changed(self, busy: bool) -> None:
        self._ui_blocked = busy
        self.power_btn.set_sensitive(not busy and not self._closing)
        self.denoise_switch.set_sensitive(
            not busy and not self._closing and self.engine.denoise_available
        )
        self._update_stream_buttons()

    def _update_stream_buttons(self) -> None:
        sensitive = not self._ui_blocked and not self._closing
        for btn in self._stream_buttons:
            btn.set_sensitive(sensitive)

    def _set_running(self, running: bool) -> None:
        changed = running != self._running
        self._running = running
        self._update_power_ui()
        if changed:
            self._fetch_streams_now()
        if running:
            self._sync_meters()
        else:
            self._stop_meters()

    def _fetch_streams_now(self) -> None:
        if self._closing:
            return
        self._tasks.run(
            self.engine.list_sink_inputs,
            on_success=self._render_streams,
            on_error=lambda exc: self._render_streams_error(str(exc)),
            block_ui=False,
        )

    def _schedule_refresh_streams(self, delay_ms: int = 350) -> None:
        if self._closing:
            return
        if self._refresh_source_id:
            GLib.source_remove(self._refresh_source_id)
        self._refresh_source_id = GLib.timeout_add(
            delay_ms, self._delayed_fetch_streams
        )

    def _delayed_fetch_streams(self) -> bool:
        self._refresh_source_id = 0
        self._fetch_streams_now()
        return False

    def _apply_locale(self) -> None:
        loc = self.engine.locale
        direction = Gtk.TextDirection.RTL if i18n.is_rtl() else Gtk.TextDirection.LTR
        self.set_direction(direction)
        self.set_title(i18n.t("window_title"))

        self.lang_label.set_label(i18n.t("language"))
        self.lang_label.set_xalign(0 if loc == "en" else 1)
        self.title_label.set_label(i18n.t("window_title"))
        self.title_label.set_xalign(0 if loc == "en" else 1)
        self.subtitle_label.set_label(i18n.t("subtitle"))
        self.subtitle_label.set_xalign(0 if loc == "en" else 1)
        self.power_hint.set_label(i18n.t("power_hint"))
        self.power_hint.set_xalign(0 if loc == "en" else 1)
        self.spec_title.set_label(i18n.t("spectrum_title"))
        self.spec_title.set_xalign(0 if loc == "en" else 1)
        self.spec_in_label.set_label(i18n.t("spectrum_in"))
        self.spec_in_label.set_xalign(0 if loc == "en" else 1)
        self.spec_out_label.set_label(i18n.t("spectrum_out"))
        self.spec_out_label.set_xalign(0 if loc == "en" else 1)
        self.range_title.set_label(i18n.t("range_title"))
        self.range_title.set_xalign(0 if loc == "en" else 1)
        self.range_hint.set_label(i18n.t("range_hint"))
        self.range_hint.set_xalign(0 if loc == "en" else 1)
        self.preset_title.set_label(i18n.t("preset_strength"))
        self.preset_title.set_xalign(0 if loc == "en" else 1)
        self.auto_label.set_label(i18n.t("auto_route"))
        self.auto_label.set_xalign(0 if loc == "en" else 1)
        self.denoise_label.set_label(i18n.t("denoise"))
        self.denoise_label.set_xalign(0 if loc == "en" else 1)
        if self.engine.denoise_available:
            self.denoise_hint.set_label("")
            self.denoise_hint.set_visible(False)
            self.denoise_switch.set_sensitive(True)
        else:
            self.denoise_hint.set_label(i18n.t("denoise_missing"))
            self.denoise_hint.set_visible(True)
            self.denoise_hint.set_xalign(0 if loc == "en" else 1)
            self.denoise_switch.set_sensitive(False)
        self.streams_title.set_label(i18n.t("active_streams"))
        self.streams_title.set_xalign(0 if loc == "en" else 1)
        self.refresh_btn.set_label(i18n.t("refresh"))
        self._update_range_label()

        self._updating_preset = True
        labels = [preset_label(p, loc) for p in PRESETS]
        if self.engine.preset_key == "custom":
            custom = self.engine.output_preset()
            labels.append(preset_label(custom, loc))
        self.preset_dropdown.set_model(Gtk.StringList.new(labels))
        if self.engine.preset_key == "custom":
            self.preset_dropdown.set_selected(len(PRESETS))
        else:
            keys = [p.key for p in PRESETS]
            try:
                self.preset_dropdown.set_selected(keys.index(self.engine.preset_key))
            except ValueError:
                self.preset_dropdown.set_selected(1)
        self._updating_preset = False

        self._update_power_ui()
        self._update_preset_desc()
        self._schedule_refresh_streams(0)

    def on_language_changed(self, dropdown, *_args) -> None:
        idx = dropdown.get_selected()
        new_locale = "fa" if idx == 1 else "en"
        if new_locale == self.engine.locale:
            return
        self.engine.set_locale(new_locale)
        self._apply_locale()

    def _tick(self) -> bool:
        if self._closing:
            return False
        self._tick_count += 1
        self._fetch_streams_now()
        if self._tick_count % 3 == 0:
            self._tasks.run(
                self.engine.is_running,
                on_success=self._set_running,
                block_ui=False,
            )
        if self._running and self.engine.auto_route:
            self._tasks.run(
                self.engine.auto_route_meetings,
                on_success=lambda moved: self._on_auto_routed(moved),
                block_ui=False,
            )
        if self._running and not self._meters_on:
            GLib.idle_add(self._sync_meters)
        elif not self._running and self._meters_on:
            GLib.idle_add(self._stop_meters)
        return True

    def _on_auto_routed(self, moved: int) -> None:
        if moved:
            self._fetch_streams_now()

    def _update_power_ui(self) -> None:
        if self._running:
            self.status_label.set_text(i18n.t("status_on"))
            self.status_label.set_css_classes(["status-on"])
            self.power_btn.set_label(i18n.t("turn_off"))
            self.power_btn.set_css_classes(["danger"])
        else:
            self.status_label.set_text(i18n.t("status_off"))
            self.status_label.set_css_classes(["status-off"])
            self.power_btn.set_label(i18n.t("turn_on"))
            self.power_btn.set_css_classes(["toggle-on"])
        self.status_label.set_xalign(0 if self.engine.locale == "en" else 1)

    def _update_preset_desc(self) -> None:
        if self.engine.preset_key == "custom":
            preset = self.engine.output_preset()
        else:
            preset = preset_or_default(self.engine.preset_key)
        self.preset_desc.set_text(preset_description(preset, self.engine.locale))
        self.preset_desc.set_xalign(0 if self.engine.locale == "en" else 1)

    def _update_range_label(self) -> None:
        self.range_value.set_text(
            i18n.t(
                "range_value",
                floor=f"{self.range_selector.floor_db:.0f}",
                ceil=f"{self.range_selector.ceil_db:.0f}",
            )
        )
        self.range_value.set_xalign(0 if self.engine.locale == "en" else 1)

    def _on_range_live(self, _floor: float, _ceil: float) -> None:
        self._update_range_label()

    def _on_range_commit(self, floor: float, ceil: float) -> None:
        self._update_range_label()
        self._pending_range = (floor, ceil)
        if self._range_commit_source:
            GLib.source_remove(self._range_commit_source)
        self._range_commit_source = GLib.timeout_add(450, self._apply_pending_range)

    def _apply_pending_range(self) -> bool:
        self._range_commit_source = 0
        if self._pending_range is None:
            return False
        floor, ceil = self._pending_range
        self._tasks.run(
            lambda: self.engine.apply_output_range(floor, ceil),
            on_success=lambda _: self._after_range_applied(),
            on_error=self._error,
        )
        return False

    def _after_range_applied(self) -> None:
        self._tasks.run(
            self.engine.is_running,
            on_success=self._set_running,
            block_ui=False,
        )
        self._updating_preset = True
        labels = [preset_label(p, self.engine.locale) for p in PRESETS]
        custom = self.engine.output_preset()
        labels.append(preset_label(custom, self.engine.locale))
        self.preset_dropdown.set_model(Gtk.StringList.new(labels))
        self.preset_dropdown.set_selected(len(PRESETS))
        self._updating_preset = False
        self._update_preset_desc()
        self._schedule_refresh_streams(0)
        self._restart_meters()

    def on_toggle_power(self, *_args) -> None:
        if self._ui_blocked or self._closing:
            return
        if self._running:
            self._tasks.run(
                self._stop_engine,
                on_success=self._after_power_changed,
                on_error=self._error,
            )
        else:
            self._tasks.run(
                self._start_engine,
                on_success=self._after_power_changed,
                on_error=self._error,
            )

    def _start_engine(self) -> bool:
        self.engine.start()
        self.engine.auto_route_meetings()
        return self.engine.is_running()

    def _stop_engine(self) -> bool:
        self.engine.stop(restore_streams=True)
        return self.engine.is_running()

    def _after_power_changed(self, running: bool) -> None:
        self._set_running(running)
        if running:
            self._restart_meters()
        self._fetch_streams_now()

    def on_preset_changed(self, dropdown, *_args) -> None:
        if self._updating_preset or self._ui_blocked:
            return
        idx = dropdown.get_selected()
        if idx < 0 or idx >= len(PRESETS):
            return
        key = PRESETS[idx].key
        if key == self.engine.preset_key and key != "custom":
            self._update_preset_desc()
            return

        def apply() -> str:
            self.engine.apply_preset(key)
            return key

        self._tasks.run(
            apply,
            on_success=self._after_preset,
            on_error=self._error,
        )

    def _after_preset(self, key: str) -> None:
        self._tasks.run(
            self.engine.is_running,
            on_success=self._set_running,
            block_ui=False,
        )
        floor, ceil = PRESET_RANGES.get(key, (self.engine.range_floor, self.engine.range_ceil))
        self.range_selector.set_range(floor, ceil)
        self._update_range_label()
        self._update_preset_desc()
        self._schedule_refresh_streams(0)
        self._restart_meters()

    def _on_close(self, *_args) -> bool:
        self._closing = True
        self._stop_meters()
        if self._refresh_source_id:
            GLib.source_remove(self._refresh_source_id)
            self._refresh_source_id = 0
        if self._range_commit_source:
            GLib.source_remove(self._range_commit_source)
            self._range_commit_source = 0
        if self._spectrum_timer:
            GLib.source_remove(self._spectrum_timer)
            self._spectrum_timer = 0
        if self._tick_source_id:
            GLib.source_remove(self._tick_source_id)
            self._tick_source_id = 0
        return False

    def _sync_meters(self) -> bool:
        if self._running and not self._meters_on:
            self._start_meters()
        elif not self._running and self._meters_on:
            self._stop_meters()
        return False

    def _restart_meters(self) -> None:
        self._stop_meters()
        if self._running:
            self._start_meters()

    def _start_meters(self) -> None:
        if self._meters_on:
            return
        self._input_tap = SpectrumTap(
            self._on_input_spectrum,
            pulse_device="meetlevel_sink.monitor",
            client_name="MeetLevel Input Meter",
        )
        ok_in = self._input_tap.start()

        out_targets: list[tuple[str | None, str | None]] = [
            (None, "meetlevel_out"),
            (None, "MeetLevel"),
        ]
        try:
            import pulsectl

            with pulsectl.Pulse("meetlevel-meter-probe") as pulse:
                default = pulse.server_info().default_sink_name
                if default:
                    out_targets.append((f"{default}.monitor", None))
        except Exception:  # noqa: BLE001
            pass

        ok_out = False
        for pulse_dev, pw_target in out_targets:
            self._output_tap = SpectrumTap(
                self._on_output_spectrum,
                pulse_device=pulse_dev,
                pipewire_target=pw_target,
                client_name="MeetLevel Output Meter",
            )
            if self._output_tap.start():
                ok_out = True
                break

        self._meters_on = ok_in or ok_out
        if not ok_in:
            self.spec_in.clear()
        if not ok_out:
            self.spec_out.clear()
    def _stop_meters(self) -> None:
        if self._input_tap is not None:
            self._input_tap.stop()
            self._input_tap = None
        if self._output_tap is not None:
            self._output_tap.stop()
            self._output_tap = None
        self._meters_on = False
        self.spec_in.clear()
        self.spec_out.clear()
        self.range_selector.set_levels(-90.0, -90.0)

    def _on_input_spectrum(self, mags: list[float], rms: float) -> None:
        self._pending_in_mags = mags
        self._last_in_rms = rms
        self._schedule_spectrum_paint()

    def _on_output_spectrum(self, mags: list[float], rms: float) -> None:
        self._pending_out_mags = mags
        self._last_out_rms = rms
        self._schedule_spectrum_paint()

    def _schedule_spectrum_paint(self) -> None:
        if self._spectrum_timer:
            return
        self._spectrum_timer = GLib.timeout_add(80, self._paint_spectrum)

    def _paint_spectrum(self) -> bool:
        self._spectrum_timer = 0
        if self._pending_in_mags is not None:
            self.spec_in.set_magnitudes(self._pending_in_mags)
            self._pending_in_mags = None
        if self._pending_out_mags is not None:
            self.spec_out.set_magnitudes(self._pending_out_mags)
            self._pending_out_mags = None
        self.range_selector.set_levels(self._last_in_rms, self._last_out_rms)
        return False

    def on_auto_toggled(self, _switch, state: bool) -> bool:
        self.engine.auto_route = state
        if state and self._running:
            self._tasks.run(
                self.engine.auto_route_meetings,
                on_success=lambda moved: self._on_auto_routed(moved),
                block_ui=False,
            )
        return False

    def on_denoise_toggled(self, _switch, state: bool) -> bool:
        if self._ui_blocked or self._closing:
            return True
        if not self.engine.denoise_available:
            return True
        if state == self.engine.denoise:
            return False

        def work() -> bool:
            self.engine.set_denoise(state, restart=True)
            return self.engine.is_running()

        self._tasks.run(
            work,
            on_success=self._after_denoise,
            on_error=self._error,
        )
        return False

    def _after_denoise(self, running: bool) -> None:
        self._set_running(running)
        if running:
            self._restart_meters()
        self._fetch_streams_now()

    def refresh_streams(self) -> None:
        self._schedule_refresh_streams(0)

    def _render_streams_error(self, detail: str) -> None:
        self._streams_cache_key = ""
        self._stream_buttons.clear()
        while child := self.streams_box.get_first_child():
            self.streams_box.remove(child)
        err = Gtk.Label(
            label=i18n.t("streams_error", detail=detail),
            wrap=True,
            xalign=0 if self.engine.locale == "en" else 1,
        )
        err.add_css_class("muted")
        self.streams_box.append(err)

    def _render_streams(self, streams: list[SinkInput]) -> None:
        key = tuple((s.index, s.sink, s.name, s.routed) for s in streams)
        if key == self._streams_cache_key:
            return
        self._streams_cache_key = key
        self._stream_buttons.clear()
        while child := self.streams_box.get_first_child():
            self.streams_box.remove(child)

        if not streams:
            empty = Gtk.Label(
                label=i18n.t("streams_empty"),
                wrap=True,
                xalign=0 if self.engine.locale == "en" else 1,
            )
            empty.add_css_class("muted")
            self.streams_box.append(empty)
            return

        for stream in streams:
            self.streams_box.append(self._make_stream_row(stream))

    def _make_stream_row(self, stream: SinkInput) -> Gtk.Widget:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.add_css_class("stream-row")

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        name = Gtk.Label(label=stream.name, xalign=0 if self.engine.locale == "en" else 1)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        bits = []
        if stream.is_meeting:
            bits.append(i18n.t("meeting_tag"))
        bits.append(
            i18n.t("via_equalizer")
            if stream.routed
            else (stream.sink[-32:] if stream.sink else "")
        )
        meta = Gtk.Label(label=" · ".join(bits), xalign=0 if self.engine.locale == "en" else 1)
        meta.add_css_class("muted")
        text_box.append(name)
        text_box.append(meta)
        row.append(text_box)

        if stream.routed:
            btn = Gtk.Button(label=i18n.t("disconnect"))
            btn.connect("clicked", lambda *_a, idx=stream.index: self._unroute(idx))
        else:
            btn = Gtk.Button(label=i18n.t("connect"))
            btn.add_css_class("toggle-on")
            btn.connect("clicked", lambda *_a, idx=stream.index: self._route(idx))
        btn.set_sensitive(not self._ui_blocked and not self._closing)
        self._stream_buttons.append(btn)
        row.append(btn)
        return row

    def _route(self, index: int) -> None:
        if self._ui_blocked or self._closing:
            return

        def work() -> bool:
            if not self.engine.is_running():
                self.engine.start()
            self.engine.route_to_equalizer(index)
            return self.engine.is_running()

        self._tasks.run(
            work,
            on_success=self._after_route,
            on_error=self._error,
        )

    def _after_route(self, running: bool) -> None:
        self._set_running(running)
        self._restart_meters()
        self._fetch_streams_now()

    def _unroute(self, index: int) -> None:
        if self._ui_blocked or self._closing:
            return
        self._tasks.run(
            lambda: self.engine.route_to_default(index),
            on_success=lambda _: self._fetch_streams_now(),
            on_error=self._error,
        )

    def _error(self, exc: Exception | str) -> None:
        message = str(exc)
        dialog = Gtk.AlertDialog(
            message=i18n.t("error_title"),
            detail=message,
            modal=True,
        )
        dialog.show(self)


class MeetLevelApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID)
        self.engine = AudioEngine()
        self._window: MeetLevelWindow | None = None

    def do_activate(self) -> None:  # noqa: N802
        if self._window is None:
            self._window = MeetLevelWindow(self, self.engine)
        else:
            self._window.present()
            self._window._tasks.run(
                self.engine.is_running,
                on_success=self._window._set_running,
                block_ui=False,
            )
            return
        win = self._window
        win.present()
        missing = AudioEngine.missing_dependencies()
        if missing:
            dialog = Gtk.AlertDialog(
                message=i18n.t("deps_title"),
                detail=i18n.t("deps_detail", items="\n- ".join(missing)),
                modal=True,
            )
            dialog.show(win)

    def do_shutdown(self) -> None:  # noqa: N802
        if self._window is not None:
            self._window._closing = True
            self._window._stop_meters()
        try:
            self.engine.stop(restore_streams=True)
        except Exception:  # noqa: BLE001
            pass
        Adw.Application.do_shutdown(self)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv
    Adw.init()
    return MeetLevelApp().run(argv)
