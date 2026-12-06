# Colour lithophane on the U1 (CMYW)

- Snapmaker Lab's colour lithophane generator, **Frame Style** (not Light Box, which wants an LED strip). Four filaments on four toolheads: cyan, magenta, yellow, white.
- Backlight: a 120 LED USB-C board (outer 156 x 120 mm, lit area 144 x 108 mm). Test-fit the board and cable position before printing a frame.
- Photo prep matters: remove background people, match the frame aspect ratio (140:104 or 104:140), and compare faces with the original (image generators change them).
- Slice the generator's project file (it holds the colour parts' overlap), not rebuilt STLs.
- Known first-print result: the pixel size is visible (resolution limited by the generator and the 0.4 mm nozzle) and bare LEDs make white hot-spots; add a diffuser sheet or air gap and dim the board.
