#!/bin/bash
# Headless slice for the Anycubic Kobra S1 with Anycubic Slicer Next (run on the slicer host; no display needed).
#   s1-slice.sh part.stl [out-name] [--support] [--brim MM] [--layer 0.20] [--nozzle 0.4] [--filament PLA]
# Writes <project>/gcode/<out-name>.gcode.3mf  (the printer REFUSES plain .gcode: code 10537)
# Send it with: kobra.py (upload with curl -F gcode=@file, then kobra.py start NAME --yes). Never starts a print.
set -euo pipefail
[ -z "${SLICE_HOST:-}" ] || [ "$(hostname -s)" = "$SLICE_HOST" ] || { exec ssh "$SLICE_HOST" "$(printf '%q ' "$(readlink -f "$0")" "$(readlink -f "$1")" "${@:2}")"; }
STL="$(readlink -f "${1:?usage: s1-slice.sh part.stl [out-name] [opts]}")"; shift
NAME="$(basename "$STL" .stl)"; [[ "${1:-}" && "$1" != --* ]] && { NAME="$1"; shift; }
SUP=0; BRIM=0; LAYER=0.20; NOZ=0.4; FIL=Anycubic; FILTYPE=PLA
while [ $# -gt 0 ]; do case "$1" in --support) SUP=1;; --brim) BRIM="$2"; shift;; --layer) LAYER="$2"; shift;; --nozzle) NOZ="$2"; shift;; --filament) FILTYPE="$2"; shift;; *) echo "unknown $1" >&2; exit 2;; esac; shift; done
P=/usr/share/AnycubicSlicerNext/resources/profiles/Anycubic
MACH="$P/machine/Anycubic Kobra S1 $NOZ nozzle.json"
PROC="$P/process/${LAYER}mm Standard @Anycubic Kobra S1 $NOZ nozzle.json"
FILA="$P/filament/$FIL $FILTYPE @Anycubic Kobra S1 $NOZ nozzle.json"
for f in "$MACH" "$PROC" "$FILA"; do [ -f "$f" ] || { echo "missing profile: $f" >&2; exit 1; }; done
PROJ="$(dirname "$(dirname "$STL")")"; OUT="$PROJ/gcode"; mkdir -p "$OUT"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
if [ "$SUP" = 1 ] || [ "$BRIM" != 0 ]; then   # process overrides: tree supports on the plate, fixed outer brim
  SUP=$SUP BRIM=$BRIM python3 - "$PROC" "$T/proc.json" <<'PY'
import json,sys,os; d=json.load(open(sys.argv[1]))
if os.environ["SUP"]=="1": d.update(enable_support="1",support_type="tree(auto)",support_on_build_plate_only="1")
if float(os.environ["BRIM"]): d.update(brim_type="outer_only",brim_width=os.environ["BRIM"])
json.dump(d,open(sys.argv[2],"w"))
PY
  PROC="$T/proc.json"
fi
AnycubicSlicerNext --slice 0 --outputdir "$T" --export-3mf "$NAME.gcode.3mf" --load-settings "$MACH;$PROC" --load-filaments "$FILA" --arrange 1 --orient 0 "$STL" >"$T/log" 2>&1 || true
[ -s "$T/$NAME.gcode.3mf" ] || { grep -v trace "$T/log" | tail -5; echo "slice failed" >&2; exit 1; }
cp "$T/$NAME.gcode.3mf" "$OUT/"
grep -E "warning_message" "$T/result.json" | grep -v '""' || true
grep -E "^; (total filament used \[g\]|estimated printing time \(normal)" "$T/plate_1.gcode" | sed 's/^; //'
echo "-> $OUT/$NAME.gcode.3mf"
