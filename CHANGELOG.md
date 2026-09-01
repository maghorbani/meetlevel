# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
