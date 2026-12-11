# KodaCAD documentation index

Where to find things. If you only read one page first, read the
[README](../README.md).

## How things work (concepts)

One short page per idea; each is the single place that idea is explained.

- [Sessions and files: .kcad, STEP, Load, Import](concepts/sessions-and-files.md)
  -- what a session file is, what Save/Load/Import/Export each do, what is
  not saved, and why `/` stays clean.
- [Undo and Redo: what is covered](concepts/undo-redo.md)
  -- the 3D model only: what each step is, what is outside it
  (workplanes and sketches), and how long the history lasts.
- [Workplanes and workplane sets](concepts/workplanes-and-sets.md)
  -- what a workplane is, why a sketch travels with it, why workplanes sit
  outside the model, and how a set groups them for Loft.
- [The active part (and the active workplane)](concepts/the-active-part.md)
  -- what Set Active does, which tools use it, and when it is cleared.
- [Aligning one face to another (Move Face: To Face)](concepts/aligning-faces.md)
  -- how a face is moved to meet a target face (parallel, coaxial or
  tilted, on any part), and what it will not do.
- [Units: what you see and what is stored](concepts/units.md)
  -- everything is held in millimeters; the Units button changes only
  what you see and type.
- [Parts, instances and the document model](concepts/parts-and-instances.md)
  -- a part is defined once and placed many times: what Share and Copy
  mean, and what an edit or a delete does to the other placements.

## Learn by doing (tutorials)

Step-by-step, with the finished files. The README lists them with
descriptions; the folders are:

- [Building Quaoar's Chassis](../tutorials/chassis/README.md)
- [Exploring an assembly (as1-oc-214)](../tutorials/as1-oc-214/README.md)
- [Building as1-oc-214 from its parts](../tutorials/build-as1-oc-214/README.md)
- [Extracting the parts of as1-oc-214](../tutorials/extract-roots/README.md)
- [Organizing an assembly (lathe)](../tutorials/lathe/README.md)
- [Sketching a Jack-o'-Lantern](../tutorials/jack/README.md)
- [Building the OCC Bottle](../tutorials/occ-bottle/README.md)
- [Defeaturing a part](../tutorials/defeaturing/README.md)
- [Lofting a hollow part](../tutorials/lofting/README.md)
- [Moving faces](../tutorials/move-face/README.md)
- [Framing a roof valley (shared instances, copies, To Face)](../tutorials/roof-valley/README.md)

## Reference (for using KodaCAD)

- [Help topics: one short recipe per tool (the in-app Help window)](help/README.md)
- [Animate Mechanism: writing a mechanism file](MECHANISMS.md)

## Design notes and project records (for contributors)

How KodaCAD is built, and the record of how it got here.

- [Undo/Redo implementation notes](UNDO-REDO-DESIGN.md)
- [Architecture](ARCHITECTURE.md) -- code map, the document model, and
  the picking and sketch-engine designs
- [Manual regression checklist](TESTING_CHECKLIST.md)
- [Development log](DEVELOPMENT_LOG.md)
- [TODO and deferred ideas](../TODO.md)

## Keeping the docs organized

- [Writing and organizing the docs](WRITING_DOCS.md) -- the rules that
  keep this set from sprawling.
