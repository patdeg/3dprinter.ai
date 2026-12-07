# Setup

Needs one Linux x86_64 machine that runs the slicers (the "slicer host") and any machine on the same LAN for the control scripts.

1. `cp .env.example .env`, fill in the printer addresses (give both printers a fixed address in your router).
2. Slicers (the repo and your STL files must sit at the **same absolute path** on the slicer host and on this machine, for example on a shared NFS folder): `SLICE_HOST=<ssh host> scripts/install-slicers.sh install`, then `check`. Orca is an AppImage (SHA-256 checked); Anycubic Slicer Next is an apt package from Anycubic's repository, which is **unsigned** (`trusted=yes`): the script prints the commands and you decide.
3. S1 control: `python3.13 -m venv v && v/bin/pip install anycubic-lan==0.1.3` (the version tested; `kobra.py` calls two private methods of it, so do not upgrade blindly); point the `kobra.py` shebang or run it with that python. On the printer: Settings > Network > LAN Mode (turns off the Anycubic cloud and app).
4. U1: nothing to install; Moonraker answers on port 7125. No password by default: keep it off the internet.
5. Give Claude Code or Codex the repo as its working directory. `CLAUDE.md` / `AGENTS.md` carry the rules; `skills/` holds ready-made Claude Code skills (copy to `.claude/skills/`).
