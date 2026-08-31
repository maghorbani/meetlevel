"""GTK4 UI for MeetLevel."""

from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Pango", "1.0")
from gi.repository import Adw, GLib, Gtk, Pango  # noqa: E402

from .audio import AudioEngine, SinkInput
from .presets import PRESETS, preset_or_default

APP_ID = "io.meetlevel.MeetLevel"


class VoiceEqualizerWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, engine: AudioEngine) -> None:
        super().__init__(application=app, title="اکولایزر صدا میتینگ")
        self.engine = engine
        self.set_default_size(520, 640)
        self.set_direction(Gtk.TextDirection.RTL)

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

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        title = Gtk.Label(label="MeetLevel", xalign=0)
        title.add_css_class("hero-title")
        subtitle = Gtk.Label(
            label="بلندی صدای شرکت‌کننده‌های میتینگ را یکنواخت می‌کند",
            xalign=0,
            wrap=True,
        )
        subtitle.add_css_class("hero-sub")
        header.append(title)
        header.append(subtitle)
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
        hint = Gtk.Label(
            label="Meeting audio passes through the MeetLevel sink before reaching your speakers or headphones.",
            xalign=0,
            wrap=True,
        )
        hint.add_css_class("muted")
        power_card.append(hint)
        root.append(power_card)

        preset_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preset_card.add_css_class("card")
        preset_card.append(Gtk.Label(label="شدت یکنواخت‌سازی", xalign=0))
        self.preset_dropdown = Gtk.DropDown.new_from_strings(
            [f"{p.label_fa} — {p.label_en}" for p in PRESETS]
        )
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
        auto_label = Gtk.Label(
            label="اتصال خودکار اپ‌های میتینگ/مرورگر",
            xalign=0,
            hexpand=True,
        )
        self.auto_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.auto_switch.set_active(engine.auto_route)
        self.auto_switch.connect("state-set", self.on_auto_toggled)
        auto_card.append(auto_label)
        auto_card.append(self.auto_switch)
        root.append(auto_card)

        streams_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        streams_card.add_css_class("card")
        streams_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        streams_header.append(
            Gtk.Label(label="خروجی‌های صوتی فعال", xalign=0, hexpand=True)
        )
        refresh_btn = Gtk.Button(label="بروزرسانی")
        refresh_btn.connect("clicked", lambda *_: self.refresh_streams())
        streams_header.append(refresh_btn)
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

        self._update_power_ui()
        self._update_preset_desc()
        self.refresh_streams()
        GLib.timeout_add_seconds(2, self._tick)

    def _tick(self) -> bool:
        if self.engine.is_running() and self.engine.auto_route:
            try:
                self.engine.auto_route_meetings()
            except Exception:  # noqa: BLE001
                pass
        self.refresh_streams()
        self._update_power_ui()
        return True

    def _update_power_ui(self) -> None:
        if self.engine.is_running():
            self.status_label.set_text("● روشن — بین اپ و اسپیکر فعال است")
            self.status_label.set_css_classes(["status-on"])
            self.power_btn.set_label("خاموش کردن")
            self.power_btn.set_css_classes(["danger"])
        else:
            self.status_label.set_text("○ خاموش")
            self.status_label.set_css_classes(["status-off"])
            self.power_btn.set_label("روشن کردن")
            self.power_btn.set_css_classes(["toggle-on"])

    def _update_preset_desc(self) -> None:
        self.preset_desc.set_text(preset_or_default(self.engine.preset_key).description_fa)

    def on_toggle_power(self, *_args) -> None:
        try:
            if self.engine.is_running():
                self.engine.stop(restore_streams=True)
            else:
                self.engine.start()
                self.engine.auto_route_meetings()
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc))
        self._update_power_ui()
        self.refresh_streams()

    def on_preset_changed(self, dropdown, *_args) -> None:
        idx = dropdown.get_selected()
        if idx < 0 or idx >= len(PRESETS):
            return
        key = PRESETS[idx].key
        if key == self.engine.preset_key:
            self._update_preset_desc()
            return
        try:
            self.engine.apply_preset(key)
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc))
        self._update_preset_desc()
        self._update_power_ui()
        self.refresh_streams()

    def on_auto_toggled(self, _switch, state: bool) -> bool:
        self.engine.auto_route = state
        if state and self.engine.is_running():
            try:
                self.engine.auto_route_meetings()
            except Exception:  # noqa: BLE001
                pass
            self.refresh_streams()
        return False

    def refresh_streams(self) -> None:
        while child := self.streams_box.get_first_child():
            self.streams_box.remove(child)
        try:
            streams = self.engine.list_sink_inputs()
        except Exception as exc:  # noqa: BLE001
            err = Gtk.Label(label=f"خطا در خواندن استریم‌ها: {exc}", wrap=True, xalign=0)
            err.add_css_class("muted")
            self.streams_box.append(err)
            return

        if not streams:
            empty = Gtk.Label(
                label="الان هیچ خروجی صوتی فعالی نیست.\nمیتینگ را باز کنید تا اینجا ظاهر شود.",
                wrap=True,
                xalign=0,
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
        name = Gtk.Label(label=stream.name, xalign=0)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        bits = []
        if stream.is_meeting:
            bits.append("میتینگ")
        bits.append("از طریق اکولایزر" if stream.routed else (stream.sink[-32:] if stream.sink else ""))
        meta = Gtk.Label(label=" · ".join(bits), xalign=0)
        meta.add_css_class("muted")
        text_box.append(name)
        text_box.append(meta)
        row.append(text_box)

        if stream.routed:
            btn = Gtk.Button(label="قطع")
            btn.connect("clicked", lambda *_a, idx=stream.index: self._unroute(idx))
        else:
            btn = Gtk.Button(label="اتصال")
            btn.add_css_class("toggle-on")
            btn.set_sensitive(self.engine.is_running())
            btn.connect("clicked", lambda *_a, idx=stream.index: self._route(idx))
        row.append(btn)
        return row

    def _route(self, index: int) -> None:
        try:
            if not self.engine.is_running():
                self.engine.start()
            self.engine.route_to_equalizer(index)
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc))
        self._update_power_ui()
        self.refresh_streams()

    def _unroute(self, index: int) -> None:
        try:
            self.engine.route_to_default(index)
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc))
        self.refresh_streams()

    def _error(self, message: str) -> None:
        dialog = Gtk.AlertDialog(message="خطا", detail=message, modal=True)
        dialog.show(self)


class VoiceEqualizerApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID)
        self.engine = AudioEngine()

    def do_activate(self) -> None:  # noqa: N802
        win = VoiceEqualizerWindow(self, self.engine)
        win.present()
        missing = AudioEngine.missing_dependencies()
        if missing:
            dialog = Gtk.AlertDialog(
                message="وابستگی ناقص",
                detail=(
                    "این موارد لازم است:\n- "
                    + "\n- ".join(missing)
                    + "\n\nsudo apt install swh-plugins"
                ),
                modal=True,
            )
            dialog.show(win)

    def do_shutdown(self) -> None:  # noqa: N802
        # Leave the PipeWire filter running so meetings keep working after close.
        Adw.Application.do_shutdown(self)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv
    Adw.init()
    return VoiceEqualizerApp().run(argv)
