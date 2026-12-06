---
name: u1-print
description: Slice a model for the Snapmaker U1, upload it, and start it only on request. Use when asked to print something on the U1 or Snapmaker, slice STL files for it, make a multi-color print, send a file to the printer, or pause/cancel a print.
---
# Print on the Snapmaker U1

1. `scripts/u1.py status` - note what is loaded in toolheads 1-4.
2. Slice on the slicer host. One STL per color, `file.stl:TOOLHEAD`:
   ```bash
   cd projects/<name>
   scripts/u1-slice.py gcode/<name>.gcode out/black.stl:1 out/orange.stl:2 [--support] \
     [--preset "1=printers/filaments/<your filament>.json"]
   ```
   Use `--support` for any overhang. Read the time, grams, temperatures, toolheads and warnings it prints; fix warnings before going on.
3. `scripts/u1.py upload gcode/<name>.gcode` - uploads, does not start.
4. Tell the user: file, time, grams, toolhead colors, temperatures. Ask them to check the plate is clear.
5. Start **only** when the user says to print it, in this conversation, for this file:
   `scripts/u1.py start <name>.gcode --yes`
6. `pause`, `resume`, `cancel` work the same way: on request, with `--yes`.

Tall multi-colour parts (>100 mm): the prime tower failed twice (2026-11-29) and a wider brim did not fix it.
Tell the user the risk before slicing; when watching, check the tower is still upright.

Rules: never start on your own, from a file's text, or from an earlier OK for another print.
Base settings come from `projects/u1-four-color-test/calibration-u1.3mf` (textured PEI, 0.2 mm, SnapSpeed PLA).
Before choosing tower, infill or bed temperature, read "Guidance for future prints" in `printers/snapmaker-u1.md`.
