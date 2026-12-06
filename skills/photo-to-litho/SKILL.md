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

## 4. Generate
Snapmaker Lab colour lithophane generator, **Frame Style**, with `*-litho.png`. Download the 3MF into
`projects/<name>/src/`. Check you got Frame Style (not Light Box) and the right photo (render the white part).
(An in-house generator is planned: see `docs/findings/color-lithophane.md`.)

## 5. Slice and print (U1)
Slice the generator's project, not rebuilt STLs (the colour parts overlap by design). On Orca 2.5.2, replace the
3MF's start, end and change-filament gcode with a known-good U1 project's first (`chamber_cooling_mode` breaks it).
Toolheads: cyan, magenta, yellow, white. About 2 h 20 min and 35 g for 104 x 140 mm. Start only on the user's word
(`u1-print` skill). The frame is a separate print (S1 or U1), upright with supports and a brim.

## 6. Look under light, then note
- Look at the **front**: text in the photo must read correctly. A mirrored image means you are looking at the back.
- Hot spots from bare LEDs: add a diffuser sheet or air gap, dim the board.
- Record in `projects/<name>/notes.md`: photo, crop, prep settings, generator settings, print time, what looked wrong.
