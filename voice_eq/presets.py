"""Strength presets for the meeting voice leveler."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    """Preamp + LADSPA SC4 + limiter settings for voice leveling."""

    key: str
    label_fa: str
    label_en: str
    description_fa: str
    description_en: str
    preamp_db: float = 12.0
    rms_peak: float = 1.0  # 1 = RMS (better for voice)
    attack_ms: float = 10.0
    release_ms: float = 350.0
    threshold_db: float = -30.0
    ratio: float = 12.0
    knee_db: float = 6.0
    makeup_db: float = 3.0
    limit_db: float = -1.5


# Preamp is required: SC4 threshold only goes to -30 dB, so quiet speech
# must be boosted into the compressor's working range first.
PRESETS: list[Preset] = [
    Preset(
        key="soft",
        label_fa="ملایم",
        label_en="Soft",
        description_fa="کمپرس ملایم؛ تفاوت‌ها هنوز شنیده می‌شود",
        description_en="Gentle compression; natural dynamics remain audible",
        preamp_db=10.0,
        threshold_db=-28.0,
        ratio=6.0,
        makeup_db=2.0,
        attack_ms=12.0,
        release_ms=280.0,
        knee_db=5.0,
    ),
    Preset(
        key="medium",
        label_fa="متوسط",
        label_en="Medium",
        description_fa="یکنواخت‌سازی قوی برای بیشتر میتینگ‌ها (پیشنهادی)",
        description_en="Strong leveling for most meetings (recommended)",
        preamp_db=16.0,
        threshold_db=-30.0,
        ratio=15.0,
        makeup_db=3.0,
        attack_ms=10.0,
        release_ms=350.0,
        knee_db=7.0,
    ),
    Preset(
        key="strong",
        label_fa="قوی",
        label_en="Strong",
        description_fa="تقریباً همه صداها در یک رنج؛ مناسب اختلاف زیاد میکروفون‌ها",
        description_en="Nearly uniform loudness; best when mics vary a lot",
        preamp_db=20.0,
        threshold_db=-30.0,
        ratio=20.0,
        makeup_db=2.0,
        attack_ms=8.0,
        release_ms=400.0,
        knee_db=8.0,
        limit_db=-2.0,
    ),
    Preset(
        key="max",
        label_fa="حداکثر",
        label_en="Max",
        description_fa="حداکثر یکسان‌سازی (نویز اتاق هم ممکن است بلند شود)",
        description_en="Maximum leveling; room noise may become louder",
        preamp_db=24.0,
        threshold_db=-30.0,
        ratio=20.0,
        makeup_db=1.0,
        attack_ms=5.0,
        release_ms=450.0,
        knee_db=8.0,
        limit_db=-2.5,
    ),
]

DEFAULT_PRESET_KEY = "medium"

PRESET_BY_KEY = {p.key: p for p in PRESETS}


def preset_or_default(key: str) -> Preset:
    return PRESET_BY_KEY.get(key, PRESET_BY_KEY[DEFAULT_PRESET_KEY])


def preset_label(preset: Preset, locale: str) -> str:
    return preset.label_fa if locale == "fa" else preset.label_en


def preset_description(preset: Preset, locale: str) -> str:
    return preset.description_fa if locale == "fa" else preset.description_en
