"""Single source of truth for the KodaCAD application version.

2.8.0 -- 2026-12-26
* Big STEP files are now usable. Models of 300-400 MB and 1000+ parts
  load in a few minutes (an 82 MB, 972-part model loads about as fast as
  in FreeCAD), hiding or showing a thousand parts takes a few hundredths
  of a second, and moving parts between assemblies no longer meshes them
  again. How: a coarser display
  mesh (fine detail is still in the model; docs/help/huge-files.md), hidden
  parts keep their display objects, viewer updates are batched, and every
  copy of a part shares one prepared shape. Utility -> Accurate Picking
  (off by default; slower on big files) and Utility -> Refine Picking of
  Visible Parts are the safety valve for the rare cylinder that picks
  wrong.
* Re-organizing a big model: right-click an assembly -> Move Selected
  Here moves the rows you selected into it (anywhere in the tree, one Undo
  step; docs/concepts/selecting-groups.md). Assemblies new to the tree
  now arrive collapsed, with everything inside them collapsed, and moved
  items keep their hidden / transparent state.
* Help window (Help menu, ? in the line edit, What's This?) with one short
  topic per tool; the Pull, Boolean, Position and Color Faces ? windows
  read the same topics. New concept pages (units, positions and frames,
  the active part, workplanes, undo/redo, booleans and guard rails,
  selecting groups, colors, parts and instances), docs/INDEX.md,
  docs/ARCHITECTURE.md with a code map that tools/check_docs.py checks, a
  README cut down to a pitch with an annotated screenshot, tutorials
  reordered to introduce one concept at a time, and a roof valley
  tutorial.
* Fixed: Concentric Constr Circle takes the typed offset right after the
  circle is picked. A part made by Pulling into an empty part that had
  been saved and reloaded was gray ("colorless"); it now gets the usual
  new-part color. The "Loading <file> ..." box is no longer sometimes
  blank. Move Face -> Align to face starts with the face orange. The
  highlight in the 2D Translate and Rotate tools is no longer pale.

2.7.0 -- 2026-12-03
* Move Face: To Face. Tick To Face, pick the face to move, press Pick and
  pick the face it should meet, on the same part or any other (even one
  that has been moved or rotated). Parallel planes and coaxial cylinders
  fill in the distance; a TILTED target plane swings the face about the
  line where the two planes meet (up to 80 degrees per step), with the
  neighbouring faces extended or trimmed to follow, all with the usual
  live preview. A one-time move, not a constraint, and it keeps the
  part's topology. New concept page docs/concepts/aligning-faces.md.
* 2D Translate and Rotate (new toolbar buttons below Slot and 2D Fillet),
  from Pyurcad. Select geometry elements (click or box select), then move
  them, or make an array: type the TOTAL number of items first, as in the
  3D arrays (1 = just move; 6 at 60 degrees = six slots round a circle).
  Translate picks a FROM and a TO point, Rotate a center and an angle;
  points can also be typed as x,y. A yellow preview shows the result
  before it is applied. Type ? and Enter for a help window. Like all 2D
  edits these are not covered by Undo.
* Viewport right-click menu: new 'View by Curr WP' looks straight down the
  active workplane (U to the right), which also works in the middle of an
  operation, when the view cube is not available. 'Level View (Z up)'
  moved here from the Utility menu.
* The status bar's Units label is now a drop-down button (mm / in / ft /
  m), replacing four Utility menu items.
* Booleans check the answer: the volumes of the inputs and the result are
  compared, and a result that cannot be right (for example a fuse smaller
  than one of its inputs) is refused instead of accepted. Move Face
  retries a failed offset once on a STEP round-tripped copy of the part.
* Fixed: a box select of geometry elements followed by Delete Geometry
  Element could crash KodaCAD (segmentation fault). A typed offset for a
  parallel construction line now works straight after the click that made
  the line. The vestigial Utility -> dump doc item (it raised an error)
  is gone. launch-kodacad.sh keeps the terminal output in
  ~/kodacad-terminal.log.
* Docs: a docs index (docs/INDEX.md) with concept pages and a link
  checker (tools/check_docs.py); tutorials updated for the newer dialogs
  (Move Face, lofting, chassis, build-as1-oc-214 and others). Some
  screenshots still show older dialogs and will be retaken.

2.6.0 -- 2026-11-23
* Booleans can no longer freeze KodaCAD anywhere: Pull (Add and Remove
  Material) and the Loft's hollow-section cut and fuse now run in the
  same supervised worker as the Boolean dialog (a Working box with
  Cancel, a time limit and a memory limit). A refused or stopped
  operation says why and changes nothing.
* Tree right-click -> Save as STEP (at origin)...: writes a part or an
  assembly to its own STEP file at the origin, with its structure,
  names, colors and shared parts kept, so it can be used far from where
  it sits in a big model.
* Fixed: dragging an item onto '/' in the tree only moved the tree row;
  the document was not changed, so a later delete took it away again.
  It now re-parents in the document.
* Animate Mechanism: PARTS keys may name an assembly (everything under
  it) or a path such as 'rope-pair_1/rope_1', the most specific key
  winning; a mechanism file may supply describe(theta) for a readout;
  new example mechanisms/crane_lift.py; Export video... records the
  motion as an .mp4 (needs ffmpeg).
* Faster mesh-deviation check.
* Docs refreshed for the minimal-style dialogs, Pull, Boolean, Loft and
  arrays: README, tutorials, MECHANISMS, TESTING_CHECKLIST; new
  tutorials/extract-roots/README.md. Some tutorial screenshots still
  show the older dialogs and will be retaken.

2.5.0 -- 2026-11-21 (Sessions 176-181)
* Built for the Linn Cove Viaduct model (one lofted deck through a
  workplane every few segments), which also drove most of the rest:
  - Project Edge / Project Face Edges AS GEOMETRY: two new 2D buttons
    that put the projected edges on a workplane as profile geometry
    (lines, circles, arcs), not just construction lines, with no
    doubled edges. Profile edges that miss by up to 1e-4 are now
    joined, so faces from imported STEP parts (stitched at ~3e-5) close.
  - Make Workplane Set: select existing workplanes in the tree,
    right-click -> a Workplane Set holding them in creation order.
  - Loft makes HOLLOW sections: every workplane may carry holes (same
    number on each); they are lofted and cut out.
  - Making another workplane active ends the current 2D operation.
* Create Array (tree right-click): Linear and Angular arrays of a part
  or assembly, a Frame (World / Workplane / Pick) for the axis, a live
  ghost preview and an RGB triad showing the axis.
* Position: Frame = Pick (a gizmo on a picked cylinder, edge or flat
  face).
* View: MMB drag in the outer ring of the viewport spins the view about
  the screen normal; Utility -> Level View (Z up); the View Cube changes
  direction only (no fit) and RMB click is Fit.
* Booleans run in a supervised worker (Boolean dialog): a Working box
  with Cancel, a time limit and a memory limit, so a runaway Boolean
  (equal-diameter round parts with crossing axes) is stopped instead of
  freezing the computer. Pull and the Loft cut / fuse follow.
* Dialogs in the new minimal style: Boolean, Pull, Defeaturing, Move
  Face, Position, Shell, Color Faces, Create Array; the RPN calculator
  can fill a dialog's numeric field. Workplanes can be named and are
  numbered sequentially; an open profile marks where it is open.
* Docs: tutorials/as1-oc-214/KNOWN_ISSUES.md explains why that test
  assembly (all spline surfaces, loosely stitched) is a poor benchmark
  for Defeaturing, Move Face, Shell and fillets.

2.4.0 -- 2026-11-06 (Sessions 171-175)
* Utility -> Animate Mechanism...: move the parts of an assembly with a
  slider to see how a mechanism works, park it in any pose, and trace
  the path of a point. The motion comes from a small, user-editable
  Python file (examples: a 4-slot Geneva drive and a pin-jointed
  four-bar linkage). Display only: the model, the tree and undo are
  never touched. Trace path draws the path of a chosen point and
  finds its longest straight stretch within a tolerance. See
  docs/MECHANISMS.md.
* Work on a GROUP of parts. With no operation active, drag a box in the
  viewport: every part it picks is selected in the tree (and selecting
  several tree rows highlights them all in the viewport). Then:
  - drag them onto an assembly to move them all at once;
  - right-click -> Set Color... colors all of them;
  - right-click -> Delete removes all of them in ONE undoable step
    (only the instances; a part's prototype is removed only if nothing
    else uses it).
* The pen: right-click a part -> Take Color as Pen copies its color
  (the status bar shows a swatch); right-click -> Paint with Pen Color
  applies it to the part, or to every selected part.
* Units: Utility -> set Units now offers feet and meters as well as
  inches and millimeters. The workplane label ('/w1') in the lower-left
  corner of a workplane keeps its size relative to the workplane, so it
  is readable on huge models (it used to shrink to nothing).
* Crash log: if KodaCAD dies, the stack trace (and any uncaught Python
  error) is written to kodacad-crash.log next to kodacad.py, so it is
  still there when the terminal closes with the program.

2.3.0 -- 2026-10-21 (Sessions 154-169)
* Create/Modify -> Move Face: push or pull one or more faces by a typed
  distance (+ adds material, - removes it) using OCCT's per-face
  offset. Live preview: a translucent ghost of the result, the picked
  faces in orange, faces that move with them (tangent) in yellow, and
  heavy lines (green: material added, magenta: removed) showing only
  the stretch each edge changes by. Planar faces with parallel
  neighbours are moved by an exact extrude/cut instead, and the
  offset runs in a separate worker process so a slow or failed
  offset never freezes the GUI.
* When OpenCascade cannot build an offset, Move Face marks the
  "suspect" faces red (very narrow faces, or faces touching a very
  short edge: a leftover chamfer, a sliver, a countersink that just
  clips a slot) with advice to remove them first (Defeaturing).
* Ctrl+click unpicks a face in Defeaturing and Move Face; box select
  adds (drag top to bottom = window, bottom to top = crossing).
* Enter no longer completes the operation in Defeaturing or Move Face;
  only Apply does.
* Rad measurement ignores circles on hidden workplanes.
* Move status is shown in the user's units; a zero-radius circle no
  longer breaks drawing.
* New tutorial: Moving Faces (tutorials/move-face).

2.2.0 -- 2026-10-12 (Sessions 149-152)
* Native session format: File -> Save Session now writes a .kcad file
  (a zip holding the STEP model plus workplanes.json), so workplanes,
  their sketch geometry and construction geometry survive a save and
  reload. Plain .stp/.step files still load; File -> Export STEP writes
  a plain STEP for other CAD programs.
* Workplane profile geometry is stored as plain data (lines, circles,
  arcs) with edges derived from it -- lean to save, and ready for
  curves (NURBS) that can't be recovered from their edges.
* Display-only face coloring (for tutorial illustrations).
* Undo/Redo now keeps the active part, and the face-pick dialogs keep
  working across it.
* Shell repairs an invalid MakeThickSolid result instead of showing a
  ghost of the unshelled part.

2.1.2 -- 2026-10-08 (Session 143)
* Bi-directional Pull
* Boolean (Fuse + Subtract)

2.1.1 -- 2026-10-04 (Session 131)
* Polished toolbar visually, especially clipping section.

2.1.0 -- 2026-10-03 (Session 129) including:
* Pull (Linear/Angular, Add/Remove material, +/- Direction)
* Chamfer
* Loft from Workplane Set
* Defeaturing (Remove hole, remove Isolated Feature (manual/auto))
* Position (Parts/Assemblies, Workplanes)
* Section Views
* Set Part Color

2.0.0 -- THE SKETCH ENGINE ERA (Session 62). In Doug's words: 'a
foundation that, quite honestly, I didn't think was achievable.'
Pyurcad/CoCreate-style sketching on Kodacad workplanes: the
screen_to_uv bridge, app-side snap engine with the drafter's catch
policy (intersections by default; Ctrl+Shift entity-anchored
centers/midpoints), engine input on every 2D tool (no catch -> no
point; gesture clicks as their own class), rubber-band previews on
all point-sequence tools, the catch square, bold-black geometry over
dashed construction, middle-click end-operation, and the retirement
of the pre-built intersection-point paradigm. First part created
end-to-end with the new sketcher: 2026-08-06.

1.2.0: undo/redo (Edit menu, Ctrl+Z/Y, OCAF transactions, Position
dialog as one transaction per session). 1.1.x: highlight sync, the
save/reload analytic-selection pick fix, naming round-trips, STEP
header customization.
"""

APP_VERSION = "2.8.0"
