# The idea-to-object loop

```
idea ──> model ──> slice ──> check ──> send ──> start ──> watch ──> inspect ──> note
 you     OpenSCAD   headless   dims,     upload   on your  camera +   you, with   what worked
 + AI    (STL)      Orca /     temps,    only     word     status     the object  (findings/)
                    Slicer     plate
                    Next
```

| Step | Who | Rule |
|---|---|---|
| idea | you | one sentence is enough; say size, material, who it is for |
| model | AI | parametric OpenSCAD, every dimension a named variable in mm; render headless; check the bounding box |
| slice | AI | the slicer that fits the printer (see below); read every warning |
| check | AI | temperatures sane, plate clear (camera), filament loaded, file fits the volume |
| send | AI | upload only |
| start | **you** | the AI starts only after an explicit "print it" |
| watch | AI | status + a camera frame every few minutes; pause only if asked or the print is clearly failing |
| inspect | you | the AI cannot judge a lithophane, a fit or a colour from a webcam |
| note | AI | record settings that worked and what to change |

Two printers, two slicers, one set of verbs: see `AGENTS.md`.
