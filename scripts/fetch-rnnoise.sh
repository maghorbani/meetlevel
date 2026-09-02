#!/usr/bin/env bash
# Fetch werman RNNoise LADSPA plugin used by MeetLevel denoise stage.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${RNNOISE_VERSION:-v1.10}"
URL="https://github.com/werman/noise-suppression-for-voice/releases/download/${VERSION}/linux-rnnoise.zip"

DEST_USER="${XDG_DATA_HOME:-$HOME/.local/share}/meetlevel/ladspa"
DEST_VENDOR="${ROOT}/vendor/ladspa"
DEST_SYSTEM="${1:-}"

tmpdir="$(mktemp -d)"
cleanup() { rm -rf "${tmpdir}"; }
trap cleanup EXIT

echo "Downloading RNNoise LADSPA (${VERSION})..."
curl -fL --retry 3 -o "${tmpdir}/linux-rnnoise.zip" "${URL}"
unzip -qo -j "${tmpdir}/linux-rnnoise.zip" \
  'linux-rnnoise/ladspa/librnnoise_ladspa.so' \
  -d "${tmpdir}"

install_one() {
  local dest="$1"
  mkdir -p "${dest}"
  install -m 644 "${tmpdir}/librnnoise_ladspa.so" "${dest}/librnnoise_ladspa.so"
  echo "Installed ${dest}/librnnoise_ladspa.so"
}

install_one "${DEST_VENDOR}"
install_one "${DEST_USER}"
if [[ -n "${DEST_SYSTEM}" ]]; then
  install_one "${DEST_SYSTEM}"
fi
