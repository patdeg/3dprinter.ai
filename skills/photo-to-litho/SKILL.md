---
name: photo-to-litho
description: Turn a camera photo into a printed, backlit colour lithophane (CMYW on a 4-toolhead printer, LED backlight board, printed frame). Use when asked to make a lithophane, a photo frame print, or to improve one that came out badly.
---
# Photo to colour lithophane

The loop: **photo -> clean -> prepare + preview -> generate -> slice -> print -> look under light -> note.**
Every paid call and every print needs the user's word. Faces are the user's family: never change them, never publish them.

## 1. Choose and check the photo
- Subjects large in the frame, even light, no harsh shadow on faces. The colour layer is coarse
  (Snapmaker Lab: 0.8 mm per colour pixel, about 130 x 175 colour pixels for a 104 x 140 mm image), so a face
  needs to cover at least a quarter of the width to keep its features.
- Decide portrait (104:140) or landscape (140:104) from the frame you will print.

## 2. Clean (optional, paid: about $0.07 per image)
`scripts/photo-clean.py photo.jpg [--landscape] [--extra "remove the man on the left"]` prints the prompt and the
cost; add `--go` only after the user agrees. One image per call, no retries; stop on any 429 or quota error.
Then **compare the faces with the original side by side**. Image models change faces and garble text: reject and
retry with a sharper `--extra`, or skip cleaning.

## 3. Prepare and preview (free, local)
`scripts/litho-prep.py photo-clean-1.png [--landscape] [--crop L,T,R,B]` writes:
- `*-litho.png`: cropped to the frame, no pure black or pure white, lifted shadows, local contrast, saturation +15%.
- `*-preview.png`: prepared image next to a simulation of the coarse colour grid. Show it to the user.
  If the faces or text are mush in the simulation, they will be mush in the print: crop tighter and try again.
  Watch the sky: colour steps show as bands (the first print had one).

## 4. Generate (in-house)
`scripts/litho.py photo-litho.png out/<name> --grid 0.4 --dither [--lut lut.json] [--landscape]` writes
cyan/magenta/yellow/white STLs (108 x 144 mm panel, up to 2.6 mm) and `preview.png`. Show the preview first.
View it from the **relief side**, LEDs behind the smooth face: the white relief in front smooths the dither (print 2
looked far better that way). `--bed-view` mirrors it for the smooth face: sharper but grainy and harsh.
Dithering gives better colour but roughly doubles print time (0.6 mm grid: about 6 h vs 3.5 h).
Fallback: Snapmaker Lab, Frame Style (coarser 0.8 mm colour, darkens with magenta).

### Calibrate once per filament set
1. `scripts/litho.py --swatch calibration/` and print it (U1, about 50 min).
2. Photograph it smooth side to the camera on the lit LED board, room dimmed, exposure and white balance locked;
   print `skills/photo-to-litho/color-reference.pdf` and photograph it with the same settings.
3. `scripts/litho-calibrate.py swatch.jpg calibration/swatch.json lut.json --chart chart.jpg --debug check.png`;
   check that the red boxes sit inside the tiles. Then pass `--lut lut.json` to litho.py.
   Trust the measured LUT: a softer per-layer model printed far too dark and red (test 2026-12-07). With opaque-ish
   filaments one 0.1 mm layer is already strong, so pale colours (skin) can only be a dither of white and strong
   dots: blotchy unless a diffuser sits a few mm in front. Proof a face first with `--size 60x40` on a crop (1.5 h).

## 5. Slice and print (U1)
`u1-slice.py out.gcode cyan.stl:1 magenta.stl:2 yellow.stl:3 white.stl:4 --set layer_height=0.1
--set initial_layer_print_height=0.2 --set sparse_infill_density=100% --set sparse_infill_pattern=rectilinear
--set wall_generator=classic --set wall_loops=1 --set resonance_avoidance=0 --set prime_volume=20
--set wipe_tower_x=20 --set wipe_tower_y=20` (tower off the panel, or slicing fails). About 36 g. Start only on the user's word
(`u1-print` skill). The frame is a separate print (S1 or U1), upright with supports and a brim.

## 6. Look under light, then note
- Look at the **relief side** (or the smooth side for `--bed-view`): text must read correctly.
- Hot spots from bare LEDs: add a diffuser sheet or air gap, dim the board.
- Record in `projects/<name>/notes.md`: photo, crop, prep settings, generator settings, print time, what looked wrong.
