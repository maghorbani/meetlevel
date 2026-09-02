"""Locale detection and UI strings for MeetLevel (English / Persian)."""

from __future__ import annotations

import json
import locale as stdlib_locale
import os
from pathlib import Path

SUPPORTED_LOCALES = ("en", "fa")
DEFAULT_LOCALE = "en"
STATE_PATH = Path.home() / ".cache" / "meetlevel" / "state.json"

_current: str = DEFAULT_LOCALE

STRINGS: dict[str, dict[str, str]] = {
    "window_title": {
        "en": "MeetLevel",
        "fa": "MeetLevel",
    },
    "subtitle": {
        "en": "Levels meeting participant loudness for clearer calls",
        "fa": "بلندی صدای شرکت‌کننده‌های میتینگ را یکنواخت می‌کند",
    },
    "power_hint": {
        "en": "Meeting audio passes through the MeetLevel sink before reaching your speakers or headphones.",
        "fa": "خروجی میتینگ از سینک MeetLevel رد می‌شود و بعد به هدفون/اسپیکر می‌رسد.",
    },
    "status_on": {
        "en": "● On — active between apps and speakers",
        "fa": "● روشن — بین اپ و اسپیکر فعال است",
    },
    "status_off": {
        "en": "○ Off",
        "fa": "○ خاموش",
    },
    "turn_on": {
        "en": "Turn on",
        "fa": "روشن کردن",
    },
    "turn_off": {
        "en": "Turn off",
        "fa": "خاموش کردن",
    },
    "preset_strength": {
        "en": "Leveling strength",
        "fa": "شدت یکنواخت‌سازی",
    },
    "spectrum_title": {
        "en": "Live spectrum",
        "fa": "طیف زنده",
    },
    "spectrum_in": {
        "en": "Input",
        "fa": "ورودی",
    },
    "spectrum_out": {
        "en": "Output",
        "fa": "خروجی",
    },
    "range_title": {
        "en": "Output loudness window",
        "fa": "بازه بلندی خروجی",
    },
    "range_hint": {
        "en": "Drag the left and right handles to set quiet and loud limits. Drag the middle grip to shift the window.",
        "fa": "دستگیره چپ و راست را برای حد quiet و loud بکشید. نوار وسط را برای جابه‌جایی بازه بکشید.",
    },
    "range_value": {
        "en": "{floor} dB  →  {ceil} dB",
        "fa": "{floor} دسی‌بل  ←  {ceil} دسی‌بل",
    },
    "auto_route": {
        "en": "Auto-connect meeting/browser apps",
        "fa": "اتصال خودکار اپ‌های میتینگ/مرورگر",
    },
    "denoise": {
        "en": "RNNoise before leveling (cuts mic/room noise)",
        "fa": "حذف نویز RNNoise قبل از یکنواخت‌سازی",
    },
    "denoise_missing": {
        "en": "RNNoise plugin not found — run ./scripts/fetch-rnnoise.sh",
        "fa": "پلاگین RNNoise پیدا نشد — ./scripts/fetch-rnnoise.sh را اجرا کنید",
    },
    "active_streams": {
        "en": "Active audio outputs",
        "fa": "خروجی‌های صوتی فعال",
    },
    "refresh": {
        "en": "Refresh",
        "fa": "بروزرسانی",
    },
    "language": {
        "en": "Language",
        "fa": "زبان",
    },
    "lang_en": {
        "en": "English",
        "fa": "English",
    },
    "lang_fa": {
        "en": "فارسی",
        "fa": "فارسی",
    },
    "connect": {
        "en": "Connect",
        "fa": "اتصال",
    },
    "disconnect": {
        "en": "Disconnect",
        "fa": "قطع",
    },
    "meeting_tag": {
        "en": "Meeting",
        "fa": "میتینگ",
    },
    "via_equalizer": {
        "en": "Via MeetLevel",
        "fa": "از طریق MeetLevel",
    },
    "streams_error": {
        "en": "Could not read audio streams: {detail}",
        "fa": "خطا در خواندن استریم‌ها: {detail}",
    },
    "streams_empty": {
        "en": "No active audio outputs right now.\nOpen a meeting or media app to see streams here.",
        "fa": "الان هیچ خروجی صوتی فعالی نیست.\nمیتینگ یا پخش‌کننده را باز کنید تا اینجا ظاهر شود.",
    },
    "error_title": {
        "en": "Error",
        "fa": "خطا",
    },
    "deps_title": {
        "en": "Missing dependencies",
        "fa": "وابستگی ناقص",
    },
    "deps_detail": {
        "en": "The following are required:\n- {items}\n\nsudo apt install swh-plugins",
        "fa": "این موارد لازم است:\n- {items}\n\nsudo apt install swh-plugins",
    },
    "error_turn_on_first": {
        "en": "Turn on MeetLevel first",
        "fa": "اول MeetLevel را روشن کنید",
    },
    "error_sink_not_found": {
        "en": "MeetLevel sink not found",
        "fa": "سینک MeetLevel پیدا نشد",
    },
    "error_missing_deps": {
        "en": "Missing dependencies:\n- {items}",
        "fa": "وابستگی‌های زیر نصب نیست:\n- {items}",
    },
    "error_filter_start": {
        "en": "Audio filter failed to start.\n{log}",
        "fa": "فیلتر صدا بالا نیامد.\n{log}",
    },
    "error_sink_create": {
        "en": "MeetLevel sink was not created.\n{log}",
        "fa": "سینک MeetLevel ساخته نشد.\n{log}",
    },
}


def detect_system_locale() -> str:
    """Return ``fa`` for Persian system locale, otherwise ``en``."""
    candidates = [
        os.environ.get("LC_ALL", ""),
        os.environ.get("LANG", ""),
        os.environ.get("LANGUAGE", ""),
    ]
    try:
        default_loc, _ = stdlib_locale.getdefaultlocale()
        if default_loc:
            candidates.append(default_loc)
    except (ValueError, stdlib_locale.Error):  # type: ignore[attr-defined]
        pass

    for value in candidates:
        token = value.split(".")[0].split(":")[0].lower().replace("_", "-")
        if token.startswith("fa"):
            return "fa"
    return DEFAULT_LOCALE


def _read_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _write_locale(locale: str) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    state = _read_state()
    state["locale"] = locale
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def resolve_locale(stored: str | None) -> str:
    """Use stored locale, or detect from system on first run."""
    if stored in SUPPORTED_LOCALES:
        return stored
    detected = detect_system_locale()
    _write_locale(detected)
    return detected


def set_locale(locale: str) -> None:
    global _current
    if locale not in SUPPORTED_LOCALES:
        locale = DEFAULT_LOCALE
    _current = locale
    _write_locale(locale)


def get_locale() -> str:
    return _current


def init_locale(stored: str | None = None) -> str:
    """Initialize active locale from saved state or system default."""
    loc = resolve_locale(stored)
    set_locale(loc)
    return loc


def t(key: str, **kwargs: str) -> str:
    text = STRINGS.get(key, {}).get(_current) or STRINGS.get(key, {}).get("en") or key
    if kwargs:
        return text.format(**kwargs)
    return text


def is_rtl() -> bool:
    return _current == "fa"
