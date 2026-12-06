#!/bin/bash
# Fetch the Anycubic printer profiles from OrcaSlicer's GitHub (main branch) on demand.
#   orca-profiles.sh [vendor]        default vendor: Anycubic (any folder name under resources/profiles/)
# Output: <repo>/printers/orca-profiles/<vendor>/  + COMMIT.txt (upstream commit). Read-only download, nothing installed.
set -euo pipefail
V="${1:-Anycubic}"
OUT="$(dirname "$(readlink -f "$0")")/../printers/orca-profiles/$V"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
git clone -q --depth 1 --filter=blob:none --sparse https://github.com/SoftFever/OrcaSlicer "$T/o"
git -C "$T/o" sparse-checkout set --no-cone "/resources/profiles/$V/" "/resources/profiles/$V.json"
SRC="$T/o/resources/profiles"
[ -d "$SRC/$V" ] || { echo "no such vendor: $V" >&2; exit 1; }
mkdir -p "$OUT"; rsync -rt --no-perms --no-owner --no-group --delete "$SRC/$V/" "$OUT/"; cp "$SRC/$V.json" "$OUT/../$V.json" 2>/dev/null || true
git -C "$T/o" log -1 --format='%H %cd' > "$OUT/COMMIT.txt"
echo "fetched $V: $(find "$OUT" -name '*.json' | wc -l) profiles, upstream $(cut -c1-8 "$OUT/COMMIT.txt")"
echo "Kobra S1 0.4 files: $(find "$OUT" -name '*Kobra S1 0.4*' | wc -l)  ->  $OUT"
