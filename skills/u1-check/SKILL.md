---
name: u1-check
description: Check the Snapmaker U1 printer without changing anything - state, progress, loaded filament, temperatures, and a camera picture. Use when asked what the printer is doing, whether a print is finished or going well, what colors are loaded, or to look at the printer.
---
# Check the Snapmaker U1

Run on a home-network computer (the slicer host):

```bash
scripts/u1.py status                 # state, progress, filament per toolhead, temps, Z
scripts/u1-snapshot.py /tmp/u1.jpg   # turns the chamber light on, one picture, light back
```

- The plate is **out of view when it is parked low**. Z is only meaningful when homed. The bright box on the right is the purge chute, not the plate. Say so; never claim the bed is clear from such a picture.
- Pictures show the home: keep them out of the repo, delete them when done.
- Looking is all this skill does. Moving, heating or homing needs the user's request.
- Unreachable: ping $U1_HOST; the screen can show an address after Wi-Fi stalls, restart the printer.
- API key: read from `.env` by the scripts. Never print it or open that file in chat.

## Watching a print (when the user asks for it; interval and pause permission come from them)
As soon as a picture looks wrong, do not wait for the next round: take two more pictures at once and
have each of the three judged by a separate agent, asked neutrally to check every tall structure.
Pause only if all three say it is failing (or as the user directs). Never cancel or resume unasked.
