# KodaCAD 2

**History-free 3D direct-modeling CAD for Linux, Windows, and macOS.**

Inspired by HP's dynamic modeling lineage (ME-30 → SolidDesigner → CoCreate), KodaCAD lets you create mechanical parts, build assemblies, and edit imported STEP files directly—without managing a fragile parametric feature tree. Built entirely on open-source Python tools (`OCP`, `PySide6`, and `uv`), it runs natively wherever Python runs.

## Core Capabilities

* **Direct Part Creation:** Sketch on disposable workplanes and use **Pull** (extrude or revolve) to add or remove solid material.
* **History-Free STEP Editing:** Import third-party STEP geometry and modify it natively without rebuilding a recipe.
* **Live Push/Pull & Alignment:** Use **Move Face** with real-time previews, or snap planar and cylindrical faces together—even at tilted angles—with **Move Face → To Face**.
* **Smart Feature Removal:** Strip away unwanted holes, pockets, or blends with **Defeaturing**, automatically healing surrounding surfaces.
* **Lightweight Assemblies:** Build top-down assemblies, create linear or polar arrays, and reuse shared part instances that update everywhere when modified.
* **Mechanism Motion:** Animate linkages and export movement studies to `.mp4` (via `ffmpeg`).
* **Open File Formats:** Save sessions as `.kcad` (STEP geometry plus workplanes) or export standalone STEP files.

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

## Showcase: Linn Cove Viaduct Construction Model

To stress-test KodaCAD's assembly, lofting, and mechanism animation tools, I modeled the American S-20 stiff-leg crane lifting and placing Segment 65 of the curved [Linn Cove Viaduct](https://github.com/dblanding/Linn-Cove-Viaduct).



https://github.com/user-attachments/assets/b1d70dd2-c8dc-4759-b88a-180c9636b7af



## Quickstart & Installation

KodaCAD runs on **Linux, Windows, and macOS** using `uv`—no Conda environment or commercial CAD kernel required.

1. Install [uv](https://astral.sh "uv installation guide") if you do not already have it.
2. Clone the repository and launch:

```bash
git clone git@github.com:dblanding/kodacad2.git
cd kodacad2
uv run kodacad.py
```
All Python dependencies (ocp, pyside6, and build123d) are resolved and installed automatically on first run. (Optional: install ffmpeg on your system PATH if you want to export mechanism animations as .mp4 videos.)

## How to use KodaCAD

[How to use KodaCAD](docs/INDEX.md) is the way in: how to get help,
the tutorials, one short page for each idea, and the reference notes.

---

## For developers

The code map, the document model and the design notes are in
[Architecture](docs/ARCHITECTURE.md).

## Feedback Welcome

KodaCAD is an active solo project. If you try it out—especially on real-world STEP files or assembly workflows—please open an Issue to share what worked, what felt awkward, or where an operation failed. If KodaCAD stops unexpectedly, [here is what to send](docs/help/if-something-goes-wrong.md).

