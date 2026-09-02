# MeetLevel

[![CI](https://github.com/maghorbani/meetlevel/actions/workflows/ci.yml/badge.svg)](https://github.com/maghorbani/meetlevel/actions/workflows/ci.yml)

Level meeting playback loudness on Linux. **MeetLevel** sits between an app's audio output and your speakers or headphones, boosting quiet voices and taming loud ones so participants sound more consistent.

Built for **Ubuntu 24.04+** with **PipeWire**.

```
Meeting app  →  MeetLevel (RNNoise → preamp → compressor → limiter)  →  Speakers / headphones
```

## Features

- Virtual PipeWire sink with AGC-like leveling (preamp + SC4 + lookahead limiter)
- **RNNoise denoise before leveling** (cuts mic/room noise that would otherwise be amplified)
- Four presets: Soft, Medium, Strong, Max
- Auto-route common meeting apps and browsers (Zoom, Teams, Discord, Chrome, Firefox, Brave, …)
- Manual connect/disconnect per audio stream
- GTK4 desktop UI (English / Persian)
- Live input/output spectrum meters
- Interactive output loudness window (drag edges / shift)

## Quick start

### From GitHub Releases (recommended)

Download the latest `meetlevel_*_amd64.deb` from [Releases](https://github.com/maghorbani/meetlevel/releases), then:

```bash
sudo apt install ./meetlevel_1.0.0_amd64.deb
meetlevel
```

### From source

```bash
git clone https://github.com/maghorbani/meetlevel.git
cd meetlevel
./install.sh
./bin/meetlevel
```

Or search for **MeetLevel** in your application menu after install.

### Manual install (if dependencies are already present)

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
./bin/meetlevel
```

## Usage

1. Open the app and click **Turn on**.
2. Start your meeting or play audio in VLC, a browser, etc.
3. Click **Connect** on the stream in the list, or enable **Auto-connect meeting/browser apps**.
4. Choose **Medium** or **Strong** for typical meetings.

Closing the window does **not** stop the audio filter. Use **Turn off** inside the app to fully disable it.

See [docs/USAGE.md](docs/USAGE.md) for details.

## Requirements

| Component | Purpose |
|-----------|---------|
| PipeWire + pipewire-pulse | Audio routing |
| WirePlumber | Session management |
| swh-plugins | LADSPA SC4 compressor, amp, and lookahead limiter |
| Python 3.10+ | Application runtime |
| GTK 4 + libadwaita | Desktop UI |
| python3-gi | GObject introspection bindings |
| pulsectl | Move streams onto the virtual sink |

Install everything with `./install.sh` on Ubuntu.

## Project layout

```
meetlevel/
├── bin/meetlevel                    # Launcher script
├── config/
│   └── filter-chain.conf.template   # PipeWire filter graph template
├── data/meetlevel.desktop           # Desktop entry template
├── docs/                            # Guides
├── voice_eq/                        # Python package
│   ├── app.py                       # GTK UI
│   ├── audio.py                     # PipeWire / Pulse control
│   └── presets.py                   # Leveling presets
├── install.sh
├── pyproject.toml
└── requirements.txt
```

Runtime files are written to `~/.cache/meetlevel/`.

## How it works

1. A dedicated `pipewire -c filter-chain.conf` process creates a virtual sink named `meetlevel_sink`.
2. Audio routed to that sink passes through preamp, SC4 compressor, and a lookahead limiter.
3. Processed audio is forwarded to your default hardware sink.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for more detail.

## Releases

Tagged releases (`v*`) automatically build a `.deb` package and source tarball via GitHub Actions. See [docs/RELEASE.md](docs/RELEASE.md).

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

MIT — see [LICENSE](LICENSE).

## Privacy

Do **not** commit personal recordings, meeting audio, or voice samples. The `analysis/` directory and common media formats are gitignored for this reason.
