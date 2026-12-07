# Mind-to-Matter: the new frontier to turn your ideas to physical objects with AI

A small, honest toolkit that lets an AI coding agent take a request ("a 150% ornament with a name on it", "my photo as a colour lithophane") through modelling, slicing, upload, supervised printing and a record of what worked, on two real printers:

| Printer | Slicer (headless) | Control |
|---|---|---|
| Snapmaker U1 (4 toolheads) | OrcaSlicer 2.5.2 | Moonraker API |
| Anycubic Kobra S1 | Anycubic Slicer Next 2.0 | LAN mode (MQTT + HTTP) |

The point is the loop and the guard rails, not the scripts:

1. **Plain files, plain commands.** Every verb is a script that prints what it did. No daemon.
2. **The AI proposes, you start.** Upload is free; `start` and `stop` need `--yes` and your word. `--yes` is a speed bump, not a lock: any agent can type it, so the repo ships a Claude Code setting (`.claude/settings.json`) that makes it ask you first. Rules live in `AGENTS.md`/`CLAUDE.md`.
3. **Look before heating.** Check temperatures and a camera frame first, and keep checking while it prints: status numbers can look perfect while nothing is being printed.
4. **Write down what the hardware taught you** (`docs/findings/`): the S1 refuses plain gcode, the upload field must be called `gcode`, the camera needs a start command.

## Use it
```bash
cp .env.example .env                     # fill in your printer addresses
set -a; . ./.env; set +a                 # the scripts read these from the environment
scripts/install-slicers.sh check         # both slicers + headless smoke slice
scripts/check-guards.sh                 # proves start/stop refuse without --yes (no printer needed)
scripts/s1-slice.sh part.stl             # -> gcode/part.gcode.3mf
scripts/kobra.py status && scripts/kobra.py cam frame.jpg
scripts/kobra.py upload gcode/part.gcode.3mf
# you decide: scripts/kobra.py start part.gcode.3mf --yes
```
Then open the repo in Claude Code or Codex and say what you want made. Start with `docs/idea-to-object.md`; setup is in `docs/setup.md`; `skills/` has Claude Code skills (`u1-check`, `u1-print`, `s1-print`, `photo-to-litho`).

## Status
Works on the author's two printers (Kobra S1 fw 2.7.2.7, U1 stock firmware). The S1 path was first run end-to-end on 2026-12-06; read `docs/findings/` for what is confirmed and what is a guess. `scripts/photo-clean.py` is the one script that leaves your LAN: it sends a photo to Google's image model through the Demeterics API, only when you add `--go`, at about 8 cents per image. Not affiliated with Anycubic, Snapmaker, OrcaSlicer, Google or Demeterics. The S1 path uses the community library [`anycubic-lan`](https://github.com/Nino6689/anycubic-lan). Printers heat and move: you are responsible for supervising them.

MIT licensed.
