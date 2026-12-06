#!/bin/bash
# Set SLICE_HOST=<ssh host> to run remotely, or leave unset on the slicer host itself.
# Install/verify the two headless slicers on the slicer host (x86_64 Ubuntu 24.04).  Idempotent. a non-x86_64 host cannot run them.
#   install-slicers.sh check      versions + headless smoke test of both (default, changes nothing)
#   install-slicers.sh install    download Orca AppImage (SHA-256 checked) and print the apt commands for Slicer Next
# U1 -> OrcaSlicer 2.5.2 via u1-slice.py        S1 -> Anycubic Slicer Next via s1-slice.sh
set -euo pipefail
[ -z "${SLICE_HOST:-}" ] || [ "$(hostname -s)" = "$SLICE_HOST" ] || exec ssh "$SLICE_HOST" "$(readlink -f "$0")" "$@"
D="$(dirname "$(readlink -f "$0")")/.."
ORCA_V=2.5.2; ORCA_F="OrcaSlicer_Linux_AppImage_Ubuntu2404_V$ORCA_V.AppImage"
ORCA_SHA=22fa88884dec3fdbd29e90cba9912fcff6fb57a60b1bdc1a6c189c61a6b0a870   # GitHub release digest for v2.5.2
ORCA_DIR=~/.local/opt/3d/orcaslicer
case "${1:-check}" in
install)
  mkdir -p "$ORCA_DIR"
  if [ ! -f "$ORCA_DIR/$ORCA_F" ]; then
    curl -fL -o "$ORCA_DIR/$ORCA_F.part" "https://github.com/SoftFever/OrcaSlicer/releases/download/v$ORCA_V/$ORCA_F"
    echo "$ORCA_SHA  $ORCA_DIR/$ORCA_F.part" | sha256sum -c - && mv "$ORCA_DIR/$ORCA_F.part" "$ORCA_DIR/$ORCA_F" && chmod +x "$ORCA_DIR/$ORCA_F"
  fi
  ln -sfn "$ORCA_F" "$ORCA_DIR/orcaslicer.AppImage"; echo "Orca $ORCA_V ok"
  if ! dpkg -s anycubicslicernext >/dev/null 2>&1; then cat <<'TXT'
Slicer Next is an apt package (needs root; run these yourself):
  echo 'deb [arch=amd64 trusted=yes] https://cdn-universe-slicer.anycubic.com/prod noble main' | sudo tee /etc/apt/sources.list.d/acnext.list
  sudo apt update && sudo apt install anycubicslicernext
(trusted=yes skips signature checks: Anycubic's repo is unsigned. Decide whether you accept that.)
TXT
  else echo "Slicer Next already installed"; fi ;;
check)
  echo "xvfb/display needed: no (both slice with DISPLAY unset)"
  ~/.local/opt/3d/orcaslicer/orcaslicer.AppImage --help 2>&1 | grep -m1 -i orcaslicer || echo "Orca MISSING"
  dpkg -s anycubicslicernext 2>/dev/null | grep -m1 ^Version || echo "Slicer Next MISSING"
  STL="$D/projects/calibration-block/out/calibration-block.stl"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  python3 "$D/scripts/u1-slice.py" "$T/u1.gcode" "$STL" >/dev/null 2>&1 && [ -s "$T/u1.gcode" ] && echo "U1 smoke slice (Orca): OK" || echo "U1 smoke slice (Orca): FAILED"
  mkdir -p "$T/p/out" "$T/p/gcode"; cp "$STL" "$T/p/out/t.stl"
  "$D/scripts/s1-slice.sh" "$T/p/out/t.stl" >/dev/null 2>&1 && [ -s "$T/p/gcode/t.gcode.3mf" ] && echo "S1 smoke slice (Slicer Next): OK" || echo "S1 smoke slice (Slicer Next): FAILED" ;;
*) echo "usage: $0 check|install" >&2; exit 2 ;;
esac
