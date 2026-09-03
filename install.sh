#!/usr/bin/env bash
# Install system packages needed by MeetLevel (Ubuntu 24.04+)
set -euo pipefail

echo "Installing system dependencies..."
sudo apt-get update
sudo apt-get install -y \
  pipewire \
  pipewire-pulse \
  wireplumber \
  swh-plugins \
  python3-venv \
  python3-gi \
  gir1.2-gtk-4.0 \
  gir1.2-adw-1 \
  gstreamer1.0-plugins-good \
  gstreamer1.0-plugins-base \
  gstreamer1.0-pipewire \
  gir1.2-gstreamer-1.0

ROOT="$(cd "$(dirname "$0")" && pwd)"
python3 -m venv --system-site-packages "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install -U pip
"$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"

mkdir -p "$ROOT/bin"
cat > "$ROOT/bin/meetlevel" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$ROOT/.venv"

if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv --system-site-packages "$VENV"
  "$VENV/bin/pip" install -r "$ROOT/requirements.txt"
fi

cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
exec "$VENV/bin/python" -m voice_eq "$@"
EOF
chmod +x "$ROOT/bin/meetlevel" "$ROOT/scripts/fetch-rnnoise.sh"
"$ROOT/scripts/fetch-rnnoise.sh" || echo "Warning: RNNoise download failed; denoise will be unavailable until you run scripts/fetch-rnnoise.sh"

DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$DESKTOP_DIR"
sed "s|@ROOT@|$ROOT|g" "$ROOT/data/meetlevel.desktop" \
  > "$DESKTOP_DIR/meetlevel.desktop"
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo
echo "Done. Run:"
echo "  $ROOT/bin/meetlevel"
echo "Or search for MeetLevel in your application menu."
