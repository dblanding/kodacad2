# How to use KodaCAD

Where to find things. New here? The [README](../README.md) says what
KodaCAD is and how to install it; this page is the way into everything
else.

## Getting help

KodaCAD explains itself, from the menu bar:

- **Help -> Help Topics...** opens the Help window: a short recipe for
  every tool and menu item, grouped like the menus (what it does,
  numbered steps, what it will not do).
- **Help -> What's This?**, then click a toolbar button: the window opens
  at that tool's topic.
- While a tool is running, type `?` in the line edit and press Enter:
  the window opens at that tool's topic.
- The **?** button in a dialog (Pull, Boolean, Shell and so on) shows the
  same text. In the Help window and the **?** windows, Ctrl+ and Ctrl-
  zoom the text, and a link to a longer explanation opens right there with
  a Back button.
- If something goes wrong: [what to send with a report](help/if-something-goes-wrong.md) (the crash log).

The topics are short recipes. For how an idea works, see the pages below;
for step-by-step practice, see the tutorials.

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
- [Booleans and their guard rails](concepts/booleans-and-guard-rails.md)
  -- the Working box, Cancel, the time and memory limits, the sanity check,
  and what to change when a Boolean is stopped.
- [Selecting and organizing groups of parts](concepts/selecting-groups.md)
  -- window and crossing boxes, and moving, coloring or deleting many
  parts at once.
- [Color: what is saved and what is only display](concepts/colors.md)
  -- Set Color, the pen, Color Faces and transparency.
- [Frames: choosing the axes for Position and arrays](concepts/frames.md)
  -- World, Workplane or Pick, and why a frame is a snapshot.

## Learn by doing (tutorials)

Step-by-step, with the finished files. Each one builds on the skills taught
in the previous one. (They also double as regression tests.)

- [Building the OCC Bottle](../tutorials/occ-bottle/README.md)
  -- the classic OpenCascade bottle from scratch: sketching, Pull,
  Fillet, Shell, and Undo/Redo, all on a single part.
- [Sketching a Jack-o'-Lantern](../tutorials/jack/README.md)
  -- a full workout of the 2D sketch toolbar, then a multi-profile Pull
  that carves the face into a pumpkin.
- [Exploring an assembly (as1-oc-214)](../tutorials/as1-oc-214/README.md)
  -- load a pre-built assembly two ways, use the XDE hierarchy viewer,
  and watch a fillet propagate across a shared instance.
- [Building Quaoar's Chassis](../tutorials/chassis/README.md)
  -- replicate (in KodaCAD) this C++ tutorial covering sibling assemblies,
  reparenting, shared instances, Position, and Undo/Redo
- [Building as1-oc-214 from its parts](../tutorials/build-as1-oc-214/README.md)
  -- the Exploring tutorial in reverse: start from five loose parts and rebuild the assembly,
  using nearly every Position dialog method.
- [Extracting the parts of as1-oc-214](../tutorials/extract-roots/README.md)
  -- the script that splits as1-oc-214 into the loose parts the tutorial
  above starts from. You do not need to run it.
- [Organizing an assembly (lathe)](../tutorials/lathe/README.md)
  -- turn a flat file, with every part a child of the root and cryptic
  names, into a hierarchy of functional subassemblies.
- [Defeaturing a part](../tutorials/defeaturing/README.md)
  -- remove holes and faces, and extend adjacent faces to heal the gap.
- [Lofting a hollow part](../tutorials/lofting/README.md)
  -- loft outer and inner profiles through a Workplane Set, then add a
  hole and fillets and defeature them away; build a set from existing
  workplanes and loft onto an existing part.
- [Moving faces](../tutorials/move-face/README.md)
  -- push and pull the faces of an imported L-bracket with a live
  preview, and what to do when OpenCascade cannot build an offset.
- [Framing a roof valley (shared instances, copies, To Face)](../tutorials/roof-valley/README.md)
  -- which rafters should be shared and which copied, a linear array of
  stubs, and cutting each stub's compound angle with Move Face -> To
  Face.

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
