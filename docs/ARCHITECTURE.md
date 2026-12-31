# Architecture (for developers)

How the code is organized, where to start reading, and where the design
notes live. For what the program *does*, start from the
[README](../README.md) and the [INDEX](INDEX.md).

## Start here: docmodel.py

**docmodel.py is the heart of KodaCAD.** It wraps OCCT's XDE document model
(`XCAFDoc_DocumentTool`, `XCAFDoc_ShapeTool`, `XCAFDoc_ColorTool`) and
provides `parse_doc()`, which builds `part_dict` and `label_dict` from the
live document. Everything else in the application reads from these two
dicts. (XDE is OCCT's Extended Data Exchange module, built on OCAF. How it
looks from the user's side is on the
[Parts, instances and the document model](concepts/parts-and-instances.md)
page.)

**The XDE label hierarchy:**
```
0:1:1:1   as1 (assembly)       <- GetFreeShapes returns this
0:1:1:2   rod-assembly          <- prototype shapes at root
0:1:1:3   nut
...
0:1:1:1:1  rod-assembly_1  => 0:1:1:2   <- component (instance)
0:1:1:1:2  l-bracket-assembly_1 => 0:1:1:5
```

Utility -> XDE Label Hierarchy shows the live tree of the loaded model
(`xde_tree_dialog.py`).

**OCP vs PythonOCC:** Static methods get an `_s` suffix in OCP.
`GetApplication()` becomes `GetApplication_s()`. See
[DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) for the complete list of API
changes.

## Conventions you will notice

- **Arithmetic lives in plain Python.** Modules marked "plain Python" below
  (`face_gap.py`, `position_math.py`, `array_math.py`, `trace_math.py`,
  `xform2d.py`, `help_topics.py`, `move_plan.py`, `ais_retain.py`,
  `prep_share.py`, `tree_state.py`, `hidpi.py`) import neither Qt nor OCP, so they can
  be checked without the application (for example
  `python3 test_face_gap.py`).
- **One place for each text.** The Help topics in `docs/help/` are shown by
  the Help window and by typing `?` in the line edit; the file is the only
  copy of the text.

## Code map

```
kodacad2/
  kodacad.py          main entry point
  mainwindow.py       MainWindow, TreeView
  docmodel.py         XDE document model (core -- read this first)
  workplane.py        2D workplane geometry
  wp_io.py            .kcad session container + workplane save/restore
  m2d.py              2D sketch toolbar
  koda_viewport.py    OCP 3D viewport (AIS_ViewController)
  face_offset.py      Move Face geometry (per-face offset, no GUI)
  face_offset_server.py  persistent worker that computes the live preview
  face_offset_worker.py  one-shot worker used by Apply
  face_gap.py         To Face: gap and tilt arithmetic (plain Python)
                      plus a thin OCP layer that reads a face
  offset_preview.py   Qt client for the preview worker
  mechanism_dialog.py Animate Mechanism dialog (slider, Trace, video)
  video_export.py     frame list + ffmpeg command for Export video...
  trace_math.py       straight-section finder for Trace (plain Python)
  mechanisms/         mechanism files (Geneva drive, four-bar, crane lift)
                      + STEP models
  dialog_style.py     the minimal dialog theme shared by the dialogs below
  frame_chooser.py    the shared Frame row (World | Workplane | Pick)
  pull_dialog.py      Create/Modify -> Pull
  boolean_dialog.py   Create/Modify -> Boolean...
  safe_boolean.py     Fuse / Cut / Common with guard rails (busy box,
                      Cancel, time and memory limits)
  boolean_worker.py   the helper process safe_boolean runs one Boolean in
  position_dialog.py  Position -> Part/Asy (Dynamic, Mate Align, 2 Points)
  position_math.py    the arithmetic behind it (plain Python)
  wp_position_dialog.py  Position -> Workplane
  wp_set_dialog.py    Workplane -> Set... (create a Workplane Set)
  wp_sets.py          group existing workplanes into a set (tree menu)
  array_dialog.py     Create Array... (linear and angular)
  array_math.py       the arithmetic behind it (plain Python)
  face_color_dialog.py  Color Faces (display only)
  isolated_features.py  finds isolated features for Defeaturing's Auto mode
  xde_tree_dialog.py  Utility -> XDE Label Hierarchy viewer
  snap_engine.py      the 2D sketch engine
  rpnCalculator.py    RPN calculator widget
  version.py          version string and changelog
  help_topics.py      finds and reads the Help topics in docs/help/ (plain Python)
  help_window.py      the Help window (Qt)
  xform2d.py          move / rotate / array 2D profile geometry (plain Python)
  move_plan.py        decides what "Move Selected Here" moves (plain Python)
  ais_retain.py       keeps hidden parts' display objects (plain Python)
  prep_share.py       one meshed shape shared by a part's instances (plain Python)
  tree_state.py       tree expansion defaults; state kept across a move (plain Python)
  hidpi.py            Qt logical pixels to OCCT device pixels (plain Python)
  stepanalyzer.py     prints a STEP file's assembly structure as an outline
  main.py             a placeholder stub; the real entry point is kodacad.py
  OCCUtils/           OCC geometry utilities (ported from PythonOCC)
  icons/              toolbar icons
  imgs/               images used by this README
  tests/              smoke tests and the STEP files they use
  test_all.py         smoke test of the ported modules (no GUI)
  test_docmodel.py    smoke test of docmodel.py
  test_face_gap.py    offline test of face_gap's arithmetic
  test_move_plan.py   offline test of move_plan.py
  test_ais_retain.py  offline test of ais_retain.py
  test_prep_share.py  offline test of prep_share.py
  test_tree_state.py  offline test of tree_state.py
  test_hidpi.py       offline test of hidpi.py
  test_help_topics.py offline checks for help_topics.py
  minimal_repro.py    headless repro of an old save/reload bug
  boolean-sanity-check.py  patch script that added the volume check to
                      safe_boolean (already applied)
  keep-failed-bool-inputs.py  diagnostic patch: keeps a rejected Boolean's
                      inputs as .brep files for probe_bool_fail.py
  probe_bool_fail.py  replay a rejected fuse several ways
  probe_loft_roundtrip.py  lofted vs analytic parts across save/load
  probe_mesh_time.py  why meshing a large part is slow
  probe_offset_faces.py  can OCCT offset chosen faces by different amounts?
  probe_slot_offset.py   why Move Face failed on one slot
  probe_slot_offset2.py  follow-up: the slot, or the whole part?
  probe_step_files.py inspect real session files across save/load cycles
  (all of the above are diagnostics, not needed to run KodaCAD)
  src/                small label / location checking scripts
  TODO.md             broken items + future ideas
  tools/
    check_docs.py       checks the Markdown docs (links, layering, stale phrases)
  docs/
    INDEX.md            where to find everything
    ARCHITECTURE.md     this page
    concepts/           one page per idea (how it works)
    help/               the short how-to topics shown by the Help menu
    WRITING_DOCS.md     rules for keeping the docs tidy
    DEVELOPMENT_LOG.md  development history, newest entries last
    MECHANISMS.md       how Animate Mechanism works; writing a mechanism file
    PICKING_ARCHITECTURE.md  the two picking pipelines
                        (picking-pipeline.svg is its diagram)
    SKETCH_ENGINE_DESIGN.md  design of the 2D sketch engine
    TESTING_CHECKLIST.md     manual regression checklist
    UNDO-REDO-DESIGN.md how Undo/Redo is built (the user-facing page is concepts/undo-redo.md)
  tutorials/
    occ-bottle/         build the OCC bottle from scratch
    as1-oc-214/         load and explore a pre-built assembly
    build-as1-oc-214/   rebuild that same assembly from loose parts
    chassis/            build an assembly from scratch (Quaoar's chassis)
    lathe/              organizing and navigating a large assembly
    jack/               sketch a jack-o'-lantern face, then carve a pumpkin
    defeaturing/        remove holes and features, heal the gap
    lofting/            loft through a workplane set, then work it over
    move-face/          push/pull faces of an L-bracket, with live preview
    extract-roots/      script that splits as1-oc-214 into its loose parts
    roof-valley/        frame a roof valley with Move Face and arrays
  pyproject.toml      uv project file
```

## Design notes

- [Picking architecture](PICKING_ARCHITECTURE.md) -- the two picking
  pipelines (native OCCT 3D selection, and the 2D sketch engine's own
  pixel-to-workplane math) that converge on one callback dispatcher,
  including a trap worth knowing about before editing selection-mode code.
- [Sketch engine design](SKETCH_ENGINE_DESIGN.md) -- how the 2D sketch
  engine (`snap_engine.py`) is built.
