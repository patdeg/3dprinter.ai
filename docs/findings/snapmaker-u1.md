# Snapmaker U1

- Moonraker API on port 7125; no password unless you set one. Scripts: `u1.py` (status, upload, start, pause, cancel), `u1-snapshot.py` (camera; the chamber light is switched on for the picture and restored).
- Slicing uses OrcaSlicer 2.5.2 headless. Multi-colour: one STL per colour, each mapped to a toolhead; move the wipe tower when you scale the model (`wipe_tower_x/y`) or slicing fails with "G-code conflicts".
- A Snapmaker-exported 3MF does not slice directly in Orca 2.5.2: its start gcode uses `chamber_cooling_mode`. Replace start, end and change-filament gcode with those from a known-good Orca project for the U1.
- Camera shows the plate only when the bed is low; never claim a clear bed from a parked-head picture.
- If your STL folder is on a network share, caching can hide a file just written on another host; retry the upload.
