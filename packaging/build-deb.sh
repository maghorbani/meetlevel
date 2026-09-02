#!/usr/bin/env bash
# Build meetlevel_${VERSION}_amd64.deb from the repository root.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${VERSION:?Set VERSION (e.g. 1.0.0)}"
ARCH="${ARCH:-amd64}"
PKG="meetlevel"
STAGING="$(mktemp -d)"
DEB_DIR="${STAGING}/${PKG}_${VERSION}_${ARCH}"
INSTALL_ROOT="${DEB_DIR}/usr/lib/meetlevel"

cleanup() { rm -rf "${STAGING}"; }
trap cleanup EXIT

mkdir -p "${DEB_DIR}/DEBIAN"
mkdir -p "${INSTALL_ROOT}"
mkdir -p "${DEB_DIR}/usr/bin"
mkdir -p "${DEB_DIR}/usr/share/applications"

cp -a "${ROOT}/voice_eq" "${INSTALL_ROOT}/"
cp -a "${ROOT}/config" "${INSTALL_ROOT}/"
cp "${ROOT}/requirements.txt" "${INSTALL_ROOT}/"
cp "${ROOT}/LICENSE" "${ROOT}/README.md" "${INSTALL_ROOT}/"

# Bundle RNNoise LADSPA (downloaded at build time if missing).
LADSPA_DIR="${INSTALL_ROOT}/ladspa"
mkdir -p "${LADSPA_DIR}"
if [[ ! -f "${ROOT}/vendor/ladspa/librnnoise_ladspa.so" ]]; then
  chmod +x "${ROOT}/scripts/fetch-rnnoise.sh"
  "${ROOT}/scripts/fetch-rnnoise.sh"
fi
install -m 644 "${ROOT}/vendor/ladspa/librnnoise_ladspa.so" \
  "${LADSPA_DIR}/librnnoise_ladspa.so"

install -m 755 "${ROOT}/packaging/usr/bin/meetlevel" "${DEB_DIR}/usr/bin/meetlevel"
sed "s|@VERSION@|${VERSION}|g" "${ROOT}/packaging/debian/control" > "${DEB_DIR}/DEBIAN/control"
install -m 755 "${ROOT}/packaging/debian/postinst" "${DEB_DIR}/DEBIAN/postinst"

sed "s|@ROOT@/bin/meetlevel|/usr/bin/meetlevel|g" "${ROOT}/data/meetlevel.desktop" \
  > "${DEB_DIR}/usr/share/applications/meetlevel.desktop"

mkdir -p "${ROOT}/dist"
OUTPUT="${ROOT}/dist/${PKG}_${VERSION}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "${DEB_DIR}" "${OUTPUT}"
echo "Built ${OUTPUT}"
