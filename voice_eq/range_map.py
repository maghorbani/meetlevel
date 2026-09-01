"""Map a target output loudness window onto compressor/limiter settings."""

from __future__ import annotations

from .presets import Preset

# Vertical meter / range selector scale (dBFS-ish).
SCALE_MIN_DB = -54.0
SCALE_MAX_DB = 0.0
MIN_RANGE_WIDTH_DB = 4.0

# Named presets snap the output window.
PRESET_RANGES: dict[str, tuple[float, float]] = {
    "soft": (-30.0, -6.0),
    "medium": (-24.0, -8.0),
    "strong": (-20.0, -10.0),
    "max": (-16.0, -10.0),
}

DEFAULT_FLOOR_DB = -24.0
DEFAULT_CEIL_DB = -8.0


def clamp_range(floor_db: float, ceil_db: float) -> tuple[float, float]:
    floor_db = max(SCALE_MIN_DB, min(SCALE_MAX_DB - MIN_RANGE_WIDTH_DB, floor_db))
    ceil_db = max(floor_db + MIN_RANGE_WIDTH_DB, min(SCALE_MAX_DB, ceil_db))
    if ceil_db - floor_db < MIN_RANGE_WIDTH_DB:
        ceil_db = min(SCALE_MAX_DB, floor_db + MIN_RANGE_WIDTH_DB)
        floor_db = max(SCALE_MIN_DB, ceil_db - MIN_RANGE_WIDTH_DB)
    return floor_db, ceil_db


def shift_range(floor_db: float, ceil_db: float, delta_db: float) -> tuple[float, float]:
    width = ceil_db - floor_db
    floor_db += delta_db
    ceil_db += delta_db
    if floor_db < SCALE_MIN_DB:
        floor_db = SCALE_MIN_DB
        ceil_db = floor_db + width
    if ceil_db > SCALE_MAX_DB:
        ceil_db = SCALE_MAX_DB
        floor_db = ceil_db - width
    return clamp_range(floor_db, ceil_db)


def preset_from_output_range(floor_db: float, ceil_db: float) -> Preset:
    """Build SC4 + limiter settings so output is squeezed toward [floor, ceil]."""
    floor_db, ceil_db = clamp_range(floor_db, ceil_db)
    width = ceil_db - floor_db

    # Narrower window → stronger compression (maps ~meeting dynamics into the window).
    t = (width - MIN_RANGE_WIDTH_DB) / (30.0 - MIN_RANGE_WIDTH_DB)
    t = max(0.0, min(1.0, t))
    ratio = 20.0 - t * 15.0  # ~20 at 4 dB width, ~5 at 30 dB width
    threshold_db = -30.0
    # Lift quiet speech into the compressor, more when the floor is low.
    preamp_db = max(8.0, min(28.0, 10.0 + max(0.0, -16.0 - floor_db)))
    # Makeup aims the compressed signal at the top of the window.
    makeup_db = max(0.0, min(24.0, ceil_db - threshold_db - width * 0.25))
    # Lookahead limiter ceiling is −20…0 dB; quieter ceilings use makeup only.
    limit_db = max(-20.0, min(0.0, ceil_db))
    knee_db = 4.0 if width > 16 else 7.0
    attack_ms = 8.0 if width < 12 else 12.0
    release_ms = 320.0 if width < 12 else 220.0

    return Preset(
        key="custom",
        label_fa="سفارشی",
        label_en="Custom",
        description_fa=f"خروجی بین {floor_db:.0f} و {ceil_db:.0f} دسی‌بل",
        description_en=f"Map loudness into {floor_db:.0f} … {ceil_db:.0f} dB",
        preamp_db=preamp_db,
        rms_peak=1.0,
        attack_ms=attack_ms,
        release_ms=release_ms,
        threshold_db=threshold_db,
        ratio=ratio,
        knee_db=knee_db,
        makeup_db=makeup_db,
        limit_db=limit_db,
    )
