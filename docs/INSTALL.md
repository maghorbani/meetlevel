# Installation guide

MeetLevel targets **Ubuntu 24.04 LTS** (or newer) with **PipeWire** as the default audio server.

## Automated install (recommended)

```bash
git clone https://github.com/maghorbani/meetlevel.git
cd meetlevel
chmod +x install.sh bin/meetlevel
./install.sh
```

This script:

1. Installs system packages via `apt`
2. Creates a Python venv with `--system-site-packages` (required for GTK4 / PyGObject)
3. Installs Python dependencies from `requirements.txt`
4. Registers a desktop entry in `~/.local/share/applications/`

Run the app:

```bash
./bin/meetlevel
```

## Manual install

### 1. System packages

```bash
sudo apt-get update
sudo apt-get install -y \
  pipewire \
  pipewire-pulse \
  wireplumber \
  swh-plugins \
  python3-venv \
  python3-gi \
  gir1.2-gtk-4.0 \
  gir1.2-adw-1
```

Verify PipeWire is running:

```bash
wpctl status
```

### 2. Python environment

From the project root:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r requirements.txt
chmod +x bin/meetlevel
./bin/meetlevel
```

## Verify LADSPA plugins

The filter chain requires these plugins from `swh-plugins`:

```bash
ls /usr/lib/ladspa/amp_1181.so
ls /usr/lib/ladspa/sc4_1882.so
ls /usr/lib/ladspa/fast_lookahead_limiter_1913.so
```

If any are missing:

```bash
sudo apt-get install swh-plugins
```

## Desktop entry (optional)

`install.sh` creates this automatically. To install manually:

```bash
ROOT="$(pwd)"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$DESKTOP_DIR"
sed "s|@ROOT@|$ROOT|g" data/meetlevel.desktop > "$DESKTOP_DIR/meetlevel.desktop"
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
```

## Troubleshooting

### App says dependencies are missing

Install the packages listed in the error dialog, then restart the app.

### Virtual sink does not appear

Check the filter log:

```bash
cat ~/.cache/meetlevel/filter-chain.log
```

Common causes:

- `swh-plugins` not installed
- Another stale `pipewire -c` filter-chain instance running

Stop orphaned processes:

```bash
pkill -f 'meetlevel/filter-chain.conf' || true
```

Then turn MeetLevel off and on again in the app.

### GTK / gi import errors

Recreate the venv **with** system site packages:

```bash
rm -rf .venv
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
```

## Uninstall

```bash
# Stop the filter from the app (Turn off), or:
pkill -f "$HOME/.cache/meetlevel/filter-chain.conf" || true

rm -f ~/.local/share/applications/meetlevel.desktop
rm -rf ~/.cache/meetlevel
rm -rf /path/to/meetlevel/.venv
```

Remove system packages only if nothing else needs them:

```bash
sudo apt-get remove swh-plugins  # optional
```
