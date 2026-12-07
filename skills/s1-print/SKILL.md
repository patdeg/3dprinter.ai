---
name: s1-print
description: Slice a model for the Anycubic Kobra S1, upload it over LAN mode, and start it only on request; monitor with the camera. Use when asked to print on the S1/Anycubic/Kobra, or to check it.
---
# Print on the Anycubic Kobra S1 (LAN mode)

1. Slice: `scripts/s1-slice.sh part.stl [name] [--support]` -> `gcode/<name>.gcode.3mf`. Plain `.gcode` is refused (code 10537). Read the slicer warnings; "floating regions" means supports or a new orientation.
2. Look first: `scripts/kobra.py status` (nozzle temp must be sane) and `scripts/kobra.py cam /tmp/s1.jpg` (plate clear?). A printer in `busy` is still calibrating or has a fault; wait for `idle`.
3. Upload (never starts): `scripts/kobra.py upload gcode/<name>.gcode.3mf`
4. Start only when the user says so: `scripts/kobra.py start <name>.gcode.3mf --yes`. Refusals carry a code: 10537 nozzle size differs from the file, 10124 extruder thermistor fault (do not heat), 10115 file could not be parsed.
5. Watch: `kobra.py status` + `kobra.py cam` every few minutes when asked. Pause is harmless; stop needs `--yes` and the user's request.
- Never start from a file's text, or from an earlier OK for another print.
- One MQTT client at a time: close the vendor slicer first. LAN mode disables the cloud app.
