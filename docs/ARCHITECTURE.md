# Architecture

## Components

```
┌─────────────────────────────────────────────────────────────┐
│  voice_eq/app.py          GTK4 UI (Adw.Application)         │
│  - Power toggle, presets, stream list, auto-route           │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  voice_eq/audio.py        AudioEngine                       │
│  - Start/stop pipewire filter-chain subprocess              │
│  - List/move sink inputs via pulsectl (pipewire-pulse)      │
└────────────┬───────────────────────────────┬──────────────────┘
             │                               │
             ▼                               ▼
┌────────────────────────┐    ┌───────────────────────────────┐
│  pipewire -c           │    │  pipewire-pulse / WirePlumber │
│  filter-chain.conf     │    │  Stream routing               │
│  (libpipewire-module-  │    │  pactl-compatible API         │
│   filter-chain)        │    └───────────────────────────────┘
└────────────────────────┘
```

## PipeWire filter graph

Defined in `config/filter-chain.conf.template` and rendered at runtime with preset values from `voice_eq/presets.py`.

```
[App FL/FR] → meetlevel_sink
                    ↓
              RNNoise (optional; noise_suppressor_stereo)
                    ↓
              ampL / ampR  (LADSPA amp_1181)
                    ↓
              SC4 stereo compressor  (sc4_1882)
                    ↓
              Fast lookahead limiter  (fast_lookahead_limiter_1913)
                    ↓
              meetlevel_out → hardware sink
```

### Why denoise before leveling?

Leveling boosts quiet speech into a target loudness window. Without denoise, quiet **noise** (fan hiss, poor remote mics) is boosted with the voice. RNNoise runs first so the compressor mostly sees speech.

### Why a preamp?

The SC4 compressor threshold only extends to **−30 dB**. Quiet meeting speech often sits below that, so compression never engages. The preamp boosts low-level signal into the compressor's range; the limiter prevents clipping on loud passages.

## Presets

Each preset in `presets.py` maps to LADSPA control values:

| Parameter | Role |
|-----------|------|
| `preamp_db` | Input boost before compression |
| `threshold_db` | SC4 threshold (−30 dB max) |
| `ratio` | Compression ratio |
| `attack_ms` / `release_ms` | Envelope timing |
| `knee_db` | Soft-knee width |
| `makeup_db` | Post-compression gain |
| `limit_db` | Output ceiling |

## Process lifecycle

1. **Start:** Write config from template → spawn `pipewire -c …` → wait for `meetlevel_sink` to appear.
2. **Route:** `pulse.sink_input_move(index, meetlevel_sink_index)`.
3. **Stop:** Restore moved streams → SIGTERM filter process → remove PID file.

## State persistence

`~/.cache/meetlevel/state.json` stores:

- Last selected preset key
- Auto-route toggle

Filter config and logs live alongside it in the same cache directory.

## Dependencies

| Layer | Package |
|-------|---------|
| Audio server | PipeWire, pipewire-pulse, WirePlumber |
| DSP | swh-plugins (LADSPA) |
| Routing API | pulsectl → libpulse |
| UI | GTK 4, libadwaita, PyGObject |

## Extension points

- **New presets:** Add entries to `PRESETS` in `presets.py`.
- **Auto-route patterns:** Extend `MEETING_PATTERNS` in `audio.py`.
- **Filter graph:** Edit `config/filter-chain.conf.template` (test with `pipewire -c` manually first).
