#!/bin/bash
# No network, no printer: proves start/stop/cancel refuse without --yes. Run after any change to u1.py or kobra.py.
cd "$(dirname "$0")/.."; fail=0
chk() { out=$("$@" 2>&1 | tail -1); case "$out" in *"needs --yes"*) echo "ok   $*";; *) echo "FAIL $*: $out"; fail=1;; esac; }
export U1_HOST=127.0.0.1 KOBRA_HOST=127.0.0.1
chk python3 -I scripts/u1.py start x.gcode
chk python3 -I scripts/u1.py cancel
if python3 -c "import aiohttp, anycubic_lan" 2>/dev/null; then chk python3 -I scripts/kobra.py start x.gcode.3mf; chk python3 -I scripts/kobra.py stop
else echo "skip kobra.py (pip install anycubic-lan==0.1.3 first)"; fi
exit $fail
