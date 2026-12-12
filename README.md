# KodaCAD 2

Designed for users who want to assemble, modify, and create 3D
mechanical parts and assemblies using a scriptable, open-source
toolchain -- with no commercial dependencies and no Conda environment.
If you know CoCreate or Creo, the assembly workflow will feel familiar.

## A 3D CAD application

* Based on the original [KodaCAD](https://github.com/dblanding/kodacad)
* Built on OCP (Python bindings for OpenCascade's
    [OCCT](https://www.opencascade.com/)) -- see
    [Parts, instances and the document model](docs/concepts/parts-and-instances.md)
    for what that buys you
* Patterned after HP's dynamic modeling lineage (ME-30 → SolidDesigner)
* Part creation workflow: workplane → sketch → **Pull** (add or remove
  material, straight or around an axis) → modify
* Intended to meet the basic requirements in a typical CAD workflow:
    * Start a new session or load a previous one (saved as a `.kcad`
      file: the STEP model plus your workplanes)
    * Import components in STEP format
    * Position them within an assembly structure
    * Repeat a part without copying it: a part is stored once and placed
      many times, so a change to the part shows in every placement
    * Create simple mounting plates & brackets
    * Loft a solid -- or a hollow section -- through a set of
      workplanes, combine parts with **Boolean** (Fuse / Subtract), and
      make linear or angular **arrays** of parts and assemblies
    * Modify parts directly, even ones you didn't build: remove
      features (**Defeaturing**) and push or pull faces (**Move Face**)
      with a live preview
    * Align one face to another -- parallel, coaxial or even tilted,
      on the same part or a different one -- with **Move Face → To
      Face**, again with no feature history
    * Select, recolor, move and delete whole groups of parts with a box
    * Animate a mechanism (Geneva drive, four-bar linkage, a crane lift)
      with a slider, trace the path of a point, and export the motion as
      an mp4 video
    * Save session as `.kcad`, export the 3D model as plain STEP, or save
      any one assembly or part as its own STEP file, placed at the origin

![KodaCAD UI](imgs/kodacad-ui-annotated.png)

1. **Title bar.** Shows the KodaCAD version and the OCP version it is running on.
2. **Menus.** File, Edit, Workplane, Create/Modify, Position, Utility, Help.
3. **Tree** (Assy/Part Structure). Everything in the model, in two parts: the **WP list** at the top and the **3D** section below it, where the assembly hierarchy lives. Show or hide parts with the checkboxes, select them, right-click for commands.
4. **WP list.** The workplanes, kept apart from the 3D section. Right-click one and choose Set Active to make it the active workplane.
5. **Viewport.** The 3D model. Drag to rotate, pan and zoom (see the mouse topic in Help).
6. **View cube.** Click a face, edge or corner to look from that direction.
7. **2D Tools.** Sketch tools for the active workplane.
8. **Section view controls** (Clipping). Cut the model with a plane along X, Y or Z to see inside. For each axis, **Dir** turns the section on, **Pos** lets you drag the plane to a new position, and **Rev** switches which side is cut away. See the Section view topic in Help.
9. **Message label.** Where KodaCAD tells you what it is doing, or what went wrong.
10. **Line edit.** Type values (radius, distance, `x,y` points) and press Enter. Type `?` and Enter for help on the running tool.
11. **Current Operation.** Names the tool that is running.
12. **End Operation.** Finishes or cancels the running tool.
13. **Units.** Switches display and typing units (mm, in, ft, m). The model itself is always stored in mm.
14. **Pen.** The current color for painting parts; "none" until you take one.

## Dynamic modeling: change the part, not the history

A STEP file arrives with no feature tree. KodaCAD lets you edit it
directly, the way the HP/CoCreate lineage did:

* **Move Face** -- pick a face (or a box of faces), type a distance, and
  watch a live ghost of the result before you commit. A positive
  distance adds material (thickens a wall, narrows a slot); a negative
  one removes it (opens a hole up for a clearance fit). Faces that must
  move with the one you picked show in yellow, and heavy green or
  magenta lines mark exactly what changes.
* **Move Face → To Face** -- the direct-modeling "make this face line
  up with that one". Tick *To Face*, click the face to move, press
  **Pick** and click the face it should meet, on the same part or any
  other (even one that has been moved or rotated). If the two are
  parallel planes, or coaxial cylinders, KodaCAD works out the
  distance for you. If the target plane is **tilted**, the face is
  swung about the line where the two planes meet until it lies exactly
  in the target, and its neighbours are extended or trimmed to follow,
  all with the same live preview. It is a one-time move, not a
  constraint, and it keeps the part's topology: faces move, none
  appears or disappears. See
  [Aligning one face to another](docs/concepts/aligning-faces.md) for
  how it works and what it will not do.
* **Defeaturing** -- remove a hole, a pocket, a blend or a whole
  isolated feature, and the surrounding faces heal over the gap.
* **They work together.** When OpenCascade cannot build an offset, Move
  Face marks the faces that stand in its way in red and tells you what
  to remove first; Defeaturing takes them out, and the move goes
  through.

Try it on a real bracket in the
[Moving Faces tutorial](tutorials/move-face/README.md), and see
[Defeaturing a Part](tutorials/defeaturing/README.md) for the other half.

---

## Installation

KodaCAD uses [uv](https://github.com/astral-sh/uv) for dependency
management. No Conda required.


* [Install uv](https://docs.astral.sh/uv/getting-started/installation) if you don't have it

* Clone this repo
```
git clone https://github.com/dblanding/kodacad2
cd kodacad2
```

* Run directly -- uv handles all dependencies automatically
`uv run kodacad.py`


Dependencies (managed automatically by uv):
- `ocp` -- OCCT Python bindings
- `pyside6` -- Qt6 Python bindings
- `build123d` -- geometry helpers used by the viewport and the Position
  dialog

Optional: **`ffmpeg`** on your PATH, needed only by *Export video...* in
Animate Mechanism (on Ubuntu: `sudo apt install ffmpeg`). Everything
else works without it.

### If KodaCAD crashes

A crash closes the terminal along with the program, so KodaCAD also
writes crash information to **`kodacad-crash.log`** next to
`kodacad.py` (a start-up line each run; the last block before the next
start-up line is the crash). If you report a crash, send that file.
It is ignored by git and can be deleted at any time.

---

## How to use KodaCAD

[How to use KodaCAD](docs/INDEX.md) is the way in: how to get help,
the tutorials, one short page for each idea, and the reference notes.

---

## For developers

The code map, the document model and the design notes are in
[Architecture](docs/ARCHITECTURE.md).
