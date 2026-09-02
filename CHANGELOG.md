# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-09-02

### Added

- RNNoise denoise stage before leveling (optional toggle; plugin via `scripts/fetch-rnnoise.sh`)
- Packages and install script fetch/bundle `librnnoise_ladspa.so`

### Fixed

- Quiet-speech leveling no longer amplifies room/mic noise as aggressively when denoise is on

## [1.1.0] - 2026-09-01

### Added

- Live input/output spectrum meters (GStreamer + PipeWire taps)
- Horizontal output loudness window selector with draggable quiet/loud limits
- Custom preset derived from the selected output range
- Background task runner so PipeWire start/stop does not freeze the UI
- GStreamer dependencies in `install.sh` and `.deb` package

### Fixed

- Spectrum data parsing on Ubuntu PyGObject (`GstValueList` workaround)
- Custom GTK widgets render via Gsk snapshot (Cairo draw callbacks broken in PyGObject)
- Orphan filter processes and UI/state desync after closing the app
- Connect buttons and power toggle reliability; stop filter on app quit
- UI flicker from background polling disabling controls in a loop

## [1.0.0] - 2026-08-31

### Added

- **MeetLevel** — GTK4 desktop app for Ubuntu / PipeWire
- Virtual sink with preamp, SC4 compressor, and lookahead limiter
- Four leveling presets (Soft, Medium, Strong, Max)
- Auto-routing for common meeting and browser apps
- Manual per-stream routing UI
- English / Persian UI with system-locale detection on first launch
- `install.sh` launcher and desktop entry
- GitHub Actions CI and automated `.deb` releases on tags

### Fixed

- Quiet speech was not leveled because SC4 threshold alone could not reach low input levels; added stereo preamp stage before compression
