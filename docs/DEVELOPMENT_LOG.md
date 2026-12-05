# KodaCAD Development Log

This document is a chronological record of the development sessions for
kodacad2. It documents the hard-won knowledge acquired during each
session: what broke, what was discovered, what was fixed, and why.

It is written primarily for developers (and for "future Claude") who need
to understand the history of decisions made during the port from PythonOCC
+ PyQt5 + Conda to OCP + PySide6 + uv.

For user-facing documentation see `README.md`.
For outstanding issues and future ideas see `TODO.md`.

---

# KodaCAD 2

A port of [KodaCAD 0.2.2](https://github.com/dblanding/kodacad) from
PythonOCC + PyQt5 + Conda to **OCP + PySide6 + uv**.

## What is KodaCAD?

KodaCAD is a 3D CAD application built on OCCT (Open CASCADE Technology)
via Python bindings. It uses the XDE (Extended Data Framework) document
model to maintain full assembly structure, including shared part instances.
This means modifying one instance of a shared part updates ALL instances
-- the architecturally correct CAD behavior.

## Why this port?

- **No more Conda** -- `uv` handles all dependencies
- **PySide6** instead of PyQt5 (Qt6, actively maintained)
- **OCP** instead of PythonOCC (modern OCCT Python bindings used by
  build123d and CadQuery)
- Uses a proven crash-safe viewport (same AIS_ViewController pattern
  as the companion Basicad project)

## Status (initial commit)

**Working:**
- App starts with `uv run kodacad.py`
- File -> Load STEP At Top loads and displays assembly
- Assembly tree fully populated with correct part names and hierarchy
- All 18 leaf solids displayed in 3D viewport
- 3D viewport: orbit (LMB drag), pan (MMB drag), zoom (scroll)
- Checkboxes for show/hide parts

**Not yet tested / known issues:**
- Workplane creation
- Create 3D (extrude, revolve)
- Modify Active Part (fillet, shell, mill, pull, fuse)
- The goal feature: shared instance modification updating ALL instances
- Reverse-transform problem when adding new components to a positioned assembly

## Running

```bash
cd ~/Desktop/kodacad2
uv run kodacad.py
```

## Key OCC -> OCP API changes made during port

### Import paths
```python
from OCC.Core.X import Y   ->  from OCP.X import Y
from PyQt5.X import Y      ->  from PySide6.X import Y
pyqtSignal                 ->  Signal
```

### Static methods (get _s suffix in OCP)
```python
XCAFApp_Application_GetApplication()   ->  XCAFApp_Application.GetApplication_s()
binxcafdrivers_DefineFormat(app)       ->  BinXCAFDrivers.DefineFormat_s(app)
XCAFDoc_DocumentTool_ShapeTool(label)  ->  XCAFDoc_DocumentTool.ShapeTool_s(label)
XCAFDoc_DocumentTool_ColorTool(label)  ->  XCAFDoc_DocumentTool.ColorTool_s(label)
TDataStd_Name.Set(label, str)          ->  TDataStd_Name.Set_s(label, str)
topods_Edge/Face/Vertex(shape)         ->  TopoDS.Edge_s/Face_s/Vertex_s(shape)
topexp_MapShapesAndAncestors(...)      ->  TopExp.MapShapesAndAncestors_s(...)
brepbndlib_Add(...)                    ->  BRepBndLib.Add_s(...)
brepgprop_SurfaceProperties(...)       ->  BRepGProp.SurfaceProperties_s(...)
CPnts_AbscissaPoint_Length(...)        ->  CPnts_AbscissaPoint.Length_s(...)
shape_tool.GetShape(label)             ->  shape_tool.GetShape_s(label)
shape_tool.GetReferredShape(c, ref)    ->  shape_tool.GetReferredShape_s(c, ref)
shape_tool.IsSimpleShape(label)        ->  shape_tool.IsSimpleShape_s(label)
shape_tool.IsAssembly(label)           ->  shape_tool.IsAssembly_s(label)
shape_tool.GetComponents(label, ...)   ->  shape_tool.GetComponents_s(label, ...)
shape_tool.AddComponent(...)           ->  shape_tool.AddComponent_s(...)
shape_tool.AddShape(...)               ->  shape_tool.AddShape_s(...)
shape_tool.SetShape(...)               ->  shape_tool.SetShape_s(...)
```

### Instance methods (stay as-is, no _s suffix)
```python
shape_tool.GetShapes(labels)
shape_tool.GetFreeShapes(labels)
shape_tool.UpdateAssemblies()
color_tool.GetColor(...)
color_tool.SetColor(...)
```

### PythonOCC extension methods replaced with helpers in docmodel.py
PythonOCC added convenience methods to TDF_Label that don't exist in OCP.
These are replaced with module-level helper functions:

```python
label.GetLabelName()        ->  get_label_name(label)
                                Uses TDataStd_Name.Get_s(label)

label.EntryDumpToString()   ->  get_label_entry(label)
                                Uses TDF_Tool.Entry_s(label, AsciiString)

shape_tool.GetLocation(lbl) ->  get_label_location(label)
                                Uses XCAFDoc_Location.GetLoc_s(label)
```

**Critical bug found during port:** In `parse_components`, the original
PythonOCC code `c_name = c_label.GetLabelName()` was mangled by the
mechanical port to `c_name = c_label` (storing the TDF_Label object
itself as the name). Fixed to `c_name = get_label_name(c_label)`.

### Qt5 -> Qt6 changes
```python
QDesktopWidget            ->  QApplication.primaryScreen().availableGeometry()
QAction                   ->  moved from QtWidgets to QtGui
Qt.Checked                ->  Qt.CheckState.Checked
Qt.Unchecked              ->  Qt.CheckState.Unchecked
Qt.ItemIsTristate         ->  Qt.ItemFlag.ItemIsUserTristate
Qt.ItemIsSelectable       ->  Qt.ItemFlag.ItemIsSelectable
Qt.Horizontal             ->  Qt.Orientation.Horizontal
self.ExtendedSelection    ->  self.SelectionMode.ExtendedSelection
self.InternalMove         ->  self.DragDropMode.InternalMove
app.exec_()               ->  app.exec()
VERSION string removed    ->  title hardcoded as "Using: OCP with PySide6"
```

### Viewport
`myDisplay/qtDisplay.py` (PythonOCC QGLWidget-based) replaced entirely
by `koda_viewport.py`:
- `KodaViewport` -- QWidget with WA_NativeWindow + WA_PaintOnScreen
  (same proven pattern as Basicad; QOpenGLWidget conflicts with OCCT's
  own OpenGL context management)
- `DisplayShim` -- provides `canvas._display` interface for mainwindow.py
- AIS_ViewController for crash-safe mouse handling (no direct MoveTo/Select)

### OCCUtils
All files in `OCCUtils/` ported with the same OCC->OCP substitutions.
Additional fixes:
- `brepbndlib_Add` -> `BRepBndLib.Add_s`
- `topods` -> `TopoDS` (types_lut.py)
- `topexp` -> `TopExp` (edge.py, face.py, Topology.py)
- `TopTools_ListIteratorOfListOfShape` removed -- replaced with direct
  iteration over `TopTools_ListOfShape`
- `geomlib` -> `GeomLib` (edge.py)
- `face_normal` from OCCUtils.Construct reimplemented inline in workplane.py
  using OCP's `GeomLProp_SLProps`
- `BRepTools.UVBounds_s` in Construct.py and face.py
- `brepfill_Face` -> `BRepFill.Face_s` (Construct.py)

## File structure

```
kodacad2/
  kodacad.py        -- main entry point, menu setup, operation callbacks
  mainwindow.py     -- MainWindow, TreeView, UI layout
  docmodel.py       -- XDE document model (key file for shared instances)
  workplane.py      -- 2D workplane geometry
  m2d.py            -- 2D drawing toolbar callbacks
  koda_viewport.py  -- OCP viewport (replaces myDisplay/)
  stepanalyzer.py   -- STEP file structure analysis utility
  rpnCalculator.py  -- RPN calculator widget
  version.py        -- version string
  OCCUtils/         -- OCC utility functions (ported from PythonOCC)
  icons/            -- toolbar icons (copied from original kodacad)
  step/             -- sample STEP files
  pyproject.toml    -- uv project file
```

## Next steps

1. Test workplane creation on a face
2. Test fillet operation -- the key goal: verify shared instance
   modification updates BOTH l-brackets simultaneously
3. Fix the reverse-transform problem when adding new components to
   a positioned assembly (see original kodacad docs/assembly_structure/)
4. Get the OCC version string back into the title bar:
   `from OCP.Standard import Standard_Version`

---

## Session 2 fixes (after initial commit)

### Assembly location fix

**Problem:** All parts displayed at origin (prototype shapes) instead
of their assembled positions. All locations returned IsIdentity=True.

**Root cause:** `get_label_location()` used `XCAFDoc_Location.GetLoc_s()`
which doesn't exist in OCP, silently returning identity.

**Investigation:** Three approaches tested via `src/check_xcaf_loc.py`:
1. `FindAttribute(XCAFDoc_Location.GetID_s(), loc_attr)` -- WORKS on
   component labels, returns correct non-identity location. BUT segfaults
   on the root label which has no location attribute.
2. `XCAFDoc_Location.GetLoc_s(label)` -- doesn't exist in OCP.
3. `shape_tool.GetShape_s(label).Location()` -- WORKS, returns correct
   location.

**Fix:** Use `label.IsAttribute(XCAFDoc_Location.GetID_s())` to safely
check if a location attribute exists BEFORE calling FindAttribute.
`IsAttribute()` is safe on all label types including root. Only call
FindAttribute if it returns True.

```python
def get_label_location(label):
    from OCP.XCAFDoc import XCAFDoc_Location
    from OCP.TopLoc import TopLoc_Location
    try:
        if label.IsAttribute(XCAFDoc_Location.GetID_s()):
            loc_attr = XCAFDoc_Location()
            if label.FindAttribute(XCAFDoc_Location.GetID_s(), loc_attr):
                return loc_attr.Get()
    except Exception:
        pass
    return TopLoc_Location()
```

**Also fixed:** `c_name = c_label` in `parse_components` -- the mechanical
port mangled `c_name = c_label.GetLabelName()` into `c_name = c_label`,
storing TDF_Label objects as names instead of strings. Fixed to
`c_name = get_label_name(c_label)`.

### Status after session 2

**Working:**
- Full assembly displayed in correct assembled positions
- Tree shows complete hierarchy with correct part names
- All 18 leaf solids at correct world positions
- Orbit/pan/zoom navigation

**Next to fix:**
- Workplane placement: `'TopoDS_Shape' object is not iterable` error
  when clicking a face. The select callback receives a TopoDS_Shape
  but tries to iterate it (probably expecting a list).
- Test fillet on L-bracket to verify shared instance update

---

## Session 3 fixes

### Workplane on face working

**Problem 1:** `'TopoDS_Shape' object is not iterable` in select callback.
PythonOCC callbacks received `(shapeList, *args)` where shapeList is a
list. OCP's `call_select_callbacks` was passing the shape directly.
**Fix:** Wrap shape in a list: `shape_list = [shape] if shape else []`
then call `cb(shape_list, *args)`.

**Problem 2:** `Prs3d_LineAspect` constructor failing -- bare int `2`
passed for `Aspect_TypeOfLine` argument.
**Fix:** Import and use the enum:
`Aspect_TypeOfLine.Aspect_TOL_DASH` instead of `2`.

**Problem 3:** `gp_Dir::CrossCross() - zero norm` when picking two
parallel faces. This is valid user error (faces must be non-parallel).
No fix needed -- user must pick a face and a non-parallel face for U dir.

**Result:** Workplane displays correctly with:
- Cyan boundary rectangle
- Magenta H/V construction lines
- `wp1` entry in tree under WP node
- Circle drawing working (tested 10mm radius at 0,0)

**Known issue:** Intersection snap point not clickable at cline
intersection. The clickable point marker is not appearing. To fix next.

### Files changed this session
- `koda_viewport.py` -- call_select_callbacks passes shapeList not shape
- `mainwindow.py` -- Prs3d_LineAspect uses Aspect_TypeOfLine enum
- `kodacad.py` -- wpOnFaceC debug prints removed

---

## Session 4 fixes

### Fillet working with shared instance update (KEY MILESTONE)

**Problem 1:** `TopTools_ListOfShape` has no `.More()` method in OCP.
`_loop_topo` in `OCCUtils/Topology.py` used the old PythonOCC
iterator pattern. **Fix:** Replace `while occ_iterator.More():` with
`for item in occ_seq:` -- `TopTools_ListOfShape` is directly iterable
in OCP.

**Problem 2:** `edge in topo.edges()` always returned False. Python's
`in` operator uses `__eq__` which doesn't work correctly for
`TopoDS_Edge` objects that are geometrically identical but different
Python objects. **Fix:** Use `any(edge.IsSame(e) for e in part_edges)`.

**Problem 3:** `shape_tool.SetShape_s()` doesn't exist -- it's an
instance method, not static. **Fix:** `shape_tool.SetShape()`.

**Result:** Fillet operation works end-to-end. Both L-brackets update
simultaneously because `replace_shape()` modifies the root XDE label
that both instances reference. This confirms the shared-instance
architecture is working correctly -- the primary goal of KodaCAD2.

**Edge pick feedback:** `filletC` now shows "Edge N selected. Add more
edges or enter radius + Enter." in the status bar after each successful
edge pick.

### Checkbox parent/child propagation

**Problem:** Qt6 removed automatic tristate checkbox propagation.
`ItemIsUserTristate` caused checkboxes to cycle through 3 states
instead of propagating to children.

**Fix:**
- Removed `Qt.ItemFlag.ItemIsUserTristate` from item flags
- Added `_set_children_check_state(item, state)` which recursively
  sets all children to the same checked/unchecked state when a parent
  is clicked.

### Black face boundary edges

Added `SetFaceBoundaryDraw(True)` to `draw_shape()` in `mainwindow.py`.
Key details for OCP:
- Use explicit `Quantity_Color(0.0, 0.0, 0.0, Quantity_TOC_RGB)`
  not `Quantity_Color(Quantity_NOC_BLACK)` (wrong constructor)
- Use `Aspect_TypeOfLine.Aspect_TOL_SOLID` not bare int
- Must call `context.Redisplay(aisShape, False)` after setting drawer
  attributes -- OCCT does not apply drawer changes until recomputed

### Known issue: RMB FitAll not working

`AIS_ViewController` consumes RMB events entirely for its own pan
gesture -- `mouseReleaseEvent` is never called for RMB. Need to either
override `FlushViewEvents` or use Qt `eventFilter` to intercept before
`AIS_ViewController`. Deferred to future session.

---

## Session 5 fixes

### Extrude / Create 3D part working

**Problem:** `shape_tool.AddComponent_s()` and `shape_tool.AddShape_s()`
don't exist -- these are instance methods, not static.
**Fix:** Remove `_s` suffix: `shape_tool.AddComponent()`, `shape_tool.AddShape()`.

**Result:** Full Create 3D workflow works end-to-end:
  1. Place workplane on a face (two face picks)
  2. Draw profile (circle, rectangle, etc.)
  3. Extrude to create new part
  4. New part appears in tree under active assembly
  5. Shared instances: part appears in ALL instances of the active assembly

### Load / Modify / Save Demo: COMPLETE

All steps from `Load_Modify_Save_Demo.pdf` pass successfully:
  - Load STEP at top
  - Set active part, apply fillet (both L-brackets update simultaneously)
  - Rename part (all shared instances update)
  - Save to STEP
  - Reload saved STEP -- modifications preserved

**Known issues (pre-existing in original KodaCAD, not regressions):**

1. **Color loss on STEP export:** Modified parts lose their color when
   saved and reloaded. The STEP translator string changes from
   "Open CASCADE STEP translator 7.41.2.4" (old KodaCAD/PythonOCC)
   to "Open CASCADE STEP translator 7.91.2.4" (KodaCAD2/OCP) --
   reflects newer OCCT version, not a bug.

2. **New part position wrong (pre-existing KodaCAD issue):**
   When a new part is created on a workplane inside a positioned assembly,
   the part is placed in world coordinates but then gets transformed by
   the containing assembly's location, moving it to the wrong position.
   The fix (documented in `kodacad_assembly_structure.pdf`) is to apply
   the INVERSE transform of the containing assembly before storing:
   `modshape.Move(containing_assy_loc.Inverted())`
   This was the unsolved problem when KodaCAD development paused, and
   is the next major item for KodaCAD2 development.

---

## Future enhancements (to-do)

### RMB FitAll (attempted, blocked)
RMB click in viewport should call `view.FitAll()`. Attempted via
`mouseReleaseEvent` but `AIS_ViewController` consumes RMB events
entirely for its own pan gesture -- `mouseReleaseEvent` is never
called for RMB. Need Qt `eventFilter` or `FlushViewEvents` override.

### Workplane label in viewport
Display "wp1", "wp2" etc. in the lower-left corner of each workplane
rectangle so the user knows which workplane is active at a glance.
Possible approach: `AIS_Text2d` or `AIS_TextLabel` displayed at the
workplane origin, or a corner of the boundary rectangle.

### AIS ViewCube
Re-add the orientation ViewCube to the viewport corner (same as
Basicad). In Basicad this was done with `AIS_ViewCube`:
```python
from OCP.AIS import AIS_ViewCube
vc = AIS_ViewCube()
vc.SetSize(55)
vc.SetBoxColor(Quantity_Color(...))
context.Display(vc, False)
context.Deactivate(vc)
```
The ViewCube allows click-to-orient (top/front/right/isometric).
In Basicad, clicking the ViewCube face triggers `view.SetProj()`
via `AIS_ViewCubeOwner`. With `AIS_ViewController` this is handled
automatically via `FlushViewEvents`.

### Intersection snap point (workplane)
When H and V construction lines are drawn, a clickable snap point
should appear at their intersection. Currently the point marker
is not displayed. In original KodaCAD this used
`display.DisplayShape(gp_Pnt(...))` -- in KodaCAD2 this needs
`BRepBuilderAPI_MakeVertex(pnt).Shape()` to convert the point
to a `TopoDS_Vertex` before passing to `AIS_Shape`.

### Inverse transform for new parts (PRIORITY)
Fix the new-part placement so parts appear where the user drew them
regardless of the containing assembly's world position. See
`kodacad_assembly_structure.pdf` for the documented fix approach.

---

## Session 6: Drag-and-drop reparent with shared instance propagation (MILESTONE)

### The Creo workflow implemented

Creo's approach to placing new parts in assemblies:
1. Create new part at ROOT level in world position (no active assembly needed)
2. Drag part in tree to target sub-assembly
3. Creo computes inverse transform so part stays in world position
4. Because both L-bracket assemblies share the same XDE root label,
   BOTH instances automatically get the new part

KodaCAD2 now implements this same workflow.

### Implementation: reparent_component() in docmodel.py

When a tree item is dragged to a new parent:
1. Get part's world location from `part_dict[uid]['loc']`
2. Get target assembly's world location from `label_dict[uid]['world_loc']`
   (stored during `parse_components` by composing the assy_loc_stack)
3. Compute: `new_local = parent_world.Inverted() x part_world`
4. Find target assembly's REFERRED label (ref_entry) -- the shared root
   label that both instances point to
5. `shape_tool.AddComponent(target_label, ref_shape.Located(new_local))`
6. `shape_tool.RemoveComponent(comp_label)` -- remove from old location
7. `shape_tool.UpdateAssemblies()` then `parse_doc()`

Key insight: adding to the REFERRED label (e.g. `0:1:1:5` for
l-bracket-assembly) rather than the component label means ALL shared
instances automatically get the new component.

### world_loc stored in label_dict during parse_components

Assembly nodes now store `world_loc` in label_dict:
```python
world_loc = compose(assy_loc_stack) x a_loc
label_dict[c_uid]['world_loc'] = world_loc
```
This avoids the previous brittle approach of inferring world location
from children.

### _find_label_by_entry searches component labels recursively

Component labels (depth 5+) are not returned by `shape_tool.GetShapes()`.
Added `_search_children(label, entry)` which walks `TDF_ChildIterator`
recursively to find labels at any depth.

### Display refresh after reparent

`moveSelection` in TreeView walks up the Qt parent chain to find
MainWindow (direct `self.parent()` returns an intermediate container):
```python
main_win = self.parent()
while main_win is not None and not hasattr(main_win, 'ais_shape_dict'):
    main_win = main_win.parent()
```
Then clears AIS context and redraws from scratch:
```python
main_win.canvas._display.Context.RemoveAll(False)
main_win.ais_shape_dict.clear()
main_win.build_tree()
main_win.redraw()
```

### doc_linter removed from reparent_component

`doc_linter` (STEP save/reload cycle) was causing label entries to change
and losing components. Removed entirely from reparent -- direct XDE
manipulation + `parse_doc()` is sufficient.

### Result

Create button on right L-bracket top face → extrude → button appears
at root under as1. Drag button to l-bracket-assembly_2 in tree →
button appears under BOTH l-bracket-assembly_1 AND l-bracket-assembly_2
in tree and viewport. Show/hide works correctly.

---

## Session 7: Full Creo-style workflow + UI cleanup (MILESTONE)

### Tree structure now matches CoCreate/Creo
```
WP
  wp1
3D
  /
    as1
      rod-assembly_1
      ...
    button   <- new parts appear here, ready to drag
```
The `'3D'` intermediate node contains `'/'` which is the root of the
3D assembly hierarchy. New parts and imported STEP files appear as
direct children of `'/'`, not nested under `as1`.

### New part creation workflow (Creo-style)
1. Place workplane on target face
2. Draw profile, extrude → new part appears under `'/'`
3. Drag new part to target assembly in tree
4. Both shared instances of target assembly receive the part

### Key fixes

**`add_component` uses `AddShape` not `AddComponent`:**
New parts are added as free root-level shapes (siblings of `as1`),
not as components under `as1`. This places them correctly under `'/'`.

**`parse_doc` includes free root shapes:**
After the main assembly parse, `GetFreeShapes()` is called to find
standalone shapes at root level. Only non-assembly free shapes are
included (prototype shapes like nut/bolt are referenced by components
so they don't appear as free shapes).

**`reparent_component` handles free root shapes:**
Free shapes (depth 4) use `RemoveShape()` after drag.
Component labels (depth 5) use `RemoveComponent()`.
Previously both used `RemoveComponent` which silently failed for
free shapes, leaving the ghost button at root level.

**Name preserved on drag:**
After `AddComponent`, the referred shape label is also named
so instances show the correct name (not 'SOLID') in all viewers
including CAD Assistant.

**File menu simplified:**
- `Load Session` — replaces entire doc (save/load surrogate)
- `Save Session` — saves to STEP
- `Import STEP` — adds component under `'/'`
Removed: "Load STEP Under Top", "Load STEP Component",
"Open File", "Save File" (native .xbf format -- unused).

**`doc_linter` removed from `add_component` and `add_component_to_asy`:**
The STEP save/reload cycle was scrambling label entries and causing
stale UIDs. Direct XDE manipulation + `parse_doc()` is sufficient.

### Round-trip STEP verified in CAD Assistant
- Button color preserved ✓
- Button name 'button' shown correctly in both shared instances ✓
- Assembly structure preserved ✓

---

## Session 8: Free root shapes vs. component labels -- the key architectural lesson

### The problem that consumed most of this session

After implementing the Creo-style workflow (create part at root, drag to
assembly), new parts were created as **free root shapes** via
`shape_tool.AddShape()`. This placed them correctly under `/` in the tree
visually, but broke fillet, shell, and all modify operations.

The symptom: `win.activePart` was always `None` after setting a newly
created part active, even though `setActivePart` appeared to be called
correctly.

### Root cause: two fundamentally different label types in XDE

XDE has two distinct kinds of shape labels:

**1. Free root shapes (depth 4):**
```
0:1:1:1   as1          <- added via AddShape, free shape
0:1:1:2   rod-assembly  <- prototype, also free shape
0:1:1:10  button        <- newly created part via AddShape
```
- Returned by `shape_tool.GetFreeShapes()`
- Have no `ref_entry` (`ref_entry = None` in `label_dict`)
- Are NOT components of any assembly
- `replace_shape()` crashed because it did `ref_entry.split(':')` on None

**2. Component labels (depth 5):**
```
0:1:1:1:1  rod-assembly_1  => 0:1:1:2   <- component of as1
0:1:1:1:2  l-bracket-assembly_1 => 0:1:1:5
```
- Returned by `shape_tool.GetComponents_s(root, comps)`
- Have `ref_entry` pointing to their prototype shape
- `replace_shape()` modifies the prototype → all instances update
- All modify operations (fillet, shell, mill) work correctly

### Why free root shapes broke modify operations

`replace_shape()` used `ref_entry.split(':')[-1]` to find the label
index. For free root shapes, `ref_entry` is `None` → crash.

`win.activePart` was being set to `None` because `setActivePart` had
no guard: if `uid not in dm.part_dict`, it silently set `activePart=None`.
Free root shapes WERE in `part_dict` (added by the free shapes scan), but
after `parse_doc()` ran during the modify operation, label entries changed
and the uid became stale.

### The fix: '/' is a REAL XDE assembly, not just visual

The correct solution: **new parts must be added as components, not free
shapes.** This means `/` must be a real XDE assembly label that contains
new parts as components.

`add_component()` was changed from `AddShape` to `AddComponent`:

```python
# WRONG: creates free root shape (depth 4, ref_entry=None)
new_label = shape_tool.AddShape(shape, True)

# CORRECT: creates component under '/' root (depth 5, has ref_entry)
root_label = free_labels.Value(1)  # '/' is first free shape
component_label = shape_tool.AddComponent(root_label, shape, True)
```

When the document is empty (no `/` root yet), `add_component` creates one:
```python
if free_labels.Length() == 0:
    root_shape = TopoDS_Compound()
    BRep_Builder().MakeCompound(root_shape)
    root_label = shape_tool.AddShape(root_shape, True)
    set_label_name(root_label, "/")
```

### What this means for the document structure

When a user creates a new part from scratch:
```
/ (0:1:1:1)              <- created automatically if needed
  can (0:1:1:1:1)        <- component, ref_entry='0:1:1:2'
  bottle (0:1:1:1:2)     <- component, ref_entry='0:1:1:3'
```

When a user loads a STEP file (e.g. as1-oc-214.stp):
```
as1 (0:1:1:1)            <- the STEP file's own root assembly
  rod-assembly_1 ...
```
In this case, `as1` IS the root free shape. New parts added via
`add_component` find `as1` as `free_labels.Value(1)` and become
components of it -- which is correct.

### The drag-and-drop reparent also benefits

`reparent_component` already used `RemoveComponent` for components and
`RemoveShape` for free root shapes. Now that all new parts are components,
`RemoveComponent` is always used -- simpler and more reliable.

### Other fixes in this session

**`replace_shape` for free root shapes:**
Added fallback: use `label_dict[uid]['entry']` when `ref_entry` is None.
```python
target_entry = ref_entry if ref_entry else self.label_dict[uid]['entry']
```

**`setActivePart` guard:**
```python
if uid and uid in dm.part_dict:
    self.activePart = dm.part_dict[uid]["shape"]
else:
    self.activePart = None  # was crashing silently before
```

**`setClickedActive` RMB fix:**
```python
item = self.itemClicked or self.treeView.currentItem()
```
RMB now works without requiring a prior left-click.

**`BRepOffsetAPI_MakeThickSolid` OCP API change:**
```python
# PythonOCC:
newPart = BRepOffsetAPI_MakeThickSolid(workPart, faces, -shellT, 1e-3).Shape()

# OCP (builder pattern):
mkShell = BRepOffsetAPI_MakeThickSolid()
mkShell.MakeThickSolidByJoin(workPart, faces, -shellT, 1e-3)
newPart = mkShell.Shape()
```

### Lesson for future development

**Any shape that needs to be modified (fillet, shell, cut, pull, fuse)
must be a component label (depth 5) with a valid `ref_entry`, NOT a
free root shape (depth 4).** Always add new shapes via `AddComponent`
under an assembly, never via `AddShape` directly at document root.


## Session 9: STEP import losing sub-component names

**Symptom:** `File -> Import STEP` (adding a component under the current
session, as opposed to `Load STEP At Top`) worked, and the imported
assembly showed up under `/` -- but every part *inside* that assembly
showed no name (or a blank/generic label) in the tree, even though the
same STEP file's names displayed correctly via `Load STEP At Top`.

### Root cause

`load_stp_cmpnt()` pulled the imported free shape out of the temporary
STEP document with:
```python
shape = step_shape_tool.GetShape_s(label)   # <- returns bare TopoDS_Shape
```
`GetShape_s` returns pure geometry. It has no idea it was ever an
assembly with named children -- names in XCAF live on **labels**
(`TDataStd_Name` attributes), not on `TopoDS_Shape` objects. Once the
sub-assembly was flattened to a `TopoDS_Shape`, every child's name was
gone. `dm.add_component(shape, name, color)` could then only apply
ONE name (the top-level import name) to the whole flattened blob.

This is the same "geometry vs. label" distinction that bit us in
Session 8, just showing up on the import path instead of the
new-part-creation path.

### The fix: copy the label subtree, not the geometry

Added `DocModel.add_component_from_label()`, which deep-copies the
**entire OCAF label subtree** (shape + name + color + every nested
child label) from the source STEP document into the session, using
the same `TDocStd_XLinkTool`-based `copy_label()` helper that
`load_stp_undr_top()` already used (that function existed in the
codebase but wasn't wired into the "Import STEP" menu item).

Pattern used -- register a placeholder shape, add it as a component
by identity (so XCAF creates a *reference*, not a duplicate), then
overwrite the placeholder label's content via `copy_label`:
```python
placeholder_shape = TopoDS_Compound()
BRep_Builder().MakeCompound(placeholder_shape)
ref_label = shape_tool.AddShape(placeholder_shape, True)
component_label = shape_tool.AddComponent(
    root_label, placeholder_shape, True)  # same object -> reused as reference

copy_label(source_label, ref_label)   # populates ref_label's full subtree

set_label_name(component_label, name)  # only the top instance is renamed
shape_tool.UpdateAssemblies()
self.doc = doc_linter(self.doc)       # STEP round-trip to normalize
self.parse_doc()
```

`load_stp_cmpnt()` now calls `add_component_from_label()` instead of
`add_component()`. `add_component()` itself was left untouched --
it's still correct for parts created at runtime (extrude, etc.) that
have no pre-existing label structure to preserve.

**Note:** the original version of this fix used a placeholder-shape +
`copy_label()` + `doc_linter()` STEP round-trip. That was replaced in
Session 10 (below) with a single `XCAFDoc_Editor.Extract_s()` call,
once the round-trip turned out to be compensating for a specific,
documented gap in `TDocStd_XLinkTool.Copy` rather than being required
in general.

### Lesson for future development

**Any time content crosses from one XCAF document into another
(imported STEP, pasted assembly, etc.), copy the label subtree rather
than calling `GetShape_s()` + re-add-as-new-shape.** `GetShape_s()` is
fine for geometry you're about to modify (fillet/shell/boolean) within
a document you already control, but it silently discards names,
colors and structure the moment it crosses a document boundary. (See
Session 10 for the specific tool to use for the cross-document copy
itself.)


## Session 10: doc_linter -- what it was actually fixing, and removing it

**Background:** `doc_linter()` did a full STEP export/import round-trip
on the document (write to a temp `.step` file, read it back into a
fresh doc). It was called after every cross-document label copy
(`copy_label()`, i.e. `TDocStd_XLinkTool.Copy`) as a "just in case"
cleanup step, going all the way back to the initial port. It was
already removed from `add_component`, `add_component_to_asy` and
`reparent_component` in Sessions 6-7 ("direct XDE + parse_doc
sufficient") -- those are single-document operations. It survived only
in `load_stp_undr_top` and (as of Session 9) `add_component_from_label`
-- the two operations that copy a label subtree **between two XCAF
documents**.

### Was it fixing something real?

Yes. `copy_label()` used `TDocStd_XLinkTool::Copy`, and OCCT's own
class reference for that method carries an explicit warning easy to
miss:

> "If the document manages shapes use the next way: `xlinktool.Copy
> (L,XL); TopTools_DataMapOfShapeShape M; TNaming::ChangeShapes
> (target,M);`"

i.e. plain `XLinkTool::Copy` is documented as **insufficient for
XCAF/XDE documents** (documents that manage shapes) -- it needs an
extra bookkeeping step that `copy_label()` never performed. This is
independently confirmed on the OCCT forum: a user hit the identical
symptom (`Copy`/`CopyWithLink` "not working" on an XCAF document) and
an OCCT team member's answer was: *"OCAF does not know anything about
XCAF. It is better to use a special tool to copy"* -- pointing at
`XCAFDoc_Editor`, a class OCCT added (~7.6) specifically for correct
cross-document XCAF copies.

So `doc_linter`'s STEP round-trip wasn't superstition: it was a real
(if expensive) fix. Serializing to STEP and reading it back forces
OCCT's STEP importer -- which *is* XCAF-aware and does the bookkeeping
correctly -- to rebuild the whole document from scratch, papering
over whatever `XLinkTool::Copy` left inconsistent.

### The fix at the source

Replaced the `copy_label()` + `doc_linter()` combination with
`XCAFDoc_Editor.Extract_s(source_label, dest_assembly_label)`, which
clones a label's full structure (shape, name, color, children)
*directly as a new component of the destination assembly*, correctly,
in one in-memory call:

```python
# OLD: placeholder shape + copy_label + doc_linter round-trip
placeholder_shape = TopoDS_Compound()
BRep_Builder().MakeCompound(placeholder_shape)
ref_label = shape_tool.AddShape(placeholder_shape, True)
component_label = shape_tool.AddComponent(root_label, placeholder_shape, True)
copy_label(source_label, ref_label)
set_label_name(component_label, name)
shape_tool.UpdateAssemblies()
self.doc = doc_linter(self.doc)   # full STEP write+read, replaces self.doc
self.parse_doc()

# NEW: one call, no round-trip
component_label = XCAFDoc_Editor.Extract_s(source_label, root_label)
set_label_name(component_label, name)
shape_tool.UpdateAssemblies()
self.parse_doc()
```

Applied to both `add_component_from_label()` (Session 9) and
`load_stp_undr_top()`. The latter also lost its `Prototype`
placeholder-shape dance entirely -- `Extract_s` makes the whole
"register an empty compound, then overwrite it" trick unnecessary.

`doc_linter()` itself has been deleted (nothing calls it anymore).
`copy_label()`/`copy_label_within_doc()` were left in place as
general-purpose OCAF utilities, though nothing currently calls them
either.

**Caveat:** `XCAFDoc_Editor` requires a reasonably recent OCCT
(~7.6+); `uv.lock` currently pins `cadquery-ocp` 7.9.3.1.1, so this
should be fine, but I could not run OCCT in the environment I made
this change in to verify `Extract_s` behaves exactly as documented --
test the Import STEP menu item (including a STEP file with a nested
multi-part assembly) and the fillet/shell/reparent operations on an
imported part before trusting this in production.

### Lesson for future development

**A slow workaround that "seems to fix something" is a signal to ask
*why*, not a reason to leave it alone.** `doc_linter` earned its
keep for years because nobody had traced *which specific API call*
it was compensating for. Once traced (cross-document `XLinkTool.Copy`
on XCAF documents), OCCT's own docs and forum pointed straight at the
purpose-built replacement. When a defensive round-trip/retry/re-parse
step is added and nobody's sure why, write down what it's *actually*
covering for as soon as you find out -- even if you don't fix it
immediately -- so it doesn't outlive its reason five sessions later.

### Correction (same session, found on first real run)

`XCAFDoc_Editor::Extract` returns `Standard_Boolean` (success/failure),
**not** the new component's `TDF_Label` -- unlike `AddComponent`,
which does return the label it creates. First pass at this fix wrongly
did `component_label = XCAFDoc_Editor.Extract_s(...)`, which crashed
downstream (`TDF_Tool.Entry_s` called with a bool where a label was
expected) the moment it hit a real STEP import.

Fix: call `Extract_s` for its side effect (it adds the copied content
as the newest component of the destination assembly label), then
retrieve that new label separately:

```python
ok = XCAFDoc_Editor.Extract_s(source_label, root_label)
if not ok:
    ...  # handle failure
component_label = get_last_component(shape_tool, root_label)
```

`get_last_component()` (new helper, next to `get_label_entry`) just
takes `shape_tool.GetComponents_s(assembly_label, comps, False)` and
returns `comps.Value(comps.Length())` -- OCAF assigns child tags in
increasing order and `GetComponents_s` returns them in that order, so
the most recently added component is reliably last in the sequence.

**Lesson:** when a header comment says "Clones the label... @return
True if successfully extracted", read `@return` literally -- don't
pattern-match to a sibling API (`AddComponent`) that happens to return
the thing you want. Two OCCT calls that do almost the same job can
still differ in exactly this way.

### Follow-up observation: exported session files got smaller

After the Session 10 fix, a real-world session (start with a part
under an assembly, import several more STEP models, export the
session) produced a noticeably *smaller* STEP file than the same
workflow did with `doc_linter` in place. Visible content (parts,
names, colors, shared-instance edits) looked correct.

**Working hypothesis (not yet confirmed):** `doc_linter`'s STEP
write/read round-trip ran on `self.doc` -- the *whole session
document* -- on every single import, not just the newly-imported
content. Each BREP -> STEP-text -> BREP cycle risks a shared/referenced
shape no longer being recognized as identical (`TShape` identity is
not guaranteed to survive a text round-trip), which would make the
*next* STEP export write that geometry out again per-instance instead
of once as a shared reference. Across a session with several imports,
that's a compounding effect. `XCAFDoc_Editor.Extract_s` never leaves
memory, so shared-instance structure should stay exactly what OCAF's
label graph says it is -- smaller file = less duplicated geometry,
not lost geometry.

**How to actually verify this (not yet done):** export the same test
session from a pre-Session-10 build and the current build, then diff
STEP entity counts:
```bash
grep -c "MANIFOLD_SOLID_BREP" old.step new.step
grep -c "ADVANCED_FACE"       old.step new.step
grep -c "COLOUR_RGB"          old.step new.step
```
If `new.step` has meaningfully fewer solid/face entities but the same
part count and colors, that confirms deduplication rather than data
loss. If a part or color is actually missing, this comparison would
catch that too. Worth doing before relying on this in earnest,
especially on a session with heavy use of shared/dragged instances.

## Session 11: RMB delete on tree items didn't work (menu was never populated)

**Symptom:** Right-clicking a part/assembly/workplane in the tree view
and choosing Delete did nothing.

### Root cause (two separate bugs stacked)

1. `TreeView.popMenu` (a `QMenu` created in `TreeView.__init__`) was
   never populated with any `QAction`s, anywhere in the codebase.
   `TreeView.contextMenu()` just called `self.popMenu.exec_(...)` on
   that permanently-empty menu -- so RMB always showed an empty popup,
   regardless of what was clicked. (`MainWindow.contextMenu()`, used
   for right-clicking the main window itself rather than the tree,
   has the identical dead-empty-menu pattern -- not touched here since
   it's a separate, unrelated right-click target, but worth knowing
   it's the same bug if that one ever gets reported too.)
2. Even with the menu wired up, `deleteItem()` only ever handled
   workplane items (`if uid in self.wp_dict: ... else: print("Only
   workplane deletion is implemented at this time")`) -- part/assembly
   deletion from the XCAF document was never implemented.

### The fix

- Added `populate_tree_context_menu()` (called once, right after
  `self.treeView` is created) that adds real actions -- Set Active,
  Rename, Set Transparent, Set Opaque, Delete -- to `self.treeView.
  popMenu`, wired to the handler methods that already existed
  (`setClickedActive`, `editName`, `setTransparent`, `setOpaque`,
  `deleteItem`) but were previously unreachable from the UI.
- `TreeView.contextMenu()` now resolves `self.itemAt(point)` and
  calls `self.setCurrentItem(item)` before showing the menu, so RMB
  always targets whatever is under the cursor. Previously the class
  docstring said you had to left-click an item *then* right-click to
  act on it (`self.itemClicked`, set only by the `itemClicked` signal)
  -- easy to trip over and easy to mistake for "the feature doesn't
  work" when it's really "the feature requires an undocumented
  two-step click." `setClickedActive()` already had `item =
  self.itemClicked or self.treeView.currentItem()` as a partial fix;
  extended that same fallback to `deleteItem()`, `setTransparent()`,
  `setOpaque()`, `editName()` for consistency, and it's now backed by
  `contextMenu()` actually setting `currentItem()`, so it's reliable
  rather than coincidental.
- `deleteItem()` now handles parts/assemblies via a new
  `DocModel.delete_component(uid)`, which mirrors the removal step
  already proven in `reparent_component()`: `RemoveComponent` for a
  component under an assembly (drops just that reference -- other
  shared instances of the same part/assembly are untouched),
  `RemoveShape` for a free root shape. A confirmation dialog
  (`QMessageBox`) guards the actual delete since it's destructive;
  workplane deletion (already working) was left without a dialog to
  match its prior behavior.

### Lesson for future development

**A UI element that "exists but does nothing" (menu created, signal
connected, handler methods present) is a different bug from a UI
element that's simply missing -- and easy to misdiagnose as the
latter.** Every piece looked present here: `popMenu`, `contextMenu`,
`deleteItem`, even docstrings describing the intended click-then-RMB
workflow. The actual gap was one `addAction()` call that never
happened. When "the feature doesn't work" and the code for it clearly
exists, check whether the pieces are actually wired to each other
before assuming logic is broken -- half-finished wiring reads a lot
like working code at a glance.

## Session 12: RMB->Fit zoomed wildly by cursor horizontal position

**Symptom:** RMB (click, not drag) on the viewport is supposed to Fit
All. It did fit the view initially, but then zoomed wildly, tracking
the cursor's horizontal position, until the next click.

**User-supplied notes going in (unverified):** *"AIS_ViewController
consumes RMB events entirely for its own pan gesture -- mouseRelease
Event is never called for RMB clicks. Fix: use Qt eventFilter to
intercept RMB before AIS_ViewController processes it, or detect the
click duration."* Worth checking claims like this against the actual
code before acting on them -- the general instinct (AIS_ViewController
is consuming RMB for its own gesture) was right, but the specifics
were off: `mouseReleaseEvent` *was* being called for RMB (there were
even debug prints confirming it, left over from an earlier look at
this), and a click-to-FitAll handler already existed and worked --
`view.FitAll()` really was firing. The gesture AIS_ViewController
was running underneath it was Zoom, not Pan.

### Root cause

`KodaViewport._qt_buttons_to_occt()` forwarded LMB, MMB, *and* RMB
button state into `AIS_ViewController` (`self._vc`) on every mouse
event. Confirmed via an OCCT forum thread showing the actual default
gesture map: `AIS_MouseGestureMap` binds `Aspect_VKeyMouse_RightButton`
to `AIS_MouseGesture_Zoom` by default -- drag-right-button-to-zoom,
with horizontal cursor movement driving the zoom factor. That's an
exact match for the reported symptom.

So every RMB press/move/release sequence was doing two unrelated
things at once:
1. The app's own custom logic: track press position, and on release,
   if the distance moved was under the drag threshold, call
   `view.FitAll()`.
2. AIS_ViewController's own built-in Zoom gesture, silently running
   in parallel because RMB button state was also being fed to `_vc`
   via `UpdateMouseButtons`/`UpdateMousePosition`.

Even a "stationary" click has a few pixels of real mouse jitter
between press and release -- enough to nudge the Zoom gesture's
internal state. Then the app's own `view.FitAll()` call changes the
camera scale directly, bypassing the ViewController entirely. That
leaves the ViewController's cached zoom-gesture start-state (distance/
scale at button-down) stale relative to the camera's new, post-FitAll
scale. Any further cursor movement gets interpreted against that
stale baseline, producing the "zooms wildly by horizontal cursor
position" behavior.

### The fix

Stop forwarding RMB to the ViewController at all -- it's used
exclusively for the app's own click-to-Fit gesture, never for OCCT's
navigation. `_qt_buttons_to_occt()` now only sets the LMB/MMB bits;
RMB state simply never reaches `_vc`, so its Zoom gesture never starts
in the first place. `mouseReleaseEvent`'s existing click-to-FitAll
logic (already correct) is untouched. Also removed the `[RMB] ...`
debug prints left over from the earlier (inconclusive) investigation,
now that the actual cause is understood and fixed.

### Lesson for future development

**When mixing a custom app-level gesture with a framework's own
built-in gesture system on the *same* input (here: RMB), decide which
one owns that input and stop forwarding it to the other.** Feeding
the same raw button/position events to both `AIS_ViewController` and
your own click-detection logic doesn't just risk visible conflict --
it risks exactly this kind of latent state desync, where the
symptom (wild zoom) shows up nowhere near the code that causes it
(`_qt_buttons_to_occt`, not `mouseReleaseEvent`, was the actual fix
site). Also: take "unverified notes from an earlier look at this" as
a lead worth checking, not a diagnosis worth trusting outright --
the instinct here (ViewController eating RMB for a gesture) pointed
in the right direction even though the specific claim (mouseRelease
never fires; it's Pan) didn't hold up against the code.

## Session 13: Position function -- foundation + first working method

**Goal:** Port Doug's Basicad Position/Mate-Align design (see the PDF
he shared) to Kodacad, WITHOUT taking a build123d dependency -- explicit
hard requirement, to protect Kodacad's raw XCAF/XDE STEP fidelity
(Basicad, being built on build123d, has known STEP round-trip issues
Doug specifically wants to avoid re-inheriting here).

### What we found in Basicad worth porting

`src/pose.py`'s six `compute_*_move()` functions (Step 1/2/3 of
Mate/Align, plus the three Align Axis steps) turned out to be almost
entirely raw OCP calls already (`gp_Trsf`, `gp_Ax1`, `gp_Dir`,
`gp_Pnt`) -- build123d's `Vector`/`Location` are only used as thin
point/direction bookkeeping. That makes this the most portable part of
the whole design: swap the thin wrapper for a small dependency-free
equivalent (or raw `gp_Vec` arithmetic) and the actual geometry math
carries over close to verbatim.

`gui/position_dialog.py`'s state machine (`PositionState`,
`ConstraintType`, per-step pick handling, `_move_history` for
Back/Reverse) matches the PDF design closely and ports as logic, not
code -- Kodacad's `registerCallback()`/`SetSelectionModeFace()`/status
bar already do the job Basicad's own pick-collection plumbing does.

Also found (unexpectedly): `main_app.py` has a REAL, working
`AIS_Manipulator` integration for the "Dynamic" method -- not a stub.
It already solves the exact "who owns this mouse gesture" problem we
spent Session 12 on for RMB (`context.MoveTo()` +
`manipulator.HasActiveMode()` gates whether LMB goes to the gizmo or
to rotation). Originally scoped as a stretch goal; turns out to be
closer to done than Mate/Align.

### The real gap, confirmed against Kodacad's own code

Basicad's `node.move(local_move)` mutates a build123d Node's location
directly -- in build123d, that mutation *is* the model; export walks
the same live object tree. Kodacad has no equivalent: `dm.doc` (the
XCAF document) is the sole source of truth; `dm.part_dict`/
`label_dict` are caches rebuilt by `parse_doc()`. This is the exact
trap already visible in Kodacad's own `rotateAP()` (kodacad.py) --
marked `"""Experimental..."""`, mutates `win.activePart` and redraws,
never touches `dm.doc`, so the rotation is display-only and
disappears on save or the next `parse_doc()`.

### set_component_location() -- the new foundational method

Verified against the OCCT 8.0 refman (not assumed) before writing
anything, per the `Extract_s` lesson from Session 10:
`XCAFDoc_ShapeTool::SetLocation(theShapeLabel, theLoc, theRefLabel)`
-- "Sets location to the shape label. If label is reference, changes
location attribute." Exactly the purpose-built primitive: reposition
one component instance in place (same identity, same parent, same
entry), as opposed to `RemoveComponent`+`AddComponent` (would change
identity) or a display-only mutation (would not persist).

```python
def set_component_location(self, uid, new_local_loc):
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(self.doc.Main())
    comp_label = self._find_label_by_entry(self.label_dict[uid]['entry'])
    ref_label = TDF_Label()
    ok = shape_tool.SetLocation(comp_label, new_local_loc, ref_label)
    shape_tool.UpdateAssemblies()
    self.parse_doc()
    return ok
```

Deliberately operates on the component's own (instance) label, not
its referred/root label -- so moving a shared part only moves the ONE
instance being positioned, matching ordinary CAD behavior. (Contrast
with `reparent_component()`, which deliberately targets the referred
label so ALL shared instances move together -- a different, and here
intentionally different, choice.)

### First working method: 2 Points (menu: Position -> Position
Selected)

Pure translation, no DOF accounting -- the simplest possible exercise
of the full pipeline (tree pre-select -> pick 2 points via the
existing `registerCallback`/vertex-selection-mode pattern -> compute
world delta -> convert to local via the SAME parent-world-inverse
math already proven in `reparent_component()` -> `set_component_
location()` -> `parse_doc()` -> redraw), deliberately built before
Mate/Align so the new persistence primitive gets proven end-to-end
against something with no other moving parts to blame if it breaks.

Handles both parts (world loc from `part_dict[uid]['loc']`) and
assemblies (world loc from `label_dict[uid]['world_loc']`) -- these
live in different dicts because `parse_components()` only adds simple
shapes to `part_dict`, a distinction that would have been an easy bug
to miss (first draft of this code checked `uid in dm.part_dict` for
validity, which silently rejects every assembly).

### Not yet done (next up)

Mate/Align (the actual design priority, per Doug: "there is no way we
are going to skip mate/Align") and Dynamic (AIS_Manipulator, now
believed lower-risk than expected). `set_component_location()` is the
piece both depend on, now in place.

### Lesson for future development

**When a proven implementation already exists in a sibling project,
the highest-value read isn't "does the code work" but "where does its
foundation stop matching mine."** Basicad's Mate/Align math and state
machine were directly reusable; the one place it *couldn't* be reused
verbatim -- how a computed move actually gets applied and persisted --
was exactly the piece Kodacad needed built fresh, and exactly the
piece where reusing Basicad's approach uncritically would have
reintroduced the same STEP-fidelity risk Doug explicitly ruled out.

## Session 14: Position moves didn't survive save/reload -- SetLocation vs. AddComponent for STEP export

**Symptom (from Doug's real test):** loaded `as1-oc-214.stp` as the
session, imported a separate "manual lathe" STEP file, moved it in Z
using the new 2-Points Position command, saved the session, reloaded
it -- the lathe was back at its original position. Everything else in
the assembly was fine.

### Diagnostic trail

Added temporary instrumentation rather than guessing:

1. **In `set_component_location()`, right after `SetLocation()`
   succeeded:** printed the translation, then read it back two ways --
   `get_label_location()` and `shape_tool.GetShape_s(comp_label)
   .Location()`. Both agreed: `(0.0, 0.0, 60.0)`, correctly applied,
   in memory.
2. **In `save_step_doc()`, right before `Write()`:** dumped every
   component under `/` with the same two readbacks. All five
   components -- including manual-lathe -- showed the correct location
   in the live document at the moment of export.
3. **In the actual saved `.stp` file** (Doug ran `grep -n
   "CARTESIAN_POINT"` and pasted the first block): the five
   component placements appeared as `#12=(0,0,0)` (root), `#16=
   (-10,75,60)` rod-assembly, `#20=(5,125,20)` l-bracket_1, `#24=
   (0,0,0)` plate, `#28=(175,25,20)` l-bracket_2, `#32=(0,0,0)`
   manual-lathe. **Every component matched its expected location
   except manual-lathe, which was written as identity** -- even though
   step 2 confirmed the document held `(0,0,60)` for it right up until
   `Write()` was called.

Conclusion: the bug is specifically in what `STEPCAFControl_Writer`
serializes for a location that was set via `XCAFDoc_ShapeTool::
SetLocation()`, at least for a component that itself was added via
`XCAFDoc_Editor.Extract_s()` (Session 9's import path). The four
components that round-tripped correctly were all built the normal
way -- via `AddComponent()` with a located shape, either by the STEP
reader itself or (for a moved part) by `reparent_component()`, which
already uses that pattern successfully.

No documented OCCT explanation for *why* `SetLocation`'s result
doesn't survive export was found despite searching -- this may be
genuinely under-tested territory (XCAF's own docs describe `AddComponent`-
with-location as the primary/canonical mechanism for assembly
placement; `SetLocation` gets far less use in examples and forum
threads by comparison).

### The fix

Rather than chase the "why", `set_component_location()` now uses
`RemoveComponent` + `AddComponent(parent_label, ref_shape.Located(new_loc),
True)` -- the exact pattern already proven correct by
`reparent_component()`, and the same mechanism that produced the four
components that round-tripped correctly in Doug's test. Trade-off:
the component gets a new label/entry/uid each time it's repositioned
(`AddComponent` creates a new label rather than mutating the existing
one) -- harmless here since `parse_doc()` runs immediately after and
every uid gets re-derived fresh anyway.

### Lesson for future development

**"Correct in memory" and "correct after STEP export" are two
different claims, and only real save+reload (not just a redraw)
proves the second one.** The in-session redraw looked completely
correct after the move -- which is exactly why this class of bug is
dangerous: it doesn't announce itself until someone actually closes
the loop with a save and a fresh load, by which point it's easy to
mistake for "I must have mis-clicked" rather than a persistence bug.
When adding any new document-mutating operation, a save+reload check
belongs in the test pass alongside the in-session visual check -- the
Position 2-Points smoke test in Session 13's writeup only asked for
the former; this session is the reason the request now explicitly
asks for both.

**When two different low-level APIs claim to do the same thing
(`SetLocation` vs. `RemoveComponent`+`AddComponent`, both "set a
component's location"), and one of them already has a proven track
record in this codebase, prefer the proven one -- even without a full
explanation for why the alternative fails.** Understanding the root
cause is worth pursuing when it's cheap, but shipping a fix that's
demonstrably correct (matches 4/4 known-good examples) shouldn't wait
on fully reverse-engineering an OCCT internals question search
couldn't answer.

## Session 15: Position dialog + Mate/Align Step 1

Built the real Position dialog from Doug's design PDF (Methods /
Constraints / Reverse-Back-Done layout), replacing the standalone
"2 Points" menu command from Session 13 with one dialog that will
grow to hold every method. Wired up Step 1 of Mate/Align (rotate
about the intersection line of two picked face planes until flush)
and folded 2 Points in as a sibling method, both going through a new
`position_math.py`.

### position_math.py -- ported from Basicad, no build123d

Doug was explicit: no build123d dependency, even a thin one -- he'd
already learned the hard way (before Kodacad existed) that it risks
STEP round-trip fidelity, which has been the throughline of this
whole project. Turned out not to cost much: Basicad's `compute_*_move()`
functions in `src/pose.py` are already almost entirely raw OCP calls
(`gp_Trsf`, `gp_Ax1`, `gp_Dir`, `gp_Pnt`); build123d's `Vector`/
`Location` were only ever used as thin point/direction bookkeeping.
Replaced that layer with `Vec3` -- a ~60-line dependency-free class
(X/Y/Z, +, -, unary -, scalar *, dot, cross, normalized, length) --
and swapped `Location` for `TopLoc_Location` throughout. Only Step 1
(`compute_step1_move`, `find_intersection_line`) is ported so far;
Step 2/3 and Align Axis come once Step 1 is proven.

**Caught two of my own mistakes before shipping, by re-diffing against
the original line-by-line instead of trusting my first transcription:**
1. Added an extra translation step after the Step 1 rotation that
   ISN'T in the original -- the original returns just the rotation,
   because rotating about the true plane-intersection line already
   makes the faces coplanar by construction. Improvising on top of an
   already-correct, already-tested algorithm is exactly the mistake
   to avoid; caught it by re-viewing the source instead of assuming my
   memory of it was right.
2. Simplified away a genuinely dead `if result is not None: ... else:
   ...` branch (the original has it too, but `result` is provably
   non-None by that point in the function in both versions) -- this
   one was a safe, behavior-preserving simplification, not a bug, but
   worth noting as the kind of thing to flag explicitly rather than
   silently "clean up" during a port.

`resolve_face_pick()` reuses `workplane.face_normal()` verbatim rather
than re-deriving face-normal/orientation logic -- that function
already correctly handles `TopAbs_REVERSED` faces and has been in
production since Session 3.

### UID tracking through a multi-step dialog

Session 14's `set_component_location()` fix (RemoveComponent +
AddComponent instead of SetLocation) means the component's uid
changes on EVERY call -- fine for a one-shot command, but the Position
dialog applies several moves in sequence (Step 1, Reverse, Back) to
the same item. Changed `set_component_location()` to return the new
uid (`None` on failure) instead of a bare bool, and made every caller
in the dialog thread that uid through (`self.uid = new_uid`) rather
than reusing the one captured at dialog-open time.

Caught a real bug in my own first draft while implementing this:
`get_uid_from_entry()` looked like the obvious way to recover a uid
from an entry string after `parse_doc()` rebuilds `label_dict` --
except it's not a lookup, it's a *generator* (increments a counter in
`self._share_dict` on every call, used internally by `parse_doc()`'s
own walk). Calling it again after the fact would mint a fresh,
never-actually-assigned uid rather than recover the real one. Fixed
by searching the freshly-rebuilt `label_dict` for the matching entry
instead.

Caught a second instance of the same class of bug in `_on_reverse()`:
it calls `set_component_location()` twice (once to undo the previous
move, once to re-apply with the flipped mode) but the first draft
only captured the uid from the second call -- leaving `self.uid` stale
for that intermediate step. Same fix: capture and use the return
value from every call, not just the last one.

### Undo model differs from Basicad's, deliberately

Basicad's `Back`/`Reverse` call `node.move(last_move.inverse())` --
correct there because build123d's `.move()` composes onto the current
location. Kodacad's `set_component_location()` sets an ABSOLUTE local
location (a consequence of the Session 14 fix), so composing an
inverse delta isn't the right primitive here. Instead, the dialog
snapshots the item's current local location onto a history stack
*before* every move, and Back/Reverse restore that exact snapshot
directly -- simpler, and immune to compounding numerical drift from
repeated delta inversions (irrelevant for one move, but would matter
across a longer Mate/Align/Align-Axis sequence later).

`Reverse` specifically: undo the last move FIRST (restoring the part
to the exact state the original two picks were taken from), THEN
recompute with the flipped Mate/Align mode from those same picks. This
order isn't just style -- it's required for correctness, since the
picks' stored world-space point/direction are only valid relative to
where the part was *when they were taken*, not wherever it ended up
after the move being reversed.

### Also added: DocModel.get_world_loc() / get_parent_world_loc() /
world_to_local()

Small helpers extracted from logic that was about to be duplicated a
third time (once in the original 2-Points command, now again in the
dialog) -- the world-location bookkeeping already proven in
`reparent_component()`, now available as `dm` methods instead of
copy-pasted inline.

### Not yet done

Step 2, Step 3, and Align Axis of Mate/Align; Dynamic (AIS_Manipulator
port); face-owner validation (trusting click order for moving/fixed,
per Session 13's note, still deferred).

### Lesson for future development

**When porting a proven algorithm, verify by re-diffing against the
source line-by-line, not by trusting a first transcription from
memory -- even within the same sitting.** Both mistakes caught this
session (the invented extra translation, the generator-vs-lookup
confusion) were things a careful second look caught immediately but a
first pass missed. The fix isn't "be more careful" in the abstract --
it's "actually re-open the source and compare," the same discipline
this log has already recorded paying off for `Extract_s` (Session 10)
and `SetLocation` (Session 14).

## Session 16: Position dialog testing -- a real regression, a real UI bug, and two feature requests

Doug's first real test of the Position dialog (Session 15) surfaced
five things. In priority order:

### 1. REGRESSION: positions AND names reverted after save/reload

Serious -- this is the exact class of bug Session 14 was supposed to
have closed. Root cause: `set_component_location()` fetched the
referred shape via `shape_tool.GetShape_s(ref_label)` -- which returns
bare geometry with **no XCAF name/structure attached**. That's the
exact trap Session 9 fixed once already, for STEP imports (`GetShape_s`
losing names when flattening a sub-assembly to raw geometry). It got
reintroduced here in Session 14 while solving a *different* problem
(getting the location to survive STEP export) -- fixing one thing
without rechecking whether the fix reopened an already-closed one.

Compounding it: `AddComponent(parent_label, located_shape, True)` --
the `True` (`expand`) tells OCCT to decompose a Compound into a FRESH
assembly structure. For a raw, name-less `TopoDS_Shape` (which is what
`GetShape_s` returns), that decomposition has nothing to name the new
sub-labels with, so it falls back to auto-numbering. Confirmed exactly:
"manual-lathe" and the hub assembly came back named `22` and `25`
after a Position move + save/reload.

**Fix:** `XCAFDoc_ShapeTool::AddComponent` has TWO overloads (both
already confirmed against the OCCT refman in Session 14, just used the
wrong one):
```
AddComponent(assembly, comp: TDF_Label, Loc: TopLoc_Location)
AddComponent(assembly, comp: TopoDS_Shape, expand: bool = false)
```
Switched to the LABEL-based overload -- reference `ref_label` directly
(never converting to raw geometry at all), passing the location
straight through at creation time. This should fix both problems at
once: names/substructure preserved (no geometry extraction), and
location survives export (still going through `AddComponent`, the
mechanism Session 14 already proved correct, not `SetLocation`).

**Also fixed `reparent_component()` proactively** -- identical
`GetShape_s` + `AddComponent(...,True)` pattern, never specifically
reported broken, but that's very plausibly because it's only ever been
tested with leaf parts (no children to lose names for) or hasn't been
tested with save/reload after reparenting an *assembly* specifically.
Switched to the same label-based `AddComponent`, and its color-setting
call (`color_tool.SetColor(ref_shape, ...)`) to the label-based
`SetColor(ref_label, ...)` overload (confirmed to exist) since
`ref_shape` is no longer fetched.

**Not yet re-verified by real testing** -- please re-run Doug's exact
repro (move an assembly, save, reload, check both position AND name)
before trusting this.

### 2. UI bug: clicking an already-selected radio button does nothing

Real, structural Qt bug, very likely the actual cause of the "reverse
to make align into a mate" workaround Doug reached for during the
hex-shaft test. `QRadioButton.toggled` only fires on an actual state
CHANGE -- clicking "Mate" again while Mate is already the selected
constraint is a no-op as far as `toggled` is concerned, so the second
pick sequence never started. Fixed by switching the Mate/Align/2-Points
buttons from `toggled` to `clicked` (fires on every user click,
regardless of prior state) for anything that should start a new pick
sequence.

### 3. Hex-on-hex-shaft ("mate, then mate again") -- not a bug, a
missing feature

With #2 fixed, clicking Mate twice in a row now DOES start two
separate pick sequences and apply two separate moves. But it still
won't do what Doug wants for the hex-collar-on-hex-shaft case: our
current `compute_step1_move()` recomputes a full flush-rotation from
only the two NEWLY picked faces' current normals every time -- it has
no concept of "rotate only within the plane already fixed by the
previous mate." Applying it twice can partially UN-mate the first
pair unless the two rotation axes happen to coincide by luck. This is
exactly what Step 2 of the 3-2-1 workflow is *for* (rotate within the
plane Step 1 already fixed, preserving that constraint) -- deliberately
not built yet. Doug's hex-shaft example is a good concrete
justification for building Step 2 next, not a bug in what exists now.

### 4. 2-Points prompt text was misleading

"pick a point ON the part to move" implied an ownership constraint
that doesn't actually exist for this method -- confirmed by Doug's own
use of it (picked both points on an L-bracket, unrelated to the lathe
being moved, purely to capture a known reference distance). Only the
DELTA between the two points matters for 2 Points; neither point needs
to belong to the moving item. (Mate/Align's face-picking prompt is
correctly left alone -- pick 1 genuinely must be a face on the moving
part there, since the math uses that face's own orientation.)

### 5. Added: full breadcrumb path in the dialog's top section

Doug: "we want to avoid any ambiguity about which instance we are
moving." A bare name doesn't disambiguate when the same part/assembly
appears more than once in the tree (shared instances -- see Session
13). Added `DocModel.get_full_path_name(uid)`, walking the
`parent_uid` chain up to `/` and joining names, e.g. `/ / as1 /
manual-lathe`. Displayed in the dialog's top label, refreshed after
every move (since `self.uid` changes each time).

### Lesson for future development

**Fixing bug A by changing how something is built doesn't
automatically mean bug B (already fixed once, in a DIFFERENT function,
for a DIFFERENT reason) can't come back through the new code path.**
Session 14 fixed a STEP-export problem by switching from `SetLocation`
to `AddComponent`. That fix was correct AS FAR AS IT WENT -- but
picking the shape-based overload of `AddComponent` (instead of the
label-based one that was sitting right there in the same refman page)
reopened the exact `GetShape_s`-loses-names problem Session 9 had
already closed, just via a new code path. When a fix touches a
primitive that a DIFFERENT past bug also touched, it's worth
explicitly checking whether the new code still respects the earlier
fix's constraints -- not just whether it solves the problem in front
of you.

## Session 19: the actual root cause -- Extract_s labels, not set_component_location

**The breakthrough test:** after four sessions (14, 16, 17, 18) of
fixes to `set_component_location()` that all failed identically, tried
repositioning a component that was NEVER imported via "Import STEP" --
`l-bracket_1`, part of the original `as1-oc-214.stp` session file,
built entirely by `STEPCAFControl_Reader`. It worked. Name and
position both survived save/reload perfectly, on the first try, with
code that had already failed on `manual-lathe` and the hub assembly
in every prior test.

**This means every fix attempted in Sessions 14-18 was aimed at the
wrong function.** `set_component_location()` was never broken. The
actual defect is in `add_component_from_label()` (Session 9's
`XCAFDoc_Editor.Extract_s`-based STEP import) -- or more precisely, in
what `Extract_s` produces: a component that is perfectly correct in
every check we ran (displays fine, name reads back fine, survives its
OWN independent save/reload untouched -- confirmed by Doug's control
test in an earlier session), but corrupts the moment it's later
referenced by a *second* `AddComponent` call, e.g. via Position. A
component built entirely by `STEPCAFControl_Reader` never shows this
problem, no matter what `set_component_location` does to it.

### The fix: normalize at import time, not save time

Session 18 tried round-tripping the whole document through a temp
STEP file right before the final `Write()` -- reasoning that this
would force everything through the one path (`STEPCAFControl_Reader`)
proven to produce correct results. Real testing showed this doesn't
help: the corruption is already present by the time of the *first*
write (confirmed: writing the temp file already produces the
identical broken output the second write then faithfully reproduces).
Round-tripping too late can only round-trip a bug, not fix it.

The actual fix: move the round-trip to `add_component_from_label()`,
immediately after `Extract_s`, before the freshly-imported component
is ever referenced by anything else. This normalizes the Extract_s-
built structure into Reader-native form *before* the user ever gets a
chance to reposition it -- so by the time `set_component_location`
later touches it, it's structurally identical to something the Reader
built directly, matching the one case that's always worked.

`save_step_doc()`'s round-trip (Session 18) was reverted -- confirmed
ineffective, now dead weight.

### Why this took five sessions to find

Every individual piece of evidence gathered along the way was real
and correctly interpreted -- the diagnostics showing memory was
correct up to `Write()` (Session 14, confirmed again here), the NAUO
name field genuinely blank in the file (Session 17), the "identical
name" correlation that turned out to be coincidental (also Session
17, disproven by direct test rather than left as unexamined belief).
What was missing wasn't more diagnostic data -- it was a *controlled
variable*: every test case tried so far (`manual-lathe`, the hub)
had gone through the SAME import path, so nothing distinguished
"caused by set_component_location" from "caused by something upstream
that set_component_location merely exposes." The test that finally
separated those two hypotheses -- try the same operation on a
component with different provenance -- is the kind of test worth
reaching for earlier when several specific fixes to the same function
have failed identically. Session 18's honest framing ("if this
doesn't work, the problem is deeper still") was the right instinct;
the actual next step should have been changing what's being tested,
not what's being fixed.

### Lesson for future development

**When several specific fixes to the same function all fail the same
way, stop varying the fix and start varying the input.** Sessions
14-18 tried `SetLocation`, two different `AddComponent` overloads,
distinct-name forcing, and a save-time round-trip -- four different
*fixes* to the same function, against the same two test components
(`manual-lathe`, the hub), both of which shared a variable nobody had
isolated: their import history. The question that actually mattered
wasn't "which API call is correct" -- it was "does this reproduce on
a component this function didn't create the label for." Once asked,
one test settled it.

## Session 20: regression pass -- fillet crash, status bar terseness, testing checklist

Doug ran a broader regression pass (the Session 19 fix, plus the OCCT
"Bottle" tutorial as an unrelated sanity check) and reported three
things.

### 1. Hub still fails; manual-lathe now passes

Confirms Session 19's fix is real progress, not a false fix -- but the
hub-specific case is narrower than the original bug and still open.
Likely related to unusual internal structure in the hub's OWN STEP
file (we noticed `NAUO1`/`NAUO2` generic occurrence names inside it
back during the Session 17 investigation, suggesting whatever tool
originally exported that file already had some internal referencing
quirk, independent of anything Kodacad does). Logged as a known open
issue in the new testing checklist (below) rather than chased further
right now -- lower priority than the general regression it resembled.

### 2. Fillet crash with no Active Part set

```
TypeError: Init(): incompatible function arguments... 
Invoked with: <TopExp_Explorer>, None, <TopAbs_EDGE>
```

Pre-existing bug, unrelated to Position work -- just never triggered
until this regression pass. `fillet()` already anticipated "no Active
Part set" as a real scenario (there's a friendly message for exactly
that case!) but only caught `ValueError`. `Topology.Topo(None).edges()`
raises `TypeError` in this OCP binding, not `ValueError`, so the
existing guard never fired. Fixed by checking `win.activePart is None`
explicitly before constructing `Topology.Topo` at all, rather than
guessing which exception type a `None` input produces.

### 3. Position dialog status bar messages too long

Several messages restated the item's full name and a paragraph of
explanation on every pick ("Positioning 'manual-lathe': pick a
reference point (point 1). It doesn't need to be on 'manual-lathe'
itself -- only the distance from point 1 to point 2 matters.") --
wider than the status bar, so unreadable in practice. Shortened to
match the terse, count-based style `filletC` already uses elsewhere
in this codebase ("Edge 3 selected. Add more edges or enter radius +
Enter.") -- e.g. "Pick point 1 (need not be on the part)." -> "Point 1
picked. Pick point 2." Explanatory prose that isn't essential in the
moment (like Reverse's behavior) moved out of the status bar entirely
rather than shortened further -- it doesn't need to be said every time.

### 4. New: docs/TESTING_CHECKLIST.md

Doug's suggestion, and overdue -- 19 sessions of manual regression
testing existed only as scattered log entries, easy to forget to
re-check. Added a checklist organized by feature area (STEP Import,
Save/Reload, Tree/RMB, Shared Instances, Viewport, Position Dialog,
Modify Active Part), each item traceable back to the session that
found the original bug, plus a "Known Open Issues" section so
Session 19's hub case and the deferred Step 2/3/Dynamic/Align Axis
work don't get silently re-reported as new bugs later.

### Lesson for future development

**A regression checklist earns its value the first time it catches
something a targeted test wouldn't have.** The fillet crash is exactly
that case -- nothing about Position work touches `fillet()`, but
running an unrelated tutorial as a broad sanity check caught a
real, user-facing crash that narrow feature testing never would have
surfaced. Worth treating "run something unrelated" as a real testing
strategy, not just a formality.

## Session 21: modal Active Part check, upfront not after-the-fact

Following up on Session 20's fillet crash fix. The crash was gone, but
the underlying UX problem wasn't: the check only fired AFTER the user
had already picked every edge and typed a radius (a real 12-edge
fillet in Doug's case) -- console-only message, easy to miss, and by
the time it showed up all that picking work was wasted.

Added `require_active_part(op_name)`: a shared, modal check (`QMessageBox.
warning`) used consistently across every "Modify Active Part" operation
that needs one -- `fillet`, `shell` (both pick geometry before
applying, same "tedium" risk), `mill`, `pull` (less picking work, but
same missing-Active-Part crash risk), and `rotateAP`/`rev_rotateAP`
(single-shot, would otherwise crash immediately calling `.Move()` on
`None`). Checked at the point the menu item is first clicked, before
any picking/callback registration starts, not after the user has
already done the work.

Also (unrelated): fixed `KodaViewport.call_select_callbacks()`'s error
handler, which was printing only `str(e)` -- empty for some exception
types, producing the useless "Select callback error: " Doug hit while
making the second construction circle in the Bottle tutorial. Now
prints a full traceback. The underlying circle bug didn't reproduce on
a second attempt (transient or input-sequence-dependent), but the
diagnostic stays in place for if/when it recurs -- per Doug: "let's
leave the expanded error message in place in case we encounter it
again."

### Menu order: not a regression

Doug flagged Position/Modify Active Part being "swapped" from what
Basicad does, worth a quick note: the delivered code already has
Position before Modify Active Part, matching workflow order (Workplane
-> Create 3D -> Modify as one linear sequence, Position introduced as
a separate subsequent step, not inserted into that flow) -- which is
actually the OPPOSITE of the original design PDF's own mockup, which
showed Modify Active Part before Position. That deviation was made
back in Session 13 without explicitly flagging it. No code change
needed; noted here so the reasoning is on record instead of silently
implicit in a menu ordering nobody wrote down.

### Lesson for future development

**Catching an error correctly isn't the same as catching it at the
right TIME.** Session 20's fix (catch the right exception type) and
Session 21's fix (catch it before the expensive part starts) address
two different aspects of the same bug report, and only the second one
actually addresses what the user experienced as the problem ("I did
all this picking for nothing"). When a fix resolves the crash but not
the underlying frustration, that's worth noticing as a separate,
still-open issue, not folded into "already fixed."

## Session 22: root cause found -- shared instances, not assemblies

Building on Session 21's data: Doug ran two more controlled tests.
`plate` (a leaf part, reached this time via `as1-oc-214.stp` imported
INTO a `manual-lathe.step` session) survived save/reload completely --
position, name, and color. `l-bracket-assembly` failed again, in this
SAME import path (Extract_s + Session 19's round-trip -- the exact
treatment that fixed `manual-lathe`), ruling out "generalize the
round-trip fix" as the answer: whatever's different about
`l-bracket-assembly` isn't fixed by the same treatment that fixed
`manual-lathe`.

### The actual differentiator: shared instances, not assembly-ness

Requested and got the untruncated NAUO grep. Two findings settled it:

1. `l-bracket-assembly`'s occurrence that failed to save showed up
   with a BLANK name (`#139794 = NEXT_ASSEMBLY_USAGE_OCCURRENCE('237',
   '','',#133581,#134718,$)`), which is why an earlier `grep
   "l-bracket-assembly"` search didn't find it -- nothing to match on
   a blank name field.
2. That entity's child reference (`#134718`) is the SAME entity
   `l-bracket_1`'s own NAUO uses as ITS parent reference -- confirming
   `l-bracket-assembly_1` and `_2` are true XCAF-level shared
   instances of one product definition, not just visually identical.

This matches a documented OCCT `STEPCAFControl_Writer` limitation
found back in Session 14 and set aside at the time as maybe not
applicable: mishandling export when a shape has "other partner shapes
with a different location." That's exactly this scenario --
repositioning one shared instance while its sibling stays at a
different location confuses the writer specifically for the modified
instance.

### The fix: unshare before repositioning

`set_component_location()` now checks `XCAFDoc_ShapeTool::GetUsers()`
on the referred label before repositioning. If more than one
component references it (a genuinely shared instance), it clones the
referred label into an independent copy via `XCAFDoc_Editor.Extract_s`
(the same tool already proven correct for imports) before proceeding,
falling back gracefully to the shared reference if any step of the
clone fails.

**This is a deliberate behavior change, discussed and confirmed with
Doug first, not assumed:** once an instance is repositioned this way,
it stops sharing geometry with any sibling that remains linked to the
original -- e.g. editing a hole size on the repositioned instance will
no longer propagate to its sibling, the way it did before (celebrated
as correct behavior back in Session 13). The tradeoff: a part that
silently reverts position and loses its name on every save is worse
than losing an edit-propagation convenience that only applies once
you've deliberately diverged an instance's placement from its sibling
anyway. Matches how mainstream CAD tools handle this same situation
("make unique" / "break the link").

Doug's own framing mattered here too: this fix stays inside strict
XDE/XCAF conformity rather than compromising it -- `Extract_s` is
OCCT's own sanctioned cloning tool, not a workaround bolted on
alongside the format. Worth recording plainly: his insistence on not
"zagging" toward build123d's looser approach (a 200MB file bloating to
1.1GB after deleting content, in his own recent test) is exactly what
kept this investigation pointed at a real fix instead of a shortcut.

### Lesson for future development

**A documented bug report set aside as "probably not applicable" is
worth re-checking once the evidence narrows enough to test it
directly, not just once.** The Mantis report about partner shapes at
different locations was found in Session 14, considered, and shelved
because nothing at the time distinguished it from several other
candidate explanations. Five sessions of increasingly controlled
tests (varying leaf-vs-assembly, import path, and finally shared-vs-
unique) were needed to isolate the one variable that mattered --
sharing -- at which point the shelved report turned out to be the
answer all along. The lesson isn't "should have found it sooner" (the
isolating tests were genuinely necessary); it's that a plausible
discarded lead is worth a second look once new evidence narrows the
field, rather than staying discarded by default.

## Session 22 (cont'd): hub deferred, not resolved

Confirmed the hub's `NAUO1`/`NAUO2` blank names are present in the
hub's OWN source file, loaded standalone with no import, no Position,
no save/reload involved at all -- this is a pre-existing data-quality
issue in that specific file, not something Kodacad causes. However,
blank names alone don't confirm this is the SAME shared-instance bug
Session 22 fixed -- that requires checking whether NAUO1 and NAUO2
reference the same child entity (true sharing) or two different ones
(just poorly named). That check was never completed.

**Decision: deferred, not resolved.** After 22 sessions chasing what
turned out to be (at least for every other tested case) the shared-
instance bug, diminishing returns on this one specific file. If it
resurfaces later, the open question is exactly where this note leaves
it: confirm whether NAUO1/NAUO2 share a child reference before
assuming Session 22's fix should have caught it.

## Session 23: Dynamic (AIS_Manipulator) -- drag + numeric Nudge

Ported Basicad's proven `AIS_Manipulator` integration into Kodacad's
`KodaViewport`, and wired it into the Position dialog as the "Dynamic"
method. Discussed scope with Doug first: a true Creo-style floating
numeric-input box that appears mid-drag next to the active axis/ring
isn't something `AIS_Manipulator` provides on its own -- Creo builds
that UI itself. Building the real thing would mean detecting which
handle is active, floating a `QLineEdit` over the OpenGL viewport at
the right screen position, live-updating it every mouse-move, and
juggling keyboard focus between dragging and typing -- a real, options-
open future project, not this session's scope. Agreed instead: live
status-bar feedback during the drag (reusing the pattern every other
Position method already has) plus a small "Nudge" section (dX/dY/dZ
fields + Apply) for exact refinement after a rough drag -- same
deterministic input -> transform -> apply flow as 2 Points and
Mate/Align, just seeded by a drag instead of two picks.

### What ported directly vs. what needed adapting

`attach_manipulator()`/`detach_manipulator()` and the mouse-gesture-
ownership logic (`context.MoveTo()` + `manipulator.HasActiveMode()`
deciding whether LMB goes to the gizmo or falls through to rotation)
ported close to verbatim -- this is the same category of problem
Session 12 solved for RMB vs. AIS_ViewController's built-in zoom
gesture, and Basicad had already proven the pattern.

What needed rework: Basicad walks a build123d node tree to find every
leaf AIS_Shape under the thing being moved (so a multi-part sub-
assembly moves live together, since the gizmo only ever transforms
the ONE shape it's Attach()-ed to). Kodacad has no such tree -- added
`DocModel.get_descendant_part_uids(uid)`, walking `parent_uid` chains
over `part_dict`/`label_dict` instead, then mapping to `win.
ais_shape_dict` for the actual AIS_Shape objects.

### The integration point that needed real care: redraws destroy AIS_Shapes

`_apply_world_move()` (used by every Position method to actually
persist a move) ends with a full redraw: `ais_shape_dict.clear()` +
`Context.RemoveAll(False)` + rebuild. That's fine for 2 Points/Mate-
Align, which don't hold onto AIS_Shape references across the apply --
but the manipulator DOES (it's `Attach()`-ed to specific shape
objects, and `_manip_leaf_shapes` holds direct references to the
rest). Applying a drag's result without detaching first would leave
the manipulator attached to shapes that no longer exist. Every path
that calls `_apply_world_move` while Dynamic mode might be active --
`_on_manip_done`, `_apply_nudge`, and `_on_back` (Back's enablement
doesn't check which method is current, so it can fire mid-Dynamic-
session) -- now detaches first and re-attaches after, resolving fresh
`AIS_Shape` references via `_reattach_manipulator()` rather than
reusing anything from before the redraw.

### Not yet tested

None of this has been run -- Doug is away and asked me to build ahead.
Test plan for next session: attach and drag a translate arrow, drag a
rotate ring, verify live status-bar feedback, verify a multi-part
sub-assembly moves together (not just one part of it), verify Nudge
applies an exact correction on top of a rough drag, verify Back/
Reverse/Done all correctly detach/reattach around the redraw without
leaving a stale gizmo on screen, and -- per the now-standard
discipline -- save and reload afterward to confirm Dynamic-produced
moves persist exactly like every other method's.

### Lesson for future development

**Scoping a feature honestly up front (the Creo floating-box
discussion) made the actual implementation simpler to reason about,
not just faster to agree on.** Knowing from the start that "Nudge
after the drag" was the real target, rather than "numeric input mid-
drag," meant the redraw-invalidates-AIS_Shape problem only needed
solving around a small, well-defined set of call sites (`_on_manip_
done`, `_apply_nudge`, `_on_back`) instead of a live-updating input
box that would need the SAME fix applied continuously during an
active drag, which would have been a materially harder problem.

## Session 24: gizmo-jump bug -- parent resolution used the wrong entry

Doug's terminal log from the Dynamic-mode L-bracket test showed the
concrete cause directly, no guessing needed: the same uid's reported
`parent_uid` silently changed between two consecutive
`set_component_location` calls --

```
[set_component_location #1] uid=0:1:1:5:4.1 ... parent_uid=0:1:1:1:4.0   (l-bracket-assembly_2)
[set_component_location #2] uid=0:1:1:5:5.0 ... parent_uid=0:1:1:1:2.0   (l-bracket-assembly_1)
```

-- with no reparenting ever requested. Root cause: `set_component_
location()`'s parent-label resolution used `parent_info.get('ref_entry')
or parent_info['entry']`, preferring the parent's *shared product
definition* over its own specific instance entry. `l-bracket-assembly_1`
and `_2` share one underlying definition (Session 22), so resolving
the parent through `ref_entry` added the repositioned L-bracket to the
SHARED DEFINITION rather than to the one specific assembly instance it
actually belonged to -- explaining exactly why the manipulator
appeared to jump to the sibling bracket after release.

This exact `ref_entry`-preferring pattern is correct and intentional
in `reparent_component()` (deliberately making every shared instance
of a target parent receive the reparented child), which is likely why
it got carried into `set_component_location()` without being
questioned -- same-looking code, opposite correct behavior, depending
on whether the goal is "affect every instance" (reparent) or
"reposition within one specific instance" (this function). Fixed by
always using the parent's own instance entry (`parent_info['entry']`)
here, never `ref_entry`.

### The lathe save/reload regression -- still open, but narrowed

Console diagnostics for `manual-lathe` in the same log show correct
state in memory AND in the pre-write dump right up to `Write()` --
the same "correct until the file is actually written" pattern from
every prior export-time bug this project has hit. The parent-
resolution bug above doesn't explain it (the lathe's parent stayed
stable across all 4 of its calls, unlike the L-bracket's). Doug is
retesting this in isolation (moving only the lathe, not mixed with
L-bracket work in the same session) to determine whether it's
independent of the bug just fixed or was somehow triggered by it.

### Lesson for future development

**Code that looks like a reasonable default in one function can be
exactly backwards in a structurally similar one -- copy-pasting (or
mentally reusing) a pattern without re-deriving why it was correct in
its original context is a real risk, not just a style concern.** This
is the second time in this project a `ref_entry`-vs-`entry` choice
mattered (Session 13's `parse_components`, Session 22's unsharing),
and the first time it was actually chosen wrong. Worth treating
`ref_entry` vs. own-`entry` as a decision to make explicitly and
comment, every time, rather than a detail to default from a nearby
example.

## Session 25: Session 24's fix crashed -- the real problem was one level deeper

Doug's next test crashed immediately:
```
OCP.OCP.Standard.Standard_NullObject: A null Label has no attribute.
```
inside `set_label_name`, meaning `AddComponent(parent_label, ...)`
returned a null/invalid label. Root cause: Session 24 correctly
diagnosed the SYMPTOM (a repositioned child's parent silently jumping
between `l-bracket-assembly_1` and `_2`) but reached for the wrong
fix. `AddComponent` requires its "assembly" argument to structurally
hold children -- and a component/INSTANCE label (like `l-bracket-
assembly_2`'s own occurrence) does not hold children directly; only
its REFERRED (product) label does. Passing the instance label
directly, as Session 24 did, isn't just semantically wrong -- it's
not a valid target at all, hence the null result.

### The real problem: the PARENT can be shared too, not just the child

Session 22 built unsharing for the CHILD being repositioned (if ITS
own geometry is shared). That's necessary but not sufficient:
`l-bracket-assembly_2`'s referred label is itself shared with `_1`
(that's the whole reason cross-contamination was possible). Removing
and re-adding a child under a shared PARENT structure edits the
shared product directly, affecting every sibling instance of that
parent -- a different, deeper problem than child-level sharing, and
one the current code has no answer for yet (would need to recursively
unshare the parent, and potentially ITS parent, and so on -- real
future work, not something to improvise untested).

**Fix, this session:** restored `ref_entry` preference for parent
resolution (required -- `AddComponent` needs a real assembly-
structured label), but added an explicit check: if the parent's own
referred label has more than one user, refuse cleanly with a clear
message instead of crashing or silently cross-contaminating a
sibling.

### Reconciles the earlier successful test

Doug's Session 22 write-up moved `l-bracket-assembly_2` (the whole
assembly) FIRST, which unshared it -- THEN moved the L-bracket part
within it, by which point the parent was already independent. Today's
tests moved `l-bracket_1` directly, without that first step, so the
parent was still shared. Same underlying limitation, different order
of operations exposed it. Practical workaround until parent-unsharing
is built: reposition the containing assembly first (any real move
unshares it), then reposition children within it.

### Also: Nudge input boxes too narrow for 3-digit values

Cosmetic but reported alongside the above -- `setMaximumWidth(60)` was
too tight to display "180" legibly. Widened to 80px across all six
Nudge fields (translation and the new rotation ones).

### Lesson for future development

**Diagnosing the right symptom doesn't guarantee the right fix if the
underlying structural assumption is wrong.** Session 24's diagnosis
(parent cross-contamination via `ref_entry`) was accurate. Its fix
assumed "the parent's own instance entry" was a viable alternative
target for `AddComponent` -- without confirming that instance labels
can actually hold children (they can't). Worth verifying not just
"does this fix the symptom" but "does this target the API actually
expects to receive" before shipping a structural change like this. In
this case, the crash caught it fast and safely (Doug's test-in-
isolation discipline again paying off) -- better than the quieter,
more dangerous alternative Session 24 could have produced elsewhere.

## Session 26: Session 19's "fix" removed -- it was never actually working

Doug's fully isolated test (single import, single nudge, nothing else
touched in the session) showed the exact same corruption Session 19
believed it had fixed: `manual-lathe`'s occurrence written with a
blank NAUO name and identity location, despite the document being
100% correct in memory and in the pre-write dump right up to
`Write()`. Confirmed via file inspection (same technique as every
previous round of this investigation): `PRODUCT('manual-lathe', ...)`
present and correct, but the NAUO for the moved occurrence blank-
named, and its `CARTESIAN_POINT` back to identity `(0,0,0)`.

This means Session 19's round-trip (write the freshly-Extract_s-built
document to a temp file, read it back, replace self.doc) never
actually solved anything for `manual-lathe` -- earlier tests that
looked successful must have coincided with success for some other,
unidentified reason, not because the round-trip normalized anything.

### The fix: remove the round-trip, don't add another one

Direct comparison caught what months of theorizing about "what's
different about Extract_s-built structures" missed: `set_component_
location()`'s unsharing logic (Session 22) uses the exact same
`XCAFDoc_Editor.Extract_s` clone -- and that path is CONFIRMED working
(Doug's L-bracket unshare test survived save/reload with correct name
and position). The only structural difference between the two code
paths was the round-trip Session 19 added. Removed it from
`add_component_from_label()`, restoring the simpler pre-Session-19
shape (Extract_s -> name -> UpdateAssemblies -> parse_doc -> done),
while keeping Session 15's uid-recovery fix (search `label_dict` for
the matching entry, since `get_uid_from_entry()` is a generator, not
a lookup -- almost got reintroduced by accident while reverting the
round-trip, caught before shipping).

**Not yet re-tested.** If this resolves it, the actual lesson is that
Extract_s's clone was fine all along and the "fix" for a real bug
(confirmed in Session 14, `manual-lathe` genuinely didn't survive
export back then) was actually solving nothing -- something else
Session 14 changed at the same time must have been the real fix, or
the original Session 14 bug and this one were never quite the same
bug to begin with. If it does NOT resolve it, the round-trip theory
is fully dead, and whatever's actually wrong with Extract_s-imported
top-level components remains open -- worth revisiting Session 14's
original diagnostic trail from scratch rather than assuming anything
carried forward from it still holds.

### Lesson for future development

**A fix that "worked" in early testing but was never re-verified in a
fully isolated test can quietly stop being trustworthy evidence.**
Session 19's round-trip got treated as settled for five sessions
because early tests looked successful -- but those tests always had
other things happening in the same session (multiple moves, mixed
with other bugs being chased). The moment Doug ran a genuinely
isolated single-operation test, the fix's actual (lack of) effect
became visible immediately. Isolation testing isn't just useful for
finding NEW bugs -- it's the only way to actually confirm an old fix
still holds, rather than assuming past success generalizes.

## Session 27: round-trip theory confirmed dead; testing cross-document vs. same-document Extract_s instead

Doug's re-test after Session 26 (round-trip removed) showed the exact
same corruption -- blank name (this time "34"), reverted position.
**This definitively kills the round-trip theory** -- it was never the
mechanism, in either direction (adding it in Session 19, or removing
it in Session 26 both left the bug unchanged). Genuinely useful
result, even though frustrating: four different fixes (`SetLocation`,
two `AddComponent` overloads, round-trip added, round-trip removed)
are now ruled out with real evidence, not abandoned on a hunch.

### The one remaining, confirmed structural difference

Direct comparison of the two `XCAFDoc_Editor.Extract_s` call sites:
- `set_component_location()`'s unsharing (Session 22, CONFIRMED
  working -- Doug's L-bracket test survived save/reload correctly):
  `Extract_s(ref_label, unshare_root)` -- both labels already inside
  `self.doc`. Same-document.
- `add_component_from_label()`'s import (CONFIRMED failing, every
  test so far): `Extract_s(source_label, root_label)` -- `source_
  label` comes from the separate, temporary document `_load_step()`
  creates for the imported STEP file. Genuinely cross-document.

This is the first real, structural distinction found between a
working and a failing use of the same primitive -- not a coincidence
noticed in passing, but the ONE variable that differs between the two
confirmed outcomes.

### Experiment: re-clone same-document, right after the cross-document import

Added a second Extract_s call in `add_component_from_label()`,
immediately after the cross-document import completes: re-clone the
just-imported referred label from WITHIN self.doc back into self.doc,
then discard the original cross-document-created component and use
the same-document re-clone instead. Cheap (in-memory, not a file
round-trip) and directly tests the one remaining distinguishing
factor, rather than another blind variation on where names/locations
get set. Falls back gracefully to the original import at every step
if anything about the re-clone fails, so this can't make the import
path worse than it already was even if the hypothesis is wrong.

**Not yet tested.** If this works, it's strong evidence the STEP-
import document itself (or something about a truly cross-document
Extract_s specifically) is where the corruption originates -- worth
understanding properly rather than just working around, once
confirmed. If it doesn't work, cross-document-vs-same-document is
ruled out too, and the remaining honest options are: (a) build a
minimal, standalone repro script outside the full app to test OCCT's
actual behavior in isolation (more rigorous than continued trial-and-
error inside Kodacad's full complexity), or (b) treat this as a
documented, accepted limitation and move on, the way the hub was set
aside in Session 22.

### Lesson for future development

**A failed fix is still worth full evidentiary credit -- it eliminates
a hypothesis as surely as a successful one confirms it.** Neither
Session 19 nor Session 26 "worked," but together they definitively
prove the round-trip was never the mechanism in either direction --
that's real ground covered, not wasted effort, and it's what actually
narrowed the search down to the cross-document/same-document
distinction being tested now.

## Session 28: minimal repro -- flat case works, testing nesting next

Doug ran `minimal_repro.py` (a headless script driving docmodel.py's
real `add_component_from_label`/`set_component_location` against a
two-box toy model, built after Session 27's fifth failed fix). Result:
**the bug did NOT reproduce.** Name and position both survived cleanly
-- `NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','imported_box_1',...)` correctly
named, `CARTESIAN_POINT('',(50.,0.,0.))` correctly positioned, and the
re-read document showed the same, correct, on the first try.

This is a genuinely valuable negative result, not a null one: it rules
out "the cross-document Extract_s + reposition mechanism is
fundamentally broken" as a category. Whatever's actually wrong depends
on something the flat single-box model doesn't have. The clearest
candidate: `manual-lathe` isn't a flat leaf shape -- it's a multi-level
assembly (e.g. `1925-4008-0048 assembly` is one of ITS OWN children,
itself presumably containing further parts). The minimal repro's test
box had no nesting at all.

Extended the script with a second scenario: a wrapper assembly
containing two sub-boxes (one level of nesting), built and moved the
same way, to test whether assembly depth is the missing variable.
**Not yet run.**

### Lesson for future development

**A minimal repro that DOESN'T reproduce the bug is exactly as valuable
as one that does -- it eliminates a whole category of explanation in
one clean result.** After five failed fixes all aimed at "something
about how Extract_s-imported components are built or referenced,"
this test shows that explanation was too broad: the mechanism itself
is fine in the simple case. The search space just got smaller in a
way six sessions of varying fixes inside the full app couldn't
achieve, because the full app never let us isolate "flat vs. nested"
as a variable on its own.

## Session 28 (cont'd): nesting confirmed as the trigger; re-clone experiment removed

The extended `minimal_repro.py` (Scenario B: a wrapper assembly
containing two sub-boxes, instead of a flat leaf shape) DID reproduce
the bug. `nested_assembly_1` -- whose name `set_component_location`
explicitly set and confirmed correct right up to `Write()` -- came
back after reload as bare `'3'`. **Nesting is confirmed as a real
trigger; flat is confirmed clean.** First genuinely new, actionable
fact this investigation has produced since Session 22.

The file also showed component-level names like `'=>0:1:1:3'` --
XCAF's own auto-naming placeholder for a reference that was never
explicitly named. Traced this to a gap in the TEST SCRIPT itself (the
sub-box components under the wrapper were never named, only their
referred labels were) -- an artifact of how the test was built, not
evidence about real STEP files, which come with their components
already named by whatever tool exported them. Fixed the script to
name components properly, to get a cleaner signal on a re-run.

Doug separately suggested round-tripping real-world STEP files through
CAD Assistant to clean them up before import. Good practice in
general, but worth being direct about: it would NOT have prevented
this specific bug, since the nested test model was built fresh,
in-memory, by a script, seconds before failing -- there was no messy
source file involved. The bug is inside Kodacad's own handling of
nested structures, not caused by, or fixable by cleaning, the input
file.

### Session 27's re-clone experiment removed

Confirmed it failed on the nested case too, and confirmed (by reading
its own logic again) that it leaves a genuinely orphaned duplicate
referred label behind on every run -- removing a component's
reference to a label doesn't delete the label, so the original
cross-document import's referred label was never cleaned up after the
re-clone replaced it. That orphan is very likely what produced the
"2 free shapes" Doug noticed in an earlier save. Removed the whole
experiment; `add_component_from_label()` is back to a single,
straightforward `Extract_s` call.

### Where this leaves the investigation

Six sessions (14, 16, 17, 18, 19/26, 27) of fixes aimed at "how the
component gets built or referenced" are now fully ruled out by direct
evidence. The confirmed remaining variable is nesting depth within
the imported structure itself -- something about how `Extract_s`
recursively clones a multi-level assembly (or how the rest of the
pipeline handles the result) breaks in a way the single-level case
doesn't hit. Next step: re-run the corrected (properly-named) nested
test without the removed re-clone experiment, to get a clean signal
on nesting alone.

### Lesson for future development

**A diagnostic script needs the same rigor as production code --
including catching its own construction bugs before trusting its
output.** The auto-naming placeholder in this test's output looked
alarming at first glance but turned out to be the script's own
oversight, not new evidence about the real bug. Worth explicitly
separating "what the tool is telling us" from "what I forgot to set
up correctly" before drawing conclusions from either.

## Session 29: root cause fixed -- build assembly structure natively, Extract_s only for leaves

The corrected nested test (component names fixed, confirming the
earlier `'=>0:1:1:3'` symptom was a test-script artifact, not a real
finding) completed the pattern: sub-component names now survived
correctly, but the TOP-level wrapper assembly's own name and position
still failed -- identical to every prior test. Combined with all prior
data, six independent, contradiction-free data points now show
exactly one rule: **cross-document `XCAFDoc_Editor.Extract_s` survives
save/reload reliably for leaf/simple shapes, never for anything that
is itself an assembly with children.** Same-document copies of
assemblies (Session 22's unsharing) are fine. Cross-document copies of
leaves are fine. Only cross-document + assembly-structure fails,
every time it's been tested.

### The fix

Added `extract_component_recursive()` (module-level function): copies
a component from a source document into a destination assembly label,
branching on whether it's a leaf or an assembly. Leaves still go
through cross-document `Extract_s` directly (proven reliable, six
confirmations). Assemblies are built NATIVELY in the destination
document instead -- plain `AddShape(empty_compound, True)` +
`AddComponent`, exactly how every other working assembly in Kodacad
(`/`, `as1`, etc.) is already built -- and the function recurses into
each child, so cross-document `Extract_s` is used only for leaf
content, at any depth, never for assembly-level structure.

`add_component_from_label()` now branches the same way at the top
level: a leaf import goes straight through `Extract_s` as before; an
assembly import builds its own wrapper natively and recurses via
`extract_component_recursive()` for each child. Signature changed to
accept `source_shape_tool` (needed for the recursive case to query
the source document) -- the one real caller (`load_stp_cmpnt`) and
`minimal_repro.py` both updated to match.

**A mistake caught and fixed before it did real damage:** the first
version of this edit accidentally placed the new module-level function
in the middle of the `DocModel` class body, at column 0 -- which
silently terminated the class early and turned `add_component_from_
label` and every method after it into a nested function inside the
new helper, no longer real methods of `DocModel` at all. `py_compile`
did not catch this (it's syntactically valid Python, just structurally
wrong) -- caught it by checking the actual class structure via `ast`,
not by trusting a clean compile. Worth remembering: a clean
`py_compile` only proves valid syntax, never correct structure.

**Not yet tested against the real bug.** `minimal_repro.py` (Scenario
B, now using the new code path) is the immediate next test; if that
passes, the real next step is retesting against `manual-lathe` and the
hub in the actual app.

### Lesson for future development

**Six sessions of testing "how the component gets built or
referenced" without changing "which primitive builds assembly
structure at all" could never have found this** -- every prior fix
(SetLocation, two AddComponent overloads, round-trip added/removed,
same-document re-clone) still used Extract_s to copy the ENTIRE
assembly structure across documents in one call; none of them stopped
doing that. The fix that (potentially) works isn't a better way to
call Extract_s -- it's recognizing Extract_s was never the right tool
for assembly-level structure in the first place, only for the leaf
content underneath it.

## Session 30: wrap-up decision -- revert the native-rebuild dead end, close out Position work for now

Doug's call, and the right one: after Session 29's native-rebuild
approach failed an isolated re-test identically to every prior
attempt, and was found to have a genuine additional downside (see
below), continuing to chase this specific bug had crossed into
diminishing returns. Reverted Session 29's changes; kept everything
else from Sessions 21-29 that's actually proven working.

### What got reverted

`add_component_from_label()` and the `extract_component_recursive()`
helper it introduced (Session 29's native-rebuild-with-recursion
approach) -- back to the simple, single cross-document `Extract_s`
call from before Session 29. Two reasons, not one:

1. It didn't work. A fully isolated re-test (minimal_repro.py,
   Scenario B, using the new code) showed the exact same corruption
   as every prior attempt -- blank NAUO name, identity location, on a
   purpose-built, perfectly clean test structure.
2. It made a DIFFERENT thing worse. `extract_component_recursive()`
   rebuilds every assembly-typed child from scratch via `AddShape`,
   with no de-duplication check -- so if a real imported STEP file
   internally reuses the same sub-assembly definition in two places (a
   common pattern for repeated hardware), the native-rebuild approach
   would silently create two independent copies instead of preserving
   that internal sharing. A regression nobody asked for, on top of not
   fixing the bug it was meant to fix.

`minimal_repro.py`'s one call site was updated to match the reverted
signature so the diagnostic script doesn't bit-rot into something
broken if this investigation is picked up again later.

### What was KEPT (all independently proven, none of it touches
add_component_from_label)

- **Session 21**: modal "No Active Part" check, checked upfront before
  any picking starts.
- **Session 22**: shared-instance unsharing in `set_component_
  location()` -- the actual high-water mark. Confirmed working,
  including a real multi-move test respecting shared instances
  correctly.
- **Session 23**: AIS_Manipulator ("Dynamic" method) + Nudge
  refinement. Doug used this successfully to precisely mate the lathe
  assembly to the plate, centered, using the calculator's edge-length
  key to compute exact Nudge values -- a genuinely proven, working
  feature.
- **Session 25**: the manipulator gizmo-jump crash fix, and the safe
  (non-crashing, non-corrupting) refusal when a component's PARENT is
  itself shared -- a real, distinct case from Session 22's child-level
  unsharing, still open as future work but no longer dangerous.
- **Session 26 / 28**: the Session 19 round-trip and Session 27
  same-document re-clone removed -- both confirmed to not matter
  either way, net code simplification.

### Honest final status of Position, as of this decision

- **2 Points**: fully working, including shared instances and
  multi-move sessions. Checked off.
- **Mate/Align**: Step 1 only (flush-rotate about the picked faces'
  intersection line). Step 2/3 and Align Axis not built.
- **Dynamic**: working -- drag to translate/rotate, Nudge to refine
  numerically. Proven in real use (the lathe-to-plate mating).
- **Known, accepted limitation**: an imported (via "Import STEP") item
  that is itself an assembly with children does not survive a save/
  reload round trip correctly -- confirmed narrowly and precisely (not
  a mystery-shaped gap: we know exactly which case fails and roughly
  why, just not how to fix it yet). Items native to the session file,
  and imported LEAF/simple parts, are unaffected. Tracked in
  docs/TESTING_CHECKLIST.md rather than chased further for now.

### Lesson for future development

**Knowing when to stop is as much a project-management skill as
debugging is, and reverting a well-reasoned but unsuccessful attempt
is not the same as reverting a mistake.** Session 29's approach was
principled, evidence-based, and genuinely worth trying -- it just
didn't pan out, and it happened to introduce a new problem in the
process. Recognizing "this specific path is a dead end AND has a real
cost" and closing it out cleanly, rather than leaving it half-resolved
alongside seven other closed hypotheses, is what actually protects
the project's overall integrity here -- exactly the concern Doug
raised in asking for this cleanup.

## Session 31: propagation restored -- Sessions 24/25 were fixing a misdiagnosis, not a real bug

Doug pushed back, correctly: the Session 19-era behavior he wants is
propagation -- move a shared child once (e.g. the L-bracket inside
l-bracket-assembly_1/_2), see the correction in BOTH assemblies,
survives save/reload -- the same mental model as shape edits already
propagating to every shared instance. That behavior worked at the end
of Session 19. Session 24 broke it, reading correct propagation
behavior (a component's reported parent_uid appearing to alternate
between l-bracket-assembly_1 and _2 across calls) as corruption, and
"fixed" it in a way that crashed (Session 25's null-label fix), then
added a refusal on top rather than reconsidering the original
diagnosis.

**Removed the Session 25 refusal.** Parent resolution goes back to
preferring the parent's referred (shared) label -- Session 22/pre-24
behavior -- so repositioning a child within a shared parent
propagates to every instance again, matching Session 19 and what Doug
explicitly wants.

### The gizmo-jump bug is real and separate -- now has a concrete
hypothesis

Doug asked directly whether the shared-parent "fix" and the
manipulator gizmo-jump bug had been wrongly conflated. Very likely
yes. Re-examining: `l-bracket`'s component reference lives structurally
INSIDE the one shared `l-bracket-assembly` product, not duplicated per
instance -- so it's reachable through TWO parent paths during
`parse_doc()`'s tree walk, getting a fresh uid generated at each
encounter even though it's the same underlying label. `set_component_
location`'s uid-recovery step (search label_dict for a matching entry)
takes whichever one comes first, which can differ between calls purely
based on walk order -- not corruption, but real ambiguity about WHICH
of two equally-valid occurrence-uids to report back. If `position_
dialog.py`'s `_reattach_manipulator()` ends up with "the other"
occurrence's uid, it would attach the gizmo to the sibling's AIS_Shape
-- exactly the reported symptom. Plausible, well-reasoned, but NOT yet
re-confirmed against fresh data -- next test will show whether this
holds up.

### Lesson for future development

**When two different reports get "fixed" by the same change, check
whether they're actually the same bug before assuming they are.**
Session 24 treated a confusing diagnostic reading (parent_uid
alternating) as the root cause of BOTH the "cross-contamination" worry
AND, implicitly, was in the neighborhood of the manipulator gizmo-jump
report from the same testing session. They were never actually shown
to be the same bug -- the connection was assumed because they surfaced
close together. Doug catching this by asking a direct question
("shouldn't these be separate?") rather than accepting the bundled
fix is exactly the kind of check that would have caught this sooner
if asked earlier.

## Session 32: the actual gizmo-jump fix -- uid recovery preferred whichever parent the tree walk visits first

Doug retested immediately: propagation confirmed correct (2 Points on
a shared L-bracket updated both l-bracket-assembly_1 and _2, exactly
as wanted). The Dynamic/manipulator gizmo jump reproduced identically
to before, confirming Session 31's hypothesis was on the right track
and this is a genuinely separate bug from the propagation question.

### Root cause, confirmed (not just theorized this time)

`set_component_location()`'s uid-recovery step searched `label_dict`
for the first entry matching the newly-created label's entry string.
A shared child (living inside the ONE shared `l-bracket-assembly`
product, not duplicated per parent instance) is reachable through
BOTH `l-bracket-assembly_1` and `_2`'s occurrence paths during
`parse_doc()`'s recursive walk -- generating a SEPARATE uid per path
for the same underlying label. Since the walk always visits
`l-bracket-assembly_1` before `_2` (plain document order), the "first
match" was deterministically always the assy_1 view -- regardless of
which sibling the user actually started from. Every previous test
that happened to select assy_2 would silently jump to assy_1 after
any move.

### The fix

When more than one candidate matches the entry (i.e. the moved label
is reachable through more than one parent), prefer the candidate
whose OWN parent's entry matches the parent this call actually started
from (captured in `parent_info` earlier in the same function, before
`parse_doc()` reran). This keeps the caller tracking the SAME
occurrence across repeated calls -- so `_reattach_manipulator()` in
the Position dialog, which relies entirely on `self.uid` staying
correctly anchored to "the thing the user is looking at," stops
losing track of which sibling was selected.

**Known remaining limitation:** this resolves one level of sharing
ambiguity (a shared child under a shared parent). If sharing were
nested more than one level deep (a shared grandparent whose own
parent is also shared), the same ambiguity could recur further up the
chain -- not currently in play for anything tested, but worth knowing
if a future report looks similar in a more deeply nested structure.

### Lesson for future development

**A "recover the uid" helper that just takes the first match is
implicitly assuming uniqueness it was never actually guaranteed.**
This bug existed from the moment `set_component_location()`'s uid-
recovery pattern was written (Session 15) -- it just never surfaced
until Session 22 made repositioning shared children a real, working
feature, and Session 23 built something (the manipulator) that
actually depended on uid continuity across repeated calls to notice
the consequence. Worth treating "search for a match" helpers as
needing an explicit disambiguation rule from the start whenever the
underlying data model allows more than one truthful answer, not just
when a bug report eventually reveals it.

## Session 33: Mate/Align Steps 2 and 3, with real DOF tracking

Ported `compute_step2_move` and `compute_step3_move` from Basicad's
`pose.py` into `position_math.py` (verified against the source
directly, not recalled from memory, same discipline as Step 1's
port). Step 2 rotates WITHIN the plane Step 1 already established
(about the same mated-normal axis, not a new intersection line) and
translates to close the gap -- consumes 2 of the 3 DOF remaining
after Step 1. Step 3 (wall case only -- the "hole" case needs Align
Axis's own axis-picking, not built) translates along the single
remaining free direction (`mated_normal x wall_normal`) -- consumes
the last DOF.

**The one thing worth generalizing on the way in, not after:**
Basicad's Step 2 hardcodes its target to Align (parallel) only. This
was flagged as a real limitation back when the hex-on-hex-shaft case
came up -- applying a second constraint that should be a Mate
required reaching for Reverse to fix a wrong guess. Generalized Step
2 to accept `mate: bool` directly, the same way Step 1 already does.

### The actual missing piece: DOF tracking

Every prior Mate/Align application was a standalone flush-rotation
with no memory of what a previous application had already
constrained -- a second Mate could silently undo the first one's
result instead of narrowing what's left. Added real state to
`PositionDialog`: `_mate_align_step` (0-3, how many of the 3 steps
have been applied), `_mated_normal` (Step 1's result, needed by Step
2), `_step2_wall_normal` (Step 2's result, needed by Step 3).
`_apply_mate_align` now dispatches to whichever step's math applies
based on the current count, and each successful application records
what it established for the next step via a shared
`_record_step_success` helper (factored out specifically so
`_apply_mate_align` and `_on_reverse` can't drift out of sync with
each other's bookkeeping).

**Clean Slate**, per the original design: switching to a different
Method (2 Points or Dynamic) resets the DOF tracker via
`_reset_mate_align_dof()` -- constraint accounting only makes sense
as one continuous Mate/Align session.

**Back and Reverse both had to learn about DOF, not just position:**
`_on_back` now steps `_mate_align_step` backward too, clearing
whichever step's contribution is being undone (so a stale
`_mated_normal` from an undone Step 1 doesn't leak into a
subsequent Step 2 attempt). `_on_reverse` now dispatches to whichever
step was actually last applied (previously hardcoded to always
recompute via `compute_step1_move`, which would have been silently
wrong the moment Step 2/3 existed) -- undoes, decrements, recomputes
with the flipped mode via the correct step's math, then re-advances
the counter and re-records via the same shared helper `_apply_mate_
align` uses. Reverse is disabled entirely when the last-applied step
was Step 3, since pure translation has no mate/align choice to flip.

**Not yet tested.** Doug specifically wants to run this and find
issues empirically rather than have the design over-specified first
-- shipped without further attempts to anticipate edge cases beyond
what's described above.

### Lesson for future development

**Undo/redo logic needs to be updated in lockstep with any new
state a feature introduces, not just the state that existed when
undo/redo were first built.** `_on_back` and `_on_reverse` were
written when Mate/Align had no DOF concept at all; adding one without
revisiting both would have left Back "working" (positions would
still restore correctly) while silently corrupting the DOF tracker's
count -- a bug that wouldn't surface until several steps later and
would have been confusing to trace back to its origin.

## Session 34: Mate/Align 3-2-1 confirmed working end-to-end

Doug ran the full sequence live: Mate/Align through all 3 steps
(choosing Mate or Align independently at each step -- the
generalization added in Session 33 rather than inheriting Basicad's
hardcoded-Align-on-Step-2 limitation), Back three times to unwind
back to the start, then 2 Points, then Dynamic -- all in one session,
all working correctly. First time all three Position methods have
been exercised together in sequence.

**Not yet confirmed: save/reload specifically for a multi-step
Mate/Align result.** Every method individually has been through that
check before, but Steps 2/3 (new this session) haven't yet -- asked
Doug to confirm before treating the whole 3-2-1 workflow as fully
closed out, given how many times "worked live" and "survives save/
reload" have turned out to be different claims in this project.

### Status of Position, updated

- 2 Points: done.
- Mate/Align: Steps 1/2/3 with real DOF tracking, confirmed working
  live (Session 34); save/reload confirmation pending.
- Dynamic: done (Session 23/25/32).
- Align Axis: not built -- the one remaining piece of the original
  design doc's scope.

## Session 35: Align Axis, per Doug's original PDF design (not Basicad's)

Doug's PDF describes Align Axis two ways: (1) chained after a face
Mate/Align as an alternative Step 2 -- pin a hole-on-face intersection
point, leaving only theta_z for a final Align -- and (2) a standalone,
always-fresh 4-DOF axis alignment for a "bolt in a hole" scenario.
Checked Basicad's actual, working implementation before building
anything: it only implements (2), as a fully independent 3-step/6-DOF
section, never chained onto Mate/Align. Doug confirmed explicitly:
build (1), the PDF's original, more carefully-considered design --
Basicad's version was noted as "a bit rough," useful for its
algorithms, not its architecture.

### What ported directly from Basicad (worth keeping regardless of
architecture)

`_resolve_circle`/`_fit_circle_to_edge` -- real, hard-won code,
including a documented bug fix for a genuine failure mode (sampling a
straight edge produces collinear points, whose cross products are all
zero, and normalizing a zero vector throws an OCCT error that isn't a
catchable ValueError -- explicitly guarded against, ported as-is).
Adapted from build123d's `Edge.geom_type`/`position_at()` to raw
`BRepAdaptor_Curve`/`GeomAbs_Circle` -- fast path for genuine circles,
Kasa least-squares fit fallback (with a residual-vs-radius tolerance
check) for anything else, same as the original.

### What's new: Align Axis as an alternative Step 2

The key realization that made this a clean fit rather than a bolt-on:
Align Axis-as-Step-2 is just **Step 2 with different math**, plugging
into the exact same 3-step counter built in Session 33.
`compute_align_axis_pin_move()` intersects each picked hole's own
axis with the plane Step 1 already established (a real line-plane
intersection, `line_plane_intersection()`) and translates the moving
part so the two intersection points coincide -- x/y consumed, theta_z
left. `compute_step3_move()` gained the "spin" branch it was always
going to need (ported from Basicad's `compute_step3_move`'s "hole"
case, which existed but was never ported since Align Axis wasn't
built yet) -- pure rotation about the mated normal, pivoting at the
Align Axis pin point (not either picked face's own point, which would
translate the part as an unwanted side effect of the rotation).

New dialog state tracks which KIND of Step 2 happened
(`_step2_wall_normal` for a normal face-align vs `_align_axis_pivot`
for Align Axis), since Step 3 needs to know which `compute_step3_move`
branch to call. Align Axis is validated as Step-2-only --
`_on_constraint_chosen` refuses it with a clear message unless
`_mate_align_step == 1`. Back/Reverse/Clean-Slate all extended to
cover the new state the same way they already covered Step 1/2/3 --
Reverse specifically disabled for Align Axis's own pin move (no
mate/align choice exists there to flip).

**Caught before shipping, not after:** the pivot for Step 3's spin
needs to be the FIXED hole's own (unmoved) intersection point, not a
recomputation from the moving hole's original pick -- recomputing from
the moving side would use its stale, pre-move position. Worth noting
as the kind of subtle correctness issue that's easy to get backwards
in a first draft.

**Completely untested.** New picking mode (circular edges via
`SetSelectionModeEdge`), new geometry resolution, new math, new DOF-
state branching -- genuinely more surface area than Session 33's
Step 2/3 port, which reused existing face-picking machinery
throughout.

### Lesson for future development

**Checking a reference implementation's actual behavior, not just its
existence, caught a real architecture mismatch before any code got
written.** Basicad's Align Axis "existing" wasn't enough to assume it
matched the PDF's design -- reading its actual dialog wiring
(`_active_section` as a mutually-exclusive selector) revealed it had
evolved into something structurally different from what the PDF
originally specified. Worth verifying not just "does a precedent
exist" but "does the precedent's actual behavior match what's being
asked for" before porting from it.

## Session 36: standalone Align Axis -- Basicad's actual architecture, for the case the PDF used it that way too

Doug's last piece: "bolt in a hole" -- aligning two cylindrical FACES
directly (not circular edges, which the chained-pin role from Session
35 uses) as a genuinely standalone first step, consuming 4 DOF at
once. Confirmed this specific case DOES match Basicad's own
architecture (an independent axis-coincidence move, not chained onto
anything) -- unlike Session 35's other Align Axis role, which
deliberately diverged from Basicad in favor of the PDF's original,
more carefully-considered chaining design.

### What ported from Basicad

`compute_align_axis_move` (the 4-DOF coincidence -- reimplemented
directly in Vec3/TopLoc_Location rather than via build123d's Plane
machinery, since the spin resulting from a from-plane/to-plane
transform is arbitrary and gets superseded by later steps regardless
of how it's computed) and `compute_axis_step2_move` (axial
translation along the now-shared axis, with the real "180-degree flip
if the current face relationship doesn't match the requested mate/
align state" logic Basicad's original has -- ported faithfully,
including the `_any_perpendicular` helper it depends on).
`resolve_cylinder_pick` is new (no build123d equivalent needed
porting -- cylindrical surfaces are reliably typed as GeomAbs_Cylinder
in OCCT, no BSpline-misclassification fallback needed the way circular
edges sometimes require).

### The state model, reorganized around explicit discriminators

Two different things can now happen at Step 1 (normal face mate, or
standalone Align Axis) and two different things at Step 2/3 (normal
face-align leaving a wall_normal, or either kind of Align Axis leaving
a spin pivot instead). Introduced `_step1_kind` and `_step3_kind` as
explicit fields set at the point each step succeeds, rather than
inferring "which path was this" from which of several other variables
happens to be non-None -- the kind of implicit-state inference that's
caused real, hard-to-trace bugs earlier in this project (Session 24's
misdiagnosis being a version of exactly this class of mistake:
drawing a conclusion from indirect evidence about program state
instead of tracking the state directly).

Same button ("Align Axis") now serves both roles depending on
`_mate_align_step` at the moment it's clicked -- 0 routes to the
standalone cylindrical-face flow, 1 routes to Session 35's chained
circular-edge pin flow, anything else refuses with a clear message.
Both DOF paths total exactly 3 constraint-applications either way
(3 for normal Mate/Align-Align-Align, or 4+1+1 for Align Axis-Align-
Align) -- meaning the existing "step X of 3" UI language and the
existing `_mate_align_step` counter needed zero changes to
accommodate this, once the accounting was worked through on paper
first.

**Completely untested**, same as Session 35.

### Lesson for future development

**Working out the DOF accounting on paper before writing any dialog
code avoided what would have been a much bigger rewrite.** The
initial instinct was that a 4-DOF-first path would need a different
step-counting model from the existing 3-step one. Actually tracing
through both paths' constraint counts (3 vs. 4+1+1, both totaling 3
applications) showed the existing framework already fit -- the real
work was just making Step 1 and Step 3 branch on which path was
taken, not rebuilding the counter itself.

## Session 37: cylindrical surface misclassification -- the same bug class as circular edges, one level up

Doug's first real test of standalone Align Axis (rod-assembly against
a hole in the plate, as1-oc-214.stp) hit exactly the gap flagged as a
risk but not built for: both the rod's and the hole's cylindrical
surfaces reported as `GeomAbs_BSplineSurface`, not `GeomAbs_Cylinder`.
The assumption that cylindrical surfaces are "reliably typed," stated
in Session 36's docstring, was wrong -- confirmed directly, not
theorized.

### The fix: the same fallback pattern as circular edges, one level up

Refactored `_fit_circle_to_edge`'s core Kasa least-squares fit into a
shared `_fit_circle_to_points(points)`, taking a plain list of Vec3
rather than sampling an edge itself -- so the same fitting math can
be reused for a surface's cross-section, not just an edge's curve.

`resolve_cylinder_pick` now falls back, when the surface isn't
genuinely typed as `GeomAbs_Cylinder`, to sampling a cross-section and
fitting a circle to it: for a true cylinder (even if BSpline-
approximated), one iso-parametric direction traces a circle and the
other a straight line. Which direction is which isn't a guaranteed
convention, so both a fixed-V and a fixed-U sample are tried, and
whichever fits within tolerance (reusing `CIRCLE_FIT_RELATIVE_
TOLERANCE`, the same threshold already used for circular edges) is
kept. The fitted circle's own center and axis normal directly give
the cylinder's axis -- no separate cylinder-fitting math needed.

**Not yet re-tested** against the actual failing case (rod-assembly
vs. the plate hole).

### Lesson for future development

**"Surfaces are more reliably typed than edges" was an assumption
carried over from general OCCT knowledge, not verified against this
specific codebase's actual data -- and it was wrong the first time it
got tested against a real file.** The circular-edge case had already
demonstrated this exact failure mode for curves (Basicad's own hard-
won fix); the surface case should have gotten the same fallback
treatment from the start, on the strength of that precedent, rather
than assuming a different (better) outcome without evidence. Same
lesson as Session 28's minimal-repro discipline, in miniature: a
claim about "how OCCT reliably behaves" is worth treating as
unverified until tested against real, specific data, not just
plausible in general.

## Session 38: AIS_ViewCube with RGB-colored axes, ported from Basicad plus a real forum-confirmed addition

Doug wanted CAD Assistant's corner ViewCube (Basicad already has one,
without axis coloring) with RGB X/Y/Z axis indicators added on top.

### What ported directly from Basicad

`gui/assembly_viewer.py`'s existing `AIS_ViewCube` setup -- already
real, working code with a genuine gotcha already solved (the same
`Quantity_Color` construction issue this codebase already handles for
the background color: needs an explicit RGB or named-color
construction, not a bare float triple) and the corner-pinning
`Graphic3d_TransformPers` setup. Ported into `koda_viewport.py`'s
`InitDriver()` close to verbatim.

### What's new: RGB axis coloring

Basicad's version doesn't have this. Found the documented, working
answer directly from a real OCCT forum thread where a user asked this
exact question ("how to change the color of the coordinate system
near the viewcube") and got a confirmed-working answer:
`Prs3d_DatumAspect`'s per-axis `ShadingAspect()`. Verified the enum
naming convention (`Prs3d_DP_XAxis` etc., flat top-level names, same
pattern as every other OCCT enum already used throughout this
codebase) against OCCT's own class reference before using it, rather
than assuming the forum snippet's naming translated directly to OCP.

### One thing I can't verify without running it

`AIS_ViewCube` is designed to integrate with `AIS_ViewController`'s
own built-in picking pipeline (automatic camera transform on
click/selection is documented as part of the class itself, not
something the application needs to code). Since Kodacad's mouse
handling already routes through `AIS_ViewController` for the "no
active drag" case, ViewCube clicks should reach it automatically --
but whether that interaction is clean with Kodacad's OWN additional
click handling (part selection via `_on_click()`, the manipulator
gesture-interception from Session 23) hasn't been tested. Worth
specifically checking that clicking a ViewCube face doesn't also
trigger an unwanted part-selection attempt.

### Lesson for future development

**A forum thread answering the exact question being asked is worth
more than general API documentation, but its exact syntax still needs
independent verification against the actual binding being used.** The
forum answer was C++; confirming `Prs3d_DP_XAxis` translates to a flat
top-level OCP name (not nested inside a wrapper enum class) took a
second, separate check against OCCT's own class reference -- exactly
the discipline that's caught several wrong assumptions earlier in
this project (WriteNames, GeomAbs_Cylinder's reliability). A forum
answer confirms the APPROACH is right; it doesn't excuse skipping the
binding-specific verification step.

## Session 38 (cont'd): the actual bug -- DatumAspect() returns null until explicitly assigned

Doug's terminal output pinpointed it exactly: `'NoneType' object has
no attribute 'ShadingAspect'` -- `vc.Attributes().DatumAspect()`
itself returns null on a freshly-constructed `AIS_ViewCube`, before
anything has explicitly given it a `Prs3d_DatumAspect`. The forum
snippet copied earlier skipped this step (or assumed it already
existed from some other setup) -- confirmed by finding a second,
more complete real-world example that includes the missing line:

```cpp
aDrawer->SetDatumAspect(new Prs3d_DatumAspect());   // required first
const Handle(Prs3d_DatumAspect)& aDatumAsp = aDrawer->DatumAspect();
```

Added `drawer.SetDatumAspect(Prs3d_DatumAspect())` before retrieving
it. The earlier `UpdateCurrentViewer()` addition (this session's first
fix attempt) turned out not to be the actual problem, but it's a
correct, low-risk improvement worth keeping regardless.

### Lesson for future development

**The very first forum snippet found isn't always the complete
picture -- a second search specifically for the failing symptom
turned up a MORE complete example that included a step the first one
omitted.** Worth treating an initial confirmed-working-elsewhere
example as a strong lead, not a guarantee of completeness, especially
when it's presented as a short snippet rather than a full working
file. When it fails, searching for the SPECIFIC error message
directly (rather than re-searching the general topic) found the exact
missing piece fast.

## Session 38 (cont'd again): ViewCube vanishing on redraw -- fixed at the actual source, not just the reported symptom

Doug reported the ViewCube disappearing after loading a session.
Traced to `redraw()`'s `context.RemoveAll(False)`, which wipes
EVERYTHING in the AIS context, not just part/workplane geometry --
the ViewCube was only ever added once, at `InitDriver()` time, with
nothing restoring it after any subsequent wipe.

**This is broader than just session load.** `redraw()` is called
throughout the app -- Position moves, RMB delete, drag-and-drop
reparenting -- session load is just where Doug happened to notice it
first. Checked all three `RemoveAll` call sites in the codebase (`main
window.py` x2, `position_dialog.py` x1): two are direct calls to
`redraw()` itself, and the third (drag-and-drop reparent) calls
`redraw()` immediately afterward -- so fixing `redraw()` once, at the
end right before the final `UpdateCurrentViewer()`, covers every wipe
path in the app, not just the one that was reported.

### Lesson for future development

**When a symptom is reported at one specific trigger, check whether
the underlying cause is shared by other triggers before fixing only
the one reported.** `RemoveAll()` wiping non-part objects is a general
property of that call, not something specific to session loading --
grepping for every call site before considering the fix complete
caught two other places that would have hit the identical bug later,
reported as separate-seeming issues if left unfixed.

## Session 39: manipulator spurious-capture -- confirmed shared with Basicad, one real fix kept, one attempted fix crashed and was reverted

Doug reported the Dynamic manipulator capturing LMB drags before any
handle was clicked, or after releasing a translation handle -- both
inducing unwanted rotation/scaling, requiring Back to undo. Confirmed
by Doug testing directly: this ALSO happens in Basicad, ruling out a
Kodacad-specific porting error -- it's a real characteristic of the
manual-detection pattern both codebases share, not something
introduced in this port.

### Confirmed and fixed: scaling was never actually disabled

Session 23's scaling-disable code tried three guessed attribute names
(`"Scaling"`, `"Scale"`, `"AIS_MM_Scaling"`) as attributes of the
`AIS_Manipulator` class itself, silently falling through all three on
failure. Confirmed via a real pythonocc-core stub file:
`AIS_MM_Scaling` is a top-level member of the SEPARATE
`AIS_ManipulatorMode` enum, not an `AIS_Manipulator` class attribute
-- none of the three guesses could ever have matched. This is very
likely why Doug saw scaling behavior at all; it was never disabled.
Fixed with the confirmed-correct import. This fix is unrelated to
everything below and was kept throughout.

### Attempted: DetectedInteractive() as a second gate -- crashed,
reverted

Found a real OCCT forum thread describing almost exactly Doug's
symptom, with a response noting `HasActiveMode()` alone can be
unreliable in a manually-driven `context.MoveTo()` + check pattern.
Added `context.DetectedInteractive() == self._manipulator` as an
additional, more specific check alongside `HasActiveMode()`. This DID
stop spurious capture on an empty-space drag right after entering
Dynamic mode -- but surfaced two further problems: the same drag
didn't fall through to normal camera orbit the way it should, and the
application crashed a few seconds later with NOTHING printed to the
terminal (consistent with a native-level crash in the OCCT/OpenGL
layer, not a catchable Python exception -- a materially harder class
of problem than anything fixed by reading a Python traceback so far
in this project).

Whether this specific change caused the crash, or just happened to be
the first test scenario to trigger a pre-existing native-level issue,
is genuinely unknown -- not enough evidence to attribute cause
responsibly. Reverted via `git revert HEAD` (confirmed via `git show
--stat HEAD` beforehand that the commit being undone was scoped to
exactly this change plus its own doc entries, not the unrelated
ViewCube work in the prior commit), then the scaling fix reapplied on
its own, cleanly, on top of the reverted state. `mousePressEvent`'s
manipulator gate is back to the simpler, `HasActiveMode()`-only check
from Session 23/32.

### The actual resolution: Doug's own characterization of the real
behavior

Doug's own hands-on testing found the actual mechanism, which the
attempted fix above was never quite aimed at: the manipulator captures
subsequent LMB drags whenever the cursor has HOVERED over it -- not
requiring a click on a handle first -- and releases that capture once
the cursor moves away without hovering it again. Predictable and
avoidable in practice once known. Doug's own words: "I think I can
live with that."

### Status of Dynamic, honestly stated

Hover-based capture (not click-based) is the actual behavior -- worth
knowing rather than fighting, not a bug requiring more chasing.
Scaling is now genuinely disabled. A crash risk remains, narrowly
scoped to the reverted `DetectedInteractive()` code path which is no
longer in use -- not currently believed to affect the reverted,
shipped state, though this was never independently re-confirmed after
reverting. The deeper architectural fix this session's research
pointed toward (letting `AIS_ViewController` drive the manipulator
directly, rather than manual `StartTransform`/`Transform`/
`StopTransform` calls -- a forum reply confirms this removes the need
for the manual calls entirely, but no confirmed concrete example of
the internal wiring was found) remains available as real future work
if hover-based capture ever becomes more than a "live with it" quirk.

### Lesson for future development

**Confirming a bug reproduces in the ORIGINAL codebase a port came
from is valuable evidence, not just a formality** -- it immediately
ruled out an entire category of explanation (porting error) and
redirected the investigation toward the shared underlying pattern.
**A user's own hands-on characterization of a UI quirk is sometimes
more valuable than another round of source-diving** -- "hover, not
click, and it releases when I look away" directly explained the
original symptom through simple, direct observation, after an entire
research-driven fix attempt had already crashed trying to solve the
same thing a different way. **Recognizing when a bug has crossed from
"debuggable with the tools at hand" into "needs different, heavier
tools" is itself a useful diagnosis, even without a fix** -- a crash
with zero output is qualitatively different from every other bug this
project has solved, where there's always been a stack trace, a print
statement, or a file to grep.

## Session 41: Bottle tutorial regression pass -- four issues, four separately-chunkable fixes

Doug went through the Bottle tutorial again with a careful eye,
catching several real issues in the early sketch/create steps -- the
same value of "run something unrelated as a regression check" that
caught the fillet crash back in Session 20.

### 1. `arc3p` status bar text -- wording fix

Changed to Doug's exact preferred wording: "Pick 3 points on arc, 1st
and last picks are end points". `m2d.py`.

### 2. ViewCube unresponsive during 2D sketching -- investigated,
deliberately not fixed

2D sketch operations call `SetSelectionModeVertex()` and similar --
exclusive selection modes on the whole AIS context. This very likely
suppresses the ViewCube's own hover/click detection as a side effect,
since it relies on the same context's detection pipeline. A proper
fix would need the ViewCube to hold its own persistent activation
mode independent of whatever selection mode sketching currently has
active -- real complexity, touching every place that currently just
calls `SetSelectionModeXxx()` directly. Doug explicitly said not
worth it if the fix adds complexity; documented as a known, accepted
limitation rather than touched.

### 3. `extrude` status bar not acknowledging the first value --
fixed

`extrudeC()` (the callback fired each time a value is submitted) only
acted once BOTH the length and the name were in -- nothing updated
the status bar between them, so it sat on the original "Enter
extrusion length, then enter part name" text with no acknowledgment.
Added an intermediate message when the length lands, prompting for
the name. `kodacad.py`.

### 4. RMB tree actions crashing with "Internal C++ object already
deleted" -- fixed at the root; not independently reproducible on
later attempts, kept anyway (see reasoning below)

Doug's original report included a complete, unambiguous Python
traceback -- not a vague symptom. That gave a clear mechanism to
trace: `self.itemClicked or self.treeView.currentItem()`, used
identically in FIVE handlers (`setClickedActive`, `deleteItem`,
`setTransparent`, `setOpaque`, `editName`), all equally vulnerable.
`self.itemClicked` goes stale whenever the tree is rebuilt (e.g.
`extrude()` -> `build_tree()`) after an item was clicked but before
an RMB action is taken on it -- the underlying C++ QTreeWidgetItem is
destroyed, but the dead shiboken wrapper is still Python-truthy, so
`or` never falls through to `currentItem()` the way the old code
assumed, and calling `.text(0)` on it raises the crash directly.

Fixed with `shiboken6.Shiboken.isValid()`, the documented, correct
way to check whether a wrapper's underlying C++ object is still
alive. Added one shared `_get_clicked_or_current_item()` helper and
updated all 5 call sites to use it.

**On follow-up, Doug could not reproduce the crash** with a more
careful, deliberate sequence across several attempts (at one point
deleting the workplane instead of the bottle by mistake, then
successfully deleting the bottle cleanly). Doug raised a genuinely
good question, worth answering directly rather than just deferring to
caution: given it didn't reproduce, is the fix still needed?

Yes, kept -- this is a different situation from something like the
Dynamic manipulator's silent crash (Session 39), which we genuinely
had no diagnostic handle on and rightly deferred. Here, the original
traceback gave a complete, understood mechanism (a stale Qt reference
that's Python-truthy despite being C++-dead), confirmed present
identically in five places by reading the code directly -- independent
of whether Doug's later, more careful manual attempts happened to hit
the exact triggering sequence again. This class of bug is inherently
sequence-dependent (the crash needs: click an item, THEN rebuild the
tree via some other action, THEN RMB the same stale item without
re-clicking) -- not retriggering it in careful, deliberate testing is
exactly what you'd expect from a real timing bug, not evidence it
isn't real. The fix itself is minimal, grounded in a documented API,
and can't make anything WORSE even if the original diagnosis somehow
turns out to be wrong (the fallback behavior -- using
`currentItem()` -- is unchanged for every case where `itemClicked`
was already valid).

### Lesson for future development

**A crash traceback naming one specific function is a starting point
for a grep, not necessarily the full scope of the fix** -- four other
handlers had the identical vulnerability, just hadn't been the one
exercised in this particular test session. **A confirmed mechanism
from a real traceback doesn't need repeated reproduction to justify
keeping the fix** -- that bar makes sense for vague, diagnosis-free
symptoms (where "I can't tell if this is even real" is the honest
state of things), but here the mechanism was independently verified
by reading the code, not inferred from the symptom alone. Doug's own
discipline of writing down a first occurrence and attempting to
reproduce it before treating it as a confirmed, standing issue is
exactly right in general -- worth applying per-bug rather than
uniformly, since a bug with a full traceback and a code-level
explanation is already a different category of confirmed than one
with neither.

## Session 41 (cont'd): calculator entry glitch -- narrowed to a specific, useful lead

Doug's "clineH stopped working" turned out to be unrelated to the
Session 41 m2d.py edit (confirmed: the edit only touched arc3p's
status text, nowhere near clineH; class structure verified intact).
Traced by Doug himself to the RPN calculator widget: entering 30, then
clicking x/2, produced 0.0 instead of 15 -- something after a
stumbled entry (saw "300", removed a digit) left the calculator
holding a value that displayed as 30 but wasn't actually 30.

**Follow-up narrowed the trigger further**: happens specifically when
a value is entered via the LAPTOP KEYBOARD, not the calculator
widget's own on-screen buttons. A real, specific starting point for
whenever this gets picked up -- worth comparing exactly how the two
input paths differ in how they update the calculator's internal
value vs. its displayed text. Not investigated further this
session -- Doug's call, deferred.

## Session 42: RPN calculator keyboard-entry bug -- root cause found and fixed

Doug's Session 41 lead ("laptop keyboard entry, not the calculator's
own buttons") was exactly the right clue. `rpnCalculator.py`'s
`xdisplay` (the X-register's QLineEdit) is fully editable -- nothing
stops direct keyboard typing into it -- but every button handler
(`func`, `calculate`, `pr`, `mm2in`, `in2mm`, `storex`, `trimx`,
`swapxy`, `putx`) reads and writes `self.x` directly, and nothing
connected the widget's own text back to that variable. Typing "30"
via keyboard correctly updated what's DISPLAYED; `self.x` (the actual
value every calculation and the X-register send-to-Kodacad button
use) silently stayed at whatever it was before -- confirmed exactly
matching Doug's report: displayed 30, but `x/2` computed against a
stale `self.x`, producing 0.0.

Fixed by connecting `xdisplay.editingFinished` (Qt's standard signal
for "user finished editing this field," firing once on Enter or focus
loss -- not per-keystroke, so no risk of a feedback loop with the
existing `setText()` calls scattered throughout the rest of the
class) to a small handler that parses the current display text into
`self.x`. Clicking away to another button naturally triggers a focus-
loss before that button's own handler runs, so `self.x` is correctly
synced before any subsequent calculation reads it.

Deliberately NOT made read-only -- direct keyboard entry is Doug's
normal workflow, not a misuse of the widget; the fix makes it actually
work correctly rather than blocking it.

Y/Z/T displays share the same editable-QLineEdit-with-no-sync
pattern, in principle, though Doug's report and testing were specific
to X. Not touched this session -- worth the same fix later if the
same symptom ever shows up on those registers.

### Lesson for future development

**A specific, narrowed lead from a prior session (Session 41's
"laptop keyboard, not buttons") turned what could have been another
open-ended investigation into a direct, half-hour trace to the exact
missing signal connection.** Worth treating Doug's own narrowing work
as seriously as a stack trace when deciding where to look first.

## Session 43: calculator fix generalized to all 4 registers; dev log heading formatting fixed throughout

Generalized Session 42's X-register fix to Y/Z/T as well, per Doug's
request to do all four at once rather than wait for the same bug
report three more times. One shared `_sync_register_from_display()`
handler, wired to all four displays' `editingFinished` signals via a
loop (matching the existing `lambda state, r=...: ...` default-arg
pattern already used elsewhere in this file for button wiring, to
avoid the classic Python late-binding closure bug).

Separately, Doug flagged that this log's own `## Session N: ...`
headings lose their heading styling wherever the heading text wraps
onto a second line in the raw markdown -- Markdown headings are
single-line by definition, so a literal newline partway through one
silently ends the heading and starts an ordinary paragraph. Affected
17 of this document's 51 headings (long descriptive titles wrapped for
raw-text readability, without realizing this would break rendering).
Fixed programmatically -- joined every split heading back onto one
line -- rather than by hand across 3000+ lines; verified afterward
that all 51 headings survived with none still split.

### Lesson for future development

**A markdown-formatting convention that looks fine in a text editor
can silently break at render time, and it's worth checking the
RENDERED output occasionally, not just the raw source.** Wrapping
long lines for readability while writing is a reasonable habit in
general, but headings are one of the few Markdown constructs where
that habit actively breaks something -- worth remembering for any
future long entries.

## Session 44: delEl (delete profile element) silently not deleting -- same bug class as fillet, fixed the same way

Doug found `delEl` picks a profile edge cleanly but never actually deletes it. Root cause: `if shape in wp.edgeList: wp.edgeList.remove(shape)` used Python's default equality on TopoDS shapes -- the exact same bug class already fixed once in `kodacad.py`'s `fillet()` (Session 20-era): a freshly-picked `TopoDS_Edge` can be a different Python wrapper object around the identical underlying geometry, so `in`/`remove()` silently never matches even when the edge genuinely is in the list. The pick worked; the membership check just never found it, so nothing was ever removed, and `redraw()` ran harmlessly on an unchanged list -- explaining exactly why this looked like "selection works, deletion doesn't."

Fixed with the same `IsSame()`-based matching already proven in `fillet()`. Checked the rest of the codebase for the same pattern before considering this done -- only one `.remove()` call exists anywhere in `m2d.py`/`kodacad.py`/`mainwindow.py`/`workplane.py`, and it's the one just fixed, so this isn't a multi-site bug like the RMB handlers or `RemoveAll()` wipe were.

### Lesson for future development

**A bug fixed once in one function is worth remembering as a pattern to check for elsewhere the next time something "silently doesn't work" rather than crashes** -- the symptom here (pick succeeds, action silently no-ops) was different from fillet's crash, but the underlying cause was identical. Recognizing "this smells like the TopoDS-equality issue" from the symptom alone, before even opening the file, made this a fast, confident fix rather than a fresh investigation.

## Session 45: tidying up -- boilerplate headers, version consistency, menu order

Doug caught the file headers still referencing the original pyocc-era "kodacad" repo (no "2") and asked whether to fix the URL or drop the boilerplate. Found real precedent already in the repo: `docmodel.py` had been updated at some point to a shorter form -- project name corrected, full GPL paragraph and stale URL both dropped -- rather than just patching the URL. Confirmed a `LICENSE` file (GPLv3) already exists in the repo root, and confirmed Doug wanted to follow standard GPL practice: a short per-file notice, full legal text living once in `LICENSE`, not repeated six times. Applied `docmodel.py`'s pattern to the other five files (`kodacad.py`, `m2d.py`, `mainwindow.py`, `rpnCalculator.py`, `workplane.py`), and added one small, standard addition to all six for full consistency: a one-line license reference (FSF's own recommended short-form notice includes this; `docmodel.py`'s version hadn't had it either). Worth noting for the record: the old boilerplate referenced GPLv2, while the actual `LICENSE` file is GPLv3 -- a real mismatch, moot now that the old text is gone, but good to have caught.

Also fixed real version inconsistencies beyond the one Doug had already caught (`version.py` -> `1.0.0`): `README.md` had "KodaCAD 3.0" in two places (title and body text), and `pyproject.toml` had `version = "0.1.0"`, a third, disconnected number. All three now agree.

Moved "Position" one spot right in the menubar, after "Modify Active Part" -- worth noting this reverts to the exact order the original PDF design mockup showed, which an earlier session had deliberately deviated from (reasoning Position fit better woven into the Create-3D-to-Modify flow) and Doug had validated at the time. Not clear whether this is a reconsideration or just a preference shift -- noted for the record either way, not questioned further.

### Lesson for future development

**A previously-made, undocumented style change (docmodel.py's shortened header) is worth surfacing as precedent before making a fresh decision from scratch.** Doug's question presented two options (fix the URL, or drop the boilerplate); the actual best answer was a third one already sitting in the repo, just not the file that happened to prompt the question.

## Session 46: Nudge ignoring the user's chosen units -- confirmed missing, fixed

Doug switched Kodacad to inches for a real project (2x4 lumber), typed 0.75 into Nudge meaning 3/4", and the part moved 0.75 MM instead -- Nudge was silently ignoring the units setting entirely. Confirmed directly: `position_dialog.py` never referenced `win.unitscale` anywhere, while every other numeric entry point in the app (extrude, mill, pull, fillet, shell, all 2D sketch entry) already follows the established, documented convention in `mainwindow.py`: "(user input values) * unitscale = value in mm." Nudge's translation fields were the one typed-numeric-value entry point in the whole Position dialog that never got wired into it -- everything else in that dialog (2 Points, Mate/Align, Align Axis) works from picked geometry, which is inherently already in mm, so this specific gap never showed up until someone actually typed a distance by hand in a non-mm session.

Fixed by multiplying dx/dy/dz by `self.main_win.unitscale` right after parsing, before they're used in the translation. Rotation values (rX/rY/rZ, always degrees) are correctly left alone -- angles don't have a length-unit dependency. Checked the rest of `position_dialog.py` for any other raw `float(...text())` parsing before considering this complete -- Nudge's six fields are the only typed-value entry point in the file.

### Lesson for future development

**An established, documented convention used consistently everywhere else in a codebase is worth checking explicitly for in any new numeric-input feature, not just assumed to be inherited automatically.** Nudge was built in Session 23, well after the unitscale convention was already standard practice across `kodacad.py` and `m2d.py` -- it just never got connected, because nothing about building it made the omission obvious until a real, non-mm use case exposed it directly.

## Session 47: deleted parts orphaned instead of removed -- confirmed via CAD Assistant, fixed

Doug used as1-oc-214.stp as a starting point for a real project, deleted the original components, and found them still present in the saved STEP file (viewed in CAD Assistant) as free shapes sitting alongside `as1`, even though Kodacad's own tree correctly showed them gone. Doug's own diagnosis was exactly right: `delete_component()`'s `RemoveComponent` call only drops the one component *reference* -- correctly so, since that's what has to happen for shared instances (breaking a sibling that still legitimately references the same part would be worse) -- but nothing ever checked whether that was the *last* reference, so a component with no siblings just became an orphaned, unreferenced free shape instead of being fully removed. XCAF writes every free shape to STEP regardless of whether anything points at it, which is exactly what showed up as siblings of `as1` in CAD Assistant.

Fixed by checking `GetUsers_s()` (the same method already used for shared-instance detection since Session 22) immediately after removing the component reference -- if zero users remain, the now-orphaned referred shape is removed too via `RemoveShape`. Verified against OCCT's own reference documentation before trusting this: `RemoveShape` explicitly "returns False (and does nothing) if shape is not free or is not top-level shape" -- a real safety guarantee independent of the `GetUsers_s` check, so even if that check somehow missed something, `RemoveShape` itself refuses to touch anything still genuinely in use. Two independent layers of protection, not one relying on the other being perfect.

### Lesson for future development

**A fix that's correct for the shared case can still be incomplete for the common case, and it's worth checking both rather than stopping once the harder case is handled.** `RemoveComponent` alone was the *right* choice for not breaking shared instances -- the gap was never testing what happens when there's nothing shared to protect. Doug catching this by cross-checking the saved file in a second, independent tool (CAD Assistant) rather than trusting Kodacad's own tree view is exactly the kind of verification that's caught several of this project's real bugs before.

## Session 47 (cont'd): existing orphans need a one-time external cleanup -- Kodacad's own tree can't see them

Doug asked the right follow-up question: will the orphans already baked into his saved (pre-fix) session file go away on their own, or does he need to redo the work? Checked `parse_doc()` directly to answer precisely: it uses `shape_tool.GetShapes(labels); root_label = labels.Value(1)` -- only ever looking at the FIRST free/top-level shape in the document as "the root." Any additional free shapes -- including the orphans from before Session 47's fix -- are invisible in Kodacad's own tree and unreachable through the app's normal UI, regardless of the fix now being in place for future deletions.

Built `cleanup_orphans.py`, a standalone, two-step script (matching the same safe pattern as `occt_bug_repro.py`/`minimal_repro.py`): Step 1 lists every free shape in a file (read-only); Step 2 removes everything except explicitly-named entries to keep, writing to a NEW file rather than overwriting the original. Never guesses which shape is the "real" root -- Doug confirms that himself from the Step 1 listing.

Caught and fixed one mistake before shipping it: the entry-extraction helper initially passed a plain Python string to `TDF_Tool.Entry_s` as an out-parameter, which can't work (Python strings are immutable) -- fixed to match `docmodel.py`'s own proven pattern (a mutable `TCollection_AsciiString` object) before it ever got run.

**Worth a separate design conversation, not resolved here:** should Kodacad's own tree-building show every free shape in a document (making a stray orphan visible and manageable through the normal UI, if one ever occurs again for some other reason), or is enforcing "exactly one root" a deliberate simplification worth keeping? Not changed this session -- a bigger, more invasive change than fixing the immediate problem needed, with unclear ripple effects on other code that may assume a single root.

### Lesson for future development

**A fix that prevents a problem going forward doesn't automatically clean up damage the problem already caused, and it's worth checking explicitly whether it does before telling someone the issue is resolved.** Session 47's `delete_component()` fix is complete and correct for anything deleted from now on -- but Doug's file was already saved before that fix existed, and the fix has no mechanism (and, by design, no way) to retroactively reach back into an already-written file. Worth stating this distinction plainly rather than letting "fixed" imply "and your existing file is fine now too."

## Session 47 (cont'd again): orphan cleanup needed to recurse, not just check one level -- fixed in both places

Doug's first cleanup run left new orphans behind: removing `rod-assembly` and `l-bracket-assembly` (both correctly identified as orphaned) exposed their OWN children -- `rod`, `nut-bolt-assembly`, `l-bracket` -- as newly-orphaned free shapes one level deeper, since `RemoveShape(label, True)` doesn't cascade orphan-detection through nested levels on its own. Doug's own diagnosis and proposed fix ("a -r option, or rerun until stable") was exactly right.

Fixed in both places this affects:

- `cleanup_orphans.py` now loops automatically (up to 20 passes) -- each pass re-checks `GetFreeShapes()` rather than computing the removal list once, so it keeps going until a full pass removes nothing new. No manual re-running needed.
- **The same gap almost certainly exists in the main app's `delete_component()` fix from earlier this session** -- it only checked one level of orphaning, so deleting a multi-level nested assembly (like `l-bracket-assembly`, which contains `nut-bolt-assembly`) would very likely leave the same kind of deeper orphan behind. Fixed with a new, recursive `remove_shape_and_orphaned_descendants()` helper: captures a shape's children's referred labels *before* removing it (removal destroys the component references needed to find them), then recursively checks each captured child for orphan status and cleans it up too. `delete_component()` now uses this instead of a bare `RemoveShape()` call, for both the "component under an assembly" and "free root shape" cases.

### Lesson for future development

**A fix confirmed correct for the reported case can still have the same structural gap one level deeper, and it's worth checking explicitly for recursion rather than assuming a single level was the whole problem.** The earlier delete_component() fix (checking GetUsers_s once, after one RemoveComponent) was correct as far as it went -- it just didn't go far enough for nested assemblies, and nothing about testing a single-level deletion would have revealed that. Doug's own cleanup script run, on real multi-level data, is what actually exposed it.

## Session 48: recursive orphan fix still leaving l-bracket-assembly behind -- hypothesis attempted, diagnostic added, not yet confirmed

Doug tested Session 47's recursive `delete_component()` fix directly: loaded as1-oc-214.stp, deleted BOTH shared instances of l-bracket-assembly, saved, checked in CAD Assistant. Still present as an orphan -- the fix did not resolve this case.

**Best-reasoned hypothesis attempted, not confirmed:** `UpdateAssemblies()` was only called once, at the very end of `delete_component()`, after the orphan-detection decision had already been made. Added an explicit `UpdateAssemblies()` call immediately after `RemoveComponent()`, before checking `GetUsers_s` -- on the theory that XCAF's internal bookkeeping about what's now free might need an explicit refresh right after removing a component reference, before `GetUsers_s`/`RemoveShape` can correctly see the change reflected. `RemoveShape` explicitly documents that it refuses to act on anything not genuinely free/top-level, so a stale view at exactly this point would produce precisely Doug's symptom -- appearing to silently do nothing.

**Also added a diagnostic print** reporting the actual `n_users` count `GetUsers_s` sees at the moment the removal decision is made. Not removed even if the hypothesis above turns out to be right, since it's cheap and directly answers the one question needed to confirm or rule out this line of reasoning without another round of blind guessing.

**Explicitly not confirmed working.** This is being shipped as a well-reasoned attempt with a built-in diagnostic, not a verified fix -- worth being honest about that distinction given how many prior sessions on this exact class of bug (component deletion / shared-instance orphaning) turned out to need more than one attempt.

### Lesson for future development

**When a fix doesn't work and the reason isn't obvious, pairing the next attempt with a diagnostic that directly answers the open question is better than either guessing again silently or asking for another round of raw terminal output first.** If this attempt is also wrong, the printed `n_users` value tells us immediately whether the orphan-detection logic itself is sound (and something else is the problem) or whether `GetUsers_s` genuinely isn't seeing what it should at that point -- narrowing the next attempt considerably either way.

## Session 48 (cont'd): confirmed working -- likely a stale-process false alarm on the first test

Doug retested the exact same scenario (delete both l-bracket-assembly instances one at a time via RMB, letting the tree refresh between each) and this time it worked correctly -- confirmed via the `[save_step_doc]` pre-write dump showing exactly one free shape (`as1`, with only `rod-assembly_1` and `plate_1` as children, no orphaned sibling), and confirmed again in CAD Assistant.

Doug's own theory is the most likely explanation: Kodacad wasn't restarted between receiving the Session 47/48 code and the first test, so that run was very likely still executing the pre-fix `delete_component()` regardless of what was already saved to disk -- Python doesn't hot-reload a running process's already-imported modules.

**One loose end, not chased further right now:** the terminal output from the successful run does NOT show the `[delete] orphan check: ref_label users=N` diagnostic added in Session 48's `UpdateAssemblies()`-timing attempt -- meaning this successful run may still have been on Session 47's code alone (without Session 48's addition), which would mean the recursive-removal fix by itself was already sufficient, and the `UpdateAssemblies()` timing theory was never actually tested. Worth a clean-restart confirmation to know for certain which specific change deserves credit, but not urgent -- either way, deletion + save now produces a correct result for this exact scenario.

### Lesson for future development

**"Did you restart the app after the code changed?" is worth asking early when a fix appears not to work, before investigating further** -- a stale, already-running process executing old code is a mundane, extremely common explanation that produces symptoms indistinguishable from a genuinely unfixed bug, and costs nothing to rule out first.

## Session 49: undo/redo and native save/load -- smoke tests written, not yet run

Doug's Quaoar tutorial insight: OCAF has BOTH undo/redo and native document save/load built in, and Kodacad already creates its documents in BinXCAF format -- OCAF's own native persistence format, not just a format STEP happens to use internally. Worth genuinely investigating rather than assuming either "too hard" (Doug's original impression from early in the port) or "just works" (unverified optimism) -- exactly the kind of claim this project has learned to verify empirically before building on.

Researched both APIs before writing anything. Undo/redo: `SetUndoLimit()` (disabled by default, takes effect on the next `NewCommand()`), `NewCommand()` (commits the current transaction and opens a new one), `Undo()`/`Redo()` (one step each). Confirmed directly: undo/redo history does NOT persist across save/load (a real OCCT forum thread confirms this explicitly) -- a session-only feature by design, matching how most CAD tools work anyway, not a limitation specific to this approach.

Native save/load: `TDocStd_Application::SaveAs`/`Open`, `PCDM_StoreStatus`/`PCDM_ReaderStatus`. Found a genuinely mixed signal worth being honest about rather than glossing over: a real, confirmed GitHub issue (CadQuery/OCP#182, CadQuery/cadquery#1599) reports `Open()` returning an EMPTY document specifically in OCP's wrapping, as recently as last year -- while other real code (CadQuery/OCP#55) shows `SaveAs` working correctly. This is exactly the kind of uncertain-until-tested-on-THIS-specific-setup situation Doug's smoke-test instinct is built for.

**Two smoke tests written, testing real operations rather than trivial cases:**

- `smoke_test_save_load.py` -- builds an assembly with a genuinely SHARED instance (not just a bare leaf part), saves via `SaveAs`, reopens in a completely fresh document via `Open`, and dumps the result for comparison. Sharing was specifically included because that's exactly the kind of thing that's gone wrong with STEP round-trips in this project before -- worth checking whether native persistence handles it correctly rather than assuming it does just because it's "native."
- `smoke_test_undo_redo.py` -- tests undo/redo against the SPECIFIC XCAF operations `docmodel.py` actually performs: `AddComponent` (the normal part-add path) and the `RemoveComponent`+`AddComponent` reposition pattern (`set_component_location()`, Session 22 onward) -- not a trivial attribute change, since what matters is whether OCAF's transaction system correctly tracks the actual operations Kodacad uses, not whether undo/redo works in the abstract.

**Not yet run.** Written and compiled, but the real answer -- whether either capability is usable in Kodacad's actual environment -- can only come from Doug running them and sharing the output, the same as every other empirical question in this project.

### Lesson for future development

**A "maybe this is achievable" question is worth researching thoroughly enough to find the REAL uncertainty (a confirmed, contradictory GitHub issue) before writing any test code**, rather than either taking the OCCT documentation at face value or assuming a clean answer exists. The mixed signal found here isn't a reason to avoid testing -- it's the precise reason a smoke test is the right next step, and it's also valuable context to hand back to Doug rather than silently writing tests as if the outcome were already known.

## Session 49 (cont'd): results in -- undo/redo confirmed working, native save/load confirmed blocked by a real OCP bug

Doug ran both smoke tests. Split result, both conclusive:

**Undo/redo: CONFIRMED WORKING.** Every step of the real-operations test passed exactly as expected -- 2 available undos after 2 committed transactions, `Undo()` x2 correctly reverted the reposition then the `AddComponent` back to an empty assembly, `Redo()` x2 correctly replayed both, ending in a state matching the original "after reposition" dump exactly. OCAF's transaction system correctly tracks the actual XCAF operations `docmodel.py` performs (`AddComponent`, the `RemoveComponent`+`AddComponent` reposition pattern) -- this is a real, usable foundation for an undo/redo feature, not just a documented capability that might not apply to Kodacad's specific usage.

**Native save/load: CONFIRMED BLOCKED.** `SaveAs` returns `PCDM_SS_OK`, `Open` returns `PCDM_RS_OK` -- both report success -- but the reopened document has ZERO free shapes. Completely empty despite both status codes claiming success. This matches a real, previously-found GitHub issue (CadQuery/OCP#182, "Empty document when trying to use TDocStd_Application::Open wrapped by OCP") closely enough to be confident it's the same underlying binding-layer bug, not something specific to this test or a mistake in how it was set up. This is a genuine limitation in the OCP binding itself, not something fixable from Kodacad's side without either a workaround or an upstream OCP fix.

### What this means going forward

Undo/redo is worth pursuing as a real feature -- the mechanism is confirmed sound on real operations. Integrating it into Kodacad would mean wiring `NewCommand()` calls around user-initiated operations throughout `kodacad.py`/`m2d.py`/`position_dialog.py`, plus UI wiring (Ctrl+Z/Ctrl+Y, menu items, keeping the UI in sync after an Undo/Redo changes the document without going through the normal operation handlers) -- a real integration effort, but built on a confirmed-solid foundation rather than an open question.

Native document save/load is blocked for now. STEP export remains the only viable persistence path, with its own already-documented, already-worked-around limitations (the assembly-import-persistence issue from Sessions 17-30, now also the subject of the ongoing OCCT discussion thread). Worth revisiting if OCP fixes the underlying issue upstream, or if a workaround surfaces -- not investigated further this session pending Doug's call on whether that's worth the effort.

### Lesson for future development

**Writing the smoke test before committing to integration work paid off exactly as intended -- one path confirmed genuinely viable, one path confirmed genuinely blocked, both on real evidence rather than documentation-reading or optimism.** Worth noting the asymmetry: a positive smoke-test result (undo/redo) still requires real integration effort to become a feature, while a negative result (save/load) closes the question cleanly and immediately, saving what would have been a much more expensive discovery mid-integration.

## Session 50: leaf-part import/reposition persistence confirmed via real external data (FreeCAD)

Doug tested with genuinely external, real-world STEP files for the first time on this question: imported 2 FreeCAD-authored parts (simple, no internal assembly structure) into an as1-oc-214.stp session, repositioned them from their at-origin import locations to the plate's corners, deleted everything else, saved, and reloaded. Positions survived correctly.

This confirms, via real external data through the actual application workflow, the same leaf-vs-assembly distinction the `minimal_repro.py` investigation established back in Session 28 (Scenario A: flat leaf shape import + move, WORKS; Scenario B: nested assembly import + move, FAILS) -- and further confirmed by `occt_bug_repro.py`'s Case 2 control case. What's new here isn't the underlying diagnosis, which was already well-characterized -- it's independent, real-world confirmation that the diagnosis holds for actual FreeCAD-authored content through Kodacad's real UI (import, Position dialog, delete, save/reload), not just synthetic test geometry run through a standalone script.

**Practically useful, worth stating plainly:** importing and repositioning individual parts is a fully reliable workflow today, independent of the ongoing OCCT discussion thread. The known limitation is specifically scoped to repositioning an imported assembly (something with its own internal component structure) as a unit -- not to importing external STEP content in general.

### Lesson for future development

**Confirming an existing diagnosis against real, independently-sourced data (a different CAD tool's actual export, not synthetic test geometry) is worth doing even when the underlying mechanism is already well understood** -- it turns "we believe this is scoped correctly, based on our own test cases" into "we've confirmed this holds against real external content too," which is a meaningfully stronger claim to stand behind, and a genuinely useful thing to know is true before recommending a workaround to rely on.

## Session 51: FreeCAD's actual source confirms a real alternative strategy -- smoke test built to verify it, carefully, given Session 29's history

Doug's FreeCAD experiment (Session 50-adjacent) succeeded where Kodacad has struggled -- imported two assemblies, repositioned one, exported, and both survived a full round trip with names and locations intact. Doug asked whether FreeCAD's open source could show us how. It can, and does, directly.

Read FreeCAD's actual `ExportOCAF::saveShape()` source (confirmed via GitHub, not inferred): FreeCAD never uses `XCAFDoc_Editor::Extract_s` or any cross-document label copying. On import, it reads shape/name/location out of the source document as plain data into its own separate `App::DocumentObject` model (confirmed via FreeCAD's own architecture documentation), discarding the original document entirely. On export, it rebuilds a completely fresh XCAF document from scratch using ordinary same-document `AddShape`/`AddComponent` calls. Every shape FreeCAD writes is, from that document's own perspective, natively created -- exactly matching the case already confirmed reliable in Kodacad (native session content never shows this bug; only `Extract_s`-based cross-document import does).

**Explicit caution carried into this session:** Session 29 already attempted something in this spirit (native-rebuild-with-recursion) and it regressed internal sharing within imported files -- rebuilding naively duplicated shared geometry instead of preserving it. Doug's own prior finding (the p-curve filesize discovery) increased confidence that FreeCAD's OCAF handling is generally careful and well-considered, but that's still a reason to verify rather than a substitute for it.

Built `smoke_test_freecad_strategy.py`: constructs a source assembly with a genuinely shared leaf part (two instances, different locations), rebuilds it natively into a destination document via a recursive `rebuild_natively()` function using a memo dict keyed by source entry (so a shared part is rebuilt once and referenced twice, not duplicated -- the specific thing Session 29 got wrong), adds it as a component of existing destination content, repositions it via the exact `RemoveComponent`+`AddComponent` pattern that has been the failure point in every prior attempt, writes to STEP, and reads back fresh. Added an explicit sharing-verification step (comparing the reloaded instances' referred-entry strings directly) rather than leaving sharing correctness to be inferred from a name/location dump alone.

**Not yet run.** This is the test that will tell us whether Kodacad should adopt this strategy for `add_component_from_label` -- real answer pending Doug running it.

### Lesson for future development

**A competitor/peer project's success at something we've struggled with is worth investigating at the actual source level, not just observing the outcome and guessing at the mechanism.** Reading FreeCAD's real export code turned "they must be doing something different" into a specific, checkable, three-sentence description of exactly what's different -- which is what made it possible to design a precise smoke test around the exact risk (sharing preservation) rather than a generic "does this work" test.

## Session 51 (cont'd): FreeCAD-strategy hypothesis disproven -- new, sharper question isolated

Doug ran smoke_test_freecad_strategy.py. Surprising, valuable negative result: the fully native rebuild (AddShape/AddComponent only, zero Extract_s anywhere) failed IDENTICALLY to the original bug -- blank/auto-generated name, identity location. This directly disproves the "cross-document Extract_s copying is the root cause" hypothesis this whole investigation (including the OCCT discussion thread) has been built on -- a native rebuild in the SAME document hits the exact same failure.

This conflicts with something already well-established in this project: l-bracket-assembly (itself containing nested nut-bolt-assembly children) has been repositioned via this exact RemoveComponent+AddComponent pattern reliably, confirmed surviving save/reload many times across many sessions (Sessions 33-36 and after). So "reposition an assembly" is not inherently broken -- something else differs between that confirmed-working case and this newly-failing one.

One real difference identified: l-bracket-assembly's structure was read WHOLESALE by STEPCAFControl_Reader from an existing STEP file. smoke_test_freecad_strategy.py's rebuild, and add_component_from_label's real usage, both construct NEW label structure via explicit Python-level AddShape/AddComponent calls within the current session. Built smoke_test_pure_native_assembly.py to isolate this specific variable: an assembly built via AddShape/AddComponent from the very start, in ONE document, no cross-document anything at all -- as pure a native case as this project has tested for an ASSEMBLY specifically (leaf parts already confirmed fine via occt_bug_repro.py's Case 2; this is the assembly equivalent).

If this also fails: the bug isn't about import/Extract_s/rebuilding at all -- it's specifically about repositioning any assembly-typed component via RemoveComponent+AddComponent, and l-bracket-assembly's success must depend specifically on being reader-constructed. That would be a significant pivot in understanding this entire limitation, seven-plus sessions in. If it succeeds, the dividing line is specifically "built via Python calls this session" vs. "read wholesale by the STEP reader" -- also a real, actionable finding, just a narrower one.

**Not yet run.**

### Lesson for future development

**A hypothesis that looked well-evidenced (confirmed via reading real, working competitor source code) can still be wrong, and disproving it cleanly is worth just as much as confirming one would have been.** The FreeCAD-strategy test wasn't wasted effort even though it failed -- it eliminated an entire plausible explanation with a single clean data point, and in doing so pointed at a sharper, more specific question (construction method, not document boundary) that a vaguer "why doesn't this work" investigation might not have found as directly.

## Session 51 (cont'd again): pure native assembly ALSO fails, worse than before -- new hypothesis, instrumented test built

Doug ran smoke_test_pure_native_assembly.py. Result: the component is COMPLETELY ABSENT after the round trip -- not blank-name/identity-location like every prior failure, but genuinely missing entirely. This rules out the "reader-constructed vs Python-constructed" hypothesis (since a genuinely pure, single-document, zero-import native case still fails) -- and it conflicts even more sharply with l-bracket-assembly's confirmed-reliable repositioning throughout this project.

Worse-than-before is itself a meaningful clue, not just a bigger failure. New hypothesis: RemoveComponent() may silently prune the now-unreferenced underlying shape internally -- the same cleanup Session 47 had to add EXPLICITLY for delete_component() (GetUsers_s + RemoveShape). If OCAF does something like this internally for RemoveComponent too, the ref_label captured immediately beforehand (the exact pattern this project has used throughout for every reposition) could already be dangling by the time it's reused in the following AddComponent() call -- and OCAF may silently accept a component built on a dangling reference rather than raising an error, consistent with the pattern of silent no-ops this project has hit repeatedly elsewhere (guessed-wrong enum names, stale Qt references).

Built smoke_test_removecomponent_timing.py to check this directly: captures the document's actual state (via GetFreeShapes) at the precise moment between RemoveComponent() and the next AddComponent(), rather than only checking the final round-trip result. If the referred assembly isn't present as a free/orphaned shape at that exact moment, that's a strong, direct confirmation of this hypothesis -- and would mean the fix is to re-resolve or re-validate the referred label immediately before reuse, not to change where the original content came from at all.

**Not yet run.**

### Lesson for future development

**When a new test's result is WORSE than a previously-understood failure, not just a repeat of it, that difference is itself informative and worth chasing specifically rather than folding into "yet another instance of the same bug."** A single symptom category ("name/location lost on reposition") had been treated as one bug for many sessions; "completely absent" versus "present but blank" turned out to be the detail that pointed toward a genuinely different, more specific mechanism (a stale reference from RemoveComponent's own internal behavior) rather than anything about import or construction history at all.

## Session 51 (cont'd yet again): RemoveComponent-staleness hypothesis disproven -- pivoting to raw-file inspection

Doug ran smoke_test_removecomponent_timing.py. Clean, important negative result: ref_label stays completely valid immediately after RemoveComponent(), GetFreeShapes() correctly shows it as an orphaned free shape, and the following AddComponent() succeeds perfectly -- the new component's own referred shape resolves correctly, and that shape's own child (sub_box_1_1) is exactly right. The in-memory state is 100% correct. This disproves the "RemoveComponent silently invalidates the label" hypothesis.

Combined with smoke_test_pure_native_assembly.py's failure (component completely absent after a full write/read round trip using this exact same, now-confirmed-correct in-memory state), the conclusion narrows sharply: the bug is not in the reposition logic at all -- it's specifically in the STEP write or read step, for a case (pure single-document, natively-built assembly, repositioned) that has never actually been inspected at the RAW FILE TEXT level before. Every prior raw-file inspection in this project (going back to minimal_repro.py) was done on the cross-document Extract_s case specifically.

Built smoke_test_raw_file_inspection.py: repeats the exact confirmed-correct build+reposition, writes to STEP, and greps the RAW FILE TEXT directly for NEXT_ASSEMBLY_USAGE_OCCURRENCE and CARTESIAN_POINT entities -- before ever involving a fresh reader pass. This separates two genuinely different possible failures cleanly: the WRITER never putting correct data in the file to begin with, versus the file being written correctly and the READER failing to reconstruct it.

**Not yet run.**

### Lesson for future development

**Disproving a specific, well-reasoned hypothesis with a clean instrumented test is real progress, not a wasted attempt** -- each of this session's three tests eliminated a distinct, plausible explanation (cross-document copying, construction-method history, RemoveComponent staleness) with actual evidence rather than leaving them as unexamined possibilities, narrowing what's left to investigate at every step rather than accumulating a pile of unresolved guesses.

## Session 51 (cont'd once more): zero NAUO entities at all -- a much more severe result than expected, forcing reconsideration

Doug ran smoke_test_raw_file_inspection.py. Severe result: ZERO NEXT_ASSEMBLY_USAGE_OCCURRENCE entities anywhere in the raw file text -- not malformed, not blank-named, completely absent. None of the CARTESIAN_POINT values show the (50,0,0) reposition translation anywhere either; the only points present are the two boxes' own corner coordinates. The writer isn't writing this assembly's structure incorrectly -- it isn't writing it at all.

Confirmed Kodacad's real save_step_doc() uses the identical write pattern as every test script this session (STEPCAFControl_Writer(WS, False), Transfer(doc, STEPControl_AsIs), Write()) -- ruling out a missing call in the test scripts specifically.

This forces an uncomfortable reconsideration of this whole session's working assumption. occt_bug_repro.py's Case 1 -- which DID show 'base' with a child present in the file (wrong name/location, but structurally there) -- went THROUGH XCAFDoc_Editor::Extract_s before the component was added. Every native test this session (never touching Extract_s) has shown either the same failure or worse. That raises the possibility that Extract_s isn't purely the villain this entire investigation (including the OCCT discussion thread) has assumed -- it may perform some necessary setup that purely manual AddComponent construction is missing, without which the writer can't recognize the assembly relationship at all.

Built smoke_test_native_no_reposition.py to isolate REPOSITION as a variable directly: identical structure, added as a component ONCE and left alone -- no RemoveComponent+AddComponent at all. If this ALSO shows zero NAUO entities, reposition isn't the trigger -- ANY purely native, Extract_s-free, multi-level assembly fails to write its structure, a far more fundamental finding than anything this entire multi-session investigation has been built around. If it succeeds, the trigger is specifically reposition applied to a purely-native assembly -- still a new finding, but a narrower one.

**Not yet run.**

### Lesson for future development

**A severe, unexpected result (complete structural absence, not a degraded version of a known symptom) is a strong signal that a foundational assumption needs to be questioned, not just that the same bug got worse.** This session's tests were built to test variations on "does avoiding Extract_s fix the known bug" -- the actual result is forcing a check of whether the entire premise (Extract_s as the primary suspect) was correctly scoped in the first place. Worth remembering: seven-plus sessions and an ongoing OCCT discussion thread were built on that premise, and it may need revisiting rather than just extending.

## Session 51 (yet another continuation): a real structural difference found between every test this session and Kodacad's actual document layout

Doug ran smoke_test_native_no_reposition.py -- confirmed conclusively that reposition is NOT the trigger. Even a never-touched, purely native two-level assembly writes zero NAUO entities. This ruled out reposition as a variable entirely, and forced a check of whether the test scripts themselves were structurally representative of Kodacad's real document layout at all.

Checked docmodel.py directly rather than continuing to theorize. Found two real, concrete differences between every test this session and Kodacad's actual code:

1. Kodacad's real root ('/') is a DEDICATED, EMPTY compound -- created once via AddShape(empty_compound, True) -- and never given its own separate raw geometry afterward. Every test this session instead made 'base' a literal box (BRepPrimAPI_MakeBox) that ALSO had a component added to it -- mixing "has its own raw geometry" with "holds components" on the same label, something Kodacad's real code never does anywhere in the codebase.

2. Kodacad's real native-part-add code (add_component()) uses the SHAPE-based AddComponent overload (AddComponent(root_label, raw_shape, True)) for adding a brand-new part -- not the label-based overload every test this session used throughout. Separately confirmed: set_component_location() (the reposition code, long confirmed correct for native content) deliberately uses the LABEL-based overload instead, with its own documented history explaining why (the shape-based overload was tried for repositioning and found to lose names, auto-numbering results as '22'/'25').

Built smoke_test_dedicated_root.py to test both corrections together: a genuinely empty-compound root matching '/' exactly, the shape-based overload for the initial add (matching add_component()), and the label-based overload for the reposition step (matching set_component_location()'s own confirmed-correct usage). If this succeeds, the entire severe "zero NAUO" result this session was specific to how the test scripts were built, not a property of Kodacad's real document structure -- meaning real sessions were never at risk of this at all, and the original, narrower "imported assembly loses name/location on reposition" question (the subject of the OCCT discussion thread) remains the actual, correctly-scoped problem.

**Not yet run.**

### Lesson for future development

**When a minimal reproduction produces a much more severe or surprising result than the real application ever has, the reproduction's own structural fidelity to the real code is worth checking before trusting the result** -- this project's own established discipline (verify against the actual codebase, don't assume a simplified test accurately represents it) applied to itself, several tests deep into an investigation, rather than only ever being applied to OCCT API claims. A test can be internally consistent and still not actually be testing the thing it was built to test.

## Session 51 (continued yet again): dedicated-root structure confirmed working for a leaf part -- now testing the actual question, an assembly-with-children

Doug ran smoke_test_dedicated_root.py. Success -- 'leaf_moved' at (50,0,0), name and location both correctly surviving the full round trip. This resolves the scare from the prior two tests: the severe "zero structure at all" failures were specific to how those test scripts mixed raw geometry with components on one label, not a property of Kodacad's real document layout. Real sessions were never at risk of that particular failure.

Important to be precise about scope, though: this test used a leaf part, matching what occt_bug_repro.py's Case 2 already confirmed works. It does not yet answer the actual question this entire investigation (and the OCCT discussion thread) has been about -- an assembly WITH ITS OWN CHILDREN, repositioned, losing name/location.

Built smoke_test_corrected_assembly.py: a genuine two-level assembly ('/' -> sub_assembly -> sub_box_1_1), using the corrected structure throughout (dedicated empty-compound root, shape-based AddComponent overload for the initial add matching add_component(), label-based overload for reposition matching set_component_location()). Flagged a specific, real risk directly in the test rather than assuming it away: adding the sub-assembly under root requires passing its raw shape (via GetShape_s, which returns bare geometry with no XCAF structure attached) through the shape-based overload's expand=True path -- exactly the trap set_component_location()'s own Session 16 history warns produces auto-numbered, unnamed results. The test's own output (checking whether 'sub_box_1_1' survives even before any reposition or STEP write) will show directly whether this specific step is itself a problem, separate from anything about reposition or STEP writing.

**Not yet run.** This is the test that actually answers the original question.

### Lesson for future development

**Precisely scoping what a passing test actually proved, rather than letting a success generalize further than the evidence supports, matters as much as chasing down a failure.** smoke_test_dedicated_root.py's success was real and worth the relief it provided, but it answered "does a leaf part work with the corrected structure" (already known) rather than "does an assembly-with-children work with the corrected structure" (the actual open question) -- worth stating that distinction explicitly rather than letting the good news be mistaken for more than it was.

## Session 51 (the FreeCAD pivot): Doug's workflow observation isolates the one variable never tested -- the remove/re-add cycle itself

Doug went back to FreeCAD and characterized its actual workflow precisely, with screenshots: manual-lathe was moved while still a FREE item (its Placement property set to (105, 66, 61) while sitting outside any assembly), and only THEN dragged into the newly-created Assembly -- added as a component exactly once, already at its final position. The "add as component, then reposition via RemoveComponent+AddComponent" two-step -- which every single failing test across this entire investigation has performed -- never happens in FreeCAD's workflow at all.

This isolates a variable nothing has directly tested: is the fragility specifically in the remove/re-add CYCLE, rather than in NAUO placement itself, construction method, document boundaries, or root structure (all now ruled out by this session's earlier tests)?

A mechanical detail sharpens the hypothesis further: the two AddComponent overloads differ in how location travels. The label-based overload takes a location parameter directly. The shape-based overload takes no location at all -- but a TopoDS_Shape can carry its own location (shape.Moved(loc)), and XCAF ingests a located shape by splitting it into prototype-at-identity plus instance-carrying-the-location -- which is exactly how STEPCAFControl_Reader itself constructs components when reading a file. That is the construction pattern underlying l-bracket-assembly, whose repositioning has been confirmed reliable throughout this project, and very likely what FreeCAD's export effectively produces (each object added once, already carrying its final placement).

Built smoke_test_freecad_single_shot.py -- three cases, one variable each:
- CASE A: label-based AddComponent, once, at the final location -- no prior add, no RemoveComponent, ever.
- CASE B: shape-based AddComponent of a pre-located shape (shape.Moved(loc), expand=True) -- mimicking reader/FreeCAD construction directly.
- CASE C: the known-failing remove+re-add cycle, but with UpdateAssemblies() sandwiched between the remove and the re-add -- a cheap probe of the "RemoveComponent leaves stale internal state that poisons the next AddComponent on the same referred shape" theory.

If A and/or B pass where every reposition-based attempt has failed, the practical fix for Kodacad's set_component_location() is to make repositioning look like a single fresh add (or a located-shape add) rather than a remove-then-re-add -- a genuinely actionable, bounded change. If C also passes, the fix is even smaller (one UpdateAssemblies call). API note: Moved() chosen over the in-place Move() (both standard TopoDS_Shape methods; Move() already proven in this exact binding in docmodel.py/kodacad.py) specifically to avoid mutating the shape record stored under the source label.

**Not yet run.**

### Lesson for future development

**A user's precise characterization of a DIFFERENT tool's working workflow -- including what that workflow never does -- can isolate an untested variable that no amount of API-level investigation had surfaced.** Every prior hypothesis this session came from reading code and documentation; the one still standing came from Doug watching FreeCAD's actual sequence of operations and noticing the two-step add-then-reposition pattern simply never occurs there.

## Session 51 (the breakthrough): ALL THREE single-shot cases PASS -- and the earlier freecad-strategy failure is now explained as confounded

Doug ran smoke_test_freecad_single_shot.py. ALL THREE CASES PASSED -- name and location surviving the full round trip for a genuine assembly-with-children in every one, including CASE C, the remove/re-add reposition cycle itself (with UpdateAssemblies between the remove and re-add). Raw NAUO lines confirm it: 'sub_assembly_moved' correctly named in the file in all three cases.

The coherent picture, finally: the NAUO placement mechanism is completely healthy. What matters is the HEALTH OF THE STRUCTURE being written -- label-based construction, reader-constructed content, and located-shape adds all produce healthy structures the writer handles correctly (including through reposition cycles); raw-geometry-with-expand roots and (per the original bug) Extract_s-imported content produce structures the writer cannot generate a proper NAUO for.

**Critical retroactive realization:** smoke_test_freecad_strategy.py's earlier "failure" -- which had been logged as disproving the native-rebuild approach -- used a destination 'base' built as a raw box that also held components: the exact mixed-geometry-root flaw discovered only AFTERWARD in this same session. That failure was very likely confounded by the flawed destination structure, not a verdict on the rebuild approach at all. The rebuild-natively strategy remains viable -- and Kodacad's real '/' root already IS the dedicated empty compound the approach requires.

Built smoke_test_production_fix.py -- the decisive, exact-production-scenario test: source assembly with a genuinely shared leaf part, dedicated-'/' destination already holding native content, memo-guarded native rebuild, add under '/' at identity, reposition via RemoveComponent + UpdateAssemblies + AddComponent at (50,0,0), STEP round trip, then verify all three criteria explicitly: name survives, location survives, sharing survives. Also fixed a real visibility gap while at it: every earlier test's dump() stopped at the instance level (never resolving component references), so the sub-part level was never actually shown; dump_full() here recurses through references, making the complete tree -- including the shared-leaf level -- visible in the output.

If this passes, the fix goes into docmodel.py's add_component_from_label: replace Extract_s with the native rebuild.

**Not yet run.**

### Lesson for future development

**When a later discovery invalidates the conditions under which an earlier negative result was obtained, the earlier conclusion needs explicit re-examination -- a logged "hypothesis disproven" can itself be wrong if the disproving test was confounded.** The freecad-strategy rebuild was declared a dead end hours before the mixed-geometry-root flaw was found; only holding both results side by side revealed that the "disproof" and the flaw were the same event seen from two angles.

## Session 52: THE FIX IS IN -- production test passed all three criteria, docmodel.py updated

Doug ran smoke_test_production_fix.py: ALL PASS CRITERIA MET. Name survived ('imported_assembly_moved'), location survived ((50,0,0)), and sharing survived (leaf_instance_1 and leaf_instance_2 both referencing entry 0:1:1:4 after reload). All four NAUOs in the raw file correctly named. The exact production scenario -- shared leaf part, dedicated '/' root already holding native content, memo-guarded native rebuild, import at identity, reposition via RemoveComponent + UpdateAssemblies + AddComponent, full STEP round trip -- validated end to end.

Implemented in docmodel.py:

- New module-level `rebuild_imported_structure(src_label, shape_tool, color_tool, memo)` -- the validated recursive native rebuild, reading source-document labels as data via the static (_s) accessors and recreating them via this document's own AddShape/AddComponent (label-based throughout). Memo keyed by source entry string preserves sharing within an imported file (shared part rebuilt once, referenced multiple times). Extended beyond the smoke test with best-effort COLOR transfer -- Extract_s carried colors, so the rebuild must too or imports would visibly lose them: source document's color tool resolved via XCAFDoc_DocumentTool.ColorTool_s(src_label) (same any-label mechanism as the ShapeTool_s(doc.Main()) calls throughout), shape-keyed GetColor matching parse_doc's proven read pattern (Surf first, Gen fallback), applied with the proven SetColor(label, color, XCAFDoc_ColorGen); wrapped so a color hiccup prints a warning but never breaks the import. One import bug caught pre-delivery: XCAFDoc_ShapeTool wasn't in module-level imports -- local import added in _transfer_color.
- `add_component_from_label`: Extract_s replaced with the rebuild + label-based AddComponent under '/' at identity. Docstring's KNOWN LIMITATION section now records the resolution (Session 52) with the mechanism. Session 17's same-name suffix guard applied here too (the rebuilt referred label keeps the source's name, and the requested component name is often the identical string -- e.g. 'manual-lathe' -- exactly the case the writer leaves NAUO names blank for).
- `set_component_location`: UpdateAssemblies() inserted between RemoveComponent and AddComponent, matching the validated sequence exactly (Case C insurance).
- `load_stp_undr_top` (dead code, no callers) marked with an explicit warning that it still contains the Extract_s anti-pattern and must be ported to rebuild_imported_structure before ever being wired back in -- left in place rather than deleted without Doug's say.
- Deliberately NOT changed: the Session 22 unshare path inside set_component_location still uses same-document Extract_s. That's cloning reader-constructed/native content within one document -- confirmed working for l-bracket across many sessions -- a different animal from the cross-document import case. Watch item: if unsharing a REBUILT imported component ever misbehaves, port that path to the rebuild too.

Also retroactively explained by the Session 51/52 chain: Session 29's native-rebuild attempt very likely failed its export test for the same confounded reason as smoke_test_freecad_strategy.py (test destination structure), while its sharing regression was real -- the memo now handles what that attempt actually got wrong.

Next: Doug tests the real workflow -- import manual-lathe and as1-oc-214 into a session, reposition, save, reload, verify names/locations/colors/sharing in Kodacad and CAD Assistant. Then update the OCCT discussion thread (#1395) with the root-cause finding: the issue is not reposition or import per se, but that Extract_s produces structures STEPCAFControl_Writer cannot generate proper NAUOs for -- reproducible, with the native-rebuild workaround validated.

### Lesson for future development

**The fix that finally worked was assembled almost entirely from previously-failed attempts whose failures were later understood: Session 29's rebuild (flawed only in sharing), the freecad_strategy test (confounded by its own destination), and the dedicated-root discovery (found by chasing a "worse" failure).** None of those dead ends were wasted -- each contributed a constraint the final fix had to satisfy, and the validated result is the intersection of all of them. Keeping honest records of WHY each attempt failed is what made reassembling them possible.

## Session 52 (cont'd): REAL-WORLD CONFIRMATION -- and the one glitch (yellow first-import colors) diagnosed and fixed

Doug ran the real workflow: imported manual-lathe into an as1-oc-214 session, repositioned it, saved, reloaded. Names survived, position survived, colors survived -- verified in Kodacad, CAD Assistant, AND FreeCAD. The Sessions 14-30 limitation is confirmed fixed on real data, not just the synthetic production test.

One glitch: on FIRST import (before any save/reload), every lathe part displayed YELLOW; colors became correct after the round trip. Diagnosed from the symptom itself: yellow is Quantity_Color's default-constructor color (Quantity_NOC_YELLOW) -- the classic OCCT tell that a color lookup found nothing and the caller displayed the untouched default. parse_doc's display read is GetColor(shape, XCAFDoc_ColorSurf, ...) (line ~386), with no fallback to Gen -- but _transfer_color wrote only XCAFDoc_ColorGen. So: first import -> Surf read finds nothing -> default yellow; STEP write exports the Gen color; STEP reader re-registers it as Surf on reload -> correct colors thereafter. Fixed by writing BOTH types in _transfer_color (Gen kept for export-convention consistency with add_component(); Surf added so parse_doc's read finds it immediately).

### Lesson for future development

**OCCT's default-yellow is diagnostic gold: when something displays as pure yellow, the first hypothesis should be "a Quantity_Color was default-constructed and never filled" -- i.e. a color LOOKUP miss, not a color STORAGE problem.** Here the round-trip-fixes-it behavior plus the yellow tell pinpointed the exact mismatch (write-as-Gen vs read-as-Surf) without needing any new diagnostic scripts.

## Session 53: real-world shakedown with vendor STEP files -- three bugs found and fixed, two features identified

Doug built the manual lathe assembly from individual vendor-supplied STEP component files, testing whether Kodacad has the necessary tools for a real project workflow. Good news: positioning worked correctly for every component. Three bugs found and fixed, two features identified as needed.

### Bug 1: yellow/missing colors on imported parts (not surviving save/reload either)

Two independent issues combined to make colors fail completely:

(a) _transfer_color WROTE via the label-keyed SetColor(dst_label, ...) overload, but parse_doc READS via the shape-keyed GetColor(ref_shape, ...) overload. These are genuinely different storage paths in XCAF -- a label-keyed write stores the color association somewhere the shape-keyed read can't find it. Fixed by writing via SetColor(dst_shape, ...) to match the read path.

(b) Vendor STEP files store colors inconsistently -- some on the shape, some on the label, some on sub-shapes. The source read now tries shape-keyed first (matching parse_doc's own read path), then falls back to label-keyed as a second attempt.

The Session 52 "yellow on first import, fixed after round trip" symptom was an earlier, partial manifestation of this same shape-vs-label mismatch -- the STEP reader re-registers colors in a way the shape-keyed read can find, which is why a save/reload appeared to "fix" it. The full fix addresses both the first-import and the persistence cases.

### Bug 2: assembly component names showing as "NAUO1", "NAUO2"

rebuild_imported_structure faithfully copied the component-reference names from the source STEP file's NAUO entities. Vendor files often have empty or generic NAUO descriptive-name fields, which the STEP reader assigns as literal "NAUO1", "NAUO2", etc. -- meaningless identifiers. The actual part name lives on the REFERRED shape, not the component reference. Fixed: when a component name is empty or starts with "NAUO", fall back to the referred shape's name with a "_1" suffix (matching the naming convention used throughout this app).

### Bug 3: .STEP file extension not recognized

The file dialog filter was missing uppercase ".STEP" (only had .stp, .STP, .step). One line fix -- added *.STEP to the filter on line 1374.

### Features identified as needed (not implemented this session)

4. Create new assembly -- needed for organizing imported parts into sub-assemblies. Basicad does this via a RMB click in the tree.
5. Create shared instance of an assembly or part -- needed for parts used multiple times (Doug's 1602 assembly is used twice). Could be done via RMB click on a tree item.

### Lesson for future development

**The first real-world project attempt finds things no amount of synthetic testing can** -- the NAUO naming issue in particular is a property of HOW vendor STEP files are structured (generic NAUO identifiers rather than meaningful names), not something any test built from hand-constructed labels would ever hit. The shape-vs-label color mismatch is subtler: it's a genuine API distinction (two different SetColor/GetColor overloads that store associations differently) that only matters when the read and write paths are written at different times by different people looking at different parts of the codebase. Both are exactly the kind of integration issue a real shakedown is built to find.

## Session 53 (cont'd): colors still yellow -- "after save/reload too" pinpointed the real issue: sub-shape colors

Doug retested: NAUO names fixed, but parts still yellow BOTH initially and after save/reload. The "after save/reload too" detail is the decisive diagnostic: if _transfer_color had found a color and written it anywhere at all, the STEP writer would have exported it and the reader re-registered it on reload -- still-yellow-after-round-trip means the SOURCE READ found nothing. All four lookups (shape/label x Surf/Gen) missed, so nothing ever reached the document or the file.

Most likely mechanism (now instrumented to confirm): vendor part files typically attach colors to SUB-SHAPES -- the solid or faces INSIDE the product -- with nothing on the part label itself. Both the transfer read AND parse_doc's own display read only ever looked at the top level. This also explains cleanly why the whole-lathe-assembly file worked earlier (its parts carry top-level colors) while individual vendor part files don't.

Two fixes plus instrumentation:

- _transfer_color now ALSO enumerates the source label's sub-shape labels (GetSubShapes_s), reads their colors, creates matching sub-shape labels on the destination (FindSubShape/AddSubShape), and applies the colors there. Signature gained shape_tool (needed for AddSubShape). Prints a one-line "[color] <part>: top-level FOUND/none, sub-shape colors transferred: N" diagnostic per part -- the next terminal run will show exactly what each vendor file actually contains, replacing guesswork with data.
- parse_doc's display read replaced with get_part_display_color(): full fallback chain of top-level Surf -> top-level Gen -> first colored sub-shape. Without this, even correctly-transferred sub-shape colors would still display yellow, since Kodacad shows one color per part read from the top level. (A genuinely multi-colored part now displays its first sub-shape color -- a display simplification, not data loss; the document keeps all sub-shape colors and exports them.)

**Awaiting Doug's next terminal output with the [color] lines to confirm the sub-shape hypothesis against real vendor-file data.**

### Lesson for future development

**"Broken after a round trip too" versus "broken until a round trip" split the color problem into two different bugs with two different fixes -- the persistence detail in a symptom report is load-bearing and worth asking about explicitly when it isn't volunteered.** Session 52's yellow (fixed BY reload) was a write-path mismatch; Session 53's yellow (surviving reload) was a read-path miss. Same visible symptom, opposite halves of the pipeline.

## Session 53 (cont'd again): the binding's own error message identified the exact API fix -- label-keyed GetColor is static (GetColor_s)

Doug's terminal output contained the binding's own signature listing: the instance GetColor accepts ONLY shape-keyed calls (all three listed overloads take TopoDS_Shape). The label-keyed GetColor variants are declared static in OCCT, which in this binding means GetColor_s -- the exact _s convention documented throughout this project (GetShape_s, IsAssembly_s, GetUsers_s, ...). A miss that the convention itself should have caught before shipping.

Consequence of the bug: the failed label-keyed call raised BEFORE the sub-shape scan ran, aborting the whole transfer inside one shared try block -- so the [color] diagnostic never reported what the vendor file actually contains, and the sub-shape hypothesis remains unconfirmed. Two fixes:

- All label-keyed color reads switched to XCAFDoc_ColorTool.GetColor_s(...) in both _transfer_color and get_part_display_color (the display helper had the identical bug, silently swallowed by its own try/except -- returning default yellow with no error printed).
- _transfer_color restructured into independent try blocks (top-level transfer / sub-shape scan), so a failure in one section can no longer blank out the other's diagnostic -- exactly what hid the sub-shape data on the first instrumented run.

Label-keyed SetColor remains an instance method (unchanged) -- proven working in production since add_component's color handling.

**Still awaiting the [color] diagnostic lines from a re-import to confirm what the vendor files actually contain.**

### Lesson for future development

**A pybind11 "incompatible function arguments" error is a complete, authoritative API reference for that method -- read the listed overloads as documentation, not just as a failure notice.** The error printed exactly which overloads exist on the instance, which immediately implied (via the established _s convention) where the label-keyed variants live. Also: one shared try block around a multi-stage diagnostic means the first failure silences all later stages' output -- diagnostics that exist to gather data need failure isolation between stages, or a bug in stage one costs the data from stage two.

## Session 53 (cont'd once more): diagnostic reports NO colors found anywhere -- built a full-characterization probe before guessing again

Doug's re-run with the fixed GetColor_s calls: "[color] '1107-0005-0144 rev1': top-level none, sub-shape colors transferred: 0" -- same for every part. Neither the part labels nor their registered sub-shapes carry colors where the transfer looks. Two very different explanations remain, and the next step is data, not a fourth patch:

(a) These individual vendor part files may genuinely contain NO color data. The colored lathe seen earlier came from the vendor's own ASSEMBLED manual-lathe file -- colors could have been assigned at the assembly level in the vendor's authoring tool, with the per-part exports left uncolored. If so, Kodacad's yellow is simply the no-color default doing its job, and the "fix" is at most cosmetic (a nicer default than OCCT yellow).

(b) Colors exist but are stored somewhere the scan doesn't reach (deeper sub-shape nesting, Curv type, RGBA-only storage, or reader placement not covered).

Built probe_colors.py -- a one-shot full characterization: (1) raw file text scan counting COLOUR_RGB / DRAUGHTING_PRE_DEFINED_COLOUR / STYLED_ITEM / OVER_RIDING_STYLED_ITEM / PRESENTATION_STYLE_ASSIGNMENT entities (zero color entities in the raw text = the file has no colors, investigation over); (2) the read document's ENTIRE color table via GetColors; (3) every shape label in the document with its kind, sub-shape count, and color status probed via every read variant (shape-keyed instance x Surf/Gen/Curv, label-keyed static x Surf/Gen/Curv), including all sub-shape labels. Also suggested the instant manual check: open one vendor part file directly in CAD Assistant -- gray there too means no colors in the file, full stop.

### Lesson for future development

**When two consecutive instrumented runs both report "found nothing," the next move is a full characterization of the data source, not a third targeted patch** -- each patch so far encoded a guess about where colors live; the probe instead asks the file itself, covering every storage variant at once, including the possibility that there is nothing to find. The raw-text entity count in particular can end the investigation in one line of output.

## Session 53 (resolved): probe_colors verdict -- the vendor files contain NO color data at all; yellow was the no-color default doing its job

Doug ran probe_colors.py on a real vendor file (1602-0032-4008 assembly.STEP). Definitive: ZERO color entities in the raw file text (COLOUR_RGB, DRAUGHTING_PRE_DEFINED_COLOUR, STYLED_ITEM, OVER_RIDING_STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT all 0), zero registered colors in the read document's color table, NO COLOR on any label by any read variant. Doug independently confirmed the same in CAD Assistant on two part files (1121, 1602) -- no colors there either.

Explanation for the colored appearance elsewhere: Onshape and Creo Elements Direct display their own APP-SIDE default color schemes on colorless imported geometry (Creo ED in particular auto-assigns per-part colors). Neither was reading colors from these files. The assembled manual-lathe.step DOES carry real color entities -- which is why it imports colored -- those colors were present in that export.

Conclusion: the Session 52-53 color-transfer machinery (shape-keyed writes, GetColor_s label reads, sub-shape transfer, display fallback chain) is correct and stays -- it's what makes color-carrying files import properly. Nothing was broken for the colorless files; OCCT's default-constructor yellow was simply an ugly "no color found" indicator.

One cosmetic change: get_part_display_color now returns a neutral gray (0.72 RGB) instead of OCCT yellow when nothing is found anywhere. DISPLAY-ONLY, deliberately not SetColor'd into the document -- exported files stay honestly colorless as authored, no fake color data written.

Possible future nicety (not implemented): a "Set part color" RMB action, so Doug can assign his own colors to imported colorless parts within Kodacad -- would pair naturally with the create-assembly and shared-instance RMB features already identified in Session 53's shakedown list. Also worth Doug checking whether Onshape's STEP export settings have an include-appearances option, which would put real colors in the files at the source.

### Lesson for future development

**"Displays colored in application X" is not evidence the FILE contains colors -- CAD applications routinely paint colorless geometry with their own default schemes, and only a raw-entity scan (or a deliberately neutral viewer) distinguishes file data from app cosmetics.** Three patch rounds were spent on a transfer pipeline that had nothing to transfer; the five-line raw-text scan that settled it should have been the FIRST diagnostic, not the last -- it's the same raw-file-inspection discipline this project already learned for NAUOs in Session 51, applied to a different entity type.

## Session 54: two RMB tree features implemented -- Create New Assembly, Create Shared Instance -- plus the smoke test that decides the unshare question

Doug's two requested features from the Session 53 shakedown list, both implemented as RMB tree actions following the existing handler patterns exactly (_get_clicked_or_current_item -> uid -> dm method -> build_tree/redraw):

- **Create New Assembly** (docmodel.create_new_assembly): resolves the clicked item to its referred label if it's a reference, requires an assembly target, creates an empty compound via AddShape(compound, True) -- the exact '/'-root construction, the healthiest structure this project knows -- and adds it at identity via the label-based AddComponent. Name prompted via QInputDialog; component named with the _1 suffix (Session 17 same-name guard). Documented caveat, printed on creation: an EMPTY assembly may not survive STEP save/reload (a product with no geometry can be dropped by the writer) -- intended workflow is create-then-populate before saving.

- **Create Shared Instance** (docmodel.create_shared_instance): new component under the SAME parent (comp_label.Father()), referencing the SAME underlying shape, at the SAME location -- superimposed, ready for the Position dialog. One more NAUO pointing at one product: exactly as1's own l-bracket-assembly structure. Works for parts and assemblies alike. Named ref_name_{users+1}. Root guarded (cannot be instanced).

**The landmine flagged before building:** Doug's stated workflow (create shared instance -> move it) currently collides with set_component_location's Session 22 UNSHARE step -- moving one of multiple shared instances silently clones it into an independent copy first, defeating the sharing. Session 51/52's findings (healthy label-based structures survive reposition cycles; as1's shared-at-different-locations l-brackets round-trip fine) suggest the Session 22 corruption evidence -- which predates every structural discovery of Session 51 -- may have been confounded the same way smoke_test_freecad_strategy was. Built smoke_test_shared_reposition.py to settle it: two shared instances (create_shared_instance's exact mechanism), one moved to (50,0,0) with NO unshare, STEP round trip, verifying presence + names + locations + preserved sharing -- for BOTH a shared leaf part and a shared assembly-with-children (Doug's real 1602 case). If both pass, the unshare gets removed and the workflow yields genuine persistent sharing end to end; if either fails, the unshare stays for that case with a documented caveat.

**Features shipped; smoke test not yet run.**

### Lesson for future development

**When a new feature's intended workflow routes through an old defensive mechanism, check the collision BEFORE the user discovers it as mysterious behavior** -- the unshare step is invisible in the UI; Doug would have created a shared instance, moved it, saved, and only much later noticed his "shared" parts no longer updated together, with no error and no obvious cause. Tracing the workflow through the existing code path ahead of time turned a future debugging session into a one-smoke-test decision.

## Session 54 (cont'd): both smoke-test cases PASS, both features confirmed in the real app -- the Session 22 unshare is retired

Doug ran smoke_test_shared_reposition.py: BOTH CASES PASS. Leaf part and assembly-with-children alike: two instances after the round trip, correct names, one at origin and one at (50,0,0), both still referencing the SAME underlying shape. Raw NAUOs all correctly named. The Session 22 unshare-on-reposition is confirmed unnecessary -- its corruption evidence predated every Session 51 structural discovery and was evidently confounded by that era's Extract_s-tainted structures, exactly like smoke_test_freecad_strategy's first result.

Doug also confirmed both new RMB features working in the real app: Create Shared Instance made '1602-0032-4008 assembly_2' (2 users sharing one underlying assembly), positioned via Nudge/dynamic to the other end of the assembly; Create New Assembly created 'new_assembly' under as1 with the populate-before-saving reminder printing correctly.

Changes:
- The unshare block in set_component_location is REMOVED (history preserved in a comment at the site: what Session 22 observed, why it was defensible then, and which test retired it). This was the LAST functional Extract_s in any live code path -- remaining references are docstrings, history comments, and the dead load_stp_undr_top (already fenced off with its Session 52 warning).
- create_shared_instance's docstring updated from "under investigation" to the Session 54 resolution.

**Note passed to Doug:** the 1602 instance he moved during this test session was created BEFORE the unshare removal, so it is an independent clone, not a shared instance -- the terminal shows the unshare firing ("unsharing before repositioning -- using independent clone"). To get genuine sharing he should delete that instance and redo create-instance -> move on the updated code.

### Lesson for future development

**A defensive mechanism added on real evidence can outlive the bug it defended against -- when the underlying understanding changes fundamentally (Session 51), every defense built on the old understanding deserves re-testing, not just the primary bug.** The unshare was correct engineering in Session 22 given what was observable then; it became silently harmful (defeating a feature's entire purpose) once the real cause was structural health rather than a writer limitation. The retirement comment at the site preserves both halves: why it existed, and what evidence removed it.

## Session 55: nudge rotations orbited instead of spinning in place -- pivot moved to the manipulator's position

Doug reported: dynamic-nudge a vendor part -48mm in Y (correct), then nudge RX 90 degrees -- the part swung far away (up and to the right in the LEFT view) instead of rotating about the manipulator's white dot as expected. (Initially reported as RZ, corrected to RX -- the correction mattered: an RZ can never change a point's Z coordinate, so the part visibly gaining altitude briefly looked like an impossible result and had an instrumentation plan queued; RX rotates in exactly the Y-Z plane the part moved in, dissolving the contradiction and confirming the plain diagnosis.)

Root cause: _apply_nudge pivoted rotations about the part's LOCAL-FRAME ORIGIN's world position (get_world_loc's translation part). That was already better than the global origin (the previous hazard the old comment guarded against), but a vendor-authored part's local origin can sit arbitrarily far from its geometry -- wherever the vendor's modeler left the datum -- so an intended in-place spin becomes an orbit about a distant point. The AIS_Manipulator gizmo, meanwhile, places itself at the attached object's geometric center: exactly where the user visually expects the pivot to be.

Fix: new canvas accessor manipulator_position() (reads AIS_Manipulator.Position().Location(), returns None when detached); _apply_nudge now pivots about the manipulator's actual position when attached, falling back to the part's world location otherwise. Pivot captured before detach_manipulator(). A one-line "[nudge] rotation pivot: (x, y, z) via manipulator" diagnostic prints on rotation nudges so the retest confirms the pivot source directly.

### Lesson for future development

**When a reported result appears geometrically impossible (an RZ that changed Z), verify the reported INPUTS before hunting for an exotic mechanism** -- the queued instrumentation plan was about to chase a contradiction that one corrected detail (RX, not RZ) dissolved entirely. The underlying UX bug was real and simple; the "impossibility" was only ever in the report. Asking "exactly which field did you type into?" is cheaper than any diagnostic run.

## Session 56: the '////' accumulating-root-wrapper bug -- Basicad item 30 ported properly, two band-aids reverted

Doug spotted '/ / / / as1_1 / new-asy_1 / button_1_1' in the Position dialog path and recalled Basicad had fixed the same thing (DESIGN_BACKLOG item 30). He was right to redirect to it: the first two patches written before reading item 30 were name-level band-aids (rename '/' roots on load; temp-rename before export) that would not have removed any wrapper LEVEL -- just relabeled it -- and would have created duplicate product names in the file (Session 17 blank-NAUO territory). Both REVERTED this session, stated plainly.

**The actual mechanism, reasoned from evidence rather than patched at the symptom:** the tree screenshot shows nested '/' items in the LIVE document. Save and load are structure-preserving -- the STEP writer does not invent wrappers -- so the nesting was created by an in-app operation, and the only operation that nests an entire tree under the current root is IMPORT. The cycle is exactly Basicad item 30's: save a session (file root '/'), later IMPORT that file into a session (rather than loading it as the session) -> the file's '/' root gets wrapped as a component under the current '/' -- one extra level per save+import cycle.

**The two-sided fix, ported to Kodacad's XCAF architecture:**

- IMPORT side (load_stp_cmpnt): a free shape named '/' in the imported file (a saved-session wrapper) is not imported as a node -- its children are imported directly via add_component_from_label, each at its saved location (composed through nested wrapper levels via a worklist, so a legacy multi-wrapped file unwraps completely in one import). add_component_from_label gained an optional loc parameter for this (default identity, unchanged behavior for all existing callers).
- EXPORT side (save_step_doc): when the root is a '/'-wrapper CHAIN -- each level named '/', exactly one child, at identity location -- the writer descends to the first real assembly and exports THAT as the file root, by rebuilding it into a temporary document via rebuild_imported_structure (the validated Session 52 machinery: names, locations, sharing, colors all carry). The in-memory document is untouched. Because the descent walks the whole chain, ONE RE-SAVE fully cleans a legacy multi-wrapped session file ('/'->'/'->'/'->as1 exports as just as1). Any deviation from the safe pattern (multiple children, non-identity location, nothing but wrappers) falls through to writing the document as-is.

Together: export never produces a '/'-rooted file in the common single-assembly case; import never nests a '/' wrapper even when given one. The save+import cycle is idempotent (Basicad item 30's own success criterion), and the wrapper count is bounded at one in every remaining path.

Migration for Doug's existing nested session: just re-save it (single-chain case, handled by the export descent), or import it into a fresh session (multi-branch case, handled by the import unwrap) -- both produce a clean file.

### Lesson for future development

**"I recall we fixed this in <other project>, item N" is a reference worth reading BEFORE designing a fix, not after** -- the first two patches here were written from a partial mental model and aimed at names when the problem was structure; five minutes reading Basicad's actual item 30 writeup supplied the confirmed mechanism (import-of-saved-session nesting), the design shape (two-sided: export unwraps, import unwraps), and the success criterion (cycle idempotency). Porting a proven fix beat re-deriving one, and the honest revert of the premature patches cost far less than shipping them would have.

## Session 57: Tier 1 naming cluster -- three fixes from code reading, one probe for empirical confirmation

Doug's TODO triage put the naming cluster first, on the suspicion it might relate to recent changes. Correct suspicion. All three findings came from READING the code before touching it:

**Fix 1 -- 'button' nameless in CAD Assistant/FreeCAD but fine in Kodacad:** add_component() named the occurrence AND the product with the IDENTICAL string -- exactly the Session 17 rule (identical occurrence/product names make STEPCAFControl_Writer blank the NAUO's name field). External viewers display the NAUO name (blank); Kodacad displays the occurrence label, which the READER back-fills from the product name when the NAUO is blank -- hence the asymmetry, including after a round trip. Fixed: product gets the base name, occurrence gets name_1 -- matching create_new_assembly's convention and as1's own file. This also answers the TODO's "_n suffix -- why?" item: the suffix is the guard against this exact blanking, and add_component was the one path not applying it.

**Fix 2 -- rename of the top assembly lost on save/reload: OUR Session 56 regression, two days old.** The export unwrap descends past the top-assembly occurrence (where a user's rename lives -- change_label_name renames the occurrence label) to the referred product, and exported the PRODUCT's name -- the rename was never consulted, deterministically discarded on every save. Fixed: the descent tracks the final hop's occurrence name; if it's a user rename rather than the auto '<ref>_<digits>' pattern, the exported root carries it (set on the rebuilt temp-doc root before writing).

**Fix 3 -- latent crash branch in change_label_name:** the 4-part-entry case (renaming the root free shape itself) set k=None then called comps.Value(k) -- would raise. The whole legacy j/k tag arithmetic replaced with _find_label_by_entry, the same robust resolver delete_component and set_component_location already use for both root and component entries.

**probe_names.py** built for empirical confirmation on Doug's real manual-lathe+kc.step: raw PRODUCT entity names, raw NAUO entity names (a blank second field is the smoking gun), and the reader's reconstructed tree showing occurrence AND product names at every level. Confirms the button diagnosis against the actual file rather than resting on code reading alone, and doubles as a permanent diagnostic for any future which-viewer-shows-which-name question.

### Lesson for future development

**A user-visible naming asymmetry between viewers ("shows in app A but not app B") is a question about WHICH FIELD each viewer displays, not about whether the name was saved** -- the name was in the file all along, in the PRODUCT entity; the NAUO field was blank. Different viewers legitimately read different fields, and the Session 17 rule quietly determines which field survives. Also: the top-assembly-rename regression went undetected for two days because no checklist item covered "rename, save, reload" -- added now.

## Session 57 (cont'd): probe data corrects the button diagnosis -- unnamed PRODUCT, not NAUO blanking -- repair + tripwire shipped

Doug ran probe_names.py on manual-lathe+kc.step and made the decisive observation himself: CAD Assistant and FreeCAD display PRODUCT names (Kodacad displays occurrence names). The raw data then corrected Session 57's diagnosis, which must be retracted honestly: button's NAUO (#232892) carries 'button_1_1' just fine -- nothing blank, no Session 17 blanking involved. The actual defect is the last line of the probe's tree: button's PRODUCT is named 'Open CASCADE STEP translator 7.9 3.7.1' -- the placeholder STEPCAFControl_Writer stamps on a product label that has NO name at all. Unnamed product -> placeholder in the file -> nameless (well, translator-named) in every product-name-displaying viewer, while Kodacad shows the occurrence and looks fine. (Session 57's Fix 1 -- the suffix convention in add_component -- REMAINS correct and stays: the Session 17 rule is real from its own original evidence; it just wasn't the mechanism here.)

Which path left the product unnamed? All three current paths verify as correct by reading: add_component names the ref (did even pre-57), reparent_component names the new ref explicitly, replace_shape uses SetShape on the same label (name untouched). The leak is likely in a since-replaced code state. Rather than further archaeology, shipped a two-chokepoint fix with a self-identifying tripwire:

- repair_unnamed_products(doc): finds product labels with empty or translator-placeholder names and names them from their first occurrence's name stripped of trailing _N suffixes ('button_1_1' -> 'button').
- Wired at session LOAD (fixes Doug's existing files on next load: reload -> [repair_unnamed_products load] prints -> save -> clean file) and immediately before SAVE (covers both write branches, since the temp-doc rebuild copies names from self.doc). If the save-side one ever fires on content created in the current session, its printout identifies a live leak path by footprint -- turning any remaining unknown into a self-reporting one.

Also confirmed by Doug this session: the top-assembly rename fix works -- 'as1' -> 'lathe-asy' survived save/reload and displayed correctly in all three CAD systems.

### Lesson for future development

**When a diagnosis rests on code reading alone and a probe then contradicts it, the probe wins and the retraction goes in the log with the same prominence as the original claim** -- the Session 17-blanking story was plausible, cited real prior evidence, and was wrong; the raw file showed a healthy NAUO and an unnamed product in one glance. And when the historical culprit for a data defect can't be identified, a repair-plus-tripwire beats indefinite archaeology: existing damage gets fixed unconditionally, and any still-live cause is converted from something to hunt into something that reports itself.

## Session 57 (closed): Tier 1 confirmed complete

Doug confirmed the repair fixed the button name in all three CAD systems (Kodacad, CAD Assistant, FreeCAD). Tier 1 status: top-assembly rename round-trip FIXED and confirmed; product-name display in external viewers FIXED and confirmed; the _n suffix question answered (it's the Session 17 blanking guard, now documented); the latent 4-part rename crash fixed along the way. The repair-on-load pass means every existing session file heals itself on its next load+save cycle -- no manual migration needed.

New TODO item noted by Doug for later: a progress indicator during loading of big STEP files. One heads-up recorded for whoever picks it up: OCCT's Message_ProgressIndicator is designed to be subclassed with virtual-method overrides (Show/UserBreak) -- and Basicad item 28 established that OCP's bindings silently ignore Python overrides of C++ virtual methods (the OnSelectionChanged lesson). The clean OCCT-native approach may hit that wall; a pragmatic fallback is a Qt busy indicator driven from the app side around the reader call. Worth a small smoke test of the virtual-override question before committing to either design.

## Session 58: all four Tier 0 items implemented

Working through Doug's prioritized queue, Tier 0 complete in one pass:

1. **OCP/OCCT version in title bar** (mainwindow.py): the original break was the uncertain OCP surface for the version constant, so _occt_version_string() tries every known candidate spelling (OCC_VERSION_COMPLETE attribute, Complete_s/Version_s statics, non-suffixed variants) and returns '' on total failure -- the title then simply omits the number rather than crashing at startup. Whichever candidate works on Doug's build, works; none of them working costs nothing.

2. **Test items removed from Modify Active Part** (kodacad.py): the 'Rotate Act Part' / 'Reverse Rotate Act Part' menu entries AND their now-orphaned experimental handler functions (rotateAP/rev_rotateAP) removed -- verified no remaining references.

3. **STEP header customization** (docmodel.py save_step_doc): FILE_NAME header fields set between Transfer and Write via APIHeaderSection_MakeHeader on step_writer.ChangeWriter().Model() -- name (the output filename), originating_system 'KodaCAD', author 'Doug Blanding', organization/authorisation blank; values editable at the call site. Fully defensive: the exact OCP surface (ChangeWriter().Model(), SetOrganisationValue spelling) is the one uncertain part, so any binding mismatch prints '[save_step_doc] header customization skipped: <error>' and the file gets the default header -- never a broken save. If Doug's first save prints that line, the error text identifies exactly which call to adjust.

4. **Busy indicator during STEP load** (docmodel.py _load_step): a modal 'Loading <file> ...' dialog shown and painted (processEvents) BEFORE the blocking read+transfer, closed in a finally. Honest limitation documented in the docstring so nobody chases the 'proper' route unaware: true incremental progress needs Message_ProgressIndicator subclassing with virtual overrides, which OCP silently ignores (Basicad item 28); threading the reader would enable animation but brings OCCT/Qt cross-thread risk out of proportion to the feature. The static dialog delivers the actual point -- the user sees the app is working, not frozen.

**Awaiting Doug's test:** title bar shows a version number (or gracefully doesn't); the two test menu items are gone; a saved file's FILE_NAME header shows KodaCAD/authorship (check the raw file header or watch for the skipped-print); loading a big STEP file shows the busy dialog.

### Lesson for future development

**When a feature's only uncertainty is an API spelling, ship it wrapped so that every failure mode is informative and none is destructive** -- the version string degrades to the old title, the header customization degrades to the default header with the exact error printed, and both therefore convert 'will this binding call work?' from a pre-ship research question into a costless runtime answer on Doug's actual build.

## Session 58 (cont'd): Tier 0 test results -- one pass, three revisions with better second approaches

Doug's test: test-menu removal confirmed; version string got the 'graceful absence' (all binding candidates missed); the busy dialog appeared but BLANK (title bar only, label unpainted); the header customization silently produced OCCT's default header ('Author', 'Open CASCADE').

Revisions:
- **Version**: stopped guessing at C++ binding surface entirely -- primary source is now importlib.metadata.version('cadquery-ocp'), pure Python packaging metadata that cannot miss and encodes the OCCT version and build ('7.9.3.1.1'). Binding candidates kept as fallback. Title reads '(Using: OCP 7.9.3.1.1 with PySide6)'.
- **Busy dialog**: one processEvents() pass wasn't enough to paint the label before the blocking read. Explicit setLabelText, several event-pump passes, and a forced repaint() before the block.
- **Header**: default-header output means the values never reached the written model -- either an exception (terminal print not yet confirmed either way) or the wrong model object. Made self-diagnosing rather than re-guessed: per-field try blocks (one bad spelling can't void the rest), both Organisation/Organization and Authorisation/Authorization spellings tried via getattr, a fallback attempt against WS.Model() if ChangeWriter().Model() raises, and -- ground truth -- the written file's actual FILE_NAME block is read back and printed after every save. Whatever the failure mode, the next save's terminal output identifies the exact stage.

### Lesson for future development

**Package metadata beats binding introspection for version strings** -- importlib.metadata is pure-Python, present whenever the package is installed, and immune to the exact class of API-surface uncertainty that broke this feature twice. And when a wrapped feature fails SILENTLY despite its defensive prints (the header case), the revision should add ground-truth verification of the OUTPUT (read the written file back) rather than more guarded attempts -- output readback catches every failure mode including the ones the wrapping didn't anticipate, like writing to the wrong model successfully.

## Session 59: Tier-2 standalones -- RMB flakiness root-caused and fixed; version string round 3; extrude/mill analysis awaiting Doug's symptom

**RMB Set-Active first-try flakiness -- root cause found by reading, one level subtler than expected.** The tree's contextMenu already targeted the item under the cursor (itemAt(point) + setCurrentItem). The actual mechanism: a stale-but-VALID itemClicked from an earlier left-click on a DIFFERENT item passes _get_clicked_or_current_item's shiboken validity check and shadows the currentItem fallback -- so the RMB action silently targeted the OLD item. "Works on re-click" because the re-click's left-click refreshed itemClicked. Fix: contextMenu now overwrites the main window's itemClicked with the item under the RMB cursor (or None on empty area) -- the cursor target is always the user's intent. This applies to EVERY RMB action, not just Set Active.

**Version string, round 3:** the distribution name was the remaining uncertainty -- Doug's pyproject depends on 'ocp', not 'cadquery-ocp'. Now tries 'ocp' first, the other known names after, and finally scans ALL installed distributions for any name containing 'ocp' -- the name is out of the equation entirely.

**Extrude/mill negative-value item -- analysis complete, fix awaiting Doug's exact symptom.** Read everything: no input validators, the line-edit stack path is clean (float('-10') parses fine), and the prism math is sign-correct by construction (extrude's wVec*length flips with sign; mill's wVec*-depth means negative depth aims the tool in +W). Leading hypothesis: mill with negative depth cuts ABOVE the workplane -- where there is typically no material -- so the operation completes and visibly does nothing, reading as "doesn't work." But that's a hypothesis about a symptom not yet precisely described, and the fix differs by which op and what actually happens (terminal error vs silent no-op vs part in an unexpected place). Asked rather than guessed. The +W/-W/Both chooser and add/remove-material-on-the-fly from the same TODO cluster are a design conversation queued behind the symptom answer.

### Lesson for future development

**"Already handles that case" can be true at the layer you checked and false one layer up** -- the RMB handler correctly captured the cursor item into currentItem, and the bug lived in a DIFFERENT variable (itemClicked) shadowing it in the shared fallback helper. When a reported flake survives a fix that "should" have covered it, trace which of the multiple state sources actually wins in the failing sequence, not just whether the right value exists somewhere.

## Session 59 (closed): RMB fix accepted; version string round 4 -- a wrong version is worse than none

Doug confirmed the title bar now shows a version -- but 'OCP 0.1.4', which is WRONG: OCCT is at 7.9.x, and 0.1.4 is the thin 'ocp' wrapper package his pyproject names, not the binding itself. Round 4: collect all ocp-ish distribution versions and prefer one whose major version is >= 7 (the real cadquery-ocp binding underneath the wrapper); if only wrapper-shaped versions exist, show nothing. A misleading number in the title bar actively misinforms; graceful absence merely under-informs.

RMB Set-Active fix accepted by Doug (intermittent bug -- the stale-itemClicked mechanism found by reading is the class of cause that matches intermittency: it required a prior left-click on a different item still being alive). Extrude/mill direction semantics deliberately TABLED at Doug's call -- to be taken up globally in Tier 3's 2D/modeling pass rather than patched piecemeal now.

Next session queue: Tier-2 color (set/edit part color, color picker), then the Tier-2 tree clump (tree<->viewport highlight sync, multi-select delete with batched refresh, expand-all annoyance).

### Lesson for future development

**A fallback that can return a plausible-but-wrong value is more dangerous than one that returns nothing** -- 'OCP 0.1.4' looks authoritative in a title bar and would quietly misinform every screenshot and bug report thereafter. Fallback chains for display values should validate SHAPE (does this look like an OCCT version?) and prefer absence over confident wrongness.

## Session 59 (confirmed): version string round 4 verified -- 'OCP 7.9.3.1.1' in the title bar

Doug's screenshot confirms the title bar now reads 'KodaCAD 1.1.0 (Using: OCP 7.9.3.1.1 with PySide6)' -- the real cadquery-ocp binding version found beneath the 'ocp' wrapper package, selected by the major>=7 shape check. Tier 0 fully closed; Tier-2 standalones closed or deliberately tabled. Next session: Tier-2 color, then the tree clump.

## Session 60: bidirectional tree<->viewport highlight sync (like CAD Assistant)

Doug reprioritized (spending rate) to this over color/multi-select. Implemented both directions on top of the existing plumbing rather than new infrastructure:

- **Tree -> viewport**: treeView.currentItemChanged (fires on mouse AND keyboard nav, unlike itemClicked) -> onTreeCurrentChanged -> _highlight_viewport, which ClearSelected + SetSelected(ais) on the AIS context for the uid's shape from ais_shape_dict.
- **Viewport -> tree**: registered an ALWAYS-ON select callback (install_highlight_sync, called once after InitDriver) -> onViewportSelect -> reverse-map picked shape to uid (_uid_for_selected_shape: IsEqual on whole shapes, then TopExp ancestry match for sub-shape/face/edge picks) -> setCurrentItem + scrollToItem.

Two design constraints handled deliberately:
1. **Re-entrancy guard** (_syncing_highlight): each side's highlight setter fires the other side's selection signal -- without the flag they ping-pong forever. Both entry points check-and-set it.
2. **Separate from operation callbacks**: registerCallback's single-slot system is for operations (mate/extrude/...) that temporarily own selection. Highlight sync is a SEPARATE channel via register_select_callback directly, and onViewportSelect no-ops whenever self.registeredCallback is not None -- so highlight sync never steals a pick from a live operation. The viewport's _on_click already fires callbacks unconditionally on a genuine (non-drag) left-click in neutral mode, confirmed by tracing mouseReleaseEvent, so no viewport change was needed.

**Awaiting Doug's test**: click a part in the viewport -> its tree row highlights and scrolls into view; click/arrow-key a tree row -> the part highlights in the viewport; a live operation (e.g. mate) still gets its picks uninterrupted.

### Lesson for future development

**Bidirectional sync is two features plus one guard, and the guard is load-bearing, not defensive polish** -- the ping-pong loop is the DEFAULT behavior without it, not an edge case. And layering an always-on channel beside an existing single-slot operation-callback system (rather than overloading that slot) is what keeps the new feature from silently breaking mate/extrude selection -- the no-op-during-operations check is the seam between the two.

## Session 60 (cont'd): viewport->tree direction fixed -- callback wrapped the shape in a LIST

Doug: tree->viewport works, viewport->tree does nothing. Root cause found by reading call_select_callbacks: it wraps the picked shape in a LIST ([shape]) and calls cb(shape_list, *args) -- the established contract every operation callback expects. onViewportSelect was mis-declared as (self, shape, *args), so it received the LIST as 'shape' and reverse-mapped a list object, matching nothing. Silent because a no-match is a legitimate outcome (click on empty space).

Fixes:
- _on_click now also passes the selected AIS object (SelectedInteractive()) as an extra callback arg -- highlight sync matches on that, robustly, rather than on SelectedShape() geometry (which is the POSITIONED sub-shape while ais_shape_dict holds BASE shapes -- geometry matching would fail even with the signature right).
- onViewportSelect re-declared to the real (shape_list, *args) contract; reverse-maps via _uid_for_ais.
- _uid_for_ais compares the AIS objects' underlying Shape() via IsSame (TopoDS identity, reliable in this binding) rather than AIS handle ==/IsEqual (binding-fragile in OCP -- the same class of quirk that has bitten this project before). Falls back to shape geometry only if no AIS object came through.
- Added a [highlight_sync] viewport pick: diagnostic so a reverse-map miss is visible during test rather than silent.

**Awaiting Doug's test + terminal**: clicking a part should now highlight its tree row; the diagnostic line reports whether the AIS object arrived and what uid it mapped to, pinpointing any residual miss.

### Lesson for future development

**A callback's established signature is a contract to read before writing a new consumer of it** -- the first implementation guessed (shape) when the codebase's own contract was (shape_list) for every existing operation callback. One grep of call_select_callbacks would have shown the list-wrapping up front. And when adding a NEW consumer to a shared callback, matching on object identity passed explicitly (the AIS object) beats re-deriving identity from geometry that other layers may have transformed.

## Session 60 (closed): the one unpickable part -- createNewAssembly was missing its post-change redraw

Doug isolated it perfectly: highlight sync worked both ways for every part EXCEPT 'button', the one part he'd moved into an assembly he created via RMB. Two symptoms pinned it -- no hover highlight (OCCT's own, independent of our code) and no click-pick, yet tree->viewport SetSelected still worked on it.

Root cause: createNewAssembly did only build_tree() after the structure change, where every other structure-changing handler (createSharedInstance, drag-drop reparent in dropEvent) does the FULL refresh: ais_shape_dict.clear() + build_tree() + redraw(). redraw() re-displays parts with SetAutoActivateSelection(True) -- the step that makes an AIS object hover- and pick-able. Without it, 'button' kept a stale context object that was drawn (visible, and SetSelected-able from the tree) but never re-activated for selection -- hence no hover, no pick, but tree->viewport still fine. The bug predates the highlight feature (Session 54's createNewAssembly); the highlight work is just what made it visible, because before bidirectional sync nobody noticed a part being unpickable.

Fix: createNewAssembly now does the same full refresh as its sibling handlers. Diagnostic print removed (root-caused). Highlight sync confirmed working bidirectionally for all normally-created parts; this closes the last gap.

### Lesson for future development

**A new feature that exercises a capability more thoroughly than anything before it will surface latent bugs in unrelated older code** -- bidirectional highlight didn't BREAK button's pickability; button was never pickable since Session 54, and nothing had needed to pick it until now. When a new feature 'fails' on exactly one item, the item's HISTORY (how it was created) is the diagnostic axis, exactly as Doug reasoned. And the fix is consistency: three structure-changing handlers, only two did the full refresh -- the odd one out was the bug.

## Session 60 (the button saga, resolved pending test): missing triangulation on the curved face -- flat faces were the only pickable surfaces

The view-angle-dependent unpickable 'button' took FIVE wrong theories before the data forced the right one -- recorded honestly, in order: (1) stale AIS / missing redraw in createNewAssembly (a real inconsistency, fixed, but not this bug -- behavior unchanged); (2) occlusion by the channel plate (Doug corrected: the button is IN FRONT, unobstructed); (3) coarse selection tessellation worsening at grazing angles from above (Doug corrected: it's BEST from above, worst edge-on); (4) thin-disk silhouette (Doug corrected: 10mm dia x 15mm long); (5) selection volume displaced from display volume (killed by the context census: 13 shapes, no duplicates, no orphans, every object registered and exactly where drawn).

With structure exhausted, the census's very cleanness pinned the mechanism at the selection-entity level, and ONE mechanism fits all four observations exactly: **a face's pickable sensitivity is built from its TRIANGULATION; the button's curved lateral face has missing/degenerate mesh, so only its flat top/bottom disks were pickable.** Straight down Z: every ray crosses the top disk -> always picks. Iso: rays through the lower body exit through the bottom disk (sensitives aren't backface-culled) -> picks; through the upper body they exit the far lateral wall -> nothing. Edge-on: rays cross only the lateral surface -> unpickable from any azimuth. Vendor parts arrive pre-meshed from the STEP reader; the button came from Kodacad's own sketch->extrude->bake pipeline, which evidently left its mesh absent or degenerate.

Fix: BRepMesh_IncrementalMesh(shape, 0.1, False, 0.5, True) in draw_shape before AIS_Shape creation -- near-free for already-meshed shapes, repairs unmeshed ones. Binding-defensive with a one-time warning. Census and bbox diagnostics removed.

### Lesson for future development

**When a census of the suspected layer comes back perfectly clean, that cleanness IS the finding -- it moves the bug down a level.** Five theories died on user corrections and measurements; each death narrowed the space until only the selection-entity layer remained, and the flat-vs-curved pick asymmetry (the earliest observation, from the very first report) was the fingerprint of triangulation-driven sensitivity all along. Also: every one of Doug's corrections ('it's in front', 'best from above', '10x15mm') was load-bearing -- precise symptom geometry from the user is worth more than any amount of code reading.

## Session 60 (button saga: CLOSED UNRESOLVED, by Doug's call -- with the best clue arriving last)

Doug called it: log as a known problem, stop chewing the bone. Final state of evidence, recorded for whoever reopens this:

**The two anomalies (same part, probably same root):**
1. In Kodacad: the 'button' (10mm dia x 15mm cylinder, axis vertical) is pickable/hoverable ONLY when the pick ray passes through its bottom face -- best looking down Z, impossible edge-on. Unobstructed, in front of other parts.
2. In CAD ASSISTANT (Doug's final observation, the most diagnostic single fact of the saga): the cylindrical surface picks EASILY -- but highlights the PARENT ASSEMBLY ('new-asy') in the tree, uniquely; every other pick in the model highlights the PART. So the anomaly is IN THE DOCUMENT/FILE STRUCTURE: it survives STEP export and confuses an independent OCCT-based viewer. The geometry itself is fine (CA picks it); its structural attribution is nonstandard.

**What was established en route (all archived above in this log):** drawn geometry healthy (bbox 10x10x15 at the right place); context census clean (13 shapes, no duplicates/orphans, everything registered); ALL THREE faces had ZERO triangulation as stored (planar faces pick via outline sensitivity without mesh -- why only the flat faces ever picked); Clean+remesh produced healthy triangle counts (52/24/24) AND a fresh AIS built from the remeshed shape -- picking unchanged, so sensitive data exists and the selector still rejects it. Fixes shipped along the way that were correct but not curative for this part: createNewAssembly's missing full refresh (real inconsistency, fixed); general pre-mesh in draw_shape (real gap -- shapes from the modify pipeline carry no triangulation -- kept).

**The part's unique history (no other part traversed all of this):** created at root via shape-based add_component, dragged through MULTIPLE assemblies via reparent, chopped shorter via replace_shape (mill), exported through the Session 56 rebuild-unwrap, reloaded, product renamed by repair_unnamed_products (it was the translator-placeholder part). The structural scar is presumably from some combination of these.

**Workaround:** delete and recreate the part (~2 minutes). 

**Leads for whoever reopens:** (a) run probe_names.py / assembly_storyboard.py against the saved file and inspect the button's label structure -- specifically whether its solid is attached at new-asy's compound level rather than (only) under its own product, which would explain CAD Assistant attributing the pick to the assembly; (b) check IsSame identity between new-asy's compound content and the button solid; (c) if recreating the part ALSO eventually degrades after reparent+modify cycles, the modify/reparent pipeline is manufacturing these scars and deserves a ShapeFix/heal step; the swap-test build (fresh cylinder at same position, never run) remains the decisive shape-vs-environment discriminator.

### Lesson for future development

**Knowing when to stop is an engineering decision, and an unresolved bug with a complete evidence archive and a cheap workaround is a legitimate closed state** -- six theories died, each killed by a precise user observation or a measurement, and the surviving facts (structure-level anomaly, visible to third-party viewers, unique to the part with the gnarliest history) are worth more to a future session than a seventh guess tonight. The best clue arrived AFTER the decision to stop: checking the artifact in an independent viewer reframed the whole problem from 'our selector is broken' to 'this part's document structure is nonstandard' -- cross-checking in a second implementation is cheap and should happen EARLY in any future saga, not last.

## Session 60 (REOPENED by Doug's decisive experiment): the damage happens in SAVE/RELOAD -- the 2-can minimal repro

Doug ran the experiment that reframes everything. Fresh session: made a clean 10x15 can (no reparenting, no chop, no history) -- hover-picks EVERYWHERE. Saved + reloaded -- the pick pathology appears (bottom-face rays only). Made a second, larger can -- picks everywhere; the reloaded first can still broken. Saved + reloaded again -- BOTH broken. Structure: '/' -> can-asy -> can_1 + big-can_1.

**Conclusions forced by the repro:**
- The damage is introduced by the SAVE/RELOAD cycle, full stop. Part history (reparents, chop) was a red herring.
- The lathe session's 'healthy' parts were all FLAT-FACE-DOMINATED (plate, blocks, brackets) -- flats pick via outline sensitivity regardless. The button was the model's only pure-cylinder part; the cans are pure cylinders. Likely EVERY reloaded part is affected and curved faces are where it shows.
- The pre-mesh at AIS-build time (in the build Doug ran) did NOT cure it -- so missing triangulation is not (or not the whole) operative mechanism. Prime remaining suspect: FACE ORIENTATION -- an inverted face renders fine (two-sided shading) but can defeat selection.

Built probe_pick_shape.py: reads a session file exactly as Kodacad does and reports per part, per face -- orientation flags, surface type, tolerance, triangulation before/after forced meshing, and the key check: whether each face's oriented normal points OUTWARD from the solid (nudge-and-classify via BRepClass3d_SolidClassifier). 'INWARD (INVERTED!)' on the reloaded cans' faces would be the smoking gun and would indict the export rebuild or the reader settings.

**Awaiting: probe output on the 2-can session file, plus whether '[draw_shape] pre-mesh failed' ever appears in Doug's terminal.**

### Lesson for future development

**A user-built minimal reproduction with clean history is worth more than every diagnostic written so far** -- Doug's 2-can experiment eliminated in one stroke the entire history-based theory space (reparents, chop, RMB assembly) that multiple sessions of instrumentation had been unable to rule out, and localized the fault to one pipeline (save/reload) with a one-variable experiment. The 'unique history' correlation on the button was real but coincidental-by-visibility: the button was merely the only part whose geometry EXPOSED a universal defect.

## Session 60 (cont'd): probe exonerates faces -- the pick pattern implicates SHELL-level orientation; probe v2 + display-only heal shipped

Doug's probe run on the 2-can file: face normals all OUTWARD (orientation theory at face level: dead), tolerances healthy, faces meshable (0 -> 52/24/24), pre-mesh never errored in the app. Two findings survive:

1. Both reloaded solids report closed=False -- uninterpretable without a fresh-shape baseline, which we have never captured.
2. THE PICK PATTERN ITSELF: the picking face is the REVERSED-orientation plane (the bottom, back-facing to a from-above ray); the non-picking faces are the FORWARD ones, including the top plane facing the camera -- the easiest conceivable target. Picks succeeding on back-facing geometry and failing on front-facing is the signature of selection treating the solid as INSIDE-OUT -- pointing one level deeper than faces: SHELL orientation/closed flags mis-set by the save/reload round trip, flipping selection winding globally while rendering stays fine (two-sided shading) and the classifier stays consistent (topology-based, which is why the face-normal probe passed).

Shipped two artifacts for one round of testing:
- probe_pick_shape.py v2: adds per-SHELL flags (orientation/closed/orientable/face count), a FRESH BRepPrimAPI_MakeCylinder baseline dumped with the identical report in the same output (the missing comparison), and an in-probe CURE TRIAL: each reloaded part re-dumped after ShapeFix_Shape.
- docmodel.py: _heal_display_shape() -- ShapeFix_Shape applied to the DISPLAY shape only in parse_doc's SimpleShape branch. Document untouched; saved files stay exactly as authored. Prints '[heal] display shape normalized for <name>' per part. If shell flags are the mechanism, the app's picking is fixed by this in the same run that the probe documents the flag diff.

**Awaiting: probe v2 output (the reloaded-vs-fresh shell-flag diff and the post-ShapeFix state) and the picking verdict in the healed app.**

### Lesson for future development

**When a probe clears every property it measures and the symptom persists, mine the SYMPTOM'S OWN GEOMETRY for the next hypothesis** -- 'the back-facing plane picks, the front-facing one doesn't' was sitting in the combination of Doug's reports and the probe's orientation flags, and it points at inverted selection winding more specifically than any further property enumeration would. The probe's face-level cleanliness plus the inverted pick acceptance together imply the defect lives at the one level between them: the shell.

## Session 60 (cont'd): shape FULLY exonerated by baseline comparison -- measuring the selection layer directly

Probe v2 verdict: the reloaded cans are INDISTINGUISHABLE from a fresh BRepPrimAPI_MakeCylinder in every measured property -- solid flags (closed=False on the fresh baseline too: that flag was normal all along), shell flags (FORWARD/closed=True/orientable, both), face orientations (one REVERSED plane each -- any correct cylinder has one), tolerances, meshability. ShapeFix_Shape changed nothing (nothing to fix), and the in-app display-only heal changed nothing (reverted -- fewer variables). Doug's from-below test also killed the inside-out/backface theory: from below the bottom face is FRONT-facing and still the only pick surface.

Sharpened symptom statement (geometric note: the two disks are coaxial and equal, so ANY ray through the top disk also crosses the bottom one -- 'must go through the bottom' from both directions actually means): DISK-CROSSING RAYS PICK; WALL-ONLY RAYS DON'T. The planar faces are sensitive; the cylindrical face contributes nothing. Reloaded parts only; fresh parts fully sensitive; both kinds processed by the identical draw pipeline in the same session with different outcomes.

With the shape exonerated, the divergence must live in the SELECTION DATA the AIS layer builds -- the one thing this entire investigation has inferred about endlessly and never measured. Added _dump_selection_entities: after each Display, dump the AIS object's mode-0 sensitive entities (class, NbSubElements -- a SensitiveTriangulation reports its triangle count -- and each entity's own bounding box). Test protocol: load the 2-can session, then CREATE one fresh can in the same session (its redraw dumps its entities alongside the reloaded ones) -- one paste gives the reloaded-vs-fresh selection diff.

### Lesson for future development

**A baseline comparison can exonerate an entire suspect class in one output** -- every property theory (orientation, shell flags, closedness, tolerance, meshability) died simultaneously the moment a fresh reference was dumped with the identical report, something worth doing FIRST next time a 'what's different about this object' question arises. And measure the layer where the behavior lives: five rounds inferred what the selection data 'should' contain from what StdSelect 'should' do; dumping the sensitive entities themselves was always available and is only now being done.

## Session 60 (SOLVED): the save/reload pick bug -- OCCT's analytic cylinder selection vs the STEP reader's reversed parametrization

THE SMOKING GUN, measured: reloaded can cylinder surface: placement=(-21.5,96.0,24.0) axis=(0,0,-1) V=[-15.0,0.0] -- the STEP reader reconstructs cylinders with a REVERSED axis and NEGATIVE V-range (legal, geometrically identical: origin at the base, V=-15 maps to the top). A fresh MakePrism cylinder is canonical (axis up, V=[0,h]).

THE DISEASE: OCCT 7.7+ builds ANALYTIC selection for cylindrical faces -- Select3D_SensitiveCylinder constructed from the surface's placement + V-range, IGNORING triangulation (why every mesh-based fix bounced off). Fed the reversed convention, it builds the sensitive extending from the origin along the axis: from z=24 DOWN to z=9 -- an invisible pickable wall displaced exactly one height BELOW the visible can (z 24..39). Every observation of the saga follows: through-the-bottom rays crossed the phantom; wall rays at real height missed; DOWN rays always worked (disks are planar -- planes never take the analytic path); fresh parts immune (canonical parametrization); vendor flat-plate parts never showed it; deep-copy didn't help (copies preserve parametrization); ShapeFix found nothing wrong (nothing IS wrong -- the parametrization is legal); and the mid-saga 'selection volume displaced downward' hypothesis was LITERALLY CORRECT, killed at the time only because the census measured geometry bboxes rather than sensitive placement.

THE FIX (production, in draw_shape): display-only BRepBuilderAPI_NurbsConvert -- surfaces become BSplines, no longer RECOGNIZED as cylinders, so the analytic path is ineligible and selection falls back to triangulation (healthy all along; ensured by IncrementalMesh). Document and saved files untouched. Verified by ray census (side->HIT for reloaded cans) AND by Doug's hover test: both previously-broken cans now highlight everywhere. Cosmetic side effect, explained: highlight wireframes show patch-seam edges (circles split into quadrants, cylinder surfaces into patches) -- the conversion's fingerprint.

This also resolves the lathe 'button' (Session 60 earlier, closed-unresolved): same mechanism -- it was simply the lathe's only curved-face-dominated part. The CAD Assistant highlights-parent-assembly observation there remains a separate curiosity, unresolved and archived.

FOLLOW-UPS (parked): (1) selective conversion -- only convert faces with non-canonical cylinder/cone parametrization, sparing canonical parts the seam cosmetics; (2) THIS IS AN UPSTREAM OCCT BUG worth reporting: Select3D_SensitiveCylinder mishandles reversed-axis/negative-V cylinders as produced by OCCT's OWN STEP reader -- minimal repro is trivial (write any extruded cylinder to STEP, reload, analytic pick displaced), and Doug already has rapport on the OCCT tracker from #1395. All diagnostics removed; probe_pick_shape.py kept in tests/ as the investigation's instrument.

### Lesson for future development

**The elimination chain was the method: shape properties, mesh, shell flags, deep copy -- each negative narrowed the space until only parametrization remained, and the direct selector-ray measurement was what made the negatives trustworthy.** Two meta-lessons stand out: (1) a hypothesis 'killed' by a measurement is only as dead as the measurement is relevant -- the displaced-selection theory was right, but the census measured geometry bounding boxes when the displacement lived in the SENSITIVE entities; (2) when an optimization layer (analytic selection) silently replaces the data path you're reasoning about (triangulation), no amount of fixing the bypassed path helps -- 'why does the fix not fire' is sometimes the question that identifies the layer that actually decides.

## Session 61: project milestone recorded; Tier-3 sketch architecture designed; undo/redo gauge built

**Milestone, in Doug's words (worth a date on the record):** Kodacad is now a working 90% solution for its original purpose -- find STEP models of things to use in a project, import them, position them, and build simple plates and brackets to hold everything together. Priorities going forward are being chosen deliberately rather than chasing every shiny pebble.

**Tier-3 sketching architecture** designed and documented in docs/SKETCH_ENGINE_DESIGN.md (foundational to every Tier-3 item, per Doug). One-paragraph summary: the current approach asks OCCT selection to understand sketch snap semantics (hence pre-built intersection AIS points); the Pyurcad-proven inversion is an APP-SIDE snap engine in workplane UV space, fed by a single bridge function -- screen_to_uv on every mouse move (ConvertWithProj ray -> gp_Pln intersection -> ElSLib.Parameters). Snap candidates (endpoints, midpoints, centers, ON-THE-FLY intersections, on-curve) ranked by pixel distance (view.Convert for zoom-constant catch radius), modifier keys as re-rankers (Ctrl+Shift centers-only = one line). Dissolves as side effects: arc-over-ccircle deletion, center-snap override, uniform snaps across tools -- and removes the most interaction-intensive feature from dependence on the OCCT selection layer Session 60 just proved surprising. Incremental path starts with a zero-risk hover-only snap marker.

**Undo/redo, Doug's chosen next target -- gauge status:** Session 49's smoke test already confirmed OCAF NewCommand/CommitCommand/Undo/Redo works on real document operations; the open question deciding easy-vs-hard is coverage of KODACAD'S full operation vocabulary. Built smoke_test_undo_redo_full.py: drives the REAL DocModel methods headlessly -- add_component, change_label_name, create_new_assembly, create_shared_instance, set_component_location (the Remove+UpdateAssemblies+Add cycle), add_component_from_label (the memo rebuild-import), delete_component (recursive orphan cleanup) -- each wrapped in a transaction, Undo verified against a pre-op canonical structure snapshot and Redo against the post-op one, with per-case PASS/FAIL and diff dumps on mismatch. All-pass verdict = integration is mechanical (transaction-wrap ops in the app, Ctrl+Z/Ctrl+Y, refresh after Undo/Redo, settle the Position-dialog Back-button design question). Any failure names exactly which operation needs special handling. SetUndoLimit(50) noted as the required enablement step.

**Not yet run.**

## Session 61 (cont'd): the gauge's first finding arrived before it measured anything -- parse_doc crashed on an empty document

First run of smoke_test_undo_redo_full.py crashed inside parse_doc: case 1's transaction included creating the '/' root (the test doc started empty), Undo correctly emptied the document, and parse_doc hit labels.Value(1) on a zero-length sequence (Standard_OutOfRange). A genuine latent app bug, not a test artifact: undo integration WILL produce empty documents (undoing the first content of a fresh session), and the parse layer crashed rather than representing that state.

Fixes:
- docmodel.parse_doc: empty-document guard -- zero shapes means empty dicts ARE the correct parse; return cleanly after the dict resets.
- Gauge hygiene: the test now seeds the '/' root and a baseline part OUTSIDE any transaction (not recorded in undo history), so each case's Undo returns to a stable non-empty baseline and the gauge measures per-operation semantics against a realistic session rather than the empty-doc edge.

**Gauge still awaiting its first full run.**

### Lesson for future development

**A readiness gauge earns its keep on integration EDGES, not just the feature core** -- the very first thing it found was not an OCAF semantics problem but the app's inability to represent the state undo produces. These edge states (empty document, post-undo uid churn, refresh-after-restore) are where 'mechanical integration' hides its surprises, and driving the real methods rather than synthetic ops is what surfaces them early.

## Session 61 (gauge GREEN): 7/7 -- OCAF undo/redo handles Kodacad's full operation vocabulary

Doug ran the full gauge: ALL SEVEN CASES PASS. add_component, change_label_name, create_new_assembly, create_shared_instance, set_component_location (the Remove+UpdateAssemblies+Add cycle), add_component_from_label (the memo rebuild-import -- many labels, colors, sharing), and delete_component (recursive orphan cleanup) -- every one restored exactly on Undo (structure snapshot match) and re-applied exactly on Redo. The 'likelihood of easy success' question has a measured answer: HIGH. (The Standard_NullObject terminate at the very end was exit-time GC destroying the two OCAF documents in an order OCCT dislikes -- after all results printed; cosmetic, test-script-only; fixed with explicit doc Close + os._exit.)

**The integration plan this greenlights (mechanical items):**
1. dm.doc.SetUndoLimit(N) at startup AND after every load_stp_at_top (session load replaces the doc object; the fresh doc needs the limit re-set, and undo history naturally clearing on session load is correct semantics anyway).
2. Transaction-wrap every mutating call site (extrude/mill part creation, delete, rename, reposition, create assembly, shared instance, import, reparent, color ops): NewCommand before, CommitCommand after, AbortCommand on exception.
3. Edit menu Undo/Redo + Ctrl+Z/Ctrl+Y -> doc.Undo()/Redo() guarded by GetAvailableUndos/Redos, then the full refresh: parse_doc + ais_shape_dict.clear + build_tree + redraw.
4. Post-undo state hygiene: cached uids (activePartUID, dialog-held uids) can dangle after undo -- clear/re-resolve active-part state on every undo/redo.
5. Known scope boundary: workplanes and 2D sketch state live OUTSIDE the OCAF document -- undo will not restore them (worth a status-line note in the UI; the future sketch engine could revisit).

**The one real design decision, awaiting Doug (Position dialog Back button vs document undo):**
(a) UNIFY: each Position move commits its own transaction; Back literally calls doc.Undo(). Elegant, one mechanism -- but every nudge becomes a history entry (Ctrl+Z after positioning walks back through 15 nudges).
(b) COMMIT-AT-DONE: the whole Position session is one transaction committed when Done is pressed; Back keeps its existing internal _history stepping within the open transaction. History stays readable ('one entry = one completed positioning'), Ctrl+Z undoes the whole placement as a unit. RECOMMENDED.
(c) Hybrid variants possible later.

### Lesson for future development

**A gauge that drives the real methods converts a scary-sounding feature into a costed checklist** -- 'undo/redo' sat in Tier 4 as a grandiose item for weeks; one afternoon of headless testing reduced it to five mechanical integration steps plus one genuine design question, with the riskiest operations (rebuild-import, orphan-cascade delete) certified BEFORE any app code changes. The remaining risk now lives where it belongs: in UI state hygiene, not in OCAF semantics.

## Session 61 (cont'd): undo/redo design decision recorded; pick-fix performance regression fixed

**Undo/redo design decision (Doug):** option (b) -- the whole Position-dialog session is ONE transaction committed at Done; the Back button keeps its existing fine-grained internal _history stepping within the open transaction. Undo history reads one-entry-per-completed-placement; Ctrl+Z undoes a placement as a unit. Integration can proceed on this basis.

**Performance regression, owned and fixed:** Doug reported visibly slower lathe display after the Session 60 pick fix. Cause (in mainwindow draw_shape, not docmodel): NurbsConvert ran on EVERY part on EVERY redraw, and because the converted shape was rebuilt each redraw, its mesh was discarded and recomputed every time -- remeshing BSpline surfaces is far costlier than meshing analytic ones. Fix, two parts:
1. SELECTIVE: _needs_analytic_workaround(shape) triggers conversion only on the measured pathology (cylinder/cone face with NEGATIVE V-range -- the STEP reader's reversed-axis signature). Fresh/canonical parts skip conversion entirely -- faster, and their clean highlight wireframes return (no patch-seam quadrants). Broadening point documented if a pick regression ever reappears on a skipped part.
2. CACHED: _display_prep_cache = {uid: (src_shape, prepared_shape)}, keyed by source-shape identity (IsSame) -- redraws reuse the prepared shape; a changed/moved part self-invalidates and re-prepares alone; stale entries pruned against part_dict each redraw.

**Awaiting Doug's confirmation: lathe display speed restored, and the regression check (curved part -> save -> reload -> hover edge-on) still passes.**

### Lesson for future development

**A correctness fix applied unconditionally in a per-frame path is a performance bug wearing a hero's cape** -- the conversion was right, but running it for every part on every redraw (and discarding the mesh with each rebuilt copy) taxed exactly the sessions that need it least. Selectivity keyed to the MEASURED pathology plus an identity-keyed cache puts the cost where the disease is, and only once.

## Session 61 (cont'd): perf round 2 -- area-fraction criterion replaces any-pathological-face

Doug diagnosed the residual slowness himself, correctly: EVERY vendor lathe part has cylindrical faces (holes), and holes carry the same reader negative-V signature -- so 'any pathological face' converted the entire lathe, taxing parts whose picking was never in question. The insight formalized: a hole's pickability is irrelevant (nobody picks a part by its holes -- the planes carry the picking); the pathology only MATTERS when pathological curved faces DOMINATE the pickable surface.

New criterion in _needs_analytic_workaround: convert iff pathological-face area / total surface area > 0.30 (BRepGProp per face -- far cheaper than the conversion it gates). Expected: cans ~75% -> convert; channel plate/bearing blocks (holes ~5-15%) -> exempt, fast, clean wireframes; leadscrew/rods ~90% -> convert, CORRECTLY (a rod is exactly a can-shaped pick case whose edge-on defect simply went unnoticed). Tradeoff documented at the function: a mostly-planar part could in principle carry a degraded sub-threshold cylinder someone picks from a hostile angle -- broadening knob is the threshold (or revert to any-pathology).

**Awaiting: load-speed verdict, plus the standing regression check (curved part -> save -> reload -> hover edge-on).**

### Lesson for future development

**The user's operational knowledge is a profiling tool** -- 'picking them never posed a challenge' encoded the real criterion better than the code's first heuristic did: the defect's SEVERITY is proportional to how much of the pickable surface it owns, not to its mere presence. Gating an expensive workaround on where the disease MATTERS (area fraction) rather than where it EXISTS (any face) is the difference between a fix and a tax.

## Session 61 (cont'd): UNDO/REDO IMPLEMENTED -- Edit menu, Ctrl+Z/Y, transactions everywhere, option (b) in the Position dialog

Doug pulled the trigger (perf confirmed restored; save/reload regression check passing). Implemented per the gauge-certified plan:

- **docmodel**: UNDO_LIMIT=50; SetUndoLimit in DocModel.__init__ AND after load_stp_at_top's doc replacement (history clears on session load -- correct semantics). New undo_transaction(dm) contextmanager: opens/commits/aborts one OCAF command per user gesture, and JOINS an already-open command instead of nesting -- the mechanism that lets option (b) work.
- **kodacad**: 'Edit' menu (after File) with Undo (Ctrl+Z) / Redo (Ctrl+Y); all 8 mutating call sites wrapped (extrude x2, modify/replace_shape x5, import x1).
- **mainwindow**: QShortcuts; editUndo/editRedo guarded by GetAvailableUndos/Redos; _refresh_after_history does the full reset (clear activePartUID/activePart/activeAsyUID/itemClicked -- cached uids can dangle after undo -- then parse_doc + ais_shape_dict.clear + build_tree + redraw, status line with remaining undo/redo counts; draw-prep cache self-invalidates by shape identity, no clearing needed). Five RMB/drag handlers wrapped (reparent, delete, create assembly, shared instance, rename) -- the if-condition sites restructured to 'with txn: result = op()' / 'if result:'.
- **position_dialog (option (b), Doug's decision)**: the whole session is ONE transaction -- opened at __init__ (guarded by HasOpenCommand), committed at Done AND at closeEvent (closing via X preserves what the user sees; an empty command commits to nothing). The Back button's fine-grained _history stepping is unchanged, operating WITHIN the open transaction; the dialog's set_component_location calls pass through undo_transaction's join path harmlessly.
- Scope boundary logged + checklist: workplanes/2D state live outside the OCAF doc, not restored by undo.
- TESTING_CHECKLIST gained the full undo/redo section (per-op round trips, the one-Ctrl+Z-per-placement check, empty-doc undo, fresh-history-after-load).

**Awaiting Doug's in-app test pass.**

### Lesson for future development

**The join-instead-of-nest contextmanager is what made option (b) cheap** -- one HasOpenCommand check lets the dialog own a session-wide transaction while every inner operation stays wrapped identically to its standalone use, no special-casing at any call site. Transaction scope became a property of who opens first, not of call-site knowledge.

## Session 61 (cont'd): version 1.2.0

Doug confirmed undo/redo working in-app (deletes of parts and assemblies, a part move -- all round-tripping; fuller test pass planned). Version bumped 1.1.0 -> 1.2.0 per semver discipline: substantial new capability, no compatibility break (session files remain plain STEP). The 2.0.0 milestone number is deliberately held in reserve -- the sketch engine landing would be a worthy occasion. version.py documents the 1.1.x -> 1.2.0 span; the STEP header's originating_system now carries the version ('KodaCAD 1.2.0'), so saved files self-identify their authoring version -- useful forensics given how much this project has learned from interrogating its own output files.

## Session 61 (cont'd): two test-pass findings fixed -- Ctrl+Y binding, rename-to-product propagation

Doug's thorough undo/redo test pass surfaced two minor issues, both fixed:

1. **Ctrl+Y dead**: QKeySequence.StandardKey.Redo maps to Ctrl+Shift+Z on Linux (which worked all along) -- the Edit menu advertised Ctrl+Y. Both are now bound explicitly.

2. **Rename didn't reach CAD Assistant/FreeCAD** (renamed 'button'->'can', saved under a new name, CA/FC still showed 'button'): the Session 57 naming asymmetry from the rename direction -- change_label_name renamed only the OCCURRENCE (what Kodacad displays); the PRODUCT (what CA/FC display) kept the old name. Now a rename of a part with a referred product names BOTH per the add_component convention: product = base name (typed name stripped of trailing _N), occurrence = typed name or base_1 when they'd collide (identical names trigger the Session 17 NAUO blanking -- the suffix exists exactly for this). Typing 'can': product 'can' (CA/FC), tree 'can_1' (consistent with every other entry). Shared products: siblings keep their old occurrence names -- only the part's identity and THIS occurrence change. Bonus consistency: renaming the top assembly now names its product properly too, and the Session 57 export unwrap sees the suffixed occurrence as auto-pattern and correctly exports the base name.

### Lesson for future development

**Every naming operation must answer for BOTH name populations** -- occurrence (Kodacad's display) and product (the rest of the world's display). Session 57 fixed creation; the rename path had the same single-population blind spot and waited for a user test to reveal it. The checklist now demands the cross-viewer check for rename explicitly, and any future operation that touches names (reparent already does, import does) should be audited against the two-population rule rather than trusted.

## Session 62: SKETCH ENGINE STEP 1 -- the UV bridge and the hover-only snap marker

The design (docs/SKETCH_ENGINE_DESIGN.md) begins per its own incremental path: zero behavioral change, pure observation. New module snap_engine.py:

- **screen_to_uv(view, x, y, gp_pln)** -- THE bridge: ConvertWithProj cursor ray -> gp_Pln intersection (one line of algebra, guarded for parallel rays) -> ElSLib.Parameters -> (u, v). With this, the viewport supplies continuous cursor position in workplane coordinates, exactly as Pyurcad's tkinter canvas did -- the realization the whole design rests on.
- **find_snap(wp, uv, tol)** -- app-side candidate search calling workplane.py's OWN Pyurcad-lineage math (intersection, line_circ_inters, circ_circ_inters, proj_pt_on_line -- the recon's happy discovery: the 2D brain was already in this codebase). Step-1 categories: cline/ccirc pairwise intersections computed ON THE FLY (the pre-built intersection-point paradigm's replacement), ccirc centers, wp origin, on-curve (lower priority). Ranking: (priority, distance), tolerance = view.Convert(12 px) -> zoom-constant catch radius. Every pair guarded so one degenerate entity can't kill the sweep.
- **SnapHover** -- a non-selectable AIS_Point glyph (Deactivate after Display: it can never steal a pick) at the current best snap; redisplayed only when the snap RESULT changes (no per-move churn); hides with no active wp or no catch; any error disables it with one printed line rather than ever breaking the viewport.
- **koda_viewport**: setMouseTracking(True) (Qt only delivers buttonless moves with tracking on), register_move_callback, and a hover branch in mouseMoveEvent that fires ONLY when event.buttons() is empty -- drags, orbits, and the manipulator path are untouched.
- **kodacad**: installed right after highlight sync.

**Doug's test**: create/activate a workplane, draw a few clines and a ccircle, then just HOVER: a yellow '+' should appear when the cursor comes within ~12 px of any construction intersection, circle center, the wp origin, or (when nothing sharper is near) the nearest point ON a cline/ccircle -- at any zoom level, with the 3D model visible behind. No tool behavior has changed anywhere.

### Lesson for future development

**When a design names its foundation ('the missing bridge is one function'), build exactly that first and make it observable** -- the hover marker is scaffolding-as-feature: it validates the bridge, the candidate math, and the tolerance model in one glance-able artifact before any tool depends on them, and its cost was almost entirely reuse -- the recon found the entire Pyurcad math library already living in workplane.py, waiting for the coordinate bridge the design predicted it needed.

## Session 62 (cont'd): step 1 validated by feel; step 2 -- arc3p reordered to endpoints-first with a live rubber-band preview

Doug's verdict on the hover marker: catch radius feels reasonable -- the bridge, the candidate math, and the pixel-tolerance model are validated by the only test that matters for an input feature.

**Step 2, chosen by Doug's request: the 3-point arc.** Old order was end / ON-ARC / end (the middle pick was the through-point). New order is the Pyurcad one Doug prefers -- BOTH endpoints first, then a point on the arc between -- and his stated reason ('this lets the rubber band work well') is now honored directly, because step 1's infrastructure makes the preview nearly free: after the first pick a rubber LINE follows the cursor; after the second, the ARC ITSELF follows, with the cursor as the live third point (screen_to_uv each move -> GC_MakeArcOfCircle(e1, cursor, e2) -> preview edge). Implementation notes: preview is a non-selectable AIS_Shape (Deactivate -- can never steal a pick), orange, updated via SetShape/Redisplay; degenerate/collinear cursor positions keep the last valid preview rather than flickering; the preview SELF-CLEANS -- if the operation ends any way at all (End Operation, tool switch), the first stray move notices registeredCallback changed, erases, and unregisters. koda_viewport gained unregister_move_callback for tool-scoped callbacks. Pick precision itself still rides the existing vertex-pick mechanism until step 3 migrates input to find_snap; the preview tracks the raw cursor.

**Reference material banked**: Doug provided a Creo Elements/Direct screenshot of a CoCreate workplane -- translucent pane with 'w1' written at its lower-left corner. That is the visual spec for the Tier-2 workplane clump (viewport labels via AIS_TextLabel, translucency, corner placement) when that work begins.

### Lesson for future development

**The first tool migrated onto new infrastructure should be one the user just complained about** -- the arc reorder was wanted on its own merits, and delivering it WITH the live preview demonstrates the bridge's value on day one rather than asking anyone to take the architecture's benefits on faith. 'This lets the rubber band work well' was a design requirement stated as a preference; step 1 existing made honoring it a footnote instead of a project.

## Session 62 (cont'd): arc3p confirmed by Doug; two UX refinements from his notes

Doug confirmed the reordered arc + rubber band works exactly as intended. Two refinements he suggested in passing, both implemented immediately since they were adjacent and small: (1) per-pick acknowledgement in the status bar ('End point 1 set. Pick the second end point.' / 'End point 2 set. Pick a point on the arc.') -- reassuring for the first-time user; (2) seamless restart -- the operation was already staying registered after completion, so the missing pieces were just restarting the preview and re-prompting ('Arc created. Pick 2 end points for the next arc (or End Operation).'). Continuous arc creation now flows without re-invoking the tool; End Operation exits as before, and the preview's self-clean handles that path.

## Session 62 (cont'd): STEP 3 -- clicks migrate to engine input; the arc is the first customer

The path-forward milestone, per Doug's directive (mechanism to the goal first, tool-by-tool flush-out after). The essence in one sentence: clicks stop asking OCCT 'what vertex did I hit?' and start asking the engine 'where does this land?' -- which makes the hover marker the literal input preview: the click lands EXACTLY where the marker shows, snapped when within the catch radius, free (raw UV) otherwise, INCLUDING on empty plane space with no pre-built vertex anywhere near.

Mechanism:
- koda_viewport._on_click now carries the click's pixel coords as a THIRD callback arg (contract: shape_list, ais_obj, click_xy). 3D operation callbacks and highlight sync absorb it via *args untouched; both the picked and empty-click branches pass it (empty clicks MUST reach 2D tools now -- that's the point).
- m2d.add_snap_pt_to_xyPtStack(args): pixel coords -> screen_to_uv -> find_snap with the SAME tolerance the hover marker uses -> push snapped-or-raw UV. Returns False (no coords / no wp / bridge failure) so callers can fall back to the legacy vertex path -- migration is per-tool and reversible.
- arc3pC is the first customer: engine input primary, legacy vertex path as fallback. Typed-coordinate entry (lineEdit) unchanged.

Deliberately NOT yet done (the flush-out pass): migrating line/circle/cline collectors (same one-line pattern as arc3pC), retiring the pre-built intersection-point display (step 4 -- only after nothing depends on it), and dropping SetSelectionModeVertex from migrated tools.

**Doug's step-3 test**: start an arc; hover until the marker catches an intersection; CLICK -- the endpoint lands on the snap. Then click somewhere on EMPTY plane space -- the point lands at the raw cursor position (impossible before: clicks needed a vertex). Chain a few arcs. The marker-then-click agreement is the thing to feel.

### Lesson for future development

**Adding a data channel to an existing callback contract beats adding a parallel callback system** -- the click coords ride as one more *args element that every existing consumer already ignores by construction, so the 3D operation flow, highlight sync, and the legacy vertex path all continue byte-identical while the new input path switches on per-tool with a one-line change and a built-in fallback.

## Session 62 (cont'd): Doug's design principle -- NO CATCH, NO POINT

Doug, on testing step 3: free-space clicking works but he will NEVER use it -- construction lines are the embodiment of a drafter's layout drawing (#6 hard-lead layout, dark lines drawn at the layout's intersections). Elevated from preference to principle and encoded in both the engine and the design doc: a click lands only where the engine catches; a no-catch click is REJECTED with a status hint ('No catch -- move to a construction feature...') rather than placing a raw-cursor point -- because a near-miss silently placing a slightly-wrong point is the exact imprecision the layout method exists to prevent. The hover marker is thereby the permission indicator: no marker, no input. Return-value semantics refined (True = engine had jurisdiction, point pushed OR deliberately rejected; False = engine couldn't operate, legacy fallback). Per-pick acknowledgement now fires only when a point was actually added, so a rejected click's hint isn't overwritten. Design doc gained a binding 'Input philosophy' section for every tool in the flush-out pass; numeric lineEdit entry remains the other first-class path (how the first clines bootstrap, along with origin/axis snaps).

### Lesson for future development

**When the user explains WHY with a metaphor from their craft, they are handing over a design principle, not feedback on a feature** -- the #6-pencil layout method defines what input IS in this application, and encoding it as the engine's default (catch-only, opt-in for anything freer) means every future tool inherits the philosophy instead of re-litigating it.

## Session 62 (cont'd): the two-class click taxonomy -- point input vs gesture input

Doug's parallel-cline example (a free click choosing which SIDE the new line goes) refined the input philosophy rather than reversing it: there are TWO classes of clicks. POINT INPUT defines coordinates that become geometry -- catch-only governs, no catch no point (add_snap_pt_to_xyPtStack). GESTURE INPUT chooses among discrete alternatives (side, direction, which-of-two-intersections) -- the click means 'this half-plane', not 'this exact spot'; precision is irrelevant by construction, so a free raw-UV click is the natural interface (new helper gesture_uv_from_args: raw UV, no snap, no rejection). The design doc now requires every tool in the flush-out pass to declare which class each of its clicks belongs to; there is no third class. The parallel-cline tool, when migrated, is the first gesture customer.

### Lesson for future development

**A counterexample to a fresh principle is usually a missing DISTINCTION, not a refutation** -- 'no catch, no point' survived Doug's example intact once the taxonomy separated clicks-that-define-coordinates from clicks-that-choose-alternatives; both the principle and the exception got crisper, and the flush-out pass inherits a question to answer per click ('which class is this?') instead of a rule to bend.

## Session 62 (cont'd): the Pyurcad catch square, and geometry lines join the candidate pool

Two upgrades from Doug's request, one rewrite of snap_engine.py:

1. **The catch indicator is now Pyurcad's little SQUARE** -- a wire outline drawn ON the workplane at the catch point, half-side sized in pixels (view.Convert) so it stays constant at any zoom, orange, deliberately unlike the legacy pre-built yellow-'+'-turning-blue markers it supersedes. Same non-selectable, rebuild-only-on-change discipline as before.

2. **Geometry lines participate in catching** ('intersections of either construction or geometry lines'): the workplane's linear edges are extracted to UV segments each sweep (BRepAdaptor line check -> endpoints -> ElSLib.Parameters), contributing endpoint candidates, geom x geom and geom x cline intersections (with proper on-segment bounds checks via parametric projection), and on-segment nearest points. ARCS in geometry are deferred -- arc x line and arc x arc intersection candidates are a bounded follow-up (workplane.py already has line_circ_inters/circ_circ_inters; the missing piece is arc angular-range checks).

Note toward step 4: with the square now carrying the catch-feedback role, the legacy pre-built intersection-point markers have lost their last unique purpose for MIGRATED tools -- their retirement awaits only the remaining collectors' migration (line/circle/cline, the established one-line pattern).

### Lesson for future development

**When replacing a feedback mechanism, make the replacement visually unconfusable with what it replaces** -- the first marker was a yellow '+', near-identical to the legacy markers, which would have made it impossible for Doug to tell WHICH system was talking to him during the transition. The orange square is unambiguous: square = the engine speaks.

## Session 62 (cont'd): STEP 4 -- goodbye, little yellow '+' signs

Doug's words on the catch square: 'I LOVE it! I am ready to say Good bye to those little yellow + signs.' Granted, in full:

- **All 11 remaining 2D collectors migrated** to engine-first input (line, circle, rectangle, the cline family, arcc2p, ...) via the established pattern -- one exact-line replacement each, verified by AST that every migrated collector carries *args. (The first attempt's substring replace would have mangled arc3pC's already-migrated deeper-indented fallback; the assert caught it, line-exact processing fixed it -- the probe-first discipline applied to one's own edits.)
- **The pre-built intersection-point display RETIRED** from draw_wp: wp.intersectPts() is no longer displayed as vertex-selectable markers. The snap engine computes intersections on the fly; the orange catch square carries all feedback. wp.intersectPts() itself remains in workplane.py, undisplayed.
- The legacy vertex path survives only as each collector's fallback -- now fed by nothing, exercised only if the engine cannot operate. SetSelectionModeVertex calls remain in tool entry points, harmless (nothing vertex-selectable exists on a wp anymore); removable in a cosmetic pass.

The design doc's four-step incremental path is hereby COMPLETE: bridge -> hover marker -> engine input (both click classes) -> old paradigm retired. Every 2D tool now sketches the Pyurcad way: layout with construction, catch square as the permission indicator, clicks land only on catches, geometry participates in the layout.

**Doug's checkout pass (the flush-out he planned)**: every 2D tool -- lines, circles, rectangle, each cline flavor, both arcs -- against the catch square: draw, chain, snap to cline/geometry intersections, endpoints, centers, origin, on-curve; confirm typed lineEdit input still works everywhere; confirm no stray '+' markers appear on any wp redraw.

### Lesson for future development

**Retiring an old paradigm is safe exactly when its replacement already carries every role the old one had** -- markers had two jobs (feedback and pickable input); the square took feedback in the previous session and engine input took clicking in this one, so the retirement commit deletes a display block and changes nothing else. Migration order was the whole safety argument.

## Session 62 (cont'd): rubber bands for everyone -- the preview mechanism generalized

Doug: 'It's beautiful! ... Can we get rectangles to have rubber lines?' Rather than clone the arc's preview a third time, the mechanism was generalized: _preview_start(owner_cb, builder) / _preview_move / _preview_stop -- one self-cleaning machine, per-tool builder functions of a few lines each (builder(wp, uv) -> preview shape or None-to-hold). Wired into ALL FOUR point-sequence tools:
- arc (ported from its dedicated code -- one mechanism now, tested across all tools),
- line (rubber line from first end point),
- RECT (Doug's request -- live rectangle from first corner to cursor; degenerate zero-width/height held rather than flickered),
- circle (live circle centered on the first pick, radius to cursor; both completion routes -- second point AND typed radius -- restart the preview for seamless chaining).
All previews: orange, non-selectable, updated only when the builder yields, self-cleaning when the operation ends any way at all.

**Parking lot noted at Doug's request**: Pyurcad has additional tools not yet in Kodacad; SOME may come over SOMEDAY -- no commitment now. The migration cost per tool keeps falling as the engine matures (a new tool is: a collector on engine input + a builder + wp geometry op).

### Lesson for future development

**The second copy is the signal, the third request is the deadline** -- the arc's dedicated preview was fine as a first implementation; the moment a second tool wanted the same behavior, the mechanism belonged in one place with per-tool builders. Generalizing AT the second request cost less than the third clone would have, and every future tool's rubber band is now a ~15-line builder.

## Session 62 (cont'd): the Ctrl+Shift catch override -- and the default catch set tightened to intersections

Doug's original TODO item lands, timed exactly when the engine can express it in a few lines. His framing also tightened the DEFAULT: on-curve catching ('anywhere along the line shows it selectable') was step-1 scaffolding a drafter doesn't want -- dark lines are drawn between INTERSECTIONS.

Final catch policy (also written into the design doc):
- **Normal**: intersections (construction x construction, geometry x geometry, geometry x cline), geometry endpoints, origin. NO on-curve, NO centers.
- **Ctrl+Shift held**: EXCLUSIVELY centers of circles/arcs -- construction ccircs AND geometry circles (new _geom_circles_uv extraction) -- and MIDPOINTS of straight geometry edges. The CoCreate override verbatim from the TODO's own description.
- The catch square changes colour: orange = normal set, CYAN = center/midpoint set -- the flyby feedback tells you which catch set is live (the TODO's 'flyby highlighting changes dynamically' requirement).
- Mode read via QApplication.keyboardModifiers() at each move/click; hover marker keys its change-detection on (mode, snap) so pressing the modifier re-colours on the next move. Click input (add_snap_pt_to_xyPtStack) honors the same mode, so marker and click can never disagree. No-catch hint updated to teach the modifier.
- On-curve remains IN the engine (a future trim tool will want it) but no default input path offers it.

Known small limitation, logged: pressing/releasing Ctrl+Shift without moving the mouse updates the marker on the NEXT move (modifiers are sampled per move event); a keyboard-event refresh is a cosmetic follow-up if it ever matters in practice.

### Lesson for future development

**A feature request is also a chance to re-examine the defaults it touches** -- Doug asked for the Ctrl+Shift override and, in describing it, revealed that the default on-curve catch contradicted the drafter's model entirely. Scaffolding categories that made the engine demonstrable in step 1 are not automatically the right production policy; the user's workflow language ('only intersections') is the specification.

## Session 62 (cont'd): center mode goes ENTITY-ANCHORED; geometry goes bold black

Doug verified against both reference implementations (Creo E/D and Pyurcad) and refined three things:

1. **Center mode is ENTITY-ANCHORED, not proximity-based** -- the first implementation searched for centers/midpoints near the CURSOR, which meant aiming at the empty space where a circle's center is: backwards, since the center has no visible feature. The CoCreate way: point at the ENTITY (anywhere along it, within the catch radius of the CURVE -- rim distance for circles, segment distance for lines), and the square appears at ITS center/midpoint, possibly far from the cursor; click takes the glyph's location. find_snap's center branch rewritten accordingly (ranking by curve distance). Entity hover-highlighting itself was already in place (the 2D entities are live AIS objects) and is retained as the base feedback.
2. **The chord**: Pyurcad uses plain Shift; CoCreate uses Ctrl+Shift; Kodacad follows CoCreate, per Doug -- already implemented, now recorded as a decision.
3. **Geometry lines render BOLD BLACK** (width 3.0) instead of white -- Creo E/D style, which Doug judges will read better on Kodacad's canvas than Pyurcad's white-on-black translated. Construction stays dashed magenta; the visual hierarchy is now: faint dashed construction layout, bold black finished geometry -- literally the #6-pencil-then-dark-lines metaphor, rendered.

### Lesson for future development

**When a behavior imitates a reference application, verify against the reference before shipping the guess** -- the proximity-based center mode was a plausible reading of the TODO's description; Doug's ten minutes with Creo E/D and Pyurcad produced the correct semantics (entity-anchored) plus two bonus decisions (the chord, the line styling). For workflow features with a living reference, the reference IS the spec, and checking it is cheaper than iterating on approximations.

## Session 62 (cont'd): middle-click ends the operation -- muscle memory honored

Doug: both CoCreate and Pyurcad end an operation with a middle click, and it's in his muscle memory. Implemented: a middle CLICK (press-pos + drag-threshold test, the same discrimination the left button uses to separate click from orbit) fires an app-installed hook wired to win.clearCallback -- identical to pressing End Operation. Middle-DRAG panning via AIS_ViewController is untouched. Tool previews self-clean on the next move as designed (they watch registeredCallback), and a middle click with no operation active is a harmless status reset.

### Lesson for future development

**'It's in my muscle memory' is a requirement with a precise spec attached** -- decades of CoCreate use define exactly what the gesture must do, and honoring it costs a press-position test and one hook. Input conventions from a user's formative tool are the cheapest ergonomics wins available.

## Session 62 (MILESTONE): the first part from the new sketcher -- and the honest Tier-3 ledger

Doug's screenshot: a block extruded on the plate, sketched end-to-end with the new engine -- construction layout beneath, bold geometry, catch-driven input, rubber-banded, extruded, in the assembly. His words: 'a huge improvement in the main step in the process of creating a new part.' The design doc's destination picture, achieved.

**Honest audit in answer to 'am I missing anything?' -- the Tier-3 FOUNDATION is complete; Tier 3 itself is not:**

COMPLETE: the sketch engine (bridge, catch policy with Ctrl+Shift entity-anchored centers, engine input on all collectors, generic rubber-band previews on all four point-sequence tools, old intersection-point paradigm retired, middle-click end-op, bold-black geometry, input philosophy codified).

REMAINING in Tier 3, all cheaper now:
- Extrude cluster: two-wire (inner/outer) profiles; direction choice; negative values. Doug's Creo E/D 'Pull' screenshot BANKED AS THE SPEC: explicit Direction field (+w/-w) in the flow, Distance field, 'Operation: Automatic' (add/remove material auto-determined), Keep WP / Keep Profile options.
- Project part edges onto workplane (Doug's screenshot also shows the reference: wp-created-on-face with the face's edges projected -- doubles as reference for the workplane-creation-modes work).
- Parallel clines (gesture_uv_from_args is waiting; tool not built).
- Arc-over-ccircle DELETION -- honest correction: NOT yet dissolved. Point collectors migrated to engine input, but the DELETE tools still pick entities via OCCT selection where both remain selectable. The per-operation entity-class filter is still owed.
- Booleans; Move Face; scars/healing.

**Version question raised by Doug**: the sketch engine landing was this log's own stated criterion for 2.0.0 ('a new era'). Options presented: 2.0.0 now (the character of the app changed today -- sketching IS the new era, per the criterion), or 1.3.0 now with 2.0.0 reserved for the completed sketch-to-solid workflow (direction control + multi-wire + project-edges). Doug's call.

### Lesson for future development

**'Have we finished X?' deserves a ledger, not a cheer** -- the foundation's completion is real and version-worthy, and five features still sit in the tier it enables. Conflating the two would have cost the remaining items their visibility exactly when the re-triage Doug plans should weigh them against his 90% workflow (two-wire holes serve the plates-and-brackets use case directly; booleans may not).

## Session 62 (RELEASE): KodaCAD 2.0.0 -- the sketch engine era

Doug's call, his words as the release rationale: 'we have arrived at a foundation that, quite honestly, I didn't think was achievable. Now, a whole bunch of things can be tackled.' Version 2.0.0 per the criterion this log set when 1.2.0 shipped (the sketch engine landing = the new era). version.py carries the era summary; the STEP header and title bar carry the number automatically. A PAUSE follows, at Doug's instigation -- commit, use the tool, let priorities settle.

**Post-pause priorities, Doug's triage:**
1. **PROJECT-EDGES first** -- he needs it to place mounting holes in his plates (the 90% workflow speaking).
2. Two-wire extrude: LOW -- workaround exists (make the plate, add holes subsequently).
3. Direction choice: small, but Doug wants thinking time on dialog design and option count (the Creo Pull spec is banked).
4. Arc-over-ccircle delete filter: owed, small.

**Design requirement banked ahead of project-edges (Doug): construction SEGMENTS.** Projected edges must be finite c-SEGMENTS, not infinite c-lines -- infinite lines through every projected edge would flood the layout with clutter and combinatorial false catches far from the part; segments keep the layout local. Full data-model/engine implications recorded in SKETCH_ENGINE_DESIGN.md (csegs collection, endpoint/midpoint/intersection catches reusing the geometry-segment machinery, projected holes needing c-arcs -- decide at implementation).

### Lesson for future development

**The best design requirements arrive during pauses** -- Doug stated the cseg requirement while stepping back, BEFORE project-edges exists, which means the feature will be designed around the right data model instead of retrofitted onto the wrong one. A pause that produces one sentence like 'we will need c-line segments' has paid for itself.

## Session 63: PROJECT-EDGES -- csegs land, and mounting holes have a home

Doug's post-pause priority #1, built on the cseg design he banked before the pause. UI decision: TOOLBAR, not menubar -- projection tools are sketching INPUT operations used mid-flow, the same class as line/circle/cline (and CoCreate agrees: Project lives in its Draw group). Two buttons on the construction toolbar ('Project Face Edges', 'Project Edge'), wired to icons/proj_face.gif and icons/proj_edge.gif -- Doug supplies the icons; absent files show text-only buttons, fully functional.

The build, five files:
- **workplane.py**: csegs data model ([((u1,v1),(u2,v2))]) + wp.cseg(p1,p2), with the banked rationale in the comment (finite, or the layout floods with false catches).
- **mainwindow.py draw_wp**: csegs drawn dashed magenta like clines, finite extent.
- **snap_engine.py**: ONE structural line -- csegs join the same segment machinery as geometry lines, so endpoints (a projected face's CORNERS -- the mounting-hole landmarks), seg x seg / seg x cline intersections, and Ctrl+Shift midpoints all work for free. The reuse the design doc predicted.
- **m2d.py**: _project_edge_onto_wp (linear edge -> cseg via ElSLib.Parameters projection of endpoints; circular edge with axis parallel to the wp normal -> construction CIRCLE at the projected center -- THE mounting-hole case; perpendicular lines project to points and are skipped; oblique circles (ellipses) skipped with a count -- honest v1 scope); projectFaceEdges (face pick -> all its edges, deduplicated) and projectEdge (single edge), both chaining with per-pick status counts, middle-click ends.
- **kodacad.py**: the two toolbar actions.

**Doug's test**: activate a wp coincident with (or parallel to) a plate face, Project Face Edges, pick the plate's top face -- the outline arrives as dashed csegs and every hole as a dashed c-circle; corners and hole centers (Ctrl+Shift) catch; sketch the bracket against them. The workflow his triage named: 'show where the mounting holes in my plate will go.'

### Lesson for future development

**A data model designed one session before its feature costs one structural line at integration** -- csegs slid into the snap engine's existing segment machinery exactly as the banked design note predicted, because the note was written when the machinery was fresh in mind and the feature wasn't yet rushing anyone.

## Session 63 (cont'd): project-edges fixed -- the TopoDS_Edge downcast

Doug's instrumented run delivered a textbook diagnosis in one paste: the collector fired, the face arrived, and every edge raised BRepAdaptor_Curve's pybind signature error -- TopExp_Explorer.Current() returns generic TopoDS_Shape, and the constructor demands a downcast TopoDS_Edge. Fixed with TopoDS.Edge_s() in both paths (the face-edge explorer and the single-edge pick, where SelectedShape likewise returns TopoDS_Shape even in edge mode) -- the same idiom the codebase already uses for Face_s. Diagnostic chatter trimmed to one result line per pick; the raised-print stays as a permanent tripwire (silent unless something actually fails -- the guarded-silence lesson from this very bug).

### Lesson for future development

**A guarded except that swallows silently converts a one-paste diagnosis into a mystery** -- the original helper caught this exact error and said nothing; the instrumented build's only real change was letting the exception SPEAK, and the fix was then obvious from the error text alone. Guards should be quiet on success and loud on failure, never quiet on failure.

## Session 63 (cont'd): project-edges WORKING (95% by Doug's score) -- the calculator learns to catch, and the seam-arc dedupe loosened

Doug's verdict on projection after the sample-and-recognize fix: 4 plate sides as csegs, all 6 holes as c-circles, clines drawn through the centers via Ctrl+Shift catches, geometry created against them -- '95% solution'. The BSpline-encoded hole arcs (some authoring systems write arcs that way) are now recognized by sampling + Doug's own cr_from_3p circle fit. Two follow-ups from his terminal:

1. **The missing 5%: the calculator's pnt-2-pnt measurement** expected VERTEX picks -- retired-paradigm input -- and traceback-spammed on wp clicks. Migrated to ENGINE INPUT FIRST with the 3D-vertex path as fallback; both yield world gp_Pnts, so a wp catch and a part vertex can now be measured AGAINST each other (a capability upgrade, not just a fix). Poetic detail: distPtPt contained Doug's own old comment 'How to enable selecting intersection points on WP?' -- the engine is the answer, years later. Per-pick ack added; no-catch clicks decline politely.
2. **Seam-arc dedupe** was 1e-6 -- tighter than two arc halves' sample-fitted centers agree (12 ccircs for 6 holes, visually coincident). Loosened to 1e-4: 0.1um apart is the same hole.

Remaining known measurement-family candidates for the same migration when they bite: edgeLen (edge picks still valid -- geometry edges exist as AIS), others as encountered.

### Lesson for future development

**Retiring an input paradigm obligates a sweep of EVERY consumer, not just the obvious ones** -- the 2D collectors were migrated as a family, but the calculator's measurement tools consumed the same vertex-pick paradigm from another file and were missed until they traceback'd. The grep that would have found them: SetSelectionModeVertex callers.

## Session 63 (cont'd): the sweep completes -- revolveC migrated BEFORE it bit

The SetSelectionModeVertex sweep demanded by the previous lesson found one more retired-paradigm consumer: revolveC (the revolve axis was defined by picking wp intersection-point vertices -- gone). Migrated with the identical hybrid: engine catch first (a wp catch is the natural way to define an axis in the sketch plane), 3D vertex fallback, polite decline. wpBy3PtsC audited and left alone -- it picks vertices on 3D PARTS, which still exist and still pick. The other 14 SetSelectionModeVertex hits are migrated collectors' entry points (harmless mode-setting). Sweep closed.

## Session 63 (cont'd): projection feedback round -- auto-clines retired at the source, construction ARCS arrive

Doug's field feedback after using Project Face:

1. **The H&V clines through hole centers are GONE, retired at their source**: wp.circle(constr=True) auto-called hvcl(cntr) -- a Pyurcad-era mechanism that existed precisely to make centers pickable by intersection, made obsolete by Ctrl+Shift center catching. Every construction circle benefits (interactive tool included), not just projections. The engine's logic catching up with older code.

2. **Construction ARCS (carcs)** -- Doug: projected arc edges as full c-circles 'could end up obscenely large' (a fillet's full circle dwarfing the layout). Csegs' logic applied to circles: finite construction, local to what cast it. New entity ((cu,cv), r, a0, a1 CCW radians): wp.carcs + wp.carc(); dashed magenta display via Geom_Circle + MakeEdge(geom, a0, a1) (the circle's param origin aligns with wp U through convert_circ_to_geomCirc, so UV-measured angles map directly); projection emits carcs for partial arcs (native circles by param span; BSpline-recognized by sampled-angle span with monotone unwrap) while FULL circles stay ccircs -- and a post-face COALESCE merges carcs sharing center+radius whose spans sum to a full circle (a hole arriving as two seam arcs) back into ONE clean c-circle, so holes remain single circles. Snap engine: carc ENDPOINTS catch (a fillet's tangent points are real landmarks), cline x carc / cseg x carc / carc x ccirc / carc x carc intersections via the existing circle helpers filtered by _on_arc angular containment, and Ctrl+Shift centers entity-anchored on the arc's RIM within its angular range.

The [proj] report now counts carcs. Awaiting Doug's re-test: the plate should now project cleanly (4 csegs + 6 ccircs, no clines), and a face with fillets should produce tidy local arcs instead of giant circles.

### Lesson for future development

**When a helper auto-creates side entities, its callers inherit policy they never chose** -- wp.circle quietly bundled 'and two clines' into 'a construction circle', reasonable in the era that needed it, clutter in the era that doesn't. Side-effect generation belongs at the call site (or behind an explicit flag), so each era's policy is written where it can be seen and retired.

## Session 63 (cont'd): workplane auto-fit + corner label, per Doug's sizing specification

Doug's spec, recorded and implemented:
- **Default wp unchanged** (his call: no reason to change size or the CENTERED origin -- the '/w#' label, not an origin offset, is the U-V orientation cue; the lower-left-origin item from the cosmetics list is hereby DROPPED as a design decision, not deferred).
- **Auto-fit border**: content bounding box + 12.5% margins (his 10-15% band) per side, on all four sides, growing AND shrinking with the sketch, rectangular as needed (no square requirement). Fit set: H/V clines by their defining coordinate (an angled cline crosses any border and constrains nothing), ccirc/carc extents (center +/- r), cseg endpoints, geometry edges (line endpoints, circle extents, 5-point samples otherwise -- self-contained extraction in workplane.py to keep the module dependency one-directional), and the ORIGIN (interpretation: the border never excludes its own origin). Empty wp -> default border untouched. New makeRectProfile alongside makeSqProfile; update_border() called at the top of every draw_wp.
- **'/w#' label**: AIS_TextLabel at the border's lower-left corner (border_ll tracked by both border builders), black, screen-constant, never pickable, graceful one-time warning if the binding misbehaves.
- **Noted elegance**: a future wp-on-face creation mode inherits Creo's face+margins sizing FOR FREE -- projecting the face's edges auto-fits the border to exactly that.
- Recon footnote: makeSqProfile(size) builds +/-size, so the nominal '100' default is 200mm across; left exactly as-is per 'no reason to change the default' -- flagged in case Doug ever wants the nominal and actual reconciled.

### Lesson for future development

**A user specification that names percentages, growth AND shrink, and non-requirements ('no requirement to be square') is a gift -- implement it literally** -- every clause mapped to one code decision, the one ambiguity (does the origin stay inside?) was resolved conservatively and DOCUMENTED as an interpretation, and the dropped requirement (origin offset) was recorded as a decision so future sessions don't resurrect it.

## Session 63 (cont'd): the auto-fit shakeout -- four bugs from one screenshot pair

Doug's first field run of the auto-fit border surfaced a cluster, all fixed:

1. **Creation-time H&V origin clines RETIRED** (WorkPlane.__init__ called hvcl((0,0)) -- the same obsolete pre-engine pattern as wp.circle's auto-clines, missed in that sweep). This was ALSO the tiny-workplane bug: those two clines counted as auto-fit 'content' with a single-point bounding box, shrinking a fresh wp to the 5mm minimum margins (a 10mm pane). Empty is empty again -> default border kept.
2. **draw_wp now ERASES BEFORE REDRAWING** (the 'second workplane'): draw_wp only ever ADDED display objects -- identical duplicates stacked invisibly forever, and the auto-fit border was the first thing to change size between redraws, exposing the accumulation as two panes (and doubled clines). Per-uid AIS registry: everything draw_wp displays is registered and removed at the next call; wp deletion pops its registry entry (redraw()'s RemoveAll covers the context).
3. **Latent ccirc NameError defused**: the ccirc display loop borrowed 'aisline.Attributes()' -- the last CLINE's drawer -- harmless only because creation always made clines; retiring them would have crashed any wp with circles and no clines. Now uses its own drawer.
4. **Label made robust**: lifted 0.5 off the pane (the translucent border could occlude coplanar text), guarded SetHeight(18).
Plus belt-and-suspenders explicit SetColor on cseg/carc AIS (Doug saw gray dashes where magenta belonged -- likely the first-draw duplicates; color now enforced both ways).

**Doug's re-test script**: (1) fresh default wp -> normal-size border, '/wN' at corner, NO clines; (2) wp on the bearing-support face -> default border (not tiny); (3) Project Face -> border refits to profile+margins, ONE pane, profile all magenta-dashed; (4) delete a wp -> everything of it gone.

### Lesson for future development

**Display code that only adds is a debt collected by the first thing that changes shape** -- identical redraws hid the accumulation perfectly; the auto-fit border was simply the first non-identical redraw in the codebase's history. Erase-before-redraw with an explicit registry is the boring, correct discipline -- and the retirement of a 'harmless' auto-behavior (creation clines) instantly exposed a NameError that had been impossible for years, proving again that latent coupling waits for exactly the cleanup that should be safe.

## Session 63 (cont'd): auto-fit round 2 -- the floor, the face seed, clipped clines, delete-alls

Doug's second field pass ('I think we're on the right track') itemized and answered:

1. **The 'disappearing' pane**: it shrank to 10mm -- an H+V pair at the origin is point-like content, and auto-fit dutifully fit it. FIX: min_bounds FLOOR -- the border never shrinks below a floor rectangle. Default wps floor at the default square; update_border unions content-fit with the floor. Point-like sketches keep a sane pane; growth beyond the floor unchanged (Doug's clines at 300,300 will stretch it).
2. **Face-created wp sized to the face** (Doug: 'make the wp the correct size for the face picked'): new seed_min_bounds_from_face samples the picked face's edges in wp UV and sets the floor to face + 12.5% margins -- Creo's behavior, and the pane starts right-sized before anything is projected.
3. **Clines clipped to the border** (Doug: Creo doesn't display them beyond the pane edge; ours ran to infinity -- they always had, via AIS_Line of infinite Geom_Line). Clines now draw as finite dashed edges clipped to border_bounds by a small module-level line/rect clipper; mathematically they remain infinite in the engine -- only the display is clipped. An angled cline that misses the pane isn't drawn (angled clines don't constrain the fit; noted). AIS_Line retired from draw_wp.
4. **Delete-all tools**: delAllConstr (clines+ccircs+carcs+csegs) and delAllGeom, with construction/geometry toolbar buttons (icons/del_constr.gif, del_geom.gif -- text-only until Doug drops icons). Unblocks his shrink test and checks two items off the 2D-sketching list.
5. **The label hunt continues**: still invisible with no exception -- a diagnostic print now confirms display + world position each draw_wp. If Doug's terminal shows the print while the screen shows nothing, AIS_TextLabel renders-but-invisibly here and the fallback is drawing '/wN' as stroke geometry (always works).

### Lesson for future development

**An auto-fit without a floor treats 'a point of content' as 'a tiny sketch'** -- the spec said grow and shrink with margins, and the degenerate case (content with near-zero extent) needed the unstated third rule every real implementation of the spec must contain: never smaller than the pane's reason to exist.

## Session 63 (cont'd): the invisible label was a Python scoping bug -- one terminal line solved it

Doug's diagnostic print paid off instantly: 'cannot access local variable gp_Pnt where it is not associated with a value.' The cseg display block's function-LOCAL 'from OCP.gp import gp_Pnt' made gp_Pnt a local variable for ALL of draw_wp (Python binds names function-wide), unbinding it for the label and clipped-cline blocks that execute EARLIER in the function. The label never displayed once in any prior build -- the earlier 'no name' reports were all this. Fix: gp_Pnt imported at module level, the local import removed. Clines drawn on a fresh wp would have hit the identical error.

### Lesson for future development

**A function-local import is a function-WIDE name binding** -- convenient inside one guarded block, it silently shadows the name for every other block in the function, including ones that run first. Local imports belong in functions that use the name in exactly one place, or the name belongs at module level.

## Session 63 (cont'd): scoping bug round 2 -- Quantity_NOC_BLACK, and an AST sweep says that's the last

Same disease, next victim: the bold-black geometry block's local 'from OCP.Quantity import (..., Quantity_NOC_BLACK)' shadowed the module-level name function-wide, unbinding it for the label. Removed (module-level import serves). An AST sweep of draw_wp then verified NO remaining local imports shadow module-level names -- the aliased (_Mk*) and label-block-only imports are safe. The whack-a-mole is over by proof, not by hope.

## Session 63 (cont'd): the label lies down on the plane -- stroke geometry replaces AIS_TextLabel

The scoping fixes made the AIS_TextLabel finally appear -- and immediately revealed it renders as SCREEN text: horizontal regardless of view, constant pixel size regardless of zoom. Doug wants Creo's behavior: the label square with the wp and zooming with the model. Solution: '/wN' is now drawn as STROKE GEOMETRY -- a small stick font (/, w, p, digits) in UV coordinates transformed onto the plane, one compound of edges, black, non-pickable, height 5% of the pane's smaller dimension (clamped 2.5-12mm). In-plane by construction, zooms by construction, cannot fail to render. AIS_TextLabel retired from draw_wp; the diagnostic print removed with it.

### Lesson for future development

**When a widget's rendering model fights the requirement, geometry IS the rendering model** -- screen-space text has no concept of 'lying on a plane'; twelve stick glyphs do exactly what geometry does, which is exactly what was asked. CAD has drawn its own letters since pen plotters for this reason.

## Session 63 (cont'd): the pick barrier was the border itself -- deactivated, outlined; origin clines restored

Doug's face-pick trouble diagnosed by his own observation: hovering 'through' the wp toward a part face, highlighting flickered, and sometimes 'a rectangular outline of what looks like the inside edge of a border' appeared instead. That outline WAS the border's selection highlight -- the translucent pane is an AIS face that was never Deactivated, so it competed in face-selection mode with the part face behind it (and in every other selection mode, silently, since the original port). Projection's pick-a-face-through-the-pane workflow is simply the first that made the competition visible. FIX: the pane is scenery, not an entity -- Deactivated on display, like every engine glyph.

Answering Doug's question directly: the border has 'existed' the whole time AS the translucent pane (it is what shrank in the tiny-wp bug); what never existed was a distinct OUTLINE. Now it does: a thin black non-pickable rectangle at the pane edge (CoCreate-style), so the pane reads as a bordered object against any background.

Also: **creation-time H&V origin clines RESTORED by Doug's preference** -- safe now because the min_bounds floor removed the original reason for retiring them (point-like content no longer collapses the pane), and they display clipped to the border like all clines.

(Terminal note: the repeated 'QWidgetWindow must be a top level window' lines are a harmless Qt dock-widget warning, and the repeated 'AIS_ViewCube added' lines are redraw()'s RemoveAll+re-add cycle -- noisy but correct.)

### Lesson for future development

**Every displayed object is a selection participant unless told otherwise** -- the pane competed in every pick since the original port, masked because nothing needed to pick THROUGH it until project-face. Display-only objects (panes, glyphs, previews, labels) must be Deactivated at display time as a discipline, not case by case after each new workflow exposes one.

## Session 63 (cont'd): the pick barrier's REAL mechanism -- global mode activation re-armed the pane; the never-pick registry ends it

Doug's refined symptom ('dead-normal to the face it NEVER highlights; oblique sometimes works') exposed why the previous Deactivate didn't cure it: koda_viewport's _set_selection_mode uses Context.Activate(mode) with NO object argument -- the GLOBAL overload -- re-arming EVERY displayed object for the new mode, including individually-deactivated scenery. Every tool start (SetSelectionModeFace at projectFaceEdges entry) re-activated the pane; dead-normal the coplanar pane then won the pick tie consistently, oblique the sensitivity regions let the part face through intermittently.

FIX -- the never-pick registry, enforced at the source: the viewport display keeps never_pick; add_never_pick(ais) deactivates AND registers; _set_selection_mode (all modes incl. Neutral) ends with _redeactivate_never_pick(). Registered: wp pane, border outline, corner label (mainwindow, with unregistration in the erase-before-redraw preamble), the snap hover marker, and all tool previews. Scenery is now structurally unpickable across every mode change.

Also, answering Doug's gestalt complaint ('not seeing what looks like the CoCreate wp -- greenish border, transparent interior'): the pane interior goes from 0.8 to 0.92 transparency (barely-there), and the outline is now teal-green width 2.0 (was thin black) -- the fine green edge over a whisper of fill. Stroke label retained (it is non-pickable edges and was never the blocker; no need to revert to AIS_TextLabel).

### Lesson for future development

**A deactivation that can be globally re-activated is a suggestion, not a policy** -- the fix that 'worked' lasted exactly until the next tool start, because mode changes re-arm everything. Policies about selection must live where modes are SET (the registry consulted by _set_selection_mode), not where objects are displayed. Doug's precise symptom report (normal-view-always vs oblique-sometimes) was the differential that separated 'not deactivated' from 'deactivated then re-activated'.

## Session 63 (cont'd): pick-barrier fix CONFIRMED by Doug

Dead-normal face picking through the workplane works. The never-pick registry closes the selection-mode saga. Workplane appearance-and-behavior clump effectively complete pending Doug's final gestalt verdict.

## Session 63 (cont'd): the MILL/PULL DIALOG -- Doug's banked Creo spec, built lean, with multi-profile

Doug greenlit the combined dialog. Built to the three-field spec from his Creo Pull screenshot, on the Position dialog's modeless pattern:

- **mill_pull_dialog.py** (new): Operation (Remove material (Mill) / Add material (Pull)), Direction (+W / -W), Distance (mm); Apply + Done; single-instance launcher (raised if already open); active-part label from label_dict; every failure mode reports (no part, no wp, non-numeric or non-positive distance, profile problems by name, boolean failures). One ergonomic touch: Direction DEFAULTS with the operation (Mill -> -W into the part, Pull -> +W outward) until the user touches it themselves.
- **Transaction policy, deliberately OPPOSITE to Position's**: each Apply is a COMPLETE operation, so each Apply is its own undo transaction -- Ctrl+Z peels back one mill or pull at a time. (Position's session is one logical placement; a mill and a pull are not.)
- **MULTI-PROFILE lands with it** -- wp.make_faces() in workplane.py: chains edgeList into closed loops by endpoint adjacency (reliable because engine input guarantees coincident endpoints), classifies containment via UV ray-cast, builds one face per even-depth OUTER loop with its directly-contained loops as HOLES (nesting by parity, so island-in-hole works). A plate outline plus six hole circles is ONE Apply. Open chains and construction failures return named errors, surfaced verbatim in the dialog. Multiple disjoint outers: prisms fused into one tool, one boolean against the part.
- **Menu**: 'Mill / Pull...' replaces the separate Mill and Pull items under Modify Active Part; legacy mill()/pull() remain in code, unwired.
- This closes THREE to-do items at once: the combined dialog, on-the-fly direction choice, and multiple profiles (inner & outer wires).

**Doug's test**: active part + wp on its face -> sketch an outline with a couple of circles inside -> Mill / Pull... -> Remove, -W, depth -> Apply: pocket with islands... actually: outline+holes = pocket leaving bosses at the circles. Then Add/+W on another profile. Ctrl+Z after two Applies must undo them ONE at a time. And the plate-with-holes case: outline + hole circles, one Apply, holes present in the result.

### Lesson for future development

**Transaction scope is a property of the OPERATION's meaning, not of the dialog pattern** -- the same modeless-dialog skeleton carries Position's one-transaction-per-session and Mill/Pull's one-transaction-per-Apply, because a placement is one thing built from many nudges while each mill IS the thing. Reusing the interaction pattern without re-deriving the undo semantics would have been the subtle mistake.

## Session 63 (cont'd): dialog import fix -- dm lives in mainwindow, not docmodel

First launch traceback: the dialog imported dm from docmodel, but the shared DocModel instance is created in mainwindow (module-global there; kodacad itself does 'from mainwindow import MainWindow, dm'). Corrected to the same pattern; safe because the dialog is imported at menu-build time, well after mainwindow is in sys.modules.

## Session 63 (cont'd): Mill/Pull first-run fixes -- the Wire_s downcast, and units honesty

Doug's first Apply (plate_1, rectangle + 3 circles, Remove -W 10) hit the pybind strictness family again: TopoDS_Wire.Reversed() returns generic TopoDS_Shape, and MakeFace.Add demands the downcast Wire -- TopoDS.Wire_s() applied, same idiom as the projection Edge_s fix. And his units reminder honored: the math was already unit-correct (entered value * win.unitscale), but the label hardcoded 'mm' -- the Distance label and the success message now follow win.units, refreshed at every Apply since the modeless dialog can outlive a unit switch.

### Lesson for future development

**Every OCCT method returning a topological shape returns the BASE class -- downcast at every such call site, not just the ones that have bitten** -- Reversed(), Current(), SelectedShape(), Value() have now each claimed a session's minutes; the _s-downcast is not an occasional fix but the standing calling convention of this binding.

## Session 63 (cont'd): Mill/Pull confirmed working; 'Done' renamed 'Close'

Doug: 'That works very well' -- then asked what Apply is for, revealing a naming smell: 'Done' implied commitment when it only closes. Semantics clarified and one word fixed: Apply PERFORMS the operation and keeps the dialog open for chaining (mill, adjust, pull, apply again); Ctrl+Z undoes one Apply at a time (the deliberate per-Apply transaction policy answering 'what if you don't like it'); the closing button now says Close, and the success message teaches the loop ('Apply again (Ctrl+Z undoes), or Close').

## Session 63 (cont'd): Mill/Pull restyled to the Position dialog's conventions -- one dialect, not two

Doug, with both dialogs side by side: they should share one look. Restyled to Position's conventions exactly: header = caption line ('Modifying part:') + BOLD full-path breadcrumb via dm.get_full_path_name (same as Position's 'Moving part / assembly:'); buttons = ONE '\u2705 Done' (the green-check convention), Apply RETIRED at Doug's direction since it exists nowhere else in the project. Done now validates, performs the operation (still one undo transaction), and closes on success -- validation problems keep the dialog open with the message; another operation is a menu reopen; Ctrl+Z semantics unchanged.

### Lesson for future development

**Dialog conventions are a dialect -- the second dialog either speaks it or teaches the user two languages** -- Apply-and-stay was defensible in isolation and wrong in context; the user seeing both windows at once is the test no single-dialog review performs. Doug's screenshot WAS that review.

## Session 63 (cont'd): multi-profile extrude -- create-new-part joins Mill/Pull on make_faces

Doug hit 'Unable to make wire.' extruding a multi-loop sketch into a NEW part: extrude() still used the legacy single-wire makeWire(). Swapped to the same wp.make_faces() the Mill/Pull dialog uses -- outer-with-holes faces, disjoint outers prismed and fused into one part, profile problems reported by name in the status bar instead of a bare print. makeWire() itself now has no remaining callers in the create/modify paths (legacy mill()/pull() only); candidate for retirement in a cleanup pass.

### Lesson for future development

**When a capability lands, sweep for every sibling of the code it replaces** -- multi-profile shipped in the dialog while the older extrude path kept the single-wire limitation one menu away; the user's very next workflow found the seam. The 'Unable to make wire.' bare print was also a pre-tripwire-era guard: replaced with a named status-bar report.

## Session 63 (cont'd): THE 2-COLUMN 2D TOOL PANEL -- Doug's layout PDF, phase 1

Doug's icon-folder listings decoded the layout completely (his PDF page-1 top-left mystery = noop.gif, Pyurcad's end-operation button; page-1 rows end ccirc/cc3p/cccirc; page-2's oval = slot.gif). Phase-1 build:

- **The panel**: the two QToolBars replaced by one QGridLayout of 2-column QToolButtons hosted inside wcToolBar (wgToolBar hidden), Doug's exact top-to-bottom order, QFrame.HLine separator bars, deletes quarantined at the bottom -- the accident-avoidance requirement. Missing icon -> text fallback; noop.gif needs copying from Pyurcad's icons.
- **Two new tools implemented live**: cc3p (construction circle through 3 catches, cr_from_3p math, live circle preview through the first 2 picks + cursor, collinear picks decline politely, seamless chaining) and poly (POLYLINE -- each pick chains a wp.line from the previous point, rubber-band from the pen position, middle-click ends the chain).
- **Live buttons (22)**: End Operation, H+V/H/V/2pt/angled/lin-bisector clines, ccirc, cc3p, both projections, line, poly, rect, circle, both arcs, all four deletes.
- **Disabled with '(not yet implemented)' tooltips (8)**: refang, angular bisector, parallel (the designed gesture-input first customer), perpendicular, tangent x2, concentric circle, slot, 2D fillet -- the phase-2 build list, each enabling as it lands.

### Lesson for future development

**An 'ls' is worth a thousand icon descriptions** -- two directory listings resolved every ambiguity a page of careful PDF-squinting could not, because filenames carry the original author's intent verbatim. When a spec references assets, ask for the asset LIST before interpreting the pictures.

## Session 63 (cont'd): toolbar review round 1 -- delCl reborn as an engine entity pick; everything goes bright yellow

Doug's toolbar review: clean sweep except Delete Construction Element. Two findings inside that one bug: the traceback line was an old mangled edit, but the tool was a KNOWN TODO since the original port (its own docstring: AIS_Line identification 'haven't figured out how to get') -- it never worked; the toolbar gave it its first real button. REWRITTEN as an engine ENTITY PICK: the click resolves the nearest construction entity by curve distance (cline perpendicular distance, cseg segment distance, ccirc/carc rim distance with angular containment), deletes it from the wp's own data, redraws. No OCCT selection involved -- which closes BOTH c/g filter items from the to-do list structurally: delCl searches only construction data and delEl only edgeList, so cross-type accidents are impossible rather than filtered.

Also per Doug: the catch square (normal mode) and all rubber bands go BRIGHT YELLOW (1,1,0) -- the orange was too subtle on this canvas. Center-mode cyan retained as the mode signal.

**Phase 2 spec received**: Doug walked Pyurcad's parallel-cline flow with its exact status messages ('Pick a straight element or enter an offset distance' -> 'Pick a straight element to be parallel to' -> 'Pick on (+) side of line' -- the gesture pick, arriving at last) and wants all eight greyed tools to work IDENTICALLY, messages included. Pyurcad's m2d.py requested for verbatim porting.

### Lesson for future development

**Some bugs are best dissolved, not fixed** -- the AIS-identification problem delCl carried for its whole life had no good solution in that paradigm; the engine's entity resolution makes the question 'which AIS did I click' simply never arise. When a rewrite has been circling anyway, a stubborn old bug is often pointing at the paradigm, not at a missing fix.

## Session 63 (cont'd): PHASE 2 COMPLETE -- seven Pyurcad tools ported verbatim; the gesture pick arrives

Doug uploaded pyurcad.py (single-file app; there is no m2d module -- Kodacad's m2d descends from it). Recon jackpot: EVERY needed math helper already lived in workplane.py from the original port (para_line/para_lines, perp_line, ang_bisector, line_tan_to_circ, line_tan_to_2circs, extendline, find_common_pt, find_fillet_pts) -- only the tool FLOWS were missing. All seven ported with Doug's required VERBATIM status messages, adapted to the engine's input classes (entity picks and side picks = gestures; geometry-defining points = catches):

- **clinePara** -- both Pyurcad modes: typed offset + straight-element pick + 'Pick on (+) side of line' (THE GESTURE PICK, the design doc's first customer, finally cashed) / element + through-point (catch). Repeats with the same offset like Pyurcad.
- **clinePerp** -- element gesture + point catch -> perp_line.
- **clineAngBisec** -- optional factor (default .5) + three catches -> ang_bisector.
- **clineTan1** -- circle entity gesture + point catch -> BOTH tangent clines; inside-the-circle picks decline politely.
- **clineTan2** -- two circle gestures -> external tangent cline.
- **cccirc** -- circle entity + relative radius (typed, r0+delta) OR point on the new circle; non-positive results decline.
- **slot** -- two catches + width -> Pyurcad's exact construction (perp/para lines, extendline tips, two arc3p ends, two side lines) producing a proper obround PROFILE.
- **fillet2d** -- radius + a CATCH on the corner (the shared endpoint -- the engine makes 'pick the corner' literally a catch); finds the two meeting line edges, trims them (IsSame identity removal), inserts the tangent arc with Pyurcad's own ordering logic; oversized radii decline; repeats at the same radius.
Entity resolution via two new helpers (_nearest_straight over clines/csegs/geometry lines; _nearest_circle_ent over ccircs/carcs/geometry circles). clineRefAng RETIRED: no such tool exists in Pyurcad either (icon only) -- button stays greyed with an annotation, pending Doug.

All seven toolbar buttons lit. The 2D toolset is now Pyurcad-complete minus split/join/move (Doug's exclusions) and refang (never existed).

### Lesson for future development

**Port the flows, inherit the brains** -- the original workplane.py port carried every geometry function these tools need, sight unseen, years early; phase 2 was pure state-machine transcription with message fidelity. When migrating an app family, porting the MATH LIBRARY completely -- even unused parts -- is cheap insurance that pays off the day the tools follow.

## Session 63 (cont'd): the Pyurcad way, round 2 -- direction picks and construction rubber

Doug's angular-bisector walkthrough exposed two gaps in the phase-2 ports, both now fixed:

1. **'Click on the base line' was impossible** -- those picks were ported as CATCHES, and mid-line has no catch (on-curve was removed from the default deliberately). Their true input class is the DIRECTION PICK: gesture uv PROJECTED onto the nearest straight element -- clicking anywhere along the line yields an exact on-line point (more precise than Pyurcad's raw click, same feel); no element nearby falls back to raw uv. New helper _direction_pt; abcl's base-line and second-line picks use it (the vertex stays a catch -- it is a precision point). The input taxonomy gains its third named class: CATCH (defines coordinates), GESTURE (chooses alternatives), DIRECTION (indicates an element/heading, projected).
2. **Construction rubber is NOT yellow** (Doug's design rule, now on record): the proposed cline is DASHED MAGENTA, indistinguishable from the final cline -- it previews exactly what will exist. Yellow is geometry rubber ONLY. The generic preview mechanism gains a style ('geom' yellow solid / 'constr' dashed magenta via the cline aspect), and four tools gain live construction rubber: abcl (the hypothetical bisector chasing the cursor after the 2nd point, honoring the factor), parcl through-point mode (proposed parallel), perpcl (proposed perpendicular), cccirc (proposed concentric circle) -- each clipped to the border like every real cline, each restarting for seamless chaining. (Upgrading the OLDER cline tools -- 2pts, angled, bisector-linear -- to constr rubber is a noted polish item.)

Doug also confirmed arc3p still works and the yellow geometry rubber is liked.

### Lesson for future development

**A user walkthrough of ONE tool can recalibrate a whole port** -- the abcl narration surfaced a missing input class and an unwritten color rule that apply to every construction tool at once; porting messages verbatim was necessary but not sufficient, because the INTERACTION conventions (what a click means, what rubber looks like) were the deeper spec living only in Doug's hands.

## Session 63 (cont'd): FULL RIGOR -- the base cline family rebuilt to Pyurcad flows; clrefang found and built; every toolbar button lit

Doug confirmed the angular bisector and mandated the same rigor everywhere; pyurcad.py delivered. clrefang EXISTED at line 568 -- the earlier grep was too literal ('refangcl' vs 'clrefang'); Doug's insistence found it.

Rebuilt to verbatim Pyurcad flows (messages, typed-value modes, factor prompts) with construction rubber where Pyurcad had it:
- **hcl/vcl**: 'Pick a pt or enter a value' -- typed value = y (H) or x (V); magenta rubber cline follows the cursor.
- **hvcl**: 'Pick a pt or enter coords x,y' (two typed floats accepted).
- **cl2p**: coords-entry mode on both points; rubber cline through the first point toward the cursor.
- **acl**: point then '2nd point or enter angle in degrees'; both modes; rubber.
- **clrefang** (NEW): point for the new line (catch) -> offset angle -> two DIRECTION picks on the reference line -> angled_cline at baseangle+offset. Verbatim prompts.
- **lbcl**: gains the bisector FACTOR ('Enter bisector factor (Default=.5) or specify first point'), Doug's request, plus rubber (factor-weighted perpendicular bisector chasing the cursor).
- **cc3p** messages verbatim ('Pick first/second/third point on circle').
- Pyurcad's shift_key_advice rendered as Kodacad's own: ' (Use Ctrl+Shift to select center of element)', appended exactly where Pyurcad appended its version.
Helpers angled_cline / p2p_angle / midpoint: already in workplane.py, as ever.

**Every toolbar button is now LIT.** The 2D toolset is Pyurcad-complete minus Doug's deliberate exclusions (split/join/move family).

### Lesson for future development

**'You should find what you need in the file' outranks a failed grep** -- the tool existed under a name the search didn't guess; when the user asserts the source contains something, the correct response is a broader search, not a conclusion. One listing of method names settled everything a targeted grep had gotten wrong.

## Session 63 (cont'd): typed values and the preview crash -- focus and idempotence

Doug's report (H/V typed values dead; abcl misbehaving with '[preview] disabled after error: NoneType object is not callable') diagnosed to two independent mechanism bugs:

1. **Keyboard focus**: tool ENTRIES never set lineEdit focus (only per-pick collectors did, a habit from the click-first old flows) -- so clicking a toolbar button left focus on the canvas and typed values never reached the lineEdit at all; Enter with nothing registered quietly popped the stack back. Pyurcad's tkinter bound keys globally; Qt needs the handoff. Fix: every tool entry (all of them, swept mechanically) hands focus to the lineEdit on start.
2. **Preview duplication + None passthrough**: starting tool B while tool A's preview awaited its LAZY self-cleanup left _preview_move registered twice sharing one state; after End Operation the first copy's cleanup set owner/builder to None mid-sweep and the second copy then passed the owner check as None==None and called the None builder. Fixes: _preview_start begins with _preview_stop (single registration, idempotent); _preview_move hard-guards builder-None and registeredCallback-None before the owner check; the viewport iterates a COPY of the move-callback list (callbacks unregister themselves mid-sweep).

### Lesson for future development

**Lazy cleanup plus eager restart equals duplication** -- the preview's self-clean-on-next-move was elegant for ONE consumer and a race for two; the moment a second start could precede the first's lazy stop, idempotent start became mandatory. And the focus bug: input plumbing inherited from a click-first era fails silently exactly when a NEW input mode (typed-first) arrives -- silent keystroke loss deserves the same suspicion as a silent except.

## Session 63 (cont'd): typed coords unified with catches; construction AIS becomes scenery

Doug's second toolbar pass found two RECURRING mechanisms, both fixed:

1. **Typed 'x,y' went to xyPtStack and was ignored** -- processLineEdit parses comma text into a POINT, but the collectors only checked floatStack (the H+V cross by typed coords failed outright). New _take_pt intake unifies them: typed coords ARE a clicked catch. Repaired H+V and quietly delivered the coords-entry modes Pyurcad's own messages promise ('or enter coords') on 2-points, angled, and both bisectors -- plus single-value entry still routing to floatStack for H/V values, angles, and factors.
2. **The clicked line 'disappearing' until operation end was OCCT SELECTION HIGHLIGHT** -- clines remained selectable AIS; clicking one during a direction pick selected it, and the selected-state presentation of a dashed magenta edge effectively blanks it until the selection clears ('comes back at the end'). Since delCl went engine-side, NOTHING needs construction AIS selectable -- so clines, ccircs, carcs, and csegs now join the never-pick registry at display (geometry edges stay pickable for delEl). No selection, no highlight, no vanish; gesture clicks still arrive as coordinates.

Confirmed working meanwhile: H/V typed values, angular bisector end-to-end, linear bisector ('works great'), angled cline, parallel line-first mode.

### Lesson for future development

**When a display object no longer has a selection consumer, deactivate it -- leftover selectability is not neutral** -- the construction lines' pickability was harmless while delCl needed it and became a visual saboteur the day it didn't; the vanishing-line mystery was selection feedback with nobody listening. Input unification's lesson is older still: two entry paths for 'a point' (typed vs clicked) must converge into ONE intake or every collector re-implements half of it wrong.

## Session 63 (cont'd): the two niggles -- focus follows every pick; the pick-marker answers 'will this click work?'

1. **Focus**: subsequent-step typed values required 'waking' the lineEdit by clicking it (Doug's Angled-cline example: point first, then the angle). Fix at the shared intake: every successful catch hands focus to the lineEdit -- one line, every tool inherits.
2. **Pre-click affordance for entity/direction picks** (Doug's design question, answered with the app's own vocabulary): the CATCH SQUARE now appears ON the candidate entity while awaiting an entity/direction pick, at the exact point the click would resolve to -- sliding along the line, riding the circle rim -- and VALIDITY-FILTERED: in the angular bisector, only lines passing through the chosen vertex earn a square; clutter lines earn nothing. The complete interaction grammar is two symbols: SQUARE = a point will be taken here; MAGENTA RUBBER = the result will look like this. Wired everywhere the pattern applies: abcl (with through-vertex validation), parcl (baseline await -- and a bonus: in offset mode the SIDE-RESOLVED proposal shows as rubber, answering the '(+) side' question before the click), perpcl, cltan1/cltan2 (rim markers), cccirc, clrefang (both reference picks), and delCl (the square marks the doomed entity). Mechanism: preview builders may return (shape, style) -- the marker rides the existing preview machinery with a style switch, no new display plumbing.

### Lesson for future development

**The best affordance is the one the user already knows** -- the catch square's meaning ('your click lands here') needed zero explanation when extended to entity picks; a new glyph or highlight scheme would have needed teaching AND theming. Doug's instinct to fear complexity was the right instinct pointed at the right risk -- the answer was spending existing vocabulary, not minting more.

## Session 63 (cont'd): the glyph goes away, and line 2 gets marker + EXACT rubber together

Doug's precision review of the marker behavior, both points landed:

1. **Stale glyph**: the preview mechanism was built for rubber (which always has a shape once armed) and simply returned on builder-None, leaving the last marker frozen when the cursor left catch distance. The mechanism now ERASES on empty results -- the glyph vanishes the moment no valid candidate is under the cursor.
2. **The 2nd bisector line shows the marker AND the proposal snaps exact**: the preview mechanism now accepts a LIST of (shape, style) pairs -- multiple shapes in multiple styles at once, reusing AIS objects when the shape count and styles are stable (no flicker) and rebuilding on transitions. The abcl builder's 2nd-line step resolves the candidate under the cursor with the SAME through-vertex validator as step 1; when valid, it returns the yellow marker at the projected point PLUS the magenta proposal computed FROM that projected point -- the rubber snaps from 'approximately right' to exactly the bisector that will be created. The commit path uses the identical validator and projection (_direction_pt gained a validator parameter), so reassurance and result cannot disagree.

### Lesson for future development

**A preview must be computed from the same inputs as the commit, or it is a rumor** -- the 'approximately right' rubber used raw cursor uv while the commit would project; unifying candidate resolution, validation, and projection between glyph, rubber, and commit is what turns reassurance into a guarantee. And display mechanisms sized for their first customer (single always-present rubber) need revisiting when the second customer (intermittent markers) has a different lifecycle -- erase-on-absent was not optional.

## Session 63 (cont'd): fourth workplane creation mode -- Point & Direction

Doug requested a 4th Workplane-menu entry: click a point (origin), click a face (+W), click another face (+U). Built as wpByPtDir/wpByPtDirC alongside the existing three, on the SAME pattern as wpBy3Pts (finish-when-stacks-full / else-arm-and-return) and reusing WorkPlane's existing ax3= constructor path unchanged -- only the INPUTS differ (a picked point instead of point-to-point vectors; face normals via the existing face_normal() helper instead of point directions). The one novelty: MIXED selection modes across three sequential picks (vertex, then face, then face) -- the callback itself calls SetSelectionModeFace() after step 1, since Kodacad's selection mode is global-per-tool rather than per-step. clearAllStacks (already part of clearCallback) resets both ptStack and faceStack for the next use, unchanged.

### Lesson for future development

**A new creation mode is cheap when the constructor already accepts its natural inputs** -- WorkPlane's ax3= branch existed for wpBy3Pts and took origin/wDir/uDir directly; Point & Direction needed zero WorkPlane changes, just a different collector assembling the same three arguments from different picks.

## Session 63 (cont'd): Ctrl+Shift extended to 3D -- center of a circular edge

Doug's request: the 2D center-catch convention (Ctrl+Shift) should also work on 3D circular edges, motivated by the new Point & Direction workplane mode (but benefiting every vertex-mode tool: wpBy3Pts, wpByPtDir, and Create 3D's revolve axis picker).

Mechanism, kept structurally close to the 2D convention (same modifier, same 'centers behind a held key' philosophy):

- **SetSelectionModeVertex now ALSO activates edge selection concurrently** (OCCT supports multiple simultaneously-active modes) -- a new _vertex_center_pick_active flag distinguishes this from a tool that wants edges directly (SetSelectionModeEdge, unaffected).
- **_on_click resolves the pick** via a new _resolve_vertex_or_center: a real vertex passes through unchanged; a circular edge becomes a SYNTHESIZED VERTEX at its center (BRepAdaptor_Curve -> GeomAbs_Circle -> Circle().Location(), wrapped as a real TopoDS_Vertex via BRepBuilderAPI_MakeVertex) -- but ONLY while Ctrl+Shift is held, mirroring the 2D modifier exactly. Without the modifier, an edge hit in vertex mode is a NON-PICK (matches plain vertex-only behavior, unchanged for anyone not using the new gesture). A non-circular edge is also a non-pick.
- Because the result is a genuine TopoDS_Vertex, every existing vertex-mode CONSUMER (wpBy3PtsC, wpByPtDirC, revolveC) needs ZERO changes -- BRep_Tool.Pnt_s(vrtx) on a synthesized vertex returns the circle's center exactly as it would a real one.

### Lesson for future development

**A convention introduced for one domain (2D center-catch) is often the RIGHT convention for the sibling domain (3D edge picks) with no new design needed** -- the modifier, the philosophy ('precision points hide behind a deliberate key so casual clicks stay safe'), and even the visual vocabulary all transferred unchanged; only the OCCT plumbing (concurrent selection modes, a synthesized vertex) differed. Reusing a working interaction pattern beats inventing a parallel one.

# Session 64: 3D Ctrl+Shift center-catch, and a logging correction

**Numbering note**: everything since the transcript summary got stamped 'Session 63' because that label was inherited from the compacted-conversation summary and I kept defaulting to it rather than incrementing per work session -- accurate (it genuinely was one continuous session) but useless as a finding aid once a huge amount of work piled up under one tag. Numbering increments properly from here.

## The 3D Ctrl+Shift extension -- two bugs, both found via Doug's reports

The prior attempt (logged under 'Session 63') had two real bugs:

1. **The flag lived on the wrong object.** SetSelectionModeVertex is a method of DisplayShim; _on_click is a method of the SEPARATE KodaViewport class. Setting `self._vertex_center_pick_active = True` inside the DisplayShim method set it on the DisplayShim instance -- _on_click's own `self` (KodaViewport) never saw it, so the resolve-or-discard logic never engaged and every edge hit (now reachable because vertex mode concurrently activates edges) sailed straight through to consumers as a raw Edge. Doug's traceback (TopoDS.Vertex_s on an Edge, inside wpBy3PtsC) was the exact fingerprint of this. FIX: DisplayShim's mode setters now reach through to `self._viewport._vertex_center_pick_active` -- the object _on_click actually reads.
2. **No hover reassurance existed at all** -- the 2D engine's cyan center-mode square has no automatic 3D analog; OCCT's native prehighlight would show on the EDGE itself (if anything), not at its center. Built a genuine equivalent: _center_pick_hover, a permanently-registered move callback (self-gating on the mode flag and the Ctrl+Shift check, so it's a no-op the rest of the time) that hover-detects via context.MoveTo + DetectedShape, and _show_center_marker, an AIS_Point styled as a cyan plus-marker (Aspect_TOM_PLUS) at the circle's center, reusing the never_pick registry so it's never itself pickable. Same cyan (0.0, 0.85, 0.9) as the 2D convention. A shared _edge_circle_center helper keeps the hover marker and the click resolver agreeing on exactly what counts as a valid candidate (DRY -- also fixes a bug where the click resolver still checked shape type as Edge itself instead of delegating).

### Lesson for future development

**When two classes cooperate through a shared reference (DisplayShim holding `_viewport`), a bare `self` inside a method is a landmine** -- it silently binds to whichever class the method is DEFINED on, not the class the behavior is CONCEPTUALLY about. The fix pattern (reach through the held reference explicitly) is worth a standing habit: any time a shim/wrapper class sets state meant for its owner, name the owner explicitly rather than trusting self.

## Session 65: selection-sync fix -- SetOwner/GetOwner replaces the fragile shape-identity scan

Context: an attempt to make redraw-on-delete/undo/redo incremental (avoiding a full RemoveAll()+rebuild-everything on every operation) surfaced a genuinely separate, PRE-EXISTING bug during real large-model testing (Doug's ~30-part Diffy Module assembly, rich with shared instances -- mirrored/duplicated pulleys, washers, bolts). Doug's own diagnostic clicking isolated it precisely: most parts (e.g. 'plate') highlight tree-to-viewport but NOT viewport-to-tree; only a couple of parts had correct two-way sync. Per Doug's own plan -- roll back the redraw-performance work entirely (git reset --hard on his side; this session's mainwindow.py was manually reverted to match, confirmed by grep showing zero remaining traces of that work), fix THIS bug in isolation, test it alone, THEN resume the redraw-performance effort separately.

**Root cause, found by reading the actual reverse-lookup code**: `_uid_for_ais()`'s own docstring stated the assumption plainly -- "each part's AIS_Shape wraps a distinct base shape" -- and matched a clicked AIS object to its uid by SCANNING every displayed part and comparing shape identity (`ais.Shape().IsSame(target)`). The instant two parts share an underlying TopoDS_Shape (which shared-instance assemblies do constantly), the scan returns whichever uid happens to iterate first in `ais_shape_dict` -- silently wrong, not merely slow. Tree-to-viewport highlighting uses a completely independent code path (`_highlight_viewport`, keyed directly by uid) and was never affected, which is exactly why the bug presented as one-way only.

**The fix**: `draw_shape()` now tags each AIS object with its own uid via `aisShape.SetOwner(uid)` at display time -- the AIS OBJECT is unique per occurrence even when the underlying geometry is shared, so this is unambiguous by construction. `_uid_for_ais()` reads `GetOwner()` first (O(1)) and only falls through to the old shape-scan as a safety net -- for two honest reasons: (1) this sandbox has no OCP install, so the exact binding behavior of `SetOwner(str)` accepting a plain Python string vs. requiring a Standard_Transient handle could NOT be verified directly, and this project has a real history of exactly this kind of pybind signature surprise (the `_s`-suffix statics, the `Reversed()`/`Wire_s` downcasts); (2) parts drawn by a long-running session before this fix shipped won't carry the tag yet. `draw_shape()`'s own `SetOwner()` call is wrapped in try/except with a one-time print, so a binding mismatch degrades to the OLD (imperfect but functional) behavior instead of crashing every part's display. `_uid_for_selected_shape` (the secondary fallback for bare sub-shape picks without an AIS object) was deliberately left untouched -- out of scope for a fix meant to stay small and isolated per Doug's plan; flagged here as a known-still-fragile secondary path if shared-instance sub-shape picking misbehaves later.

**Test plan**: reload the Diffy assembly, click several DUPLICATED parts (a mirrored pulley, a washer) in the viewport and confirm the CORRECT tree row highlights each time -- that's the case the old scan got wrong. If a `[draw_shape] SetOwner(uid) failed` message appears in the terminal, the binding didn't accept the plain string as hoped and the mechanism needs a different form of tag (a small follow-up, not a redesign) -- either way the app should not crash.

### Lesson for future development

**A rollback is sometimes the fastest path forward, not an admission of defeat** -- two features (redraw performance, selection sync) got tangled together purely by discovery order, and disentangling them by reverting to the last clean commit and re-applying only the isolated, well-understood fix was far more productive than continuing to debug two interacting unknowns at once. Doug's instinct to ask 'are we getting closer, or should we throw in the towel' was the right question at the right moment, and the right answer was neither -- it was to change the SHAPE of the effort, not abandon it.

## Session 65 (cont'd): Undo/Redo count on demand

Doug's small quality-of-life request: editUndo/editRedo's status-bar count flashes at the end of each step and vanishes before he can read it. Added 'Undo/Redo count' under Utility -- reads the same dm.doc.GetAvailableUndos()/Redos() editUndo/editRedo already use, shown via showMessage() with NO timeout (persists until something else replaces it, unlike the auto-clearing message that prompted the request).

## Session 65 (cont'd): redraw remedy, take two -- reapplied clean, on the solid selection-sync baseline

With Session 65's SetOwner fix committed and confirmed, and Doug's Diffy assembly reorganized (new sub-assembly, re-parented components) and independently verified in CAD Assistant as the test fixture, resumed the original goal: avoid a full RemoveAll()+rebuild-everything redraw() on every delete/undo/redo.

Reapplied the same design from the earlier (rolled-back) attempt, since the design itself was never the problem -- only its entanglement with the (now separately fixed) selection-sync bug muddied the diagnosis:

- **_incremental_reconcile(old_uids)**: caller snapshots the uid set before an operation that calls dm.parse_doc() (delete_component and undo/redo both do), diffs after. Removed uids: AIS Context.Remove()'d, dropped from ais_shape_dict and _display_prep_cache. New/changed uids (by the existing shape-identity cache check): draw_shape() called. Everything else: untouched, no AIS rebuild. hide_list pruning folded in FROM THE START this time (not as an afterthought) -- it's the same class of problem (state keyed by uid, unrefreshed when the uid space changes) and belongs in the same place.
- Wired into: workplane delete (simplest -- per-uid AIS objects already tracked in _wp_ais_reg, direct Context.Remove(), no diffing needed), part/assembly delete (snapshot before delete_component, reconcile after), undo/redo's _refresh_after_history (snapshot before parse_doc, reconcile after).
- **build_tree() bulk-update guard**: setUpdatesEnabled(False)/True around the rebuild loop, standard Qt practice, plus timing (prints only if a rebuild exceeds 0.5s) -- independent of the reconcile work, addresses the tree-specifically-lagging symptom from the earlier round.
- Diagnostics kept DELIBERATELY LIGHTER than the previous attempt: a single summary line (counts, not full uid lists) only when something was actually removed or pruned -- the earlier verbose per-uid printing was valuable for diagnosing the (now-resolved) selection-sync mystery but would just be noise now that the real bug is fixed.

Deliberately NOT touched (same scope discipline as before): the visibility-toggle and createSharedInstance full-redraw call sites.

### Lesson for future development

**Reverting to isolate a variable doesn't mean re-deriving from scratch** -- the incremental-redraw design was correct the first time; it only needed to be reapplied to a codebase where the CONFOUNDING variable (selection-sync) had already been fixed and confirmed independently. Keeping a clear mental (and written) record of a reverted design's reasoning made the second application faster and more confident than the first, not merely a repeat of the same work.

## Session 65 (cont'd): SetOwner fixed for real (the error message told us exactly what was needed); tree-delay narrowed with timing

Doug's terminal from the reorganized-model test delivered the concrete answer that guessing couldn't: 'SetOwner(): incompatible function arguments... Standard_Transient... Invoked with: AIS_Shape, str'. The defensive guard worked exactly as designed -- caught it, printed once, degraded to the old scan -- but now we know precisely what's needed instead of hoping. Fixed properly: draw_shape wraps the uid in TCollection_HAsciiString (a genuine Standard_Transient subclass built for exactly this) before calling SetOwner. _uid_for_ais's readback is layered defensively since the exact GetOwner() return behavior in THIS OCP binding still isn't verified: try direct .ToCString() first (in case pybind11 auto-downcasts the returned handle to its real runtime type), fall back to an explicit TCollection_HAsciiString.DownCast_s() (the same downcast idiom this project has needed for TopoDS shapes throughout its history) if that raises, and fall through to the old shape-scan if BOTH fail -- same graceful-degradation discipline as before, now backed by concrete information rather than a guess.

Also worth noting for the record: since SetOwner failed for EVERY part all session (the print only silences after the first failure; the SetOwner call itself was still attempted and still failed every time), the entire session was running on the old shape-identity scan throughout -- which likely explains the puzzling asymmetry Doug found between the two bearing blocks (one worked two-way, the sibling didn't) as an artifact of the scan's ambiguity rather than a second, separate bug. Worth confirming on retest now that the primary O(1) path should actually engage.

**The 12-second tree-update delay** (Doug's most important remaining report -- 'a user might not realize there's more stuff going on and start clicking'): confirmed NOT inside build_tree() itself (no [build_tree] timing line appeared, meaning under 0.5s). Diagnostics for THIS round had dropped the timing that would localize it further -- re-added: _incremental_reconcile now times itself as a whole AND times specifically the UpdateCurrentViewer()+canvas.update() repaint calls at its end. If the printed total is well under the observed 12s delay, that PROVES the time is spent after this function returns control to Qt, not inside it -- ruling out (rather than fixing) the current leading suspects with real data, the same discipline that resolved the selection-sync mystery. sync_treeview_to_active() was checked and ruled out as a likely cause (bounded 3-lookup cost, doesn't scale with tree size).

### Lesson for future development

**A binding error message is worth more than ten rounds of defensive guessing** -- 'unverified because OCP isn't installed in this sandbox' was honest but not the same as knowing; the moment the exact required type appeared in Doug's terminal, the fix stopped being speculative. When a defensive guard is in place specifically because a mechanism is unverified, the FIRST real failure it catches is not a setback -- it's the missing information arriving on schedule.

## Session 65 (cont'd): the 11-second delay is confirmed INSIDE _incremental_reconcile -- localizing further before guessing a fix

Doug's timing data is decisive: 11.27s total inside _incremental_reconcile, 0.00s of that in UpdateCurrentViewer()+canvas.update(). The delay is real, it's in this code, and it's not a Qt-event-loop-scheduling mystery -- ruling that theory out cleanly.

Leading hypothesis: the survivor loop's 'unchanged' check (cached[0].IsSame(dm.part_dict[uid]['shape'])) may be failing for most/all surviving parts after dm.parse_doc() rebuilds part_dict from scratch (confirmed by reading docmodel.py: part_dict is a FRESH dict every parse_doc() call, and each shape comes from a fresh shape_tool.GetShape_s(label) call) -- if IsSame() doesn't hold across those fresh fetches, every surviving part gets needlessly redrawn (full draw_shape() cost: tessellation-cache lookup, AIS_Shape construction, Display(), the new SetOwner() call) on every single delete/undo/redo, which would explain an ~11s delay on a ~30-part model matching the measured total closely. BUT: OCCT's XCAF/TNaming layer is specifically DESIGNED so GetShape() returns identity-stable shapes for unchanged labels (that's what makes IsSame()-based caching viable at all, in this codebase and generally) -- so this could NOT be confirmed by reading code alone, and guessing a 'fix' without knowing whether this is really the mechanism would repeat today's earlier mistake (two hypotheses already died to Doug's own diagnostic data this session).

Added, not fixed: per-loop timing (removed-loop vs survivor-loop vs repaint) AND a redrawn-vs-skipped COUNT with the list of redrawn uids printed if more than one -- Doug's next delete will show definitively whether the survivor loop is needlessly redrawing most of the model (confirming the IsSame() hypothesis) or whether the cost concentrates in just 1-2 parts (pointing somewhere else entirely, e.g. one specific complex part's tessellation path).

### Lesson for future development

**A subsystem 'designed to make X viable' is not the same as 'confirmed to make X viable in THIS codebase, on THIS data, after THIS many parse_doc() calls'** -- OCCT's TNaming shape-identity stability is real and well-documented, but this project has already found several places where its own USAGE of OCCT/XCAF deviated from the textbook case in ways that broke a textbook assumption (the SetOwner signature just being the latest). The instinct to verify with data before writing a fix, even against something that 'should' work by design, is earning its keep repeatedly this session.

## Session 65 (cont'd): the 11-second delay -- CONFIRMED CAUSE, FIXED with a provably-correct rule

Doug's data closed the question decisively: '55 redrawn, 0 skipped' on a delete that removed exactly ONE part -- the IsSame()-based 'unchanged' check was failing 100% of the time, not occasionally, despite OCCT's XCAF/TNaming layer being documented to keep shape identity stable for untouched labels. Whatever the exact reason (unconfirmed, and no longer needs to be -- possibly parse_doc()'s fresh shape_tool.GetShape_s() calls don't preserve identity the way TNaming theory suggests in this codebase's specific usage), the check was providing ZERO signal while still paying the full redraw cost for every surviving part on every delete/undo/redo -- explaining the measured 11+ second delays completely.

**Fix**: replaced shape-identity verification with pure SET MEMBERSHIP. A uid present in both old_uids and new_uids is a survivor and is now UNCONDITIONALLY skipped -- no IsSame() call, no cache lookup, nothing. Only genuinely NEW uids (in new_uids, not in old_uids) get drawn. This is PROVABLY correct for delete: delete_component can only remove entries, never modify a surviving sibling's geometry, so 'survivor = untouched' is a logical guarantee, not a heuristic.

**One known, deliberately accepted tradeoff, documented rather than hidden**: for undo/redo specifically, an operation that replaces a part's shape IN PLACE while keeping its uid (Mill/Pull's dm.replace_shape does exactly this) could leave stale geometry displayed after an undo/redo, since the uid survives in both sets and the new rule skips it unconditionally. This is a real, understood risk -- not an oversight -- and the fix if it bites in practice is small and targeted (Mill/Pull-family operations reporting their own touched uid explicitly to force a redraw), not a reason to keep paying the full-model cost for every ordinary delete, which is the FAR more common operation during normal modeling.

Doug's SetOwner question, also answered concretely: the delete's own '[delete] orphan check: ref_label users=0' output is direct evidence the two 'Bearing Block' parts do NOT share an OCAF reference/prototype -- if they did, deleting one should have left the shared prototype's user count at 1 (the surviving sibling still referencing it), not 0. They're most likely two independently-imported, geometrically-similar parts with a name collision, not a true XCAF shared-instance pair; the genuinely shared-instance content in this model is more likely the parts explicitly named with '(Mirror)' annotations. Separately confirmed: the SetOwner/TCollection_HAsciiString fix from earlier this session is working -- 'Bearing Block (1)' flipped from one-way to two-way highlighting specifically because THIS test run used the corrected code and it appears in the redrawn-uid list, getting tagged for the first time.

### Lesson for future development

**When a 'smart' check costs as much as the dumb version while providing none of its benefit, delete the smart check -- don't debug it** -- IsSame() was theoretically well-founded but empirically worthless here; the fix wasn't making it work, it was noticing that a PROVABLY correct, much simpler rule (survivor = untouched, guaranteed by what delete_component can and cannot do) existed and made the theoretically-elegant-but-broken check unnecessary. The one place the simpler rule has a real gap (in-place shape replacement under undo/redo) is now written down where the next person -- or the next AI -- will find it before rediscovering it the hard way.

# Session 66: the silent-crash bug -- Session 64's own fix reintroduced the bug it had just fixed

Doug found via git bisect that a silent crash (no terminal output at all) in the calculator's distance-between-two-points tool -- specifically when one point is found via Ctrl+Shift center-catch on a 2D construction circle -- started with the exact koda_viewport.py delivered for Session 64's 3D Ctrl+Shift center-catch feature. Correctly numbered sessions resume here per Doug's request, to stay correlated with his git commits going forward.

**Confirmed by reading the actual code, not guessed**: SetSelectionModeVertex's added edge-mode activation (for 3D circular-edge center-catch) was a SEPARATE Context.Activate(TopAbs_EDGE) call made AFTER _set_selection_mode(TopAbs_VERTEX) had already run _redeactivate_never_pick() and correctly deactivated all never_pick scenery (2D construction circles, clines, csegs, carcs, workplane panes) for the new mode. Context.Activate(mode) with no object argument is the GLOBAL overload -- documented in this very codebase's PICKING_ARCHITECTURE.md as the exact mechanism behind the ORIGINAL 'pick barrier' bug from earlier this session -- and that second, unguarded Activate() call silently re-armed every one of those scenery objects for edge selection, with nothing re-deactivating them afterward. Session 64 reintroduced, in the very act of fixing a DIFFERENT problem, the exact bug pattern it had already fixed once.

Consequence: the calculator's distPtPtC tool (and wpBy3Pts, wpByPtDir, revolveC -- anything using SetSelectionModeVertex) made 2D construction circles pickable as edges again. Ctrl+Shift-clicking near a construction circle's rim genuinely hit the circle's own AIS_Circle display object -- NOT the same kind of object as AIS_Shape, with no real TopoDS_Edge topology backing it -- which then flowed into _edge_circle_center's TopoDS.Edge_s()/BRepAdaptor_Curve() calls expecting real edge data. Operating on a shape without genuine backing topology is exactly the kind of operation that can crash at the C++ level rather than raise a catchable Python exception, matching 'no terminal output at all' precisely.

**Fix**: _set_selection_mode gained an extra_shape_type parameter -- BOTH activations (primary mode + the optional concurrent one) now happen inside this single method, with _redeactivate_never_pick() unconditionally LAST regardless of how many modes were activated. SetSelectionModeVertex no longer makes its own standalone Activate() call at all; it delegates through extra_shape_type. This makes the bug class structurally impossible to reintroduce -- no caller can add a second Activate() without going through the one method that always reapplies the safety net.

**Also added, honestly scoped as secondary**: an IsNull() guard in _edge_circle_center, cheap and genuinely crash-safe insurance since IsNull() is guaranteed not to fail even on a degenerate shape -- but explicitly NOT presented as the real fix, since a Python try/except cannot catch a native crash regardless of how many guards surround it. The real fix is preventing the malformed pick from reaching this code at all, which the _set_selection_mode change accomplishes upstream.

### Lesson for future development

**A documented bug pattern is not automatically remembered while writing NEW code that has the same shape** -- the never-pick registry's own doc comment names the exact mechanism ('Context.Activate(mode) with no object is GLOBAL') that this session's fix violated, in the same file, likely within the same sitting. Centralizing the unsafe operation (all Activate() calls funnel through _set_selection_mode) rather than trusting every future caller to remember the rule is the more durable fix -- documentation prevents a human from making the mistake once; a structural constraint prevents it from being possible at all, including for the same author who wrote the documentation.

# Session 67: the catch-wiggle mystery -- a discriminant bug from the original Pyurcad port, hand-verified and fixed

Doug's report (a catch glyph wiggling near ONE specific cline intersection, and only that one, vanishing the instant an unrelated small circle elsewhere on the workplane was deleted) pointed at something numerical rather than geometric -- a 5mm circle at the origin has no real geometric relationship to an intersection 70mm away. Root-caused by reading, then HAND-VERIFIED with actual numbers before touching code (the same discipline that solved today's earlier mysteries):

**The bug, in seg_circ_inters (inherited from the original Pyurcad port -- its OWN docstring already flagged 'Doesn't work right. It comes up with some extra points.', unfixed until now)**: `q = b**2 - 4*a*c` is the quadratic discriminant; the code branched on `if q == 0: ... elif q:` -- meaning ANY nonzero q, including NEGATIVE q (where the line/segment genuinely does not reach the circle -- no real intersection exists), fell into the 'real solutions' branch. `math.sqrt(abs(q))` on a negative discriminant doesn't compute real roots; it silently computes a numerically well-formed but mathematically meaningless pair of points -- never NaN, never an exception, just wrong -- which then competed as phantom catch candidates against genuinely real intersections anywhere they happened to land nearby.

Hand-computed for Doug's exact setup (H+V clines at origin, H+V clines at (50,50), a 5mm ccircle at the origin) and confirmed: line_circ_inters(V-line-x=50, origin-circle) produces a phantom point at (50, 49.749...) -- and the symmetric H-line-y=50 pairing produces (49.749..., 50) -- BOTH close enough to the real (50,50) cline-cline intersection to compete for 'nearest to cursor' as the mouse moves by fractions of a pixel, producing exactly the observed wiggle. Confirmed why (0,50) and (50,0) were unaffected: the origin circle's pairing against ITS OWN clines (x=0, y=0, which genuinely pass through the circle) produces REAL intersections (positive q, correct math even before the fix) at (+-5,0)/(0,+-5) -- nowhere near (0,50)/(50,0) -- so no phantom candidates ever land there.

**Fix**: check `q < 0` FIRST and return no points (the discriminant's sign must be checked before use, not forced positive with abs() after). Genuine intersections (q >= 0) are unaffected -- verified both the phantom-producing case (now correctly returns []) and a real-intersection case (origin circle vs its own axis line, still correctly returns (0,5)/(0,-5)) by direct computation. Also updated line_circ_inters's docstring, which had carried the 'doesn't work right' warning since the original port -- the warning is now resolved, not just noted.

**Scope**: line_circ_inters is called from three places in snap_engine.py's intersection-candidate gathering -- meaning this bug could produce a phantom catch candidate anywhere a circle and a NON-intersecting construction line coexist on a workplane, which is an extremely common sketch configuration. This was very likely silently degrading catch precision throughout the project's life; Doug's specific test setup just happened to place a phantom close enough to a real intersection to be visible rather than merely absorbed into normal catch tolerance.

### Lesson for future development

**A docstring that says 'doesn't work right' is a live bug report, not historical color** -- it survived the ENTIRE original port, the sketch-engine rewrite, and the toolbar-parity pass, because nothing forced anyone to look at it closely until a user's specific geometry made its symptom visible rather than silently absorbed. When inheriting code with a self-documented known issue, treat the docstring as a TODO with the fix already half-diagnosed, not as accepted lore -- and when a user's bug report seems to defy geometry ('this distant circle affects that distant intersection'), the right instinct is exactly what happened here: suspect the MATH, not the geometry, and verify a hypothesis with actual numbers before writing a single line of fix code.

# Session 68: XDE Label Hierarchy viewer -- Doug's shared-instance blind spot, made visible

Doug's Diffy-assembly experience (discovering the two 'Bearing Block' parts were NOT actually shared, via a delete's orphan-check output) motivated a standing tool: Utility -> 'XDE Label Hierarchy...' opens a modeless window showing dm.label_dict as an indented tree, matching the README's own static XDE example format, but live and always in sync with the current document (built from the exact same label_dict build_tree() uses -- no separate document walk).

**The actual value-add over a plain dump**: prototype entries referenced by MORE than one component are tallied (Counter over every label's ref_entry) and tagged '[SHARED xN]' inline -- the direct, at-a-glance answer to 'is this really a shared instance or just a similarly-named part', answering exactly the question Doug had to discover the hard way via a delete's terminal output. Natural entry sorting (splitting on ':' and comparing as integers) so '0:1:1:10' sorts after '0:1:1:2', not before it lexically. Refresh and Copy-to-Clipboard buttons; single-instance launcher (raises and refreshes if already open).

Caught before shipping: the dialog initially imported dm from docmodel (the class-defining module) instead of mainwindow (where the singleton instance actually lives) -- the EXACT bug already fixed once this session in mill_pull_dialog.py. Corrected immediately by checking against the known-correct pattern rather than trusting memory a second time.

### Lesson for future development

**A bug fixed once in one file is worth grep-checking for in every new file that touches the same pattern** -- dm's location is a standing trap in this codebase (defined in mainwindow, felt like it should live in docmodel), and 'I already fixed this exact mistake earlier today' should trigger an explicit verification, not just a habit that BECAME correct because it happened to occur to me this time.

# Session 69: fillet regression -- confirmed root cause, fixed at the source of the mismatch, one flagged unknown

Doug's git-bisected regression (fillet fails with 'Selected edge(s) must be in Active Part' since right after Session 60) traced to its exact mechanism by reading the code, not guessed:

fillet()'s ownership check compared picked edges against win.activePart's OWN topology via IsSame(): `any(edge.IsSame(e) for e in Topology.Topo(win.activePart).edges())`. But draw_shape() (Session 60's own cylindrical-pick fix, refined for performance in Session 61) can LOCALLY reassign its display shape to a NurbsConverted copy for any part whose cylindrical/conical faces dominate its surface area (_needs_analytic_workaround) -- the converted shape is what's actually DISPLAYED and PICKED FROM, while win.activePart continues to reference the ORIGINAL, unconverted shape. NurbsConvert produces geometrically-identical but structurally-DIFFERENT edge objects (re-parametrized curve representations) -- so IsSame() fails for every edge of a part that triggers the conversion, even genuinely correct picks. Doug's OWN suspicion (the cylindrical-pick fix causing this) was exactly right, and git bisect landing right after Session 60 pinpoints the same commit boundary precisely.

**Fix**: ownership verification moved from fillet() (after typing the radius) to filletC (at pick time), and switched from shape-identity matching to the AIS owner tag -- the SAME SetOwner()/_uid_for_ais() mechanism built earlier this session for the selection-sync fix. This is durable by construction: it identifies which PART a pick belongs to directly, regardless of whether the displayed shape differs from win.activePart for ANY reason, today's NurbsConvert workaround or any future one. fillet() itself now trusts win.edgeStack outright, since ownership was already verified before an edge was ever added to it.

**One thing deliberately NOT chased, flagged honestly rather than silently assumed away**: whether BRepFilletAPI_MakeFillet.Add() can itself accept an edge object from a DIFFERENT (NurbsConverted) shape than the one passed to its own constructor (workPart = win.activePart, the ORIGINAL) is unverified -- OCCT's fillet builder may do its own internal shape-identity map lookup that could reject such an edge even after the ownership CHECK above correctly passes. Whether this is even relevant to Doug's specific test is itself uncertain: the OCC Bottle's BODY is a free-form lofted (ThruSections) shape, not primarily cylindrical -- only its NECK is a simple cylinder, likely a small fraction of total surface area, quite possibly under the 0.30 area-fraction threshold that triggers NurbsConvert at all. Rather than build a speculative, unverified edge-correspondence system (matching picked-shape edges back to win.activePart's own topology by geometric proximity) for a problem that may not exist in this exact case, the CONFIRMED bug was fixed cleanly and the possible second issue was left as a named, watched-for follow-up: if fillet creation still fails downstream (a DIFFERENT error, e.g. 'Unable to make Fillet shape') even with this fix, that would confirm the second issue is real and needs its own targeted fix.

### Lesson for future development

**A fix for one problem can silently assume something a LATER fix, for a completely different problem, quietly stops being true** -- the ownership check's IsSame()-based logic was correct the day it was written, built on the (then-true) assumption that win.activePart IS what's displayed and picked from. Session 60/61's NurbsConvert workaround, built to fix picking itself, broke that assumption for a subset of parts without anyone needing to touch fillet.py at all -- the two features had no code in common, only a shared, unstated assumption. When a display-time shape transformation is introduced, every OTHER piece of code that assumes 'the model shape and the displayed shape are the same object' is a candidate for silent breakage, and is worth an explicit audit, not just a wait for bug reports.

## Session 69 (cont'd): fillet still broken -- diagnostic added, one defensive fallback added, root cause not yet confirmed

Per Doug's own numbering rule (same underlying problem, still being chased -> stays on the session it started at): the AIS-owner-tag fix did not resolve the fillet regression. The message still fires, now correctly routed through the status bar rather than print(), but the underlying ownership check is still failing.

Ruled out by reading code: onViewportSelect (the general click-sync handler that ALSO calls _uid_for_ais) explicitly no-ops while any tool owns registeredCallback (`if self.registeredCallback is not None: return`) -- it cannot be interfering with filletC's own check.

Remaining, unconfirmed suspicion: _uid_for_ais's owner-tag path was confirmed working under NEUTRAL selection mode (Doug's earlier bearing-block click-sync test, no fallback warning). Fillet runs under SetSelectionModeEdge() specifically -- a SUB-SHAPE selection mode -- and whether context.SelectedInteractive() resolves to the parent AIS_Shape identically for sub-shape picks as it does for whole-object picks is genuinely unverified in this OCP binding (no OCP install in this sandbox). This is the one real, unexplained variable separating 'confirmed working' from 'reportedly still broken'.

Two additions, not yet confirmed to be THE fix:
1. koda_viewport.py's _on_click gained a fallback: if SelectedInteractive() returns None, try context.SelectedOwner().Selectable() -- OCCT's own lower-level, purpose-built API for resolving the owning AIS object from a picked SUB-entity (edge/vertex/face), as distinct from SelectedInteractive()'s general-case path. Safe by construction: only activates when the existing mechanism already returned nothing, so it cannot change behavior for anything currently working.
2. kodacad.py's filletC gained a diagnostic print (ais_obj is None?, raw GetOwner() value, resolved uid, win.activePartUID) firing exactly when the ownership check fails -- the next test will show definitively which link in the chain (ais_obj delivery, GetOwner() readback, or something else entirely) is the actual break, rather than a fourth guess.

### Lesson for future development

**Confirming a mechanism works under ONE set of conditions is not the same as confirming it works under ALL conditions it will actually be used in** -- the owner-tag fix was validated against neutral-mode clicking and shipped as a general-purpose replacement for fillet's edge-mode check without separately validating the sub-shape-selection case, which turned out to be exactly where the behavior may diverge. When a fix generalizes from a tested case to an untested one, the untested one deserves its own verification pass, not an assumption of uniform behavior.

## Session 69 (cont'd): Doug's clarification (STEP-imported bottle, not natively constructed) -- proactively fixed the second, previously-speculative problem too

Doug clarified he's testing with a bottle SAVED and RE-IMPORTED as a STEP file, not a freshly-constructed one -- this raises confidence significantly that _needs_analytic_workaround's pathology (the STEP reader's reversed-axis cylinder parametrization) genuinely triggers for this part's neck, since that pathology was specifically characterized as a STEP-reader artifact, unlikely to appear in a natively-constructed shape. This doesn't explain the STILL-open ownership-check failure (that uses the AIS owner tag now, which shouldn't care about NurbsConvert at all -- still pending the diagnostic's next output) -- but it makes the previously-flagged, deliberately-deferred SECOND problem (BRepFilletAPI_MakeFillet built from win.activePart while picked edges come from the NurbsConverted DISPLAY copy) much more likely to be real and imminent.

Fixed proactively, in the interest of Doug's stated efficiency concern (avoid a second round-trip once ownership is sorted): workPart now sources from _display_prep_cache[uid][1] (the actual DISPLAYED shape -- possibly NurbsConverted) when a cache entry exists, falling back to win.activePart otherwise. This guarantees BRepFilletAPI_MakeFillet is built from a shape that genuinely contains whatever edges were picked from it, regardless of whether NurbsConvert intervened.

**Tradeoff, stated plainly rather than left implicit**: if the display copy IS NurbsConverted, the resulting filleted part's geometry will be based on that NURBS representation going forward (dm.replace_shape adopts mkFillet's result as the part's new shape) -- meaning a cylinder that was analytic before this fillet may be NURBS-represented after it. This is a real, minor CAD-quality cost, accepted deliberately: the alternative (a shape-correspondence system translating picked edges back to win.activePart's own analytic topology) is real, unverified extra complexity, and 'the tool works, with a small quality tradeoff on parts that needed the pick-fix anyway' is the more honest, pragmatic choice than blocking on a fix that isn't confirmed necessary yet.

### Lesson for future development

**A user's incidental clarification about HOW they're testing something can be as diagnostically valuable as a stack trace** -- 'I'm importing a saved STEP file, not building it fresh' looked like a throwaway efficiency note but directly raised confidence in a specific, previously-uncertain branch of the root-cause analysis (STEP-reader-specific pathology vs. native construction), changing a 'wait and see if this comes up' item into a 'fix it now' item.

## Session 69 (cont'd): fillet regression -- RESOLVED. ais_obj genuinely unavailable in edge mode; the real fix was the reference shape, not the matching method

Doug's diagnostic gave a clean, definitive answer, ending the guessing: `ais_obj is None: True` -- BOTH SelectedInteractive() AND the SelectedOwner().Selectable() fallback return nothing for edge-mode sub-shape picks in this environment. Chasing WHY was no longer the productive question; SelectedShape() reliably works (confirmed across every prior test today), so the fix builds on that instead.

**The actual fix**: filletC reverted to shape-identity matching (edge.IsSame() against a reference part's edges) -- but comparing against the DISPLAYED shape (win._display_prep_cache[uid][1], possibly NurbsConverted per Session 60/61's cylindrical-pick fix) rather than win.activePart, matching exactly what fillet() itself now builds BRepFilletAPI_MakeFillet from. This is the SAME fix applied to both the check and the construction: use whatever shape the picked edges actually came from as the single source of truth, consistently, in both places.

In retrospect, the ORIGINAL bug (Doug's very first report) was never really about IsSame() being an unreliable comparison method -- it was about comparing against the WRONG shape (win.activePart, which silently diverged from what was actually displayed and pickable the moment NurbsConvert entered the picture). The AIS-owner-tag detour (attempts 1 and 2) was a reasonable hypothesis given it solved an analogous-looking problem earlier this session (selection-sync), but it solved a DIFFERENT problem (identifying WHICH part an AIS object belongs to) that turned out not to be Doug's actual problem here (identifying whether a SPECIFIC EDGE belongs to a known part's CURRENT topology) -- and the AIS-tag path was blocked entirely by ais_obj being unavailable in this selection mode regardless.

The SelectedOwner() fallback added to koda_viewport.py during the investigation is harmless (fails gracefully, as designed) but did NOT solve anything -- noted here so it isn't mistaken for a working fix by a future reader; it remains in place in case some OTHER, not-yet-encountered use case benefits from it, but Session 69's fillet fix does not depend on it.

### Lesson for future development

**A fix that worked for problem A is a hypothesis for problem B, not a transplant** -- the SetOwner/AIS-tag mechanism was a genuine, confirmed fix for selection-sync (Session 65), and it was reasonable to reach for it again when fillet's bug LOOKED similar (both involved edge/AIS identity confusion) -- but 'looks similar' and 'is the same mechanism' are different claims, and this one turned out false. The diagnostic that settled it (ais_obj is None) was cheap to add and decisive; it should have been the FIRST thing added when the original owner-tag fix didn't resolve the symptom, rather than a defensive fallback attempt first. Verify a transplanted fix's PRECONDITIONS hold in the new context before trusting it to work the same way.

## Session 69 (cont'd): fillet-on-native-part failure -- a different, pre-existing bug in replace_shape, unrelated to today's edge-ownership work

Mixed result from Doug's test: fillet on the imported raw bottle now works (confirming the edge-ownership fix). Fillet on a bottle built from SCRATCH (native construction, via add_component's registration path rather than STEP import) failed with 'Unable to replace/draw shape. NCollection_Sequence::Value' -- a DIFFERENT bug, downstream of the fillet OPERATION itself succeeding (mkFillet.Shape() did not raise; the failure is in dm.replace_shape or draw_shape afterward).

**Root cause, found by reading dm.replace_shape**: it computed `n = int(ref_entry.split(':')[-1])` and used n as a POSITIONAL INDEX into shape_tool.GetShapes() -- a heuristic that happens to line up for a freshly STEP-imported document (where the reader's internal shape ordering matches the entry's own last tag) but has no structural reason to hold for a part registered via add_component's native-construction path, whose referred label can land at a different position in that sequence entirely. NCollection_Sequence::Value is exactly the exception OCCT raises for an out-of-range 1-indexed sequence access -- matching Doug's terminal output precisely.

**Fix**: replace_shape now resolves the referred label DIRECTLY via TDF_Tool.Label_s(doc_data, entry_string, label) -- the correct, general OCCT idiom for turning any entry string back into its real label, and the exact inverse of get_label_entry's own TDF_Tool.Entry_s (which is how ref_entry was derived as a string in the first place). Wrapped defensively (OCP's strict typing already bit SetOwner once this session over a bare-str-vs-Standard_Transient mismatch, so the entry string is wrapped in TCollection_AsciiString rather than assumed to work bare) with the OLD positional heuristic kept as an automatic fallback if the direct lookup fails for any reason -- the confirmed-working STEP-import case cannot regress even if the new path hits something unverified.

**Likely bonus**: Doug also reported the SHELL operation failing partway through the imported bottle's full construction sequence -- shell almost certainly calls the SAME dm.replace_shape function fillet does, and the positional-index heuristic's fragility likely COMPOUNDS with each successive replace_shape call on a document (each call restructures the label layout via SetShape+UpdateAssemblies+parse_doc, progressively invalidating the naive index for whatever operation comes NEXT) -- meaning this same fix plausibly resolves the shell failure too, as a natural consequence of fixing the shared function rather than a separately-scoped effort. Worth confirming on retest.

**Explicitly deferred, per Doug's own scope instruction**: Undo/Redo not reversing shape-modification operations (fillet, presumably shell/mill/pull too) is NOT investigated this session -- Doug flagged it as a first-time test of previously-untested territory, not a regression, and asked to keep this session's scope to fillet working correctly. Noted here as a clearly-named follow-up for a future session, not silently dropped.

### Lesson for future development

**A heuristic that works today can be one prior operation away from breaking** -- the positional-index guess in replace_shape wasn't simply 'wrong for native parts'; it was fragile in a way that compounds: each successful replace_shape call restructures the very document the NEXT call's heuristic depends on, so a chain of operations (fillet, then shell, then whatever comes next) is a chain of increasingly-unreliable index guesses. The direct, entry-based resolution isn't just more correct for one new case -- it removes an entire CLASS of latent failure that a purely STEP-import-focused test suite would never have exercised, since a single isolated STEP-import-then-modify test is exactly the case the old heuristic was tuned to survive.

# Session 70: why does a valid, exportable document not support Undo/Redo for shape modifications?

Doug's question, prompted by his own thorough OCC Bottle regression testing: KodaCAD's XDE document is clearly correct and complete at every stage (verified independently in CAD Assistant via saved b1.stp...b5.stp checkpoints), yet Undo/Redo does not reverse a fillet or shell operation. How can both be true at once?

**Findings so far, confirmed by reading the code (not guessed)**:
- The transaction wrapping itself is correctly implemented: undo_transaction(dm) properly checks HasOpenCommand(), opens NewCommand() if nothing is open, yields, and commits (or aborts on exception). fillet() and shell() both correctly wrap their dm.replace_shape() call in `with docmodel.undo_transaction(dm):` -- this rules out the simplest possible bug (a forgotten transaction wrapper).
- shell() has the IDENTICAL structure to fillet() -- both call the same dm.replace_shape(uid, newPart), meaning whatever's happening affects both operations via one shared mechanism, not two separate bugs.
- TNaming_Builder -- OCCT's documented, purpose-built API for making a REVERSIBLE modification to an existing XCAF-managed shape (Modify(oldShape, newShape), preserving proper shape-evolution history) -- is used NOWHERE in this codebase. The only mechanism ever used to change an existing part's geometry is XCAFDoc_ShapeTool::SetShape(), in replace_shape.

**Leading hypothesis, held with appropriate humility (unverifiable without live OCCT testing)**: SetShape() may be intended primarily for INITIAL shape assignment rather than as the undo-aware way to modify an EXISTING shape's geometry in place. TNaming_NamedShape (the attribute XCAF uses to store shape data) is built around an EVOLUTION model (Generated/Modified/Deleted history, not a simple old-value/new-value pair) -- if SetShape() doesn't produce a properly-tracked 'Modified' evolution entry the way TNaming_Builder.Modify() does, OCAF's generic undo mechanism (which backs up and restores TDF_Attribute content across a command boundary) may have nothing coherent to restore, even though the document's CURRENT state -- which is all STEP export or CAD Assistant ever look at -- remains completely valid. This would cleanly explain the exact paradox Doug is asking about: current-state correctness and undo-history correctness are genuinely different properties, and this codebase has only ever exercised the former.

**Diagnostic added, not a fix yet**: replace_shape now prints dm.doc.GetAvailableUndos() immediately before and after SetShape(), plus HasOpenCommand() state. Two possible outcomes point in different directions:
- Count does NOT increase -> OCAF isn't recording this change as a delta at all, supporting the SetShape-vs-TNaming_Builder hypothesis directly; the fix is switching to the Modify() pattern.
- Count DOES increase -> a delta genuinely IS being recorded, and the break is somewhere else entirely (most likely in how _refresh_after_history's post-undo re-parse/redraw picks up -- or fails to pick up -- the reverted shape), a completely different investigation.

One test (fillet, then Undo, watching the printed counts) will decisively point the rest of Session 70 in the right direction rather than guessing at OCAF internals further.

### Lesson for future development

**"The document is currently correct" and "the document's history is correctly reversible" are different claims about the SAME data structure, and a codebase can satisfy one for months while never having tested the other.** STEP export and CAD Assistant verification only ever look at current state; nothing in this project's development had exercised undo across a geometry-replacing operation until today, specifically because Doug's OCC Bottle regression test was the first workflow disciplined enough to try. The gap wasn't hiding -- it was simply never on a path anyone had walked.

## Session 70 (cont'd): first diagnostic was mis-placed -- corrected and re-shipped

Doug's result -- `GetAvailableUndos(): 1 -> 1 (HasOpenCommand: True)` -- was inconclusive by construction, not by findings: both print points were INSIDE replace_shape, meaning both readings happened mid-transaction (HasOpenCommand correctly reported True at print time). GetAvailableUndos() cannot reflect a new command until CommitCommand() actually runs, which happens when the `with docmodel.undo_transaction(dm):` block exits -- a scope replace_shape has no visibility into, since it's the CALLER's context manager. The 1->1 reading measured the wrong window entirely; it says nothing about whether the fillet's own transaction ends up recorded.

Also worth noting from that run: the count started at 1 BEFORE fillet touched anything -- almost certainly a legitimate prior undo step from the STEP import itself, not evidence of a problem on its own.

**Corrected**: removed the mid-transaction prints from replace_shape; added properly-scoped before/after prints in BOTH fillet() and shell() themselves, measuring GetAvailableUndos() immediately before their `with docmodel.undo_transaction(dm):` block opens and immediately after it has FULLY closed (post-commit). This is the test that actually answers the open question: does the fillet/shell operation's own transaction get recorded as an available undo step at all.

### Lesson for future development

**A diagnostic placed inside the wrong scope produces a confident-looking but meaningless number** -- '1 -> 1' READS like a clean null result, but it was actually just two reads of a value that hadn't had the chance to change yet, mid-transaction. Worth internalizing: whenever instrumenting a context-manager-scoped operation, the measurement points belong OUTSIDE the `with` block, not inside the code the `with` block wraps, or the read happens before the very state transition (commit) being investigated.

## Session 70 (cont'd): RESOLVED -- the accepted risk from Session 65's own docstring, confirmed and fixed

Doug's corrected-diagnostic result was decisive: `GetAvailableUndos(): 1 -> 2` across fillet's own transaction. OCAF genuinely records a delta for replace_shape -- the SetShape-vs-TNaming_Builder hypothesis is WRONG, and more importantly no longer needs chasing. The break was never in OCAF's transaction mechanism at all.

It was exactly the risk _incremental_reconcile's own docstring already named, word for word, back when the survivor rule was built: 'if an operation replaces a part's shape IN PLACE while keeping its uid ... undoing/redoing it will leave that part's OLD geometry displayed ... because its uid survives in both old_uids and new_uids and this rule skips it.' Fillet does exactly this (dm.replace_shape, same uid before and after). The rule worked precisely as designed -- correctly, by its own logic -- and the logic's known blind spot is what Doug found.

**Fix**: _incremental_reconcile gained a `redraw_all_survivors` parameter, default False (preserving delete's fast, PROVABLY-correct survivor-skip -- delete_component cannot modify a surviving sibling's geometry, so nothing changes there). _refresh_after_history (the undo/redo path) now passes `redraw_all_survivors=True` -- undo/redo cannot assume survivors are unchanged the way delete can, since the very operation being reversed may have replaced a surviving uid's shape in place. This is the 'small, targeted fix' the original docstring predicted would be needed, applied at exactly the call site the prediction named.

Diagnostics removed now that the mechanism is confirmed rather than hypothesized.

**Deliberately not pursued (documented, not silently dropped)**: a genuinely faster AND correct fix exists in principle -- querying OCAF's own delta/undo-history API (TDF_Delta, Document.Undos()/Redos()) to learn exactly which labels a given undo/redo actually touched, redrawing only those. This would restore undo/redo's speed on large models while keeping correctness. Not attempted this session: it requires exploring unverified OCP API surface (the same category of risk as today's earlier SetOwner/TDF_Tool.Label_s work, which took real iteration to nail down), and the safe, simple fix already resolves Doug's actual reported bug with zero remaining uncertainty. Left as a clearly-scoped future task if undo/redo speed on large models becomes its own complaint.

### Lesson for future development

**A deliberately-documented tradeoff is not a bug when it manifests -- it's a prediction paying off.** The fix for THIS session was written, in essence, back in Session 65, before the bug was ever reported: 'if this bites in practice, the fix is a small, targeted one... not a reason to keep paying the full-model cost for every ordinary delete.' Naming a known limitation clearly, at the moment a tradeoff is chosen, turns a future debugging session into a lookup. The real work today was verifying the prediction with real data (GetAvailableUndos: 1 -> 2) rather than assuming it -- confirming a documented hypothesis is still worth doing, not skippable just because it was anticipated.

## Session 70 (cont'd): the 'scars' were literal -- draw_shape's own latent duplicate-AIS bug, finally exposed by this session's own fix

Doug's screenshot and four-part report (scars at fillet tangencies after Undo; Redo producing no visible change; the tree's hide/show checkbox unable to make the shape disappear) all traced to ONE root cause, confirmed by reading draw_shape(): it creates a fresh AIS_Shape and does `self.ais_shape_dict[uid] = aisShape` -- OVERWRITING the dict entry -- WITHOUT ever calling context.Remove() on whatever was previously displayed for that uid. It has always only ever added.

This is the identical bug class found and fixed for draw_wp (workplanes) near the very start of today's session -- but in draw_shape specifically, it had been LATENT for the project's entire history, masked because every prior call site either went through a full redraw() (context.RemoveAll() first, wiping the slate clean before duplication could ever matter) or was genuinely displaying a uid for the first time. This session's OWN redraw_all_survivors fix (built minutes earlier, to correctly redraw a part whose shape was replaced in place by undo/redo) is the FIRST code path in the project's history to call draw_shape() repeatedly for the SAME uid with no RemoveAll() in between -- undo immediately followed by redo -- finally exposing a bug that had nowhere to hide before.

Consequence, explaining all four symptoms as one: Undo correctly reverted the OCAF shape data (confirmed by GetAvailableUndos: 1->2 last round) and correctly triggered a redraw -- but that redraw ADDED a second AIS object showing the reverted (unfilleted) geometry ON TOP OF the still-displayed, now-orphaned filleted one. Two nearly-identical overlapping surfaces, differing only at the fillet boundaries, is EXACTLY what 'scars at the tangencies' looks like. Redo added a THIRD overlapping copy, visually indistinguishable from the already-overlapping mess. And the hide/show checkbox (via erase_shape, confirmed correctly implemented -- it operates properly on ais_shape_dict[uid]) could only ever reach the MOST RECENT AIS object; the earlier orphans, no longer tracked by ais_shape_dict at all, were permanently unreachable by any normal display-management code.

**Fix**: draw_shape now pops and Context.Remove()s any PRIOR ais_shape_dict[uid] entry before creating and displaying the new one -- the exact same erase-before-redisplay discipline already proven correct for draw_wp. erase_shape itself needed no changes; it was always correct, just starved of a clean one-object-per-uid invariant to operate on.

### Lesson for future development

**A fix that changes WHEN or HOW OFTEN existing code runs can surface bugs that were always there but never had the opportunity to matter** -- draw_shape's missing erase-before-redisplay was not introduced today; it was a latent defect the entire project has carried, invisible because nothing had ever called it twice in a row without a RemoveAll() between calls. Session 70's own redraw_all_survivors fix, built to solve a REAL problem correctly, was the first thing disciplined enough to create exactly the repeated-call pattern needed to expose a second, unrelated latent bug. This is not a reason to distrust the fix -- redraw_all_survivors is correct -- it is a reminder that fixing one bug can be the mechanism that finally reveals the next one, and that's a sign of progress, not a new problem to be wary of.

# Session 71: two tree UX fixes -- expand/collapse persistence, and assembly checkbox derivation

Doug's two minor, well-scoped requests, both fixed:

**1. Expand/collapse state lost on every refresh.** build_tree() unconditionally called self.treeView.expandItem(item) for every item on every rebuild -- tedious on a large assembly, since ANY refresh (delete, undo/redo, import) discarded the user's own collapse choices. Fixed: expand state is captured (keyed by uid, walking the CURRENT tree) immediately before clearTree() wipes the widget (clearTree() destroys everything including the root items, so this has to happen first), and restored via item.setExpanded(expand_state.get(uid, True)) during rebuild -- brand-new uids default to expanded, matching the previous behavior for content the user hasn't had a chance to collapse yet.

**2. An assembly could show CHECKED while every one of its children was unchecked**, forcing a two-click workaround (uncheck then recheck) to actually show anything. Root cause: the checkbox state was always set purely from `uid in self.hide_list` for EVERY item independently -- an assembly's own hide_list membership could go stale relative to its children if they were unchecked individually rather than via the parent-cascades-to-children mechanism. Fixed in two places, since the bug could manifest both at rebuild time and live:
- build_tree() gained a bottom-up pass over self.assy_list IN REVERSE (a valid post-order traversal for free, since assy_list is appended in the same parent-before-child order label_dict guarantees) -- any assembly with children but none checked gets its checkbox forced to Unchecked. Display-only correction; deliberately does NOT add the assembly's uid to hide_list, since hide_list is reserved elsewhere in this codebase for actual drawable items (parts/workplanes -- see uncheckedToList()), and Session 65's own _incremental_reconcile pruning logic would treat an assembly uid there as stale and remove it anyway. The state re-derives correctly from children every rebuild regardless.
- treeViewItemClicked gained _correct_ancestor_checkboxes(item), walking up the ancestor chain of whatever was just clicked (cheap -- one lineage, not the whole tree) and deriving each ancestor's checkbox from whether ANY child is checked, in BOTH directions for consistency (an assembly can un-stick and re-check itself too, not just get stuck unchecked).

### Lesson for future development

**A checkbox tree with cascading state needs correction in BOTH directions to stay honest** -- this codebase already propagated parent-clicks DOWN to children (_set_children_check_state, pre-existing), but nothing propagated a child's change back UP to its ancestors. A one-directional cascade is only half of a consistent tri-state tree; the asymmetry is exactly what let a parent's displayed state drift away from what its children actually showed.

## Session 71 (cont'd): CLOSED, confirmed by Doug -- one deferred issue noted for later

Both fixes (expand/collapse persistence, assembly checkbox derivation) confirmed working by Doug's testing. Session 71 complete.

**Deferred issue found during that testing, not a regression** (Doug's own read, agreed): 'Create new assembly' (introduced Session 54) places sequential new assemblies as children of the MOST RECENTLY created one, not as siblings under the assembly actually RMB-clicked each time. Reproduced by Doug creating two sub-assemblies (rotor-asy, stator-asy) under the same parent (manual-lathe-asy) in two separate RMB->'create new assembly' actions -- the second one nested under the first instead of becoming its sibling.

Brief recon before pivoting to Doug's stated priority (below): createNewAssembly correctly reads `uid = item.text(1)` from `_get_clicked_or_current_item()`, which returns `self.itemClicked` if valid, else falls back to `self.treeView.currentItem()` -- and RMB context-menu invocation does NOT go through the itemClicked-setting handler (that's wired to LEFT clicks only), so a bare RMB-without-a-fresh-left-click relies entirely on currentItem(). createNewAssembly DOES call `self.treeView.clearSelection()` after creating -- but clearSelection() and Qt's separate 'current item' pointer are ORTHOGONAL concepts (a well-known Qt gotcha: clearing selection does not necessarily reset currentItem()), so if build_tree()'s own sync_treeview_to_active() (called just before clearSelection(), inside the redraw path) leaves currentItem() pointed at the newly created assembly for ANY reason, a second bare RMB click would inherit it. Checked one specific candidate mechanism (self.activeAsyUID being reassigned to the new assembly) and RULED IT OUT -- neither create_new_assembly nor its caller touch activeAsyUID at all. The actual mechanism remains unconfirmed; likely candidate is still somewhere in currentItem()'s Qt-level persistence across the rebuild, not in this codebase's own active-uid tracking. Left open for a future session.

# Session 72: reparent_component already exists -- drag-and-drop, world-position-preserving, from Session 16

Doug's stated goal ('understand how position is stored, get closer to CoCreate-style reparenting-without-moving') led to a major find on FIRST recon rather than needing to be built: docmodel.py already has `reparent_component(uid, new_parent_uid)`, and it does EXACTLY the computation CoCreate-style reparenting needs -- `new_local = parent_world_loc.Inverted().Multiplied(part_world_loc)`, explicitly composing the moved part's WORLD (absolute) transform against the NEW parent's world transform to derive a fresh LOCAL transform that keeps the part's absolute position in the viewport unchanged. It is WIRED UP -- mainwindow.py's tree widget has native Qt drag-and-drop reordering (takeChild/insertChild pattern) that, after the visual move, calls `dm.reparent_component(drag_uid, new_parent_uid)` inside an undo_transaction, then does a full display reset.

The function's own comments reference 'Session 16' -- earlier than this transcript's direct visibility -- and end with an explicit, standing request: 'This function hadn't been reported broken, but it had the identical pattern [to a separately-fixed bug] -- fixed proactively... Please re-test drag/reparenting an ASSEMBLY (not just a leaf part) with save/reload before trusting this.' That test appears to never have been completed -- Doug's current exploration is precisely the overdue verification that comment was asking for.

**Architecture, confirmed by reading parse_doc()/parse_components()**: each COMPONENT label carries its own local XCAFDoc_Location attribute (relative to its immediate parent assembly); parse_doc composes these down the assembly stack (assy_loc_stack, multiplied in order) to derive each part's WORLD location, stored in part_dict[uid]['loc'], and each assembly's world_loc similarly in label_dict. This is the standard XCAF pattern and it's exactly what reparent_component's math already assumes and correctly inverts.

**Next step, handed back to Doug rather than guessed at further**: try the ALREADY-BUILT mechanism directly -- drag a part or assembly onto a different assembly in the tree -- before doing the planned Creo comparison or any further architecture work. Two outcomes: (1) it already delivers the CoCreate-recalled behavior, in which case the goal is done and only needs broader testing (leaf parts, assemblies, save/reload, per the standing Session 16 note); or (2) it reveals SPECIFIC bugs in an existing, well-reasoned implementation, which is a far more tractable target than designing a reparenting feature from scratch.

## Session 72 (cont'd): Doug's Creo-vs-KodaCAD comparison -- real, reproducible divergences found; diagnostics added before guessing

Doug's methodical side-by-side test (documented in a PDF, as1-oc-214.stp as the vehicle, matching Creo Elements/Direct step for step) found KodaCAD's reparent_component does NOT match Creo's baseline (Creo: zero position change across every drag, ever). Two distinct, concrete anomalies:

1. **Position sometimes changes on reparent** -- Doug's own read: 'reparenting seems to transform the re-parented component back to the position it had prior to becoming a component of as1' -- i.e., the computed new_local appears to be missing as1's OWN local contribution somewhere, though the code's math (parent_world.Inverted() x part_world) looks structurally sound on inspection. Notably, 'plate' reparented with NO position change (explicitly remarked in the PDF) while other items apparently did move -- meaning this isn't a uniform failure, which rules out the simplest 'the formula is wrong' theory and points toward something conditional (STEP-import structure, shared-instance status, or nesting depth).

2. **A target assembly ('assembly_1') spontaneously became a child of 'as1'** after the LAST of four drag operations -- a structural side effect with no position-math explanation at all. Doug's own test sequence dragged BOTH instances of a genuinely shared prototype (l-bracket-assembly_1 and l-bracket-assembly_2, sharing one referred label per the Creo screenshot's own 'l-bracket-assembly (2)' notation) -- a real, live hypothesis: reparent_component's own docstring already documents that adding to a shared prototype affects ALL its instances, and moving TWO instances of the SAME shared prototype in sequence, into the same new target, is exactly the kind of interaction that could produce a surprising structural result if label references become stale or ambiguous between the two operations.

**Not guessed at further** -- diagnostics added directly to reparent_component: transforms (translation components, in readable form) for part_world_loc, parent_world_loc, and the computed new_local, printed at computation time; label-tree parent_uid for both the moved uid and the target BEFORE the operation; the SAME AFTER parse_doc() re-reads the document, plus the part's OWN freshly-reparsed loc for direct before/after comparison. Doug's next re-run of the same documented test sequence will show, for each of the four drags, exactly where the computed transform and the tree structure actually stand -- rather than guessing among several plausible-sounding theories (missing as1 contribution, shared-instance label staleness, something else in AddComponent/RemoveComponent ordering).

### Lesson for future development

**A rigorous cross-application comparison test is worth more than a page of code reading** -- Doug's PDF pinned down exactly what 'position math wrong' meant (reverts toward pre-nesting position, not random drift), which specific operation sequence triggers the structural anomaly, and one crucial non-uniform data point ('plate' unaffected) that a single bug-report sentence would have missed entirely. The diagnostic plan for this session exists BECAUSE that comparison was done first.

## Session 72 (cont'd): the diagnostic itself had a flaw -- uids are NOT stable across parse_doc() calls

Doug's first diagnostic run showed something stark and completely consistent: EVERY ONE of the four reparents reported `AFTER: uid's parent_uid = None` -- looking, at first glance, like every dragged item was becoming an orphaned free shape instead of a child of the target assembly. Caught before concluding that: this is almost certainly a flaw in the diagnostic itself, not evidence of true orphaning.

**Root cause of the flawed reading**: `get_uid_from_entry` builds each uid as `entry + '.' + serial`, where serial is a counter incremented PER-PARSE, every time that entry string is encountered during ONE parse_doc() walk. This means the SAME physical XCAF label can receive a DIFFERENT uid string the next time the document is parsed, particularly right after a structural change (exactly what a reparent is). The original diagnostic captured a uid string BEFORE the operation and looked it up in `label_dict` AFTER a fresh parse_doc() -- if the serial shifted even slightly (near-certain after adding/removing components), that lookup silently returns nothing, and `.get('parent_uid')` on a missing dict key returns None by Python default. Every 'None' in Doug's output is very likely this artifact, not four consistent orphaning failures.

This connects directly to a warning already written elsewhere in this codebase (_refresh_after_history's own comment: 'cached uids can dangle, labels may be re-created under new entries') -- the SAME instability, now caught manifesting concretely in a second, independent context.

**Fixed**: the diagnostic now captures the STABLE OCAF entry string (not the per-parse uid) for both the dragged item and the target BEFORE the operation, then searches label_dict.values() for a matching entry AFTER parse_doc() -- the correct way to re-identify the same label across a parse boundary. This will show, honestly, whether the dragged items are actually landing under the target assembly (or genuinely missing, or landing somewhere else) rather than an artifact of comparing a uid string to itself across a boundary where it isn't guaranteed to mean the same thing.

### Lesson for future development

**A diagnostic is code, and code has bugs -- a suspiciously uniform result (all four operations producing the identical failure signature) is itself evidence worth doubting the MEASUREMENT before doubting the SYSTEM.** Four real, independent bugs producing the exact same symptom in the exact same way is a much less likely story than one measurement technique with one systematic flaw. This is the same discipline that caught the mid-transaction GetAvailableUndos() misread earlier this session, applied to a new, unrelated instrument.

## Session 72 (cont'd): round 2 confirms the structural bug is real; round 3 diagnostics target the exact resolution point

Doug's corrected-diagnostic run (entry-based, not uid-string-based) delivered TWO real findings, one confirmed-real and one that was actually a diagnostic-design gap of its own:

1. **'Dragged item NOT FOUND by old entry' is EXPECTED, not a bug** -- caught immediately: RemoveComponent() deletes the OLD component label entirely, so of course its old entry string no longer exists afterward. The diagnostic was asking the wrong question (round 2's own flaw); redirected to search for the RELOCATED item by matching base name instead, so the next run shows where the item actually landed rather than confirming the unsurprising fact that it left its old spot.

2. **assembly_1 becoming a child of as1 is CONFIRMED REAL, not an artifact** -- this time found via the stable entry, not a stale uid. Consistently correct ('0:1:1:1.1', i.e. top) for the first THREE reparents, then wrong ('0:1:1:1:2.0', i.e. as1) specifically after the FOURTH -- dragging the SECOND instance of the shared l-bracket-assembly prototype, immediately following the FIRST instance's move in the prior operation. Too specific to the shared-instance sequence to be coincidence.

_find_label_by_entry itself was checked and ruled out as a suspect -- it's a genuine recursive entry-string comparison, not a positional-index heuristic (not the same bug class as the earlier replace_shape fix). But a real gap was found in the diagnostic itself: target_entry (the actual entry AddComponent operates on -- assembly_1's REFERRED/prototype label, not its component label) was never directly printed or verified against what _find_label_by_entry actually resolved. Round 3 diagnostics close that gap: printing new_parent_info's ref_entry/entry, the chosen target_entry, and the ACTUAL entry of whatever _find_label_by_entry resolves to (which must match target_entry -- if it doesn't, that's the smoking gun for a wrong-label resolution during the shared-instance sequence).

### Lesson for future development

**Each diagnostic round should be trusted only as far as it was actually designed to answer the question -- and re-examined for new gaps once it reveals something.** Round 2 fixed round 1's uid-instability flaw and, in doing so, surfaced a SEPARATE question (where did the relocated item actually go?) that round 2 itself wasn't built to answer. This is normal, expected iteration, not a sign of an unreliable process -- each round should narrow the search, and by round 3 the remaining unknown is a single, precisely-named value (does target_label's resolved entry match target_entry) rather than a broad 'something is wrong with reparenting'.

## Session 72 (cont'd): target resolution confirmed CORRECT; the bug correlates precisely with as1 becoming empty

Doug's round-3 data is decisive on one front: target_entry ('0:1:1:15') matches target_label's resolved entry EXACTLY on all four operations -- _find_label_by_entry and AddComponent's target resolution are NOT the bug. Better still, the AFTER-side relocated-item search now shows the reparent mechanism working CORRECTLY: after operation 4, BOTH l-bracket-assembly_1 AND l-bracket-assembly_2 (the two instances of the shared prototype) correctly show parent_uid = assembly_1. The actual document manipulation reparent_component performs is sound.

What's actually wrong is narrower and stranger: assembly_1's OWN reported parent_uid flips to as1's uid, and ONLY after operation 4 -- which is also, by simple arithmetic, the exact operation that empties as1 completely (all four of its original children -- rod-assembly, plate, and both l-bracket-assembly instances -- have been moved out by that point). Nothing in reparent_component's code ever touches assembly_1's own component label or as1's, ruling out a direct manipulation bug; this points at parse_doc()'s own tree-walk or XCAF's UpdateAssemblies() behaving differently once an assembly transitions to zero children -- exactly the scenario this codebase's own create_new_assembly docstring already flagged as fragile ('an assembly with NO children may not survive a STEP save/reload').

Diagnostic added: as1's own presence and remaining-child count, printed directly after each operation's parse_doc(), using data the EXISTING test sequence already produces -- no new test needed, just visibility into exactly when the empty-assembly transition occurs, to confirm or refute the correlation with certainty rather than inference from arithmetic.

### Lesson for future development

**A correlation this specific (fails on operation N, succeeds on operations 1 through N-1, where N happens to be exactly when a structural precondition changes) is worth testing directly rather than trusting as circumstantial** -- 'as1 becomes empty on op 4' was derivable from Doug's own data by counting, but counting is not confirming; the codebase already carries a WRITTEN warning about empty-assembly fragility, which is exactly the kind of documented risk that should be checked first when a symptom's timing lines up with it, rather than chased as a coincidence.

## Session 72 (cont'd): RESOLVED -- a genuine stack-imbalance bug in parse_components, closing out BOTH the reparenting anomaly AND the Session 71 create-new-assembly deferred issue

Doug's own insight -- connecting today's reparenting anomaly to yesterday's 'stator-asy nested under rotor-asy instead of becoming its sibling' report from Session 71 testing -- was the key that broke this open. Both trace to ONE confirmed bug in parse_components's tree walk, found by careful re-reading rather than guessed:

```
self.assy_loc_stack.append(a_loc)          # ALWAYS pushed, for every assembly component
self.assy_entry_stack.append(ref_entry)
self.parent_uid_stack.append(c_uid)
...
if r_comps.Length():
    self.parse_components(r_comps, ...)    # the matching pops live at the END of THIS call
```

The three pops lived exclusively at the end of the recursive parse_components call -- which only runs `if r_comps.Length()`, i.e. only if the assembly has at least one child. For an EMPTY assembly, the push fires unconditionally but the recursive call (and therefore its pops) never happens at all. parent_uid_stack (and the loc/entry stacks) stayed one level too deep for the rest of that walk -- every sibling processed afterward read parent_uid_stack[-1] as the EMPTY assembly's own uid instead of its real parent, mis-parenting it as a CHILD of the empty assembly instead of a sibling.

This single mechanism explains both reports precisely:
- **Session 71's deferred issue** (create-new-assembly places sequential assemblies under the most recent one instead of as siblings): a freshly created assembly is EMPTY by construction (create_new_assembly's own docstring: 'an empty compound... populate it before saving'). The very next parse_doc() walk hits it, pushes, finds zero children, never pops -- and whatever sibling assembly gets created/discovered next inherits the empty assembly's uid as its parent.
- **This session's reparenting anomaly**: as1 empties out after its fourth and final original child is dragged away; the same push-with-no-pop leaves assembly_1 (as1's next sibling under 'top') mis-parented under as1.

Both symptoms were the SAME bug wearing two different costumes -- one triggered by intentionally creating an empty assembly, one by incidentally emptying an existing one through reparenting. Doug's cross-session pattern-matching found the connection before the code reading confirmed it.

**Fix**: moved the three pops to be paired DIRECTLY with their push, inside the assembly branch itself, executing unconditionally regardless of whether the recursive call happens -- every push now has exactly one guaranteed pop. Added the same symmetry to parse_doc()'s own root-level push (not load-bearing, since these stacks reset at the top of every parse_doc() call regardless, but kept paired on principle -- a push without its own pop is exactly the bug pattern just fixed, even where it happens not to bite).

All Session 72 diagnostic instrumentation (four rounds, across reparent_component) removed now that the actual root cause -- in an entirely different function, parse_components, never reparent_component's own logic -- is confirmed and fixed. reparent_component itself checked out clean in every round of testing; it was never the problem.

**Session 71's deferred assembly-nesting issue is CLOSED by this same fix** -- no separate investigation needed.

### Lesson for future development

**The user's own memory of a DIFFERENT session's bug report can be the single most valuable diagnostic input available** -- four rounds of increasingly precise instrumentation in THIS session had narrowed the search to 'something about parse_doc's tree walk, correlated with an assembly becoming empty' -- genuinely useful progress, but Doug's recollection of an unrelated-seeming symptom from a PRIOR session ('the same thing happened when I created two sibling assemblies') supplied the missing piece: not just WHEN the bug fires, but that it fires on ANY empty assembly, confirming the mechanism was general rather than specific to reparenting. Cross-session pattern-matching by the person who has watched the system misbehave in multiple contexts is a search strategy no amount of single-session code reading reliably replicates.

## Session 72 (cont'd): CONFIRMED FIXED by Doug -- both symptoms resolved, committing. One new finding noted for tomorrow.

Doug confirmed: new assemblies no longer nest under an emptied assembly, and multiple sibling assemblies can now be created correctly. Committing this fix.

**New finding, not yet investigated** (Doug, in passing, heading offline): after dragging all 4 of as1's original components out to the new assembly, then dragging them all BACK into as1, they did NOT return to their previous positions within as1. Given today's confirmed world-position-preserving math in reparent_component (new_local = parent_world.Inverted() x part_world), and given as1 itself was briefly EMPTY during this round-trip (exactly the condition the stack-imbalance bug also hinged on), this deserves a fresh look -- worth checking whether as1's OWN world_loc/inv_loc get computed differently once it has re-gained children after being empty, or whether something about re-populating a previously-emptied assembly's label structure behaves differently than populating one that was never emptied. Not diagnosed; flagged for the next session.

**Doug's next stated direction**: explore whether Creo E/D-style reparenting (move a component in the tree with NO change to its position in the viewport, as opposed to the current world-position-preserving-via-recomputed-local-transform approach) is achievable while remaining fully XDE-compliant. To take up next session.

## Session 72 (cont'd): the stack-imbalance-corruption theory is DISPROVEN -- Doug's retest showed identical behavior with the fix in place

Doug reran the exact original comparison with today's stack-imbalance fix applied: identical movement behavior observed. This cleanly disproves the hypothesis that the apparent position-reverting was a downstream consequence of the (now-fixed) parse_components stack corruption -- worth stating plainly rather than quietly abandoning, since a disproven theory with real evidence is progress, matching this session's established discipline.

**Doug's new, sharper hypothesis**: the component's local transform doesn't survive the remove-from-old-parent / add-to-new-parent round trip at all -- RemoveComponent dissolves the old component label (transform included), and AddComponent creates a fresh one that ends up at IDENTITY rather than the carefully computed new_local, meaning reparent_component's math might be entirely correct but its RESULT might never actually be making it into the document.

**Diagnostic added**: reads the newly-created component's location straight back via get_label_location() (the same helper used everywhere else in this codebase) immediately after AddComponent returns, and prints it directly alongside the new_local value that was passed in. If AddComponent's label-based overload isn't applying the location argument as expected, this will show new_local as non-identity and the readback as identity -- a direct, unambiguous confirmation or refutation of Doug's hypothesis, no further inference required.

## Session 72 (cont'd): RESOLVED -- reparent_component's own math was correct all along; it was reading the WRONG WORLD-LOCATION SOURCE for assemblies

Doug's readback diagnostic delivered the clean, decisive answer: new_local (passed into AddComponent) EXACTLY matched what was read back off the newly-created label, on all four operations -- AddComponent applies the location correctly, disproving Doug's hypothesis about the label-based overload dropping it. But the data revealed something more precise: new_local ITSELF was identity for three of the four drags (all three ASSEMBLY-type items -- rod-assembly_1, l-bracket-assembly_1, l-bracket-assembly_2) and only genuinely non-identity for the one PLAIN PART (plate) -- a signature too specific to be coincidence.

**Root cause**: `part_world_loc = self.part_dict.get(uid, {}).get('loc', TopLoc_Location())` -- part_dict is populated EXCLUSIVELY for simple parts by parse_components's own branching (`if shape_tool.IsSimpleShape_s(ref_label): self.part_dict[c_uid] = {...}`); assemblies never receive a part_dict entry, only a label_dict[uid]['world_loc']. For every assembly-type drag, `self.part_dict.get(uid, {})` silently returned an empty dict, and `.get('loc', TopLoc_Location())` fell through to a FRESH IDENTITY default -- not because the assembly's real world location was identity, but because the lookup was checking the wrong dictionary entirely for anything that wasn't a leaf part.

**Fix**: part_world_loc now branches on `label_dict[uid].get('is_assy')` -- assemblies read their world location from label_dict[uid]['world_loc'] (the SAME field parent_world_loc already correctly reads for the destination, just never applied to the SOURCE when the source was itself an assembly); simple parts continue reading part_dict as before. Diagnostics removed; reparent_component's core algorithm (parent_world.Inverted() x part_world) was never wrong and needed no changes -- only its INPUT for one of its two categories of draggable item was wrong.

This also fully explains Doug's original Creo-comparison finding, retroactively: 'the plate didn't move' wasn't the plate being special or lucky -- it was the ONLY one of the four dragged items whose world location was ever being read CORRECTLY in the first place. The other three were being silently computed against a phantom identity location instead of their real one, for the entire history of this feature.

### Lesson for future development

**A dictionary lookup with a default value can hide a category error as a plausible-looking zero** -- `.get(uid, {}).get('loc', TopLoc_Location())` never raised an exception, never printed a warning, and returned a perfectly well-formed, valid TopLoc_Location object every time -- it just happened to be the WRONG one, for an entire category of input (assemblies) that the function's own docstring explicitly claims to support ('move a component to a new parent assembly'). The bug was invisible to every test that happened to move a simple part, and Doug's specific choice to test assemblies (not just leaf parts) -- itself lifted directly from a standing note in this very function's own comments asking for exactly that test -- is what surfaced it.

# Session 73: RESOLVED -- STEP save bloat (2.5-2.6x) traced to display tessellation mutating the live document in place

Doug's real-world find: a 14MB Onshape-exported STEP file grew to 35.6MB on a pure KodaCAD load/save round trip (no edits), while a CAD Assistant round trip only grew to 14.7MB. Diagnosed with a text-based STEP entity-count comparison (grep on the plain-text ISO 10303-21 format, no CAD kernel needed) rather than guessed:

- MANIFOLD_SOLID_BREP, NEXT_ASSEMBLY_USAGE_OCCURRENCE, ADVANCED_FACE, B_SPLINE_SURFACE, CYLINDRICAL_SURFACE, PLANE: ALL IDENTICAL between the original and round-tripped file (after correcting a line-wrapping artifact in the first count -- OCCT's writer wraps long entity definitions across multiple lines, unlike Onshape's; re-counted on semicolon-delimited logical lines). Sharing, hierarchy, and geometric representation type were completely unaffected -- ruling out two strong initial hypotheses (loss of XDE shared-instance references; display-only NurbsConvert leaking analytic-to-NURBS conversion into the saved document) with real evidence.
- CARTESIAN_POINT: 73,153 -> 192,123, a 2.63x increase -- matching the reported file-size ratio almost exactly, with every other structural count unchanged. Same topology, 2.6x the points: the signature of a supplementary mesh representation being written alongside unchanged exact geometry, not a structural or sharing change.
- Confirmed the writer never took the '/'-unwrap/rebuild_imported_structure path (that print never appeared in Doug's actual save-run terminal output) -- ruling out cross-document shape copying as the mechanism.

**Root cause, found by reading draw_shape()'s display-prep code exactly**: `shape = part_data["shape"]` reads the SAME shape object that backs the part's label inside dm.doc -- not a copy. For the common case (a part that does NOT trigger the analytic-selection NurbsConvert workaround -- explicitly 'the common case' per Session 61's own comment), shape is never reassigned before `BRepMesh_IncrementalMesh(shape, ...)` runs. BRepMesh_IncrementalMesh does not return a new shape; it attaches Poly_Triangulation mesh data directly onto whatever TopoDS_Face objects it's given, IN PLACE. Every part ever displayed in the viewport before a save therefore had permanent triangulation mesh data baked directly into the document's own stored geometry -- written out by the STEP writer as supplementary CARTESIAN_POINT entities (mesh vertices) alongside the untouched exact B-Rep, explaining precisely why solid/face/surface counts stayed identical while point count exploded.

**Fix**: draw_shape() now makes an explicit, independent copy (BRepBuilderAPI_Copy) of the shape BEFORE either the NurbsConvert branch or the meshing call -- unconditionally, so display prep can never again mutate dm.doc's own geometry regardless of which branch executes. Caught and fixed a self-introduced bug during this same edit: the cache-identity variable (src_shape, compared via IsSame() against fresh part_data["shape"] reads on every future redraw) was initially captured AFTER the copy, meaning it would have referenced the copy instead of the original -- silently breaking the cache-identity check and causing every part to re-mesh on every single redraw, undoing Session 61's own performance work. Caught before shipping by re-reading the surrounding cache logic; src_shape now captured before the copy reassigns shape.

### Lesson for future development

**An algorithm's documented behavior ('mutates its input in place' vs 'returns a new object') is a fact to verify against, not assume from familiarity** -- BRepBuilderAPI_NurbsConvert (used one branch over) correctly returns a new shape, and it was natural to assume BRepMesh_IncrementalMesh worked the same way; it does not, and that specific difference was the entire bug. The fix's OWN construction then repeated a related lesson from earlier this session (reparent_component's world-location mixup): a value used for two different purposes (working shape for display vs. cache-identity key) needs its OWN clearly-scoped variable, captured at the RIGHT moment -- conflating them, even in the process of fixing an unrelated bug, silently reintroduces a different one.

## Session 73 (cont'd): the copy-fix had zero effect -- both prior hypotheses cleanly disproven; new hypothesis is a writer configuration gap, not a document bug at all

Doug's retest was decisive and unambiguous: line count, CARTESIAN_POINT count, file size -- ALL exactly identical to the pre-fix run, down to the digit. Confirmed the fix genuinely was in effect (grep -c BRepBuilderAPI_Copy mainwindow.py returned 2) -- ruling out 'the fix wasn't tested' as an explanation. The display-prep-mutation hypothesis is dead: correctly implemented, verified in effect, zero impact on the bloat.

Also checked and ruled out: the ORIGINAL Onshape file has zero tessellation-related STEP entities (TESSELLATED_SHAPE_REPRESENTATION, TRIANGULATED_SURFACE_SET, COMPLEX_TRIANGULATED_SURFACE_SET, COORDINATES_LIST, POLYGONAL_FACE_SET all grep to 0) -- the source file is clean; nothing is being read in and passively re-emitted either.

Two real hypotheses, tested with real data, both cleanly dead. Reconsidered from scratch: identical topology (solids/faces/surfaces unchanged) with 2.6x more points, independent of ANYTHING the document pipeline does, is the textbook signature of a well-known OCCT STEP-writer default -- writing a redundant 2D parametric-curve representation (PCURVE) for every edge, alongside the 3D curve that's written regardless. PCURVEs are geometrically reconstructable from the 3D curve + surface already present; they're a reader-convenience, not required data, and different STEP writers default this setting differently. Checked: this codebase's save path had NEVER set any Interface_Static writer parameters at all -- every save has used OCCT's verbose default, unconditionally, for the project's entire history.

**Fix**: Interface_Static.SetIVal_s("write.surfacecurve.mode", 0) at both writer-construction sites (the method save_step_doc and the module-level save_step_doc function -- two separate call sites needing the identical change). This is a pure writer-verbosity knob, not a document-correctness change -- unlike the two disproven hypotheses, which involved document/mutation logic that could have had real side effects if wrong, disabling PCURVE writing can only reduce file size or do nothing; it cannot corrupt geometry, since nothing is being removed from the 3D representation itself.

Guarded defensively (try/except, falls back to OCCT's default verbose behavior with a printed warning) since the exact Interface_Static.SetIVal_s signature could not be verified against a live OCP install in this sandbox -- given this touches the save path specifically, a wrong assumption must degrade to 'larger file' rather than 'broken save'.

### Lesson for future development

**Two cleanly disproven hypotheses, each confirmed dead with real evidence, is not a failure of the investigation -- it's the investigation correctly ruling out the document/mutation category entirely** and redirecting attention to the one category that hadn't been checked: writer CONFIGURATION, as opposed to writer INPUT. 'Same topology, more points, unrelated to anything the pipeline does' was the data pointing at configuration all along; it took two ruled-out mutation theories to arrive at asking 'what does the writer choose to include, independent of what it's given' rather than 'what did we accidentally give the writer.'

## Session 73 (cont'd): CONFIRMED RESOLVED -- 35.6 MB -> 14.2 MB

Doug confirmed: the PCURVE-suppression fix resolved the bloat completely. Round-tripped file size: 14.2 MB, against the original 14 MB and CAD Assistant's own round-trip of 14.7 MB -- KodaCAD's output is now slightly LEANER than CAD Assistant's, not just comparable to it. Session 73 closed.

Investigation shape worth remembering: two well-reasoned, plausible hypotheses (display-prep tessellation mutating the live document; embedded source-file mesh data being passively re-emitted) were each tested with cheap, real diagnostics and cleanly disproven -- not wasted effort, but the necessary elimination that pointed at the actual, simpler cause: an unset OCCT writer default, unrelated to anything KodaCAD's own document-handling logic does.

# Session 74: Rad and Ang calculator buttons wired up

Doug's request: activate the calculator's 'Rad' (radius of 2D circles/arcs or 3D circular/arcuate edges) and 'Ang' (signed angle between 2 coplanar lines/edges) buttons, previously bound to self.noop. Face-to-face angle measurement explicitly deferred by Doug as seldom-needed extra complexity -- not built.

Followed the EXISTING distPtPt/edgeLen pattern precisely: a public entry method (collect-if-needed, else compute+display+chain) paired with a callback/collector, engine-path-first (2D workplane catch) with a 3D OCCT-pick fallback, exactly like distPtPtC's own precedent -- including its comment-documented reasoning for why the engine path is tried before OCCT selection.

**radMeas/radMeasC**: single pick. Engine path uses a PORTED copy of m2d.py's _nearest_circle_ent (mainwindow has no live reference to the a2d toolset instance -- ported locally rather than reaching across modules, matching distPtPt's own established precedent) -- radius comes DIRECTLY from the workplane's own ccirc/carc data, no geometric computation needed. 3D fallback: BRepAdaptor_Curve, GeomAbs_Circle covers both full circles and arcs (an arc is a circle curve with First/LastParameter bounding the arc portion) -- .Circle().Radius().

**angMeas/angMeasC**: two picks, SAME kind required (both 2D or both 3D -- mixing rejected with a clear message, matching Doug's 'on a workplane OR 3D edges' wording exactly). 2D: FULLY SIGNED CCW, using each line's canonical (-b,a) direction from its (a,b,c) coefficients and standard UV-space atan2(cross,dot) -- well-defined and reliable, matching Doug's 'clock face is the front face of the workplane' framing directly, since this codebase's workplanes are right-handed U/V/W systems. 3D: reports the UNSIGNED magnitude (0-180 deg) as a DELIBERATE, NAMED v1 scope decision -- true 'outward face' sign determination requires walking topology (TopExp ancestor maps, adjacent-face normal evaluation) that wasn't attempted blind, matching Doug's own stated preference for lean scope (he deferred face-angle measurement for the identical reason). Flagged explicitly in the docstring and in this log entry, not silently under-delivered.

**A real math bug caught and fixed before shipping**: the first draft computed the 3D cross-product magnitude via gp_Dir.Crossed() -- but gp_Dir.Crossed() returns ANOTHER gp_Dir, which OCCT always re-normalizes to unit length, meaning the magnitude would have been exactly 1.0 for every pick regardless of the true angle (every 3D angle measurement would have silently returned some fixed, wrong value). Caught by reasoning through what the OCP types actually represent, not by testing (no live OCP in this sandbox). Fixed by computing the cross product from raw component extraction (.X()/.Y()/.Z(), unambiguous on any gp_Dir/gp_Vec) with plain Python floats instead of relying on an unverifiable gp_Vec(gp_Dir) constructor overload -- sidesteps the OCP-signature-uncertainty risk entirely, matching the same plain-float approach the 2D branch already uses.

### Lesson for future development

**A geometry library's 'unit vector' type is a promise, not a convenience** -- gp_Dir exists specifically to GUARANTEE unit length, and every operation defined on it (including Crossed()) upholds that guarantee by re-normalizing its result. That's exactly correct behavior for gp_Dir's own purpose, and exactly wrong for extracting a cross-product's true magnitude, which is the whole point of using magnitude to recover sin(angle). The type doing precisely what it promises was the source of the bug, not a malfunction -- a reminder to ask 'what does this type guarantee' before reaching for an operation on it, especially when the operation's return type matches the input's.

## Session 74 (cont'd): field testing found real bugs -- radius NurbsConvert issue confirmed and fixed, angle mystery still open, a real math bug caught before shipping

Doug's methodical test of as1-oc-214.stp surfaced a cluster of distinct issues, sorted by confidence:

**1. RESOLVED -- 3D radius failures on rod/nut/plate holes.** Doug's own hint ('we've had difficulties with circular edges of cylindrical shapes') pointed straight at Session 60/61's analytic-pick NurbsConvert workaround. Confirmed against that function's own comment: rod (~90% cylindrical) IS converted; plate (~5-15%, holes only) is explicitly EXEMPT. NurbsConvert changes a circular edge's curve type from GeomAbs_Circle to GeomAbs_BSplineCurve for DISPLAY -- radMeasC's original type check only recognized GeomAbs_Circle, so any part whose display copy was converted failed measurement even though the edge genuinely is circular. (Plate's own failure has a DIFFERENT cause than NurbsConvert, since plate is exempt -- likely a curve natively represented as B-spline in the source STEP file, unrelated to this codebase's own conversion logic. The fix below covers both causes identically.)

Fix: a genuine 3D circumcenter fit (_circumcenter_3d) as a fallback for any edge whose curve type isn't GeomAbs_Circle -- samples 7 points along the curve, fits a circle from 3 of them, verifies the other 4 are consistent (within 1e-4 relative tolerance) before trusting the result. Same 'sample and verify, don't trust the declared type' philosophy as this codebase's existing 2D edge-projection code, now with a genuine 3D equivalent. The circumcenter formula itself had a REAL SIGN BUG in its first draft (cross-product order reversed -- caught by hand-deriving a test case and running it numerically BEFORE wiring it into the tool, not by testing the tool itself: distances of 1.0/3.0/2.24 from three points that should all be exactly 1.0 from a true circumcenter, an unambiguous, unmissable numerical failure). Corrected order verified against a genuine tilted 3D circle with known center/radius -- recovered to machine precision (~1e-16 error).

**2. NOT YET RESOLVED -- angle tool never acknowledges ANY pick (2D or 3D), status bar stuck on 'Pick the FIRST...'.** Read angMeasC fresh, multiple times, found no logic error; traced the full callback dispatch chain (registerCallback/clearCallback/call_select_callbacks) and ruled out stale-callback accumulation as a cause -- each callback in the dispatch list is wrapped in its own try/except with a full traceback print, so one failing callback cannot silently block a later one, and registerCallback correctly clears the old registration before appending the new one. Root cause NOT identified by code reading alone this round. Added an unconditional diagnostic print at the very top of angMeasC -- will show definitively whether the callback is even being invoked for these picks, the one fact that would immediately split the remaining hypothesis space (never called -- something wrong with how the tool arms itself; called but silently short-circuits -- something inside the function body reading data it doesn't expect).

**3. FIXED -- measured/rejected geometry stayed visibly highlighted until the next click.** A real, if minor, UX bug affecting all four measurement tools (Dist/Len too, though Doug only reported it for Rad -- the mechanism is identical and unreported issues in already-shipped tools are still worth fixing when found). Added a shared _clear_pick_highlight() helper (matching the existing _highlight_viewport pattern's own context.ClearSelected()+UpdateCurrentViewer() convention) and wired it into all four tools' chain-restart points.

**4. LIKELY WORKING, UNCONFIRMED -- ccircs 'can't be picked.'** Traced _on_click's dispatch precisely: call_select_callbacks(None, None, click_xy) fires even when OCCT's own selection finds nothing at all -- click_xy still reaches radMeasC regardless of a ccirc's deliberate never_pick status (by design, from earlier work this project). The engine path (_nearest_circle_ent, driven purely by click_xy -> UV, never by OCCT selection) should therefore measure a ccirc correctly despite it never visually highlighting. Doug's report describes the ABSENCE of highlight, not a confirmed measurement failure -- these may be the same, expected, by-design behavior read as broken due to a genuine UX gap (no hover/pick-marker feedback for this tool, unlike the sketch tools' own marker system). Not fixed this round -- flagged as a real but SEPARATE, lower-priority UX polish item, pending Doug's confirmation of whether measurement itself actually succeeds on a near-click.

### Lesson for future development

**A closed-form geometric formula deserves the same 'verify before shipping' discipline as an uncertain API call -- arguably more, since it fails silently and plausibly rather than throwing.** The circumcenter sign error would have run without error, returned a real-looking number, and been wrong by an amount that would only show up as 'this radius doesn't quite match what I expect' during actual use -- far harder to diagnose than a crash. Hand-deriving the formula was necessary but not sufficient; running it numerically against a known test case before it ever touched a picked edge is what actually caught the bug.

## Session 74 (cont'd): RESOLVED -- angle tool's stack-wipe bug, found by comparing against the working tool's own structure

Doug's diagnostic terminal output was fully decisive: angMeasC WAS being called every time, with a valid picked shape, but angStack len=0 on EVERY call, including consecutive picks in the same sequence -- something was wiping the stack between appends, not failing to append at all.

**Root cause, found by comparing against distPtPtC's own (working) structure rather than re-reading angMeasC alone**: angMeasC called self.angMeas() unconditionally after every append, including the FIRST pick, when the stack isn't yet complete. angMeas()'s own logic, seeing len==1 (not 2), falls to its else-branch and calls registerCallback() again -- and since a callback is ALREADY registered from the tool's initial arming, registerCallback() calls clearCallback(), which calls clearAllStacks(), wiping angStack right back to empty. Every single append was immediately undone by the SAME call chain that was supposed to advance the tool to its next step.

distPtPtC never had this problem: it only re-invokes distPtPt() when the stack actually REACHES 2 (the true completion condition), showing a plain progress message directly in between rather than re-entering the public method. radMeasC never hit it either, but structurally by accident rather than by correct design -- a single-pick tool's append and completion condition are satisfied in the same instant, leaving no incomplete intermediate state for the bug to live in at all.

**Fix**: angMeasC now matches distPtPtC's proven structure exactly -- append, then check len==1 for a progress message OR len==2 to actually re-invoke angMeas() and compute. Diagnostic print removed now that the mechanism is confirmed.

**Also this round**: highlight-clearing (added last round only on successful/final restart) extended to fire IMMEDIATELY at every rejection point too, in both radMeasC and angMeasC (4 call sites) -- addressing Doug's 'stays highlighted until clicking again' report at its actual source rather than only on the next successful pick. And _nearest_circle_ent's port was diffed directly against the original m2d.py version -- byte-for-byte identical apart from the docstring, ruling out a porting bug as the cause of the ccirc/carc report; combined with the earlier-confirmed dispatch trace (click_xy reaches the callback even when OCCT's own selection finds nothing), the engine path should be measuring ccircs/carcs correctly despite them never visually highlighting (never_pick, by design). Not yet independently confirmed by Doug's own near-click test -- flagged as the next thing to verify, alongside a proposed (not yet built) hover-marker addition for visual feedback on the engine path, matching m2d.py's own existing pick-marker system, if Doug wants that polish as separate, scoped follow-up work.

### Lesson for future development

**When two structurally similar functions behave differently, diff them against each other, not just against your own memory of writing one of them** -- re-reading angMeasC in isolation, repeatedly, found nothing, because the bug wasn't a local error -- it was a missing structural distinction (unconditional vs. completion-gated re-invocation) that only became visible by holding it up against the sibling tool that got that distinction right. The decisive diagnostic data (angStack len=0, always) pointed at WHERE to look; the working tool's own code is what supplied the answer.

## Session 74 (cont'd): 2D angle sign bug -- confirmed and fixed, verified numerically before shipping

Doug confirmed ccirc/carc measurement works correctly (5mm), pending only the visual-feedback follow-up already logged. Also confirmed: 2D angle measurement (both clines and geom lines) computes a real angle, but with the wrong sign.

**Root cause**: an infinite 2D line has no inherent direction. The original code derived a canonical direction (-b, a) from each line's (a,b,c) coefficients -- mathematically consistent, but arbitrary, with no reason to match what a user means by 'the direction of the line I clicked.' Doug's own spec implies the right disambiguation: 'positive values measured starting from the first clicked line' -- direction should be relative to where each line was actually clicked, not an arbitrary convention.

**Fix**: angMeasC's 2D engine path now stores (coefficients, click_uv) instead of a pre-computed canonical direction. angMeas()'s computation step, once both picks are collected, finds the TRUE intersection of the two lines (workplane.py's own intersection()) and derives each line's direction as (click_point - intersection_point) -- unambiguous, and matches what was actually clicked rather than an arbitrary sign convention. Verified numerically before shipping (matching this session's own established discipline after the circumcenter sign-bug catch earlier): a horizontal line clicked toward +U and a vertical line clicked toward +V, crossing at the origin, correctly returns exactly +90.0 degrees going from the first to the second -- the expected CCW result.

**Flagged, not yet fixed**: the identical direction-ambiguity concern likely applies to the 3D edge case too -- a straight edge's own parametric direction (First->LastParameter) is just as arbitrary relative to where it was clicked as a 2D line's canonical convention was, and getting it backwards would report the supplementary angle (180-true) rather than the true one. Doug hasn't been able to test 3D angle accuracy yet (the status-bar bug blocked all 3D testing until this session's earlier fix) -- worth watching for specifically on the next 3D test, though a clean fix isn't as straightforward as 2D's intersection-point approach, since two 3D edges don't always have as clean a common reference point (may share a vertex, may not exactly intersect as infinite lines would). Not guessed at blind; will investigate with real data if Doug's next test shows the same symptom in 3D.

### Lesson for future development

**"Compute an angle" quietly depends on "whose direction convention," and that dependency is easy to bury inside a seemingly self-contained formula.** The atan2(cross,dot) math itself was never wrong -- it was correctly computing the angle between WHATEVER two directions it was given. The bug was entirely upstream, in how those directions got chosen, and it took real user testing (not formula review) to surface it, because the formula "looked right" and even matched a hand-verified test case for the WRONG reason -- any two consistently-chosen directions produce a self-consistent, testable angle; consistency isn't the same as matching what the user meant.

## Session 74 (cont'd): hover-preview marker ported for Rad and Ang, closing two flagged follow-ups at once

Doug's request: give 'Ang' the same anticipatory yellow-square hover glyph the parallel-construction-line tool (parcl) already shows while shopping for a straight element -- 'this is the same situation.'

Read m2d.py's full preview mechanism (_preview_start/_preview_stop/_preview_move/_preview_erase_shapes, plus _pick_marker and the _marker_straight/_marker_circle builders parcl and similar tools already use) to port it faithfully rather than build a stripped-down one-off. Confirmed the self.win./self.display mappings precisely before porting (self.display in m2d.py IS win.canvas._display, per kodacad.py's own M2D(win, display) construction) rather than assuming.

Ported as new MainWindow methods (mainwindow has no live a2d/M2D reference, same reasoning as every other port this session): _uvpnt, _pick_marker, _preview_start_meas/_preview_stop_meas/_preview_move_meas/_preview_erase_shapes_meas, plus two new builder functions -- _marker_straight_meas (wired to Ang, using the already-ported _nearest_straight) and _marker_circle_meas (wired to Rad, using the already-ported _nearest_circle_ent). Building both in one pass closes TWO flagged items at once: Doug's current Ang request, and the ccirc/carc visual-feedback follow-up flagged earlier this session (measurement itself was already confirmed correct; only the hover confirmation was missing).

Wired into radMeas/angMeas's arming (else) branches; a safety-net stop added to clearCallback() (the general 'any tool is done/cancelled' hook) so switching tools or ending the operation mid-sequence can never leave an orphaned marker or move callback behind -- matching m2d.py's own 'single registration, always' discipline for the identical reason.

### Lesson for future development

**A UX pattern the user already trusts elsewhere in the app is often the right answer to 'this feels unfinished,' not a new design question.** Doug didn't ask for a hover marker in the abstract -- he named the exact existing tool that already does the right thing and asked for parity. Reading that tool's real implementation precisely, rather than designing a fresh mechanism from the behavioral description alone, produced a port that's already proven correct in production use, and building it once, generally, closed a second open item for free.

## Session 74 (cont'd): RESOLVED -- 2D angle used the raw, off-axis click position instead of the point's true projection onto the line

Doug's report ('measurement is based on cursor positions instead of the angle between the actual lines selected') pointed precisely at a real flaw in the previous round's own fix: the direction-from-intersection approach used the RAW click uv as the far point, not a point actually on the line. A real click is essentially never pixel-perfect on the line -- it lands a few pixels to one side -- and that off-axis offset, measured relative to the intersection, rotates the computed direction by a real amount. Worse the closer the click is to the intersection, since the same small perpendicular miss produces a larger angular deviation at a shorter radius.

Verified numerically before and after: a true 90 degree angle (horizontal/vertical lines through the origin), clicked realistically close to the intersection with a small 0.05-unit off-axis offset on each pick, computed as 71.08 degrees with the raw click position -- a real, meaningful error, not a rounding artifact. Projecting each click onto its own line first (workplane.py's proj_pt_on_line, the SAME function this session's hover-marker already uses to place its glyph) recovers exactly 90.0 degrees.

**Fix**: angMeasC's 2D engine path now projects the click onto the matched line immediately, storing the projected point (guaranteed to sit exactly on the true line) rather than the raw click uv. angMeas()'s computation logic itself needed no changes -- it already correctly derived direction from (stored point - intersection); the stored point just needed to actually BE on the line.

### Lesson for future development

**A fix can be correct in its formula and still wrong in what it's fed.** Last round's intersection-relative direction approach was the right idea, verified against a hand-picked test case that happened to use an exact, on-line point -- which is exactly the case real clicks never produce. The bug wasn't in the math; it was in an implicit assumption (the click position IS a point on the line) that held in the test but not in practice, and only real usage against a real, imprecise human click was positioned to catch it.

# Session 75: '2 Points' positioning method -- workplane points now acknowledged, same fix pattern as distPtPtC/angMeasC

Doug's report: the Position dialog's '2 Points' method's workplane points highlighted (the snap-engine catch glyph) but were never acknowledged on the status bar -- 3D vertex picks worked fine. Immediately recognizable as the same bug CLASS already found and fixed twice this project (distPtPtC originally, Session 63; angMeasC, Session 74): a callback that only ever handled a genuine OCCT-selected TopoDS_Vertex, with no engine path at all for a workplane catch point (an intersection, endpoint, or Ctrl+Shift center/midpoint) that isn't necessarily backed by any real TopoDS_Vertex to begin with.

Confirmed by reading position_dialog.py's _point_pick_callback directly: it downcast every shapeList entry straight to TopoDS.Vertex_s(shape), with no fallback and no workplane-catch handling whatsoever -- a workplane pick would either produce an empty shapeList or fail the downcast silently (printed to terminal only, never surfaced to the status bar), exactly matching Doug's symptom.

**Fix**: ported distPtPtC's own established engine-path-first pattern (screen_to_uv -> find_snap -> uv_to_world for a workplane catch; TopoDS.Vertex_s + BRep_Tool.Pnt_s as fallback for a genuine 3D vertex) into _point_pick_callback, translating self. -> self.main_win. throughout (position_dialog.py's PositionDialog class holds a live main_win reference, confirmed already in use for registerCallback/canvas/statusBar elsewhere in the same method). Both paths converge on a plain gp_Pnt fed into position_math.Vec3.from_gp() identically -- confirmed type-compatible before shipping (uv_to_world returns a world gp_Pnt; from_gp accepts anything exposing .X()/.Y()/.Z(), which both sources satisfy the same way). A workplane catch and a 3D part vertex can now be used interchangeably as the two points, matching distPtPtC's own established behavior.

### Lesson for future development

**A bug pattern found and fixed once is worth searching for elsewhere in the codebase, not just remembering as a one-off.** This is the THIRD point/edge-picking callback in this project found missing an engine path for workplane catches (distPtPtC, angMeasC, now _point_pick_callback) -- each one built independently, each one defaulting to 3D-only OCCT selection because that's the more obvious, more discoverable path, and each one silently failing on a workplane pick until real usage surfaced it. Worth a deliberate pass, sometime, checking every OTHER SetSelectionMode*-based picking callback in this codebase for the same gap, rather than waiting for each one to be reported individually.

# Session 76: 'Align Gizmo to Active Workplane' -- rotate about a remote, tilted axis via Nudge

Doug's request: a button on the Position dialog to place the AIS_Manipulator gizmo at the active workplane's origin, axes aligned to its U/V/W, so Nudge can rotate about a remote axis (his stated use case: rotating an assembly about a workplane's axis rather than its own center).

**Confirmed Doug's guess**: attach_manipulator()'s own comment states plainly that AIS_Manipulator positions itself at the attached object's center by default -- exactly as suspected.

**Important finding surfaced before building anything**, changing the actual scope of the fix needed: _apply_nudge's rotation axes were hardcoded to world X/Y/Z (gp_Dir(1,0,0) etc.), literally, per that code's own prior comment ('about world X/Y/Z'). The pivot POINT correctly already came from the manipulator's position -- but the rotation DIRECTION was always world-aligned regardless of where the gizmo sat. Repositioning the gizmo alone would have fixed the pivot location while silently leaving rZ still spinning about world Z, not the workplane's own W, for any workplane that isn't world-axis-aligned -- which would have delivered something that LOOKED like the requested feature but didn't actually solve Doug's stated problem for a tilted workplane. Built both pieces rather than the half that was explicitly asked for.

**Added to koda_viewport.py**: manipulator_axes() (reads the gizmo's current full orientation as plain-float (origin, x_dir, y_dir, z_dir) tuples -- matching this project's own established preference for avoiding uncertain OCP object round-tripping where plain values suffice) and reposition_manipulator(origin, w_dir, u_dir) (explicitly relocates/reorients an attached manipulator via AIS_Manipulator.SetPosition(gp_Ax2(...)), guarded -- this exact constructor overload has no live OCP install in this sandbox to verify against, so a failure degrades to a clear status message rather than a crash).

**Added to position_dialog.py**: an 'Align Gizmo to Active Workplane' button between the Nudge dialog's translate and rotate fields (matching the natural workflow order: align first, then type the rotation), wired to _align_manipulator_to_wp -- reads the active workplane's own gp_Pln.Position() (a gp_Ax3: origin, W as the main/normal direction, U as the X direction) and calls reposition_manipulator. Clear status messages for both failure cases (no manipulator currently attached; no active workplane).

**_apply_nudge itself updated**: rotation axes now read from manipulator_axes() when a manipulator is attached (whatever its CURRENT orientation is -- default center-of-shape, or workplane-aligned after the new button), falling back to world X/Y/Z only when none is attached, preserving that case's existing behavior exactly.

**Workflow note, worth Doug knowing rather than discovering by surprise**: _apply_nudge re-attaches the manipulator fresh (back to its DEFAULT center-of-shape orientation) after every applied nudge -- correct and expected, since the part has moved, but it means a second workplane-relative rotation needs the Align button clicked again first, not just typing a new rZ value.

### Lesson for future development

**A feature request phrased as a single UI addition can quietly depend on a second, unstated fix elsewhere -- worth checking the full data path before building only the requested piece.** Doug asked for a button; the button alone would have compiled, run, looked correct, and silently failed to solve his actual problem for any non-axis-aligned workplane, since the rotation-axis logic living three call-frames away had never been designed to look at the gizmo's orientation at all. Reading _apply_nudge's actual rotation-construction code -- not just the button's own logic -- is what surfaced this before it shipped as a half-fix.

# Session 77: full redraws on shared-instance creation and every Position dialog move -- switched to the fast incremental reconcile, with a self-caught correctness risk fixed before shipping

Doug's observation: KodaCAD does full viewport redraws (RemoveAll + redraw every part in the document) on creating a shared instance, and on every Nudge/manipulator-release/Mate/Align in the Position dialog -- tedious on a large assembly. He specifically noticed 'Done' does NOT redraw, which was the tell that each of these calls its own refresh independently rather than something the dialog forces as a whole.

Confirmed by reading both code paths directly: mainwindow.py's createSharedInstance and position_dialog.py's _refresh_display (called from three separate places -- _apply_world_move, _on_reverse, _on_back) both did the old, full self.ais_shape_dict.clear() + Context.RemoveAll() + build_tree() + redraw() sequence -- exactly the pattern _incremental_reconcile (Session 65/70) was built to replace for delete and undo/redo, never extended to these two operations.

**Fix**: both now snapshot old_uids immediately before their own document-modifying call (set_component_location or create_shared_instance -- both confirmed, by reading their own docstrings, to call parse_doc() internally, so the snapshot must happen BEFORE, not after) and use _incremental_reconcile instead of a full wipe. create_shared_instance's own docstring confirms it only ever ADDS a new component reference, never touching any existing one -- the default, fastest redraw_all_survivors=False path is provably safe there, no special-casing needed.

**A real correctness risk caught and fixed before shipping, not discovered as a follow-up bug report**: set_component_location only replaces the MOVED component's own label -- for a leaf part this is fully safe (its own docstring: other shared instances are untouched), but for an ASSEMBLY (Doug's own stated use case from last session -- 'I have an assembly which I want to rotate'), only the assembly's own component gets a fresh uid; its CHILDREN keep their original uids, since their own labels were never touched, only their ancestor's location changed. Their computed world position genuinely changes on the next parse_doc(), but the default fast path would have silently skipped redrawing them as 'unchanged survivors' -- every child of a moved assembly would have gone stale on screen, precisely for the use case this whole feature area serves. _refresh_display now checks whether self.uid (the just-moved item) is an assembly and passes redraw_all_survivors=True in that case only, keeping the fast default path for the (more common) plain-leaf-part move.

### Lesson for future development

**A performance fix and a correctness fix are easy to conflate, and the second one is invisible until you ask 'what else could this uid's neighbors be hiding.'** The straightforward version of this fix (just call _incremental_reconcile everywhere set_component_location is used) would have shipped, looked correct, sped up every leaf-part move genuinely, and silently left every assembly move's children stale on screen -- a regression disguised as an optimization, and one that would have hit exactly the workflow (rotating an assembly) the immediately preceding session was built to support. The fix wasn't 'add the fast path' -- it was 'add the fast path, then ask which of its own preconditions this specific caller might violate.'

## Session 77 (cont'd): REGRESSION -- redraw_all_survivors was the wrong tool for the assembly-move fix, confirmed by Doug's own timing data and fixed with a targeted alternative

Doug's report: Nudge and Back became EXTREMELY slow (15-20+ seconds) after this session's own fix, on an assembly move -- worse than the friction he originally asked to have removed. His own terminal output made the mechanism unambiguous: '[reconcile] TIMING: total 16.54s -- survivor-loop 16.52s (95 redrawn, 0 skipped)' -- 95 parts redrawn, for a move he correctly noted only involved 4.

This was a real mistake, not a subtlety: redraw_all_survivors=True does exactly what its own name says -- it redraws EVERY surviving uid in the ENTIRE document. That's the correct, necessary brute-force answer for undo/redo, where the caller genuinely has no way to know which uid(s) an OCAF undo/redo delta actually touched. It is the WRONG tool for a Position-dialog assembly move, where the caller knows EXACTLY which subtree needs it -- the moved assembly's own descendants, not the other 91 unrelated parts sitting elsewhere in the document. Using the blanket flag for a KNOWN, SMALL, PRECISELY-IDENTIFIABLE set was strictly worse than doing nothing extra at all for every part not involved in the move.

**Fix**: _incremental_reconcile gained force_redraw_uids -- a specific set of uids to redraw regardless of survivor status, independent of and complementary to redraw_all_survivors (kept, unchanged, for undo/redo's genuine 'don't know what changed' case). _refresh_display now computes the moved item's actual descendant part uids via get_descendant_part_uids -- the SAME, already-proven method _reattach_manipulator has used successfully all along for exactly this purpose (finding every displayed shape that needs to move in lockstep during a drag) -- and passes that specific, small set instead of the blanket flag. Confirmed safe for both cases by reading get_descendant_part_uids' own implementation: for a leaf part it returns just [uid] itself (redundant with, and harmlessly absorbed into, what genuinely_new already redraws); for an assembly it returns exactly its own descendant leaf parts, nothing more.

### Lesson for future development

**A parameter's name is a promise about its blast radius, and reusing an existing flag for a differently-scoped problem breaks that promise even when the flag's own logic is completely correct.** redraw_all_survivors never malfunctioned -- it faithfully redrew every survivor, exactly as designed and as its name says. The bug was entirely in choosing it for a case where 'every survivor' was never the right set to begin with. The fix wasn't a correction to existing logic; it was recognizing that 'I know precisely what changed' and 'I have no idea what changed' are different problems that deserve different mechanisms, even when both currently show up as the same boolean-shaped decision at a call site.

## Session 77 (cont'd): Undo/Redo -- targeted redraw via plain-number location comparison, replacing the blunt redraw_all_survivors default for the common case

Doug confirmed the assembly-move fix worked (15-22s -> ~1s for Nudge/drag/Back/shared-instance) but found the NEXT bottleneck immediately: Undo, on the now-99-part document, took 22+ seconds -- '99 redrawn, 0 skipped'. This is Session 70's own redraw_all_survivors=True, a deliberate, documented choice (not a bug introduced this session) made because undo/redo genuinely has no cheap way to know which uid an OCAF delta touched -- but the DOCUMENTED CONDITION for revisiting it ('if undo/redo speed on large models becomes its own problem') has now been met directly.

**The signal used this time is different in kind from what failed before**: Session 65's IsSame()-based caching attempt compared SHAPE IDENTITY (an OCCT handle/pointer-level comparison) and was confirmed unreliable -- shape identity does not survive a re-parse reliably in this codebase's usage. Location comparison uses PLAIN NUMBERS instead -- a TopLoc_Location's underlying gp_Trsf 3x4 transform matrix, all 12 values, compared with a small tolerance. Numbers don't carry OCCT's identity-vs-value ambiguity; this is a fundamentally different, much more trustworthy kind of comparison than the one that failed.

**Added**: _loc_differs (compares two locations' full transform matrix numerically, treating ANY exception as 'differs' -- the safe direction, forcing a redraw rather than risking a wrongly-skipped stale part). _refresh_after_history now snapshots each survivor's location before parse_doc() re-reads the document, compares after, and passes only the genuinely position-changed survivors as force_redraw_uids (the same targeted mechanism just built for the Position dialog fix, reused here for a different caller).

**Scope boundary stated explicitly, not glossed over**: this targets the POSITION-change case specifically -- Doug's actual current scenario, undoing a series of moves. Session 70's original, separate risk (an operation that replaces a surviving uid's SHAPE in place without necessarily changing its LOCATION -- fillet/shell's dm.replace_shape) is NOT solved by this fix and NOT made worse by it either: _loc_differs would correctly report 'unchanged' for such a uid (its location genuinely didn't change), landing on the exact same outcome the old redraw_all_survivors=True path was built to avoid. That deeper case still needs the OCAF delta introspection Session 70 explicitly deferred as a bigger, separate task -- left exactly where it was, not silently assumed solved by this narrower fix.

### Lesson for future development

**Two comparisons can look structurally identical (\"compare old vs new, skip if same\") while differing completely in trustworthiness, because what's being compared matters more than the comparison's shape.** Shape identity and numeric location are both 'compare old to new,' but one is comparing whether two references point at the same underlying OCCT object (fragile, contextual, confirmed unreliable here) and the other is comparing whether two numbers are equal (unambiguous, no hidden state). The earlier failure with IsSame() didn't mean 'caching is unsafe here' -- it meant 'THIS PARTICULAR comparison is unsafe here,' a narrower and more useful lesson that made this second attempt possible instead of ruling out the whole category.

# Session 78: two real bugs, both surfaced by Doug's first-ever test of filleting a genuinely shared part -- fixed, not just documented

Doug's report untangled into two genuinely separate problems, neither one a new regression from Session 77's redraw work:

**1. Fillet on a shared instance updated the document correctly but only redrew ONE of the shared L-brackets on screen.** Confirmed by reading replace_shape directly: it correctly targets the SHARED prototype label (its own docstring: 'this updates ALL instances sharing the same referred shape') -- the document data was genuinely correct for both L-brackets. But fillet()/shell() only ever called win.draw_shape(uid) for the ONE uid that was picked -- nothing was redrawing sibling instances' AIS objects, even though their underlying shape data was already right. A latent bug present since fillet/shell were first written, invisible until Doug's first test of filleting a genuinely shared part specifically (his earlier fillet testing, the OCC Bottle work, was on non-shared parts).

Fix: a new shared helper, _redraw_after_shape_replace(ref_entry, old_uids) in kodacad.py, used by both fillet() and shell(). Callers capture ref_entry and old_uids BEFORE calling replace_shape (uid instability across its internal parse_doc() -- the same lesson from Session 72's reparenting investigation applies here identically), then the helper finds every CURRENT instance sharing that same prototype entry and force-redraws all of them via _incremental_reconcile's targeted mechanism (Session 77), not just the one that was picked.

**2. Undoing a fillet left the fillet visibly in place -- exactly the accepted-risk boundary explicitly named two messages ago, now confirmed happening in practice rather than staying hypothetical.** _loc_differs (Session 77) only catches POSITION changes; a fillet changes SHAPE without moving the part, so it correctly (by that mechanism's own honest logic) reported 'unchanged' and got skipped.

Fix: replace_shape now records the STABLE entry (never the uid -- confirmed unstable across its own internal parse_doc()) of every prototype it touches, into dm._shape_replaced_entries. _refresh_after_history (undo/redo) resolves each recorded entry against the just-refreshed label_dict and force-redraws every CURRENT instance sharing it -- covering shared instances for the undo/redo case too, the identical fix just applied directly in fillet()/shell() for the forward case. The list is cleared once consulted, so an unrelated LATER undo/redo doesn't keep re-forcing the same part's redraw indefinitely.

**Noted, not yet fixed -- flagged rather than silently touched or silently ignored**: fillet()/shell() both end with win.setActivePart(uid), using the uid captured BEFORE replace_shape ran -- which, per the same uid-instability fact this whole fix is built around, could already be stale by that point. Not confirmed to be causing a real problem (Doug didn't report anything matching this symptom), and not touched this session without evidence -- worth watching for if active-part state ever seems to land on the wrong item right after a fillet/shell.

### Lesson for future development

**A bug that's been latent since a function was first written doesn't need a recent change to explain why it's only being found now -- it needs someone to finally exercise the specific path that was always fragile.** Neither of today's two bugs came from Session 77's work; both came from Doug doing something for the first time (filleting a genuinely shared part) that happened to land in this session's testing window. Worth remembering the next time a bug appears to correlate with a recent change: correlation in TIME is not the same as causation in CODE, and it's worth tracing the actual mechanism (as done here, reading replace_shape and fillet() directly) before assuming the most recent edit is the culprit.

# Session 79: shell's uncaught exception + a suspected reload crash on a bare-part-only STEP file

Doug's report while collecting tutorial screenshots: Shell failed with a raw Python traceback (`BRep_API: command not done`), and saving/reloading the pre-shell bottle then produced a HARD crash (`terminate called after throwing an instance of 'Standard_NullObject'` -- not a catchable Python exception, kills the whole process). Doug's own hypothesis: might need an intermediate assembly between '/' and 'bottle'.

**Fixed with full confidence -- shell()'s missing exception guard.** Compared directly against fillet(), which already wraps its own equivalent call (`mkFillet.Shape()`) in try/except RuntimeError, added Session 74. shell()'s `mkShell.Shape()` never got the same treatment -- a straightforward inconsistency, now matched. Shell failures for genuinely difficult geometry (wall thickness too large relative to the part, or a face selection that can't leave a valid manifold result) are a real, sometimes-expected OCCT limitation -- this fix doesn't change whether the geometric attempt succeeds, only that a failure now shows a clear status-bar message instead of a raw traceback.

**Traced, fixed, but NOT YET CONFIRMED against Doug's actual file -- the reload crash.** The terminal log pinpoints it precisely: the crash lands between load_stp_at_top's own 'assigning doc' and 'calling parse_doc' prints, and the only thing running in that window (besides a harmless SetUndoLimit call) is repair_unnamed_products(). Reading it closely: it calls shape_tool.GetUsers_s(label, ...) on every unnamed-looking label, INCLUDING free/root shapes, checking 'is this actually a free shape' only AFTER that call, via the returned user count. Doug's saved file has exactly one free shape -- 'Bottle', saved bare with no assembly wrapping it at all (save_step_doc's own '/'-unwrap log: 'exporting Bottle as the file root') -- precisely the untested case of a free shape with zero occurrence context.

Fixed by reordering: free-shape membership is now checked FIRST, via GetFreeShapes (already proven correct elsewhere in this exact file, not a new or unverified call), before any label ever reaches GetUsers_s. A free shape's label can no longer reach the suspected call at all.

Flagged honestly, not overstated: this is a well-reasoned, code-traced hypothesis, not a confirmed fix -- the actual pre-shell.stp file wasn't available to test against directly, and a hard C++-level terminate() (as opposed to the StdFail_NotDone that WAS cleanly caught earlier in the same session) raises real uncertainty about whether Python-level guarding can fully intercept whatever's actually happening at the OCCT layer, if this reordering turns out not to be the whole story. Doug's own practical workaround, likely to sidestep the issue entirely regardless of the code fix's completeness: wrap the bottle in an assembly before saving (create a new assembly, drag the part into it) -- a wrapped part is a component/occurrence, not a free root shape, so it would never reach the code path in question at all, confirmed vs. IsReference_s's own early check.

### Lesson for future development

**Doug's own hypothesis ('needs an intermediate assembly') and the actual code trace converged independently on the same mechanism -- a free shape with genuinely nothing above it in the tree.** That's not a coincidence worth dismissing: a user's structural intuition about where something might be under-tested is often a faster route to the real cause than code archaeology alone, especially for edge cases (a document with only ONE thing in it, and that thing bare) that are easy to never construct while testing normal, assembly-heavy files.

## Session 79 (cont'd): reload crash CONFIRMED fixed; shell exception guard was itself buggy; the real shell failure traced to a corrupted BREP_WITH_VOIDS in the SAVED FILE, upstream of shell entirely

Doug confirmed: pre-shell.stp now loads without crashing -- the repair_unnamed_products reordering fix is confirmed working, not just plausible. Real, positive result.

**A genuine bug in this session's OWN fix, caught immediately from Doug's retest**: the raw traceback still appeared for shell's failure -- `except RuntimeError` did not catch the actual `OCP.StdFail.StdFail_NotDone` being thrown. Broadened both fillet's and shell's guards to `except Exception`, corrected against Doug's own direct evidence rather than the unverified assumption (that fillet's existing RuntimeError guard was 'proven') carried over from copying that pattern.

**With the actual uploaded pre-shell.stp available, investigated the raw STEP content directly (plain-text entity census, the same technique proven earlier this project for the file-size investigation) rather than guessing further at why shell itself fails.** Found something significant: MANIFOLD_SOLID_BREP count is 0; the shape is represented as BREP_WITH_VOIDS('',#34,(#3007)) -- a genuine internal void, not the expected representation for a solid bottle body that hasn't been shelled yet at all. Traced both referenced shells directly: #34 (the outer shell) has 29 faces; #3008 (the shell underlying the 'void', #3007) ALSO has 29 faces -- the exact same count. The saved shape's internal void is a full, complete, reversed duplicate of its own outer surface, not a small defect -- geometrically this is a shape with essentially no real enclosed volume, the outer and 'void' surfaces coincide.

This strongly suggests shell's own StdFail_NotDone was a CORRECT rejection of malformed input, not a shell bug at all -- MakeThickSolidByJoin has no genuine solid material to offset if the input is this degenerate. Points upstream at Fillet (the last real operation before this save, per the tutorial sequence: Extrude -> Fillet -> attempted Shell) as the more likely place a duplicate-shell-as-void defect was introduced, though NOT YET CONFIRMED against which specific operation -- no live OCP in this sandbox to reproduce the fillet step directly and inspect its own output.

**Proposed next diagnostic step, not yet done**: a checkpoint saved right after Extrude, before Fillet, would directly settle which operation introduced the defect -- if the void-duplicate is already present pre-fillet, Extrude is the culprit; if it only appears after, Fillet is. A clean, decisive test matching this session's own established discipline, deferred to Doug's next available round since it requires stepping back through the tutorial sequence again.

### Lesson for future development

**A downstream operation refusing malformed input can look identical, from the outside, to that operation itself being broken -- and the two require completely different fixes.** Doug's shell failure and the raw-STEP investigation both pointed the same direction once the actual saved geometry was inspected directly rather than reasoned about from the failure alone: the fix for 'shell won't work' may turn out to live entirely in whatever produced the shape shell was asked to work on, not in shell's own code at all.

## Session 79 (cont'd): the Session 69 fix's fallback path is firing again -- diagnostic added, possible connection to the earlier BREP_WITH_VOIDS finding

Doug hit the exact NCollection_Sequence::Value signature from Session 69's original fillet regression, in a fresh scenario: delete an assembly (as2), then fillet the bottle. Re-verified the Session 69 fix is genuinely still in place in replace_shape (TDF_Tool.Label_s tried first, old positional heuristic only as fallback) -- this isn't a reverted fix.

Critical detail from the terminal output: the fallback's own except-clause message ('TDF_Tool.Label_s lookup failed...') never appeared -- only the final 'Unable to replace/draw shape' from the outer caller. That means the primary lookup didn't throw; it ran cleanly and simply found nothing, silently falling through to the fragile fallback with zero visibility into why the 'reliable' path came back empty. Added diagnostics on both sides: the primary lookup now reports found/IsNull() explicitly when it comes back empty rather than silently falling through; the fallback now prints the computed positional index against the actual total label count before attempting the lookup that (this time) threw.

**A real, not-yet-confirmed hypothesis worth taking seriously rather than dismissing as coincidence**: if the primary lookup can silently fail (return nothing without throwing), and the fallback's positional guess sometimes lands out of range (a clean, visible crash, as just reproduced) and sometimes lands on a wrong-but-in-range label instead (no crash at all, just a shape write to the WRONG label) -- that second, silent failure mode could be the actual mechanism behind the BREP_WITH_VOIDS duplicate-shell defect found earlier this session in Doug's original pre-shell.stp. Not confirmed; flagged as the leading hypothesis pending the new diagnostic's real output.

**Separately, and left explicitly unresolved**: the hard Standard_NullObject crash on loading pre3.stp fired on the FIRST attempt and did not fire on an immediate second attempt loading the identical file -- non-deterministic behavior on identical input, which rules out this being purely a property of the file's own content. Not investigated further this round; noted as a distinct, still-open thread rather than folded into (or assumed solved by) today's other fixes.

### Lesson for future development

**A fallback that only sometimes throws is more dangerous than one that always does.** The positional-index heuristic's real failure mode was never really 'it crashes' -- it's 'it silently writes to whatever label happens to occupy that position, right or wrong, and only visibly fails when that position happens to be out of range entirely.' A crash is an alarm; a wrong-but-in-range write is not, and may be the more consequential half of this bug's actual impact on Doug's models.

## Session 79 (cont'd): RESOLVED -- the real bug, confirmed by real data: TDF_Tool.Label_s's return value was never trustworthy, discarding a correct result on every single call since Session 69

Doug's diagnostic output was completely decisive: `found=None, candidate.IsNull()=False`. The lookup had ALREADY SUCCEEDED -- a real, valid, non-null label -- every time this code has run since Session 69. The bug was never in the lookup itself; it was in trusting a return value (`found`) that this OCP binding doesn't actually populate as a usable boolean. `if found and not candidate.IsNull()` discarded a correct result on every single call, silently falling through to the fragile positional-index heuristic every time -- not occasionally, not just in edge cases, EVERY time, since the day this fix was written. It had simply never been caught before because the fallback's own guess happened to be right often enough (STEP-imported documents, where the old heuristic's assumptions mostly hold) to go unnoticed.

Fixed: the check is now purely `candidate.IsNull()` -- the only signal that actually reflects whether the lookup found something, confirmed directly from real diagnostic data rather than OCCT documentation assumptions this sandbox has no live install to verify against.

**Also, and this is genuinely good news worth stating plainly**: re-reading Doug's own traceback shows mkShell.Shape() is NOT in the call stack -- the shell operation itself completed successfully this run. The ONLY failure was replace_shape's now-fixed label bug. shell() also gained fillet()'s existing protective structure (the whole erase/replace/redraw sequence in one try/except, recovering via win.redraw() on failure) -- explaining and fixing the 'vanished from viewport, still in tree' symptom directly: erase_shape() had already run before replace_shape failed, and nothing was recovering the display afterward.

**Still open, explicitly not claimed solved by any of this**: the original StdFail_NotDone shell-geometry failure (seen on a freshly-loaded pre3.stp, loaded via a different path -- 'at top' rather than imported into an existing session) and the non-deterministic Standard_NullObject reload crash. Both remain their own separate, unresolved threads.

### Lesson for future development

**A confirmed diagnostic beats a plausible one, and this session is a clean demonstration of the difference.** The earlier hypothesis (silent wrong-label writes explaining the BREP_WITH_VOIDS defect) was reasonable but ultimately a distraction from the actual, much simpler bug -- a return value that was never meaningful in the first place. Doug's insistence on sending real terminal output at every step, rather than accepting 'this should fix it,' is what turned four rounds of plausible-but-wrong theories into one line of unambiguous evidence (found=None, candidate.IsNull()=False) that closed the case outright.

## Session 79 (cont'd): shell fails silently, no error at all -- traced to the same display-cache gap fillet() already needed fixing for, plus a direct diagnostic confirming it

Doug's report is genuinely different in kind from anything else this session: zero terminal output at all, a fully correct interaction (face selected and highlighted, thickness typed and confirmed), yet the part visibly stayed solid. No exception means neither try/except in shell() fired -- the operation ran to completion by its own accounting, but produced no visible change.

Checked shell() against fillet()'s own already-proven fix for a structurally identical situation: fillet() resolves its working shape via `win._display_prep_cache.get(uid)`, falling back to `win.activePart` only if no cache entry exists -- because the geometry a user actually PICKS comes from whatever's currently DISPLAYED, which can be a display-only NurbsConverted copy (Session 60/61's cylindrical-pick workaround) rather than literally win.activePart. shell() never received this same fix -- it used plain `win.activePart` unconditionally. If the picked face belongs to a different shape instance than the one MakeThickSolidByJoin is told to operate on, it has nothing valid within that shape's own topology to remove material from -- and, critically, this is exactly the kind of mismatch that would fail SILENTLY (no matching face found -> no material removed -> operation completes without exception -> nothing visibly changes) rather than throwing.

Fixed by applying the identical resolution fillet() already uses. Also added a direct diagnostic -- not just inferred from pattern-matching -- that walks workPart's own topology and checks whether the picked face is actually found there via IsSame(), printing the result along with which source (cache vs. activePart) was used. This will confirm or refute the hypothesis outright on the next test, rather than leaving it as an untested, pattern-matched guess.

### Lesson for future development

**A fix applied to one tool in a shared-pattern family is worth checking against every sibling tool immediately, not just when each one is separately reported broken.** fillet() and shell() are close enough in structure that they were built from the same template, and Session 69's NurbsConvert-display-mismatch fix was general to any tool that lets a user pick 3D geometry and then operates on win.activePart directly -- shell() was exposed to the identical risk from the moment that fix landed for fillet alone, and simply hadn't been exercised on a part where it mattered until now.

## Session 79 (cont'd): CONFIRMED RESOLVED -- shell's display-cache fix verified in two independent runs

Doug confirmed shell succeeded both ways -- loading pre3.stp fresh, and importing it into an as1/as2 session after deleting as2. The diagnostic delivered exactly the confirming evidence needed: 'workPart source: display cache' and 'found: True' in both runs -- not just 'it worked,' but direct confirmation that this bottle genuinely triggers the NurbsConvert display workaround and that the picked face now correctly resolves within the shape shell() actually operates on. Diagnostic removed; mechanism confirmed, not merely inferred.

This closes the specific 'shell does nothing, no error at all' failure. Two threads from earlier in this same session remain explicitly open and unrelated to this fix: the original StdFail_NotDone geometry failure seen on one particular freshly-loaded-at-top run, and the non-deterministic Standard_NullObject reload crash (fired once, didn't recur on an identical retry). Neither is claimed solved here.

# Session 80: undo/redo froze after the FIRST undo of a multi-fillet/pull/shell sequence -- a real regression from Session 78, found and fixed

Doug's report, from the first full pass of the OCC Bottle tutorial: after Shell, the first Undo click correctly reverted to the pre-shell (fillet-at-neck-base) state -- but every subsequent undo/redo click, in either direction, left the shape frozen on that same result, regardless of position in the undo/redo history.

**Root cause, confirmed by re-reading Session 78's own code**: `dm._shape_replaced_entries` (recording the stable entry of every prototype replace_shape touches, so undo/redo can force-redraw shape-replacing operations that don't move the part) was being CLEARED after being consulted by the first undo. That's correct only if exactly one shape-replacing operation happens before the first undo. Doug's actual sequence -- 12 fillets, Pull (also confirmed to use replace_shape, via mill_pull_dialog.py), a second fillet on the neck, then Shell -- all performed before undoing anything at all, meant the list held several entries by the time Undo was first clicked. That first undo correctly consulted all of them and force-redrew the bottle -- then wiped the list clean. Every later undo/redo step had nothing left to consult; the bottle's own uid and location both stay unchanged across these operations (only its shape changes), so nothing else was left to trigger a redraw either. The display simply stopped updating, permanently, after that first click.

**Fix**: stopped clearing the list. It now persists for the life of the session, growing only when new replace_shape calls happen, and every undo/redo force-redraws every recorded entry's current instances unconditionally. Traded a small amount of possibly-redundant redraw work (occasionally re-drawing a part that was already correct) for guaranteed correctness regardless of how many shape-replacing operations preceded the first undo -- the list itself only ever holds a handful of short entry strings even across a long session, not a real cost either way.

### Lesson for future development

**"Once this specific caller has accounted for it, nothing else needs it" is a claim about ONE caller's usage pattern, not a general property of the data -- and it's exactly the kind of assumption that holds in every test run performed while writing the fix, then breaks the first time a real, longer workflow exercises it differently.** Session 78's own testing undid a single fillet in isolation; Doug's actual tutorial workflow does four shape-replacing operations back to back before ever touching Undo. The fix that looked complete against the case it was built and tested against had a precondition -- 'at most one operation before the first undo' -- that was never written down as a limitation, because it wasn't recognized as one at the time.

# Session 81: the reload crash recurs on save-then-immediate-load in the same process -- diagnostic narrowed, tree-structure question addressed separately

Doug's report: saved bottle.stp, immediately tried to load it in the same running session, crashed with the same Standard_NullObject signature Session 79 investigated. Restarting the app fresh and loading the identical file worked, and the resulting tree showed '/', 'Bottle', 'Bottle' -- different from the earlier '/', '/', 'Bottle_1' pattern. Doug asked whether the two are connected.

**Traced the tree-structure question first, since it has a real, checkable answer rather than needing speculation**: the double-'/' accumulation mechanism (documented directly in load_stp_cmpnt's own docstring: 'importing a saved session nested its / under the current /, one extra level per save+import cycle') belongs to a DIFFERENT function -- load_stp_cmpnt, used for importing a file INTO an existing session. Doug's crash and reload both went through load_stp_at_top instead (confirmed from his own terminal output), which does no such wrapping at all -- it directly replaces dm.doc with the freshly-loaded document. The '/', 'Bottle', 'Bottle' structure this produces looks very plausibly like the CORRECT representation for a bare-part file (a component named after the file's own top-level shape, referring to a prototype of the same name) -- not the same bug wearing a different name. Not yet fully confirmed, but a different, separate mechanism than the one under investigation for the crash, worth keeping apart rather than assuming connected.

**For the crash itself**: Session 79's fix addressed one specific, confirmed cause inside repair_unnamed_products (a free shape reaching GetUsers_s unsafely). Given the crash recurred, either a different mechanism within that same function is at fault, or the actual cause lies elsewhere -- plausibly related to dm.doc/dm.app being directly REPLACED (`dm.doc = doc`) without the PRIOR document/application ever being explicitly closed, which is exactly the kind of thing that could behave differently in a long-running process with an existing live document versus a fresh process with none. Not guessed at with a speculative fix this round -- diagnostic prints added bracketing the repair_unnamed_products call specifically, to confirm or rule out that function as the site before considering the document-lifecycle hypothesis further.

### Lesson for future development

**A user's structural observation ('the tree looks different now, is that related?') deserves an honest, checkable answer, not an assumption in either direction.** Confirming the two symptoms actually run through different functions before treating them as connected -- or dismissing the connection outright -- is the same discipline that's mattered all session: a plausible link is not a confirmed one, and it's cheap to check which function each symptom's log lines actually came from before building a theory on top of an assumed connection.

## Session 81 (cont'd): crash site narrowed definitively -- repair_unnamed_products ruled out, old document/application never explicitly closed before replacement

Doug reproduced the crash on a second, simpler part (a 'can', no 2D construction at all) -- same save-then-immediate-reload-in-the-same-process pattern, same crash, same fresh-process-works-fine contrast. Decisive detail from his log: the diagnostic print immediately before repair_unnamed_products ('calling repair_unnamed_products...') never appeared at all in the crashed run. That function is definitively not this crash's site -- Session 79's fix inside it addressed a real, different, separate bug.

The crash is narrowed to the handful of lines between assigning the new doc/app and that call: `dm.doc = doc`, `dm.app = app`, or `dm.doc.SetUndoLimit(...)`. Most plausible mechanism: the PREVIOUS document and application were simply being overwritten, left for Python's eventual garbage collection to release the underlying OCCT C++ objects at some unpredictable later point rather than being explicitly closed -- exactly the kind of thing that would differ between a session with an existing live document (crashes) and a fresh process with none to replace (works). Also noted: 'Unable to make Shell shape. BRep_API: command not done' appears in this same log -- the same, still-open StdFail_NotDone thread from earlier in this project, unrelated to this fix, not investigated further this round.

**Fix**: explicitly close the previous document/application (`old_app.Close(old_doc)`) before replacing them, giving OCCT a clean, known release point instead of an implicit, deferred one. Guarded with try/except -- this exact Close() call has no live OCP install in this sandbox to verify against, so if it fails for any reason, the code falls back to the previous (crash-prone but at least known) behavior rather than introducing a new failure mode.

### Lesson for future development

**Ruling a function OUT with the same confidence as ruling one IN is real progress, not a null result.** The absence of an expected print statement is exactly as informative as its presence -- it took one bracketing diagnostic to eliminate an entire, previously-fixed function as a candidate and redirect the entire investigation to a completely different, three-line window. Diagnostics earn their keep by narrowing the search space decisively in either direction, not just by confirming what was already suspected.

## Session 81 (cont'd): first fix confirmed ineffective and removed; a different, more promising mechanism identified and tried instead

Doug's retest showed the close attempt itself failing every time: 'cannot close a document that has not been opened'. Traced why rather than accepting the 'no crash' result at face value: create_doc() (used for BOTH the initial session document and every subsequent load, via _load_step's own identical call) creates every document exclusively through app.NewDocument() -- never app.Open(). Confirmed the application instance itself is a genuine singleton (XCAFApp_Application.GetApplication_s()), ruling out a mismatched app/doc pair as the explanation. TDocStd_Application.Close() apparently requires a document that was specifically Open()-ed from disk; a NewDocument()-created one is never eligible, meaning the Session 81 fix would have failed this exact same way on every future load, forever, without exception. Confirmed dead and removed rather than left in as permanent, misleading noise -- the 'no crash' result on that test run cannot be attributed to it, and is more likely the same non-determinism already established for this crash (it fired once on a fresh pre3.stp load and didn't recur on an immediate identical retry, well before any of today's fixes existed).

**A different, structurally more plausible mechanism found while investigating the caller**: load_session() (kodacad.py) calls load_stp_at_top -- which replaces dm.doc -- BEFORE win.redraw(), the function that actually clears win.ais_shape_dict and rebuilds the viewport's own displayed AIS objects. That means every AIS object built from the OLD document's shapes stays alive, referenced by the viewport, throughout the entire load sequence (repair_unnamed_products, parse_doc, everything) -- with nothing clearing them until the very end. If Python releases the old document's underlying C++ object the moment its Python reference is replaced, those still-alive AIS objects would be left holding dangling references to shape data being torn down out from under them -- exactly the kind of mechanism that would only manifest with an existing document to replace, never on a fresh process with nothing loaded.

**Fix**: load_session() now clears win.ais_shape_dict and the display context BEFORE calling load_stp_at_top, not after -- ensuring nothing holds a reference into the old document's shapes at the moment it gets replaced.

**Honesty about confidence level, given the established non-determinism of this exact crash**: this is a well-reasoned, structurally distinct hypothesis from the confirmed-dead first attempt, not a guaranteed fix. A single successful reload cannot confirm it either way, for the same reason the earlier 'no crash' result couldn't. Asked Doug for repeated save-then-reload cycles (not just one) to get an actual sense of whether the crash rate has genuinely changed, rather than treating one data point as conclusive in either direction.

### Lesson for future development

**Removing a confirmed-ineffective fix is as important as adding a new one -- leaving it in place would have meant a permanent, misleading error message shipping to every future load, quietly training whoever reads it to associate a real, honest failure report with a change that never actually did anything.** The instinct to keep a fix 'just in case it's helping somehow' is worth resisting once its own mechanism is directly disproven by the evidence it was supposed to explain.

## Session 81 (cont'd): second hypothesis also disproven -- crash window narrowed to three individual lines, each now bracketed separately

Doug's retest: crashed on the very first reload attempt, at the same location as before. The viewport-clearing fix (clear AIS objects/display before replacing dm.doc, rather than after) was tested directly and did NOT prevent the crash -- ruling out stale AIS-object references as the mechanism, cleanly, the same way the Close() attempt was ruled out last round. Two reasonable, structurally different hypotheses tested and disproven in a row.

Rather than propose a third guess, the remaining three-line window (dm.doc = doc; dm.app = app; dm.doc.SetUndoLimit(...)) is now bracketed individually -- a print after each line -- to pinpoint exactly which single line is the actual crash site, rather than continuing to reason about the group of three as if they were one unit.

### Lesson for future development

**Two independently-reasoned hypotheses failing in a row is itself useful data, not just two dead ends** -- it means the crash is NOT explained by 'the old document isn't cleanly released' in either of the two most natural ways that claim could manifest (an unclosed OCAF document object; dangling viewport references into its shape data). That doesn't mean document lifecycle is irrelevant, but it substantially narrows what kind of mechanism is left standing, and made bracketing the three remaining lines individually -- rather than guessing at a third theory for the group -- the correct next move.

## Session 81 (cont'd): crash site pinpointed exactly -- the old document's own destructor, triggered by the reassignment itself

Doug's granular retest was completely decisive: NONE of the three individually-bracketed prints fired -- not even the first one, immediately after `dm.doc = doc`. A plain Python attribute assignment cannot crash on its own; what it CAN do is drop the OLD document's reference count to zero, and CPython destroys an object immediately (not deferred) the moment that happens -- invoking the old TDocStd_Document's C++ destructor right at that exact line. That destructor throwing Standard_NullObject now explains every observed fact simultaneously: only happens with an existing document to replace (a fresh process has nothing to destroy), unaffected by clearing the viewport first (a separate object graph from the document's own internals, explaining why that fix didn't help), and lands exactly where the diagnostic pinpointed it.

**Fix**: keep every replaced document alive for the life of the process (appended to dm._retired_docs) rather than letting its reference count reach zero at all. This sidesteps the crash at its actual source without needing to understand or fix whatever is failing inside the destructor itself -- which would require live OCP access this sandbox doesn't have, and may be a genuine OCCT/OCP-binding-level issue beyond what's fixable from application code regardless. Trades an unbounded-but-small memory leak (one retired document kept alive per save-then-reload in a session -- not thousands, not per-frame, just per explicit reload) for not crashing.

This is offered with meaningfully higher confidence than the two disproven attempts before it, precisely because the diagnostic data this time pinpoints the exact line rather than a three-line window -- but confidence is not confirmation; Doug's next test is what actually settles it.

### Lesson for future development

**A crash inside what looks like a single, atomic operation (one assignment statement) can actually be two operations layered on top of each other -- the visible one (storing a new reference) and an invisible one (destroying whatever was there before), and only one of the two is actually where the failure lives.** Three rounds of bracketing narrowed a vague 'somewhere in this function' down to a specific line, and understanding that CPython's reference counting makes object destruction a synchronous, immediate side effect of reassignment -- not a vague, deferred GC event -- is what turned 'this line crashes' into an actual, actionable theory about WHY.

## Session 81 (cont'd): CONFIRMED RESOLVED -- six consecutive reload cycles, zero crashes, against a crash that was previously 100% reproducible on the first attempt every time

Doug's test: three reloads per process launch, two separate launches, six total -- no crash, where every prior attempt (across multiple different parts, multiple sessions) had crashed on the very first reload without exception. Diagnostic prints removed now that the root cause is confirmed; the fix (retaining every replaced document in dm._retired_docs rather than letting its reference count reach zero) is kept in place.

Also noted in Doug's log, not investigated -- a separate, unrelated message ('Problem with processing line edit stack') appearing at the start of both process launches. Flagged for its own future session, not conflated with this fix.

### Lesson for future development

**A crash reproducible 100% of the time on first attempt, across multiple different parts and multiple sessions, going to zero-for-six after a change is about as strong a confirmation as empirical testing can offer without a live debugger.** This investigation is a clean example of the discipline that made it tractable: two reasonable, well-formed hypotheses tested and honestly disproven in a row (explicit document Close(); clearing viewport AIS references first), rather than declared successful on ambiguous evidence -- which is what left the search space narrow enough for individual-line bracketing to actually pinpoint the real mechanism on the next round. Neither disproven attempt was wasted; each one eliminated a genuine candidate and left a smaller, more tractable problem behind for the next round to solve.

# Session 82: item 4 (RMB tree-menu duplicates) resolved -- turned out broader than the single pair Doug noticed

Doug's own observation was Delete/Delete Item specifically. Investigation found the same vestige affecting five of six entries in kodacad.py's old popMenu-building block: Set Active, Delete Item, Make Transparent, Make Opaque, and Edit Name were all confirmed duplicates (same target function, sometimes a different label) of entries already added by mainwindow.py's populate_tree_context_menu -- whose own docstring documents it as the deliberate, newer fix for a previously-empty context menu. Only Item Info (win.showClickedInfo) was genuinely unique to the old block.

Fixed: Item Info moved into populate_tree_context_menu (the confirmed-active, canonical menu builder); the entire six-line vestigial block removed from kodacad.py.

### Lesson for future development

**A user's single, specific observation is often the visible tip of a broader, structurally identical issue** -- Doug named one duplicate pair; checking the surrounding code found four more built the exact same way. Worth checking a reported vestige's immediate neighbors before fixing only the specific line named, since the same root cause (an old menu-building block never removed when a newer one replaced it) had produced a small family of near-identical duplicates, not just one.

## Session 82 (cont'd): item 3 resolved -- Fuse removed entirely, per Doug's own call to keep any future boolean-ops work clean

Investigation found fuse()/fuseC() served a genuinely different purpose than Mill/Pull (combining two independently-built solids, vs. sketching and pulling directly on the active part's own face) -- surfaced to Doug rather than assumed away. Doug's decision: remove it regardless, since any future, deliberate addition of boolean operations should be built fresh rather than extended from this narrow, single-purpose vestige.

Removed: fuse() and fuseC() entirely, and the Fuse menu registration. Checked before removing rather than assumed: win.shapeStack (fuse's own collector storage) is a generic, reusable stack matching the same pattern as floatStack/edgeStack/faceStack -- left in place, since it's not fuse-specific and could plausibly serve that future clean addition. BRepAlgoAPI_Fuse's import also confirmed still needed (Mill/Pull's own join logic uses it directly) and left untouched.

### Lesson for future development

**Removing dead code well means checking each of its dependencies individually rather than sweeping everything it touched -- some belong to the removed thing, some just happened to be borrowed by it.** shapeStack and BRepAlgoAPI_Fuse both looked, at a glance, like they might be fuse-only debris; checking each one's actual usage separately confirmed both were shared, general-purpose infrastructure that needed to survive the removal intact.

# Session 83: item 5 (hidden workplanes spontaneously reappearing) resolved -- Session 71's own fix, never applied to this specific code path

Doug's question connecting this to Session 71's expand/collapse and checkbox-derivation work was exactly right, and led straight to the bug. repopulate_2D_tree_view() -- the function that builds the tree's WP branch, called via clearTree() at the start of every build_tree() -- unconditionally set every workplane's checkbox to Checked, never consulting hide_list at all. The parts/assembly loop directly above it in build_tree() already does this correctly (Session 71's own area of work). Since build_tree() runs after essentially every modification, every rebuild was silently re-showing anything the user had hidden -- exactly matching Doug's report.

Fixed by mirroring the already-proven pattern from the parts/assembly loop: check hide_list before setting each workplane's checkbox state. Confirmed no broader scope needed -- expand/collapse doesn't apply to individual (childless) workplane items, and wp_root itself is already covered by Session 71's generic, root-agnostic expand-capture loop.

### Lesson for future development

**A principle fixed in one place doesn't fix itself everywhere it applies -- each code path that does structurally the same thing (rebuild a tree section, discard or preserve prior state) needs the SAME fix applied to it individually, even when the underlying lesson was already learned.** Session 71 established 'a tree rebuild must not discard user-set state' as a real principle here, but only touched the code path it was actively debugging at the time. The workplane branch was a structurally identical, entirely separate implementation that simply never got the memo -- worth remembering that fixing a bug's specific instance and fixing its underlying principle everywhere it applies are two different amounts of work, and the gap between them is exactly where bugs like this one hide.

# Session 84: item 1 -- 3D edge/vertex catch radius made to match 2D, turned out simpler than expected once the real OCCT API was found

Doug's question ('is it that simple') deserved an honest answer rather than an easy one. Initial check confirmed this codebase has zero existing selection-sensitivity configuration for 3D picking (grep, prior session) -- but rather than assume that meant a complex fix, searched OCCT's own documentation and real source directly rather than guess from memory (the exact discipline this project has needed repeatedly). Found AIS_InteractiveContext::SetPixelTolerance -- a genuine, long-standing OCCT method (confirmed present since v6.9.0, and confirmed via a real working example in OCCT's own source tree: SetPixelTolerance(8)) that sets the MoveTo()/picking pixel tolerance CONTEXT-WIDE, not per-object or per-shape-type. Default is 2 pixels -- versus SNAP_PIXELS = 12 used throughout the 2D snap engine, a genuine 6x difference, confirming this was never just a perception on Doug's part.

Fixed: context.SetPixelTolerance(SNAP_PIXELS) called once at context creation (koda_viewport.py), matching 3D pick tolerance to the existing 2D catch radius exactly rather than picking an arbitrary new number. Guarded with try/except -- this exact OCP binding of the call can't be run end-to-end without a live install, so a failure here falls back to OCCT's own default sensitivity rather than crashing anything.

### Lesson for future development

**"We've never configured X" is evidence that X needs research, not evidence that X is hard.** The honest answer to Doug's question started as 'no, this isn't simple' based on the absence of existing code -- but the actual complexity turned out to live entirely in not yet knowing the right API, not in the underlying problem. Checking OCCT's own documentation and source directly, rather than reasoning from what wasn't already in this codebase, turned a feared multi-session investigation into a single, well-confirmed line.

# Session 85: item 2 -- traced both file-loading paths fully, confirmed solid, documented for future users

Doug's framing was forward-looking: not just resolving his own confusion, but making sure the current design won't paint him into a corner as others discover the app. Traced both paths completely rather than relying on prior sessions' partial investigation:

Load Session (load_stp_at_top) REPLACES the entire document -- structurally immune to '/' accumulation regardless of save/load cycle count, because there's no existing root to nest anything under. Import STEP (load_stp_cmpnt) ADDS content under the current root -- the one path that genuinely could accumulate nested '/' wrappers, and its own docstring documents the exact historical bug and fix (Session 56, ported from a sibling project's item 30): any '/'-named root in the imported file is unwrapped and its children composed through any nested legacy wrapper levels, in one pass, before being added.

Also resolved the ORIGINAL double-'/' observation from the bottle tutorial (a fresh, never-saved session, unrelated to either load path): the tree's '/' under its '3D' header is pure UI scaffolding, always present; the document's own root assembly label is separately, deliberately ALSO named '/' by convention. Two different things sharing a name, not a bug -- confirmed by reading create_root_items() (the synthetic scaffolding) against create_doc()'s own docstring (the real document root at entry 0:1:1:1).

Documented in docs/README.md's existing 'Loading a STEP file' section, expanded with why each path is safe and the two-things-named-slash clarification -- written for a future user encountering this for the first time, not just as an internal note. Also fixed a small, unrelated drift found while there: the RMB context-menu list in the README was stale after Session 82's menu cleanup (still listed 'Make Transparent'/'Edit Name', the pre-cleanup labels).

### Lesson for future development

**"Is this on solid ground" is a different, more valuable question than "is this bug fixed," and it deserves tracing the full mechanism even when nothing is currently broken.** Every prior session touching this territory (78, 79, 81) investigated it under time pressure, mid-crisis, chasing a specific symptom -- correct in each case, but never with the leisure to trace both paths completely end to end and write down why each is safe by construction rather than by accident. That's the difference between a fix and an understanding, and only the latter actually answers 'will this hold up when someone else starts using it.'

# Session 85: 'cannot create an assembly in a fresh session' -- root cause found and fixed, one known limitation remains

Doug discovered this while writing the as1-oc-214 tutorial's own "create a sibling assembly" step, in the cleanest possible test case -- a genuinely empty session. Two symptoms, traced to the SAME underlying OCCT/XDE fact: "being an assembly" is structural in XDE, dependent on CURRENTLY having at least one child label, not a persistent flag. An assembly with zero children simply isn't recognized as one by IsAssembly_s(), regardless of what it used to be or will become.

Symptom 1 ('/ cannot hold a new assembly', a fresh session): the tree's top-level '/' is pure UI scaffolding (create_root_items' slash_root, permanent uid '0') -- in a genuinely empty session, the document's own real root label doesn't exist as a discoverable dm.label_dict entry at all yet, since nothing has ever been parsed into it. Confirmed by the caller's own check (uid not in label_dict) firing before dm.create_new_assembly is ever reached.

Symptom 2 ('root is not an assembly', a reloaded, emptied assembly): this label IS found (the lookup succeeds -- the error is specifically IsAssembly_s() failing, not an unknown uid), but an assembly that HAD children, then had them all deleted, then got saved and reloaded, genuinely fails OCCT's own structural test -- this was never a KodaCAD bug, it's the underlying XDE model itself.

Doug's own established habit -- seed a session with an assembly that already has children (so it registers), delete the children, use the now-recognized-but-empty label -- was a real, working workaround for exactly this limitation, discovered independently well before this session diagnosed it properly.

**Fixed**: the root-level case (symptom 1), by mirroring add_component's own, already-proven mechanism for the identical problem -- check GetFreeShapes first; if there's nothing there yet, create the '/' root before proceeding, rather than requiring a pre-existing valid target. dm.create_new_assembly now accepts parent_uid=None as "create at the top-level root, creating it first if needed"; the RMB handler recognizes a click on the tree's synthetic '/' (uid '0') and routes to this path instead of failing outright.

**NOT fixed, and flagged honestly rather than silently left**: symptom 2, creating a new assembly under some OTHER (non-root), already-emptied assembly. This is a deeper, genuine OCCT/XDE limitation -- KodaCAD would need to track "the user intends this to remain an assembly" as its own, independent, application-level concept, since XDE's own model has no way to express that for an empty label. The root-level fix removes Doug's own immediate need for the seed-and-delete workaround entirely (a first assembly can now be created directly, from scratch), but doesn't generalize to every empty-assembly scenario.

### Lesson for future development

**A user's own long-standing workaround is often the clearest evidence that a real, diagnosable bug has been silently tolerated rather than fixed.** Doug had already solved this well enough to keep working -- which is exactly why it never got investigated as a bug in its own right until a genuinely fresh, empty session (the cleanest possible test case, with no workaround habits accidentally masking it) forced the question. Worth remembering that "I've found a way to work around X" and "X is fine" are very different claims, and the gap between them is worth periodically checking.

## Session 85 (cont'd): the extra '/' layer created by the root-level fix itself, resolved by merging it into the tree's existing scaffolding

Doug's report: creating an assembly at the root now works, but produces 'assy_root -> / -> new-assy' instead of the expected 'assy_root -> new-assy' -- an extra, redundant '/' level, introduced by the previous fix's own success (it now genuinely creates the document's real root label when one doesn't exist yet, and that label is, by convention, ALSO named '/').

Traced to build_tree()'s main loop: any top-level (parent-less) label gets its own separate tree item under assy_root, the synthetic '/' scaffolding -- correct for any OTHER top-level content, but redundant specifically when that label IS the document's own '/' root, since it's the same conceptual thing as assy_root itself, not a distinct child of it.

Fixed by merging: when a top-level label is specifically named '/', it's no longer given its own tree item -- parent_item_dict[uid] points directly at assy_root instead, so its own children attach there directly. Confirmed safe against both checkbox mechanisms before shipping, not just assumed: the bottom-up derivation loop only walks assy_list, and this merged uid is deliberately excluded from it; the ancestor-correction walk already guards against non-checkable ancestors (assy_root was never checkable), so it terminates cleanly at the merge point regardless. Confirmed at most one genuine top-level '/' can ever exist in a normal session -- both add_component and create_new_assembly's own root-creation logic explicitly reuse an existing root rather than ever creating a second one -- so this merge can't accidentally collapse two GENUINELY different things that happen to share a name.

### Lesson for future development

**A fix that correctly solves the reported problem can introduce a new, visible side effect precisely BECAUSE it succeeded at something the codebase previously never did.** The redundant '/' wasn't a leftover bug from before -- it's a direct, honest consequence of the root now genuinely getting created where it never existed before. Worth remembering that "the fix worked" and "the fix is finished" aren't always the same claim, especially when a fix causes a previously-impossible code path to start running for the first time.

## Session 85 (cont'd): Position dialog's breadcrumb path -- a separate function, its own separate double-counting bug

Doug's screenshot ('/ / / / wheel-axle-asy_1 / wheel_2') came from a completely different code path than the tree-widget fix earlier this session -- dm.get_full_path_name(), used only by PositionDialog's own header label, not build_tree() at all. Confirmed by its own docstring, which documented '/ / as1 / manual-lathe' as the expected example -- already showing two slashes, meaning this over-counting existed from the function's very first version, not introduced by anything recent.

Root cause: the walk-up loop already naturally reaches and collects the document's own root label (itself named '/' by convention) as its last entry before parent_uid runs out and the loop terminates. A separate, unconditional names.append('/') ran after the loop regardless, double-counting that same root on every single call.

Fixed by removing the redundant append -- the loop's own natural termination already provides exactly one '/' for the root. Flagged honestly rather than promised: if Doug's specific wheel-axle-asy session still shows more than one '/' after this fix, that would point at genuinely nested '/'-labels baked into that particular file's own saved data (plausibly from before this session's earlier fixes existed), not at this function's counting -- worth checking that file's actual structure directly if it recurs, rather than assuming this fix alone accounts for every slash.

### Lesson for future development

**The same visible symptom (extra slashes in a displayed path) coming from two unrelated functions in the same conversation is a reminder that a fix's scope is exactly as wide as the code it touched -- no wider, no matter how similar two symptoms look from the outside.** Today's earlier tree-widget merge fixed build_tree()'s own redundant '/' entirely; it had zero effect on get_full_path_name(), a separate function with its own separate implementation of essentially the same idea (walk to the root, represent it once). Worth checking whether a visually similar bug shares an actual code path before assuming a prior fix already covers it.

# Session 86: chassis tutorial bug 1 -- 2-Points positioning failed on the axle's end, same root cause Rad already solved

Doug's exact reproduction: first pick (wheel's top rim, above the workplane) acknowledged; second pick (axle's end) failed with 'No catch or vertex there'. Doug's own correction mid-investigation -- the first pick was ALSO above the workplane, not a workplane-engine-path success as initially assumed -- redirected the diagnosis correctly: a circular edge's seam vertex (real topology, sitting ON the circle) likely caught accidentally for the wheel, not its true center; the axle simply had no equivalently convenient vertex to snap onto.

Traced through koda_viewport.py's existing Ctrl+Shift center-catch infrastructure (SetSelectionModeVertex -> _on_click -> _resolve_vertex_or_center -> _edge_circle_center) rather than treating this as needing new machinery -- the mechanism for exactly this already existed, wired up since Session 63. Found the actual gap in _edge_circle_center: it only ever handled analytic GeomAbs_Circle edges, with no fallback for non-analytic (B-spline) circular edges -- exactly the same limitation Rad's own radMeasC already solved (Session 74) via a sample-and-verify approach. The axle -- long, thin, heavily cylindrical -- is a strong candidate for the NurbsConvert display workaround (Session 60/61), whose circular edges come back GeomAbs_BSplineCurve; the wheel -- a short, flat-dominant disc -- is much less likely to trigger that conversion, explaining precisely why one worked and the other didn't.

Fixed by porting Rad's own, independently-verified _circumcenter_3d formula and sample-and-verify logic directly into koda_viewport.py's _edge_circle_center (duplicated rather than cross-imported, to avoid any circular-import risk between koda_viewport and mainwindow). Because _edge_circle_center is shared by both the hover marker and the click resolver, this also extends the cyan center-preview marker to non-analytic circular edges as a direct side effect -- not a separate fix.

### Lesson for future development

**When a fix for one tool solves a real geometric problem, checking every OTHER tool that does conceptually the same kind of pick is worth doing at the time, not waiting for each one to be separately reported broken.** Rad solved 'find the center of a possibly-non-analytic circular edge' at the measurement level in Session 74; the 3D Ctrl+Shift center-catch mechanism needed the identical fix at the picking level, and simply hadn't been exercised on a sufficiently cylinder-dominant part before Doug's own axle did.

# Session 86 (cont'd): chassis tutorial bug 2 -- Redo fails after a full undo sequence, root cause still open

Doug's exact reproduction: an ~14-operation session (workplane, sketch, two extrudes, assembly creation, drag-reparenting, shared-instance creation, positioning via three methods, a second assembly, second shared instance, second positioning), undone completely back to the start, then Redo throws:

Standard_DomainError: This label has already such an attribute.

Investigated the two most likely candidates directly rather than guess:

1. Session 85's own create_new_assembly root-creation fix -- ruled out. By the time Doug's sequence reaches Create New Assembly (step 3), the wheel and axle have already been extruded, so the root already exists and that fix's root-creation branch never fires in this sequence at all.

2. Workplane creation (the very first operation) -- ruled out directly by reading makeWP(): it never touches dm.doc at all, confirmed by tracing every line. It's not part of OCAF's undo/redo history in any way, consistent with Doug's own separate observation that workplanes don't survive a session reload either.

Root cause not yet found -- the failure is inside OCAF's own Redo() call itself, a single opaque C++ operation that can't be bracketed line-by-line the way a multi-line Python function (like Session 81's load_stp_at_top investigation) can be. "This label has already such an attribute" is consistent with an attribute-add delta being replayed onto a label that already carries one of that type, but confirming which attribute, on which label, and why the corresponding undo didn't clear it first requires more direct evidence than is available from the traceback alone.

**Fixed for now, honestly scoped as a safety net rather than a resolution**: editUndo/editRedo (mainwindow.py) no longer let an OCAF-internal failure propagate as a raw, uncaught traceback -- both show a clear status-bar message and print recovery guidance (save and reload) instead. A diagnostic printing available undo/redo counts and HasOpenCommand() state was added before the Redo call itself, to give the next reproduction more to work with.

**Requested from Doug for the next round**: whether a much shorter, simpler sequence (e.g., create one part, undo, redo) reproduces the same failure, or whether it's specific to something in this longer, more complex chassis sequence -- that answer would directly separate 'this is a general OCAF/undo-transaction problem' from 'something specific to shared instances, nested assemblies, or the Position dialog's own transaction handling is the actual trigger.'

### Lesson for future development

**Ruling out two well-reasoned, directly-checked candidates is real progress even without a confirmed root cause -- it narrows an otherwise-unbounded search space (OCAF's own internals) down to a specific, smaller set of remaining possibilities**, rather than leaving the investigation exactly where it started. Worth resisting the pull to guess at a plausible-sounding fix once the obvious candidates are exhausted; the honest answer here is that more targeted reproduction data is needed before a real fix (as opposed to a safety net) can be attempted responsibly.

## Session 86 (cont'd): chassis tutorial bug 2 -- root cause narrowed to a specific mechanism, fix attempted, needs Doug's test to confirm

Doug's minimal reproduction (workplane, sketch, one extrude, undo, redo -- nothing else) fully isolated the bug: it's entirely contained within add_component's single transaction, needing no second part and no positioning at all. Since Redo always replays chronologically, the failure on the very first Redo click is necessarily the very first add_component call -- the one that both creates the root '/' label and adds the first-ever component to it.

Traced add_component's exact sequence within that one transaction: AddShape(root_shape, True) sets root_label's own shape attribute (an empty compound); AddComponent(root_label, shape, True), a few lines later in the SAME transaction, updates that SAME label's shape attribute again to reflect the new component. set_label_name was checked and ruled out directly -- TDataStd_Name.Set_s is OCCT's standard, idempotent helper, not something that can throw a duplicate-attribute error.

**Reasoned hypothesis, not live-verified**: OCCT's shape-attribute (TNaming) mechanism has known complexity around exactly this kind of double-touch of one label's shape within a single transaction, particularly for assembly/compound updates. Not confirmable without a live OCP install to test OCAF's own redo internals directly.

**Fix attempted**: split root-creation into its own, separately committed transaction from the first component-add, in both add_component AND create_new_assembly (Session 85's own root-creation fix has the identical pattern -- AddComponent touching the just-created root's shape attribute again -- and was fixed identically for consistency, even though Doug's own chassis sequence never exercised that specific path). Both changes are scoped tightly: they only run the very first time either function ever creates the root at all; every subsequent call (root already existing) is completely unaffected. Cost: undoing the very first part or assembly ever created in a fresh session now takes 2 clicks instead of 1 -- a minor, honest tradeoff for a fix whose real effectiveness is still unconfirmed.

**Explicitly not yet claimed resolved.** This needs Doug's own retest of the identical minimal sequence (wp, sketch, extrude, undo, redo) to confirm the split actually prevents the failure, rather than being presented as fixed on reasoning alone.

### Lesson for future development

**A minimal reproduction is worth asking for even when a longer one already exists and already fails reliably -- it does more than confirm the bug is real, it directly bounds where the fix has to live.** Doug's 14-step chassis sequence and his 3-step wheel-and-axle test both failed the same way, but only the second one made it possible to point at ONE specific transaction with confidence, rather than searching a much larger space of 14 candidate operations for whichever one was actually responsible.

## Session 86 (cont'd): CONFIRMED RESOLVED -- Redo failure fixed, confirmed by Doug's identical minimal test

Doug re-ran the exact minimal reproduction (workplane, sketch, one extrude, undo, redo) with both fixes in place: the wheel came back correctly, no exception. The diagnostic added alongside the safety net confirms the mechanism directly -- HasOpenCommand: False immediately before the successful Redo call, meaning the transaction split (root-creation committed and closed before the first component-add's transaction opens) is doing exactly what it was designed to do. Not just 'it didn't crash' -- direct evidence the two transactions are now genuinely separate.

Both chassis-tutorial bugs (2-Points positioning on a non-analytic circular edge; this Redo failure) are now resolved and confirmed by Doug's own retesting, not just reasoned about.

# Session 87: moving a component nested inside a shared parent didn't visibly propagate to the other occurrence -- traced to a stale display-layer assumption, not the data model

Doug's report, found while extending the as1-oc-214 tutorial with a bidirectional-highlighting demo: moved nut-bolt-assembly_1 (nested inside l-bracket-assembly_1, one of two shared occurrences of l-bracket-assembly) conspicuously in Z, expected the corresponding component in l-bracket-assembly_2 to move too (matching the fillet-propagation demo already in Step 3 of that tutorial), but it stayed put.

Initial hypothesis -- that set_component_location targets the specific occurrence rather than the shared parent -- was directly disproven by reading the function's own code: it ALREADY resolves the parent through its own referred (shared) entry when the parent is itself a shared instance, with a comment explicitly confirming this was deliberately designed and confirmed with Doug in an earlier session (31) as the desired behavior -- moving a child within a shared parent should propagate the same way editing the child's own shape already does.

Given the data-model logic was already correct, traced the actual gap to the display layer instead: PositionDialog._refresh_display's default fast path explicitly cited set_component_location's own docstring ('other instances of a shared part are untouched') to justify skipping every surviving uid -- but that citation is stale for exactly this case, where propagation to a shared PARENT's other occurrences does happen. The document data was correct in both L-bracket-assemblies; nothing was telling the second one's display to redraw. Same shape of bug as the earlier fillet/shell propagation fix (Session 78) -- correct data, missing redraw signal -- just in the position-move path instead of the shape-replace path.

Fixed by mirroring that fix's proven mechanism directly: set_component_location now records the shared parent's entry into dm._shared_parent_moves whenever its parent-resolution logic actually takes the shared-propagation branch. _refresh_display resolves each recorded entry to every CURRENT sibling sharing that same parent, force-redrawing each one (and its own descendants, in case that sibling is itself an assembly) before calling _incremental_reconcile.

Also likely explains (not yet confirmed by Doug) the first of two additional 'quirks' reported: nut-bolt-assembly_3 vanishing from the viewport while still checked in the tree -- a sibling of the moved component sharing the same now-modified shared parent, which this same fix should now correctly force-redraw. The second quirk (tree order shuffling after the move -- items renumbered/reordered) is separate and NOT addressed here: a cosmetic side effect of set_component_location's remove-then-re-add mechanism naturally appending rather than preserving original position, flagged but not fixed this round.

### Lesson for future development

**A stale comment citing another function's docstring as justification is a real liability -- it can be true when written and silently become false the moment that OTHER function's own behavior changes, without either function's own code visibly breaking.** set_component_location's propagation behavior (Session 31) and _refresh_display's fast-path assumption about it (Session 77) were written far enough apart, for different reasons, that the second was never revisited when the first's guarantee changed. The fix that already existed for shape-replacing operations (fillet/shell) didn't automatically cover position-changing operations, even though both ultimately rely on the identical underlying claim about shared-instance propagation.

## Session 87 (cont'd): CONFIRMED RESOLVED -- both display symptoms fixed, confirmed by Doug's screenshot and terminal output

Doug's retest: the moved nut-bolt-assembly now correctly shows in BOTH l-bracket-assembly_1 and l-bracket-assembly_2, and the previously-vanishing nut-bolt-assembly_3 is intact and visible in both, in sync with its checkbox. Confirms the fix's force-redraw correctly reached every sibling sharing the modified parent, not just the specific instance being watched.

Doug confirmed the tree-reordering behavior (items renumbering after a move) is already understood and doesn't need fixing -- a known, accepted side effect of the remove-then-re-add mechanism, not something to chase further.

# Session 88: Import STEP's own Redo failure -- same root cause and fix as Session 86, a third occurrence found and closed

Doug found this while polishing the as1-oc-214 tutorial's Step 1 (the two loading paths): Import STEP into an empty session, Undo back to empty, Redo -- fails identically to Session 86's bug ('This label has already such an attribute'). Confirmed via git checkout across recent commits that this predates Session 86 entirely -- not a regression from anything recent, a separate, pre-existing occurrence of the identical pattern.

Traced directly to add_component_from_label (called by load_stp_cmpnt, Import STEP's own implementation): the exact same structure as Session 86's two fixed functions -- AddShape(root_shape, True) creates the root's shape attribute, then AddComponent(root_label, ...) touches that same attribute again within the same transaction. Fixed identically: split into two separately-committed transactions, only on the very first call that actually creates the root (every subsequent call, including later items in the same import's own worklist, is unaffected).

Searched exhaustively for every occurrence of this pattern across docmodel.py rather than assuming three was the full count -- found a fourth, in load_stp_undr_top, whose own docstring confirms it's been dead code with no callers since Session 52. Left unfixed deliberately: fixing code nothing calls doesn't help Doug and adds nothing to test.

### Lesson for future development

**A bug fixed in one function, once confirmed as a real mechanism rather than a one-off, is worth searching the whole codebase for by its actual PATTERN (the exact code shape), not just waiting for each remaining occurrence to be separately reported.** Session 86 fixed two instances of this pattern from two different bug reports, days apart. This session found the third from a single, deliberate grep across the whole file -- the same search that could have caught all three at once, had it been run right after the first fix confirmed the pattern was real rather than incidental.

# Session 89: the Redo failure's real shape found -- structural fix instead of another patch

Doug's precise reproduction (undo once -> redo works fine; undo TWICE -> redo fails) revealed that Session 86/88's fix, while a real and correct fix for what it addressed, never actually got tested against the specific case that still breaks: redoing the transaction that creates a document's very-first-ever label, from a state of genuinely zero free shapes. Every prior confirmation (Session 86's own retest included) stopped one undo short of that state.

Rather than continue chasing whatever OCAF-internal reason redoing a document's first-ever label creation doesn't replay cleanly, this sidesteps the problem structurally: DocModel.__init__ now creates the root '/' label BEFORE SetUndoLimit is ever called, so its creation is never recorded as an undoable transaction in the first place -- the same way the tree's own permanent '/' UI scaffolding was never something the user did and can undo. For the app-startup session, there is no longer a 'redo the root's creation' scenario to reach at all: importing a file becomes a single undoable transaction (the component-add alone), and undoing it returns to the same permanently-existing empty root with zero undos remaining -- Doug's own two-undo reproduction shouldn't be reachable anymore.

The visible startup screen is unchanged: the tree's synthetic '/' scaffolding displays independently of label_dict's content regardless, and the document's new root label becomes visible the first time any real operation calls parse_doc()/build_tree(), which already happens naturally on a user's first action.

Session 86/88's fixes (splitting root-creation into its own transaction inside add_component, create_new_assembly, and add_component_from_label) are left in place as a safety net for any other path that might still encounter a genuinely rootless document -- _load_step's own, separate document creation for a freshly-read file was not changed here.

**Not yet confirmed by Doug's own retest** -- offered with real confidence given the structural reasoning, but confidence isn't confirmation for anything touching OCAF's own undo internals.

### Lesson for future development

**When a patch keeps almost-but-not-quite working, it's worth asking whether the SCENARIO can be eliminated rather than continuing to patch around its symptoms.** Session 86 and 88 both correctly fixed the specific transactions they were built against; neither noticed that the deeper case (redoing a document's very-first label) was never actually exercised by either confirmation test. Removing the root's creation from the undo history entirely doesn't require understanding OCAF's own internal reason the redo fails -- it just makes sure that specific redo is never attempted at all.

## Session 89 (cont'd): Session 89's structural fix reverted per Doug's own call -- landing point is Session 86/88's known-limitation state

Doug's retest of Session 89's fix confirmed the structural prediction exactly (only 1 undo after import, second undo correctly reports 'nothing to undo') but the remaining single transaction still failed to redo -- revealing the deeper, recursive nature of the problem (rebuild_imported_structure's identical create-then-wire pattern recurring at every level of nested assembly structure, not just the root).

Given the choice between chasing that recursive case further (many transactions, uncertain payoff) or making Import STEP non-undoable outright, Doug made a third, simpler call: keep imports undoable -- he specifically wants to be able to undo a SEQUENCE of several imports -- and accept the known, narrow limitation from Session 86/88's own fix as an acceptable tradeoff: undoing ONE step and redoing works correctly (the common case); undoing all the way back on a first-ever import or part, past the root's own creation, then redoing, still fails, but that's a minor, rare edge case rather than something worth further risk to eliminate.

Reverted DocModel.__init__ to its Session 86/88 state (SetUndoLimit called immediately after create_doc(), no pre-created root). The three transaction-split fixes inside add_component, create_new_assembly, and add_component_from_label remain in place and unaffected -- confirmed directly rather than assumed.

### Lesson for future development

**Not every bug needs to be fully eliminated -- sometimes the right outcome is a well-understood, narrow, documented limitation that the person who has to live with it explicitly accepts, rather than continuing to add risk chasing a deeper fix.** Doug's own judgment about the tradeoff here (undoable imports, including sequences of several, versus a rare two-click edge case on the very first one) is exactly the kind of call that belongs to the person actually using the tool, not something to keep pushing past once a reasonable, working state has been reached.

# Session 90: empty-part creation, then Pull, survives save/reload -- two independent bugs found and fixed along the way

Motivated by a planning conversation about a future, unified create/modify dialog (patterned partly after Creo Elements/Direct's own Pull dialog): rather than Extrude always creating a brand-new component in one step, could KodaCAD create a genuinely empty part first -- the way Creo's own 'p1', 'p2' defaults work -- then let Mill/Pull's existing "Add material" logic fill it in? A throwaway Utility-menu smoke test (test_create_empty_part) was built to answer the underlying feasibility question directly, without touching any production dialog code, since that code is expected to change substantially anyway once the real, unified dialog gets built.

XDE has no native concept of "a label with no shape at all" -- every shape label needs a real TopoDS_Shape at creation. The first attempt used an empty TopoDS_Compound as the placeholder. This immediately surfaced a real surprise: Doug's own retest showed the new part highlighting blue instead of yellow on Set Active, and the status bar calling it "the active assembly" -- IsAssembly_s(), checked directly, confirmed True. An empty Compound is apparently assembly-shaped to XDE regardless of whether it has any actual children, likely tied to the 'makeAssembly' flag add_component's own AddComponent call passes unconditionally -- a genuinely different mechanism from the "structural, zero-children" rule documented elsewhere in this file for a label that USED TO have children and lost them. Switching the placeholder to an empty TopoDS_Solid instead resolved this cleanly (IsAssembly_s confirmed False), and is also the more semantically honest choice regardless, being the shape family the part will actually become once real geometry lands.

## Bug 1: BRepAlgoAPI_Fuse against a degenerate, empty solid silently produced the wrong shape type

With the placeholder fixed, Set Active, hide/show, and a real Pull operation (adding a cylinder's worth of geometry) all worked correctly in-session. But save, then reload, and the part vanished from the viewport -- present in the tree, entirely missing from the 3D view.

A companion diagnostic (BRepCheck_Analyzer + ShapeType(), added at the exact point the save-time '/' unwrap logic reads the shape for export) found the actual cause: the Pull result's ShapeType was TopAbs_COMPOUND, not TopAbs_SOLID -- topologically VALID (IsValid()=True), which is exactly why it displayed and behaved correctly in every in-session check, but not the same shape type Extrude's own, unrelated code path ever produces.

Root cause: Mill/Pull's own "Add material" logic (mill_pull_dialog.py, _on_done) always calls `BRepAlgoAPI_Fuse(part, tool)`. Boolean operations expect two genuine, non-degenerate solids. The empty placeholder solid is degenerate on purpose -- zero faces, zero volume -- and fusing against it apparently makes OCCT fall back to a structurally-safe-but-different result: a Compound wrapping the tool's own geometry, rather than a bare Solid.

Fixed in the same throwaway-test spirit as the rest of this investigation (a new Utility-menu function, test_pull_on_active_part, rather than touching mill_pull_dialog.py's own, real code, which is due for more substantial rework once the comprehensive dialog exists): check the active part's face count BEFORE ever reaching for the fuse. If it's genuinely empty, skip the boolean entirely and use the tool's own shape directly as the result -- confirmed via the same diagnostic to correctly produce TopAbs_SOLID.

## Bug 2: parse_doc()'s reload logic assumed the top-level free shape is always a '/'-style wrapper

Fixing Bug 1 did NOT fix the save/reload symptom -- the part still failed to appear after reload, with an unchanged, identical-looking failure. This turned out to be a second, completely independent, pre-existing bug that happened to produce the exact same symptom, which is why it looked at first like Bug 1's fix hadn't worked.

save_step_doc has its own, separate, legitimate optimization: when a session contains exactly one part directly under '/', with nothing else, the '/' wrapper is redundant and gets stripped before writing, promoting the single part to be the file's own root (confirmed directly via a Doug-provided XDE Label Hierarchy screenshot comparison: two labels before save, one bare label after reload, sitting at the entry '/' used to occupy). This is correct, working behavior on its own terms -- it keeps single-part STEP files clean.

parse_doc()'s own reload logic was never written to expect this. It unconditionally treats the top-level free shape as the assembly root (`'is_assy': True`, set without checking), looks for its components, and calls parse_components() -- the ONLY function that ever populates part_dict -- only if any are found. A genuine leaf part has zero components by definition. When the top-level shape IS a leaf part (exactly what the '/'-unwrap produces for a single-part session), parse_components() never runs, part_dict stays completely empty, and redraw() -- which simply iterates part_dict -- has nothing to draw, even though the shape data itself is correct and intact (confirmed independently via a post-load dump: IsNull=False, correct face count, every time).

### Why the fix needs all three conditions, and what breaks if any one is dropped

The fix adds a new branch to parse_doc(), tried only when the established, normal path (parse_components on the root's components) finds nothing:

```python
if top_comps.Length():
    self.parse_components(top_comps, shape_tool, color_tool)
elif root_name != '/' and not shape_tool.IsAssembly_s(root_label):
    # populate part_dict directly for root_label itself
```

Each of the three conditions is answering a genuinely different question, and dropping any one of them reopens a real failure mode -- not a redundant safety margin.

**Condition 1 -- `top_comps.Length()` is zero (checked first, as the existing `if`).** This asks: did the normal, already-correct mechanism find anything to walk? If a real assembly with real children is sitting at the root (the ordinary, everyday case), this is where the story ends -- parse_components already handles it correctly, and the new branch below never runs at all.

*What breaks without it:* the new branch would also try to run on a normal, populated assembly -- treating the assembly's own root label as if it were a single bare part, ignoring every real child underneath it. An entire, correct assembly tree would collapse into one wrong, empty-shaped part_dict entry.

```
Normal case (Condition 1 true -> new branch never runs):
  /  (root, IsAssembly_s=True, real children)
    can_1 => can
    lid_1 => lid
  parse_components walks BOTH children correctly. Fine as-is.

If Condition 1 were skipped (new branch ran anyway):
  /  (treated as if it were a single bare part)
  -- can_1 and lid_1 never walked at all. Tree collapses to one
     wrong entry; the real assembly structure is silently lost.
```

**Condition 2 -- `not shape_tool.IsAssembly_s(root_label)`.** This asks: even with zero children RIGHT NOW, is this label still structurally assembly-shaped? An assembly can genuinely have zero children in the moment (every part just removed from it, mid-session) without having stopped being conceptually an assembly.

*What breaks without it:* a currently-empty assembly gets misclassified and populated into part_dict as if it were a real, drawable part -- with an empty, meaningless shape. redraw() would then try to draw nothing where a legitimate (if temporarily empty) assembly should have been recognized as one.

```
Empty-but-still-an-assembly case (Condition 2 catches this):
  /  (root, IsAssembly_s=True, 0 children -- last part just deleted)
  Condition 2 is False here (IsAssembly_s IS True) -> new branch
  correctly does NOT run. Root stays correctly typed as an assembly.

If Condition 2 were dropped:
  /  (same state) -- now WOULD be populated into part_dict directly,
  with an empty shape. redraw() draws nothing meaningful in a spot
  that should still be recognized as (an empty) assembly.
```

**Condition 3 -- `root_name != '/'`.** This is the one this session's own investigation almost missed. A freshly-bootstrapped, genuinely-empty '/' root -- the exact placeholder add_component's own bootstrap creates, before anything has ever been added underneath it (a state reachable via Undo, given the deliberate transaction-split pattern from Sessions 86/88/89) -- ALSO shows zero components AND IsAssembly_s()=False, by the identical "structural, zero-children" rule Condition 2 is checking. Conditions 1 and 2 alone cannot tell a genuine, promoted, single real part apart from this synthetic, empty wrapper -- both look identical by every check available so far. The '/' root is always literally named '/', by convention confirmed in every tree screenshot throughout this project; a real, promoted part never would be.

*What breaks without it:* a brand-new session's own bootstrap wrapper -- before the user has done anything at all -- gets misclassified as if it were a real, empty-shaped "part," polluting part_dict with a meaningless entry representing internal scaffolding, not anything the user created.

```
Fresh, empty '/' bootstrap (Condition 3 catches this):
  /  (root, name IS '/', IsAssembly_s=False -- structurally, zero
      children right now, same rule as Condition 2 describes)
  Conditions 1 and 2 alone would NOT distinguish this from a real,
  promoted bare part -- both look identical by those two checks.
  Condition 3 (root_name != '/') correctly excludes it.

If Condition 3 were dropped:
  /  (same state) -- misclassified as a real part with an empty
  shape. part_dict gains a meaningless entry for internal '/'
  scaffolding the user never created or asked to see.

The actual bug this session fixes (all three conditions true):
  empty_part_test_solid  (root, name is NOT '/', IsAssembly_s=False,
                           zero components, REAL geometry attached)
  Correctly recognized as a genuine, promoted bare part.
  part_dict populated directly; redraw() finds it and draws it.
```

Where the new branch does fire, it builds the same part_dict/label_dict shape parse_components() already builds for the normal case -- including `ref_entry` pointing back at root_label itself (there being no separate component/prototype split to point at instead), which matters for replace_shape to keep working correctly on a part reloaded this way, not only for it to display once.

Confirmed by Doug's own full retest of the complete loop -- create empty part, Set Active, workplane, sketch, Pull, save, reload -- with part_dict correctly populated after reload and the part genuinely visible in the viewport, not just reported present in diagnostic output.

### Lesson for future development

**Two bugs that produce the identical symptom can hide behind each other -- fixing the first one confirmed and evidenced doesn't mean the investigation is over if the original symptom persists unchanged.** Bug 1 (the degenerate boolean producing the wrong shape type) was fixed and directly confirmed via diagnostic evidence -- ShapeType=TopAbs_SOLID, all the way through to the STEP writer's own statistics output. The save/reload symptom looked completely unchanged afterward, which could easily have read as "the fix didn't work." It had worked; a second, independent, already-diagnosed-and-deliberately-deferred bug (parse_doc()'s own reload assumption) was still live underneath it, producing the same "part doesn't appear after reload" symptom through a completely different mechanism. Only re-running the full diagnostic trail -- not just checking the final outcome -- made it possible to tell that the two bugs were separate at all, rather than one fix simply having failed.

# Session 91: Shell (and, it turned out, Fillet) were both operating on Session 60's picking surrogate, not the real geometry

## Background: three false starts before the real cause

This session opened chasing "Unable to make Shell shape. BRep_API: command not done" on the OCC Bottle -- a regression from what had been routine, working behavior. Before the real cause was found, several plausible-looking leads were checked and each was genuinely ruled out, not just abandoned:

- **Dependency drift.** Doug had recently run `uv remove build123d` / `uv add cadquery-ocp` then reversed it, and separately gone back to an earlier git commit (`f5b268ca23`, "session 77 era") to see if Shell still worked there. It didn't. Comparing the actual installed package versions against that commit's own `uv.lock` line by line (`cadquery-ocp-novtk`, `cadquery-ocp-proxy`, `ocp`, `ocp-gordon`, `ocp-linux-amd64`, `ocpsvg`) showed every single version identical, old environment vs freshly rebuilt current one. This ruled out dependency-version drift completely, not just made it seem unlikely.
- **A general OCCT/system-level weakness.** A standalone script (no KodaCAD code at all) confirmed Shell succeeds on a plain box but fails opening a cylinder's *curved* face specifically. Real, but a dead end for explaining the Bottle -- the Bottle's own Shell step opens a *flat* face (the neck's top), never a curved one.
- **An old-commit theory.** Doug's own code inspection found `_display_prep_cache` already present at `f5b268ca23`, ruling out "this predates the Session 79 fix" as the explanation. Doug then made the actual, real breakthrough independently: he remembered that Session 60's picking fix (see below) changed how circular/cylindrical faces are *displayed*, and connected the timing directly -- "when I went back to session 77, I thought I had gone far enough, but I hadn't" (Session 60 predates 77).

## The real mechanism

**Session 60's own fix, briefly:** OCCT 7.7+'s analytic selection for cylindrical faces (`Select3D_SensitiveCylinder`) mishandles the STEP reader's reversed-axis/negative-V-range cylinder parametrization -- picks land on a displaced, invisible version of the face. The fix (`mainwindow.py`, `draw_shape`, gated by `_needs_analytic_workaround`) is a *display-only* `BRepBuilderAPI_NurbsConvert` of qualifying parts, cached per-uid in `_display_prep_cache` as `(src_shape, prepared_shape)`. Selection then falls back to triangulation, which works correctly. A full 360-degree analytic cylindrical face cannot be expressed as a single unbroken NURBS patch -- converting one always produces *multiple* patches with seams between them. This is mechanically what Doug had independently noticed and correctly connected to "quadrant lines" on circular faces well before this session's own investigation reached the same conclusion from the code side.

**Where this went wrong:** both `shell()` and `fillet()` (`kodacad.py`) read `_display_prep_cache[uid][1]` -- the *converted, multi-patch surrogate* -- and used it directly as `workPart`, the shape the actual operation runs on. This was a deliberate, working fix at the time it was written (Session 79's own comment: "the picked face comes from whatever's actually DISPLAYED... not literally win.activePart"), solving a real face/edge-identity mismatch. What it didn't anticipate: `BRepOffsetAPI_MakeThickSolid` (Shell) offsetting *every remaining face*, not just the one being removed, has to correctly join across the seams between converted patches on any face still part of the result -- and chokes doing so. Confirmed directly: a standalone script shelling a cylinder by its curved face alone failed with the identical error; a flat face on the same, never-converted cylinder succeeded.

## The fix: map back to the original, analytic geometry, not the surrogate

The picked face or edge necessarily comes from the surrogate -- it's the only thing ever actually displayed, so it's the only thing a viewport click can land on. The fix doesn't avoid picking from the surrogate; it maps what was picked back to where it came from.

`BRepBuilderAPI_NurbsConvert` (like other OCCT shape-modifying operations) exposes `Modified(original_sub_shape)` -- given a face or edge from *before* the conversion, it returns the list of sub-shapes that same feature became *after*. This is the proper, built-in mechanism for tracking "what turned into what" across an operation; the code just never called it before.

`draw_shape` now keeps the `BRepBuilderAPI_NurbsConvert` operation object alive (not just its `.Shape()` result) long enough to walk the pre-conversion shape's own faces and edges, calling `Modified()` on each, building two lists of pairs: `[(analytic_face, surrogate_face), ...]` and `[(analytic_edge, surrogate_edge), ...]`. Deliberately lists, not dicts -- matching a picked face/edge back against these needs `IsSame()` comparison, not Python hashing, which OCP-wrapped shapes aren't guaranteed to support the way ordinary Python objects would. One analytic face can map to *several* surrogate faces (exactly the seam/patch phenomenon above), which a list handles naturally and a dict keyed the "wrong" direction wouldn't.

Stored in a brand-new cache, `self._face_prep_map[uid] = (analytic_shape, face_pairs, edge_pairs)`, kept completely separate from the existing `_display_prep_cache` so nothing already reading that one is disturbed at all. `analytic_shape` itself is the shape *after* the existing `BRepBuilderAPI_Copy` display-prep step but *before* NurbsConvert -- the same object the conversion's own `Modified()` calls are relative to, and genuinely analytic (still real cylinders, tori, planes -- not yet split into patches). Built only inside the existing `_needs_analytic_workaround` branch, wrapped in its own try/except that degrades to "no map for this part" on any failure, so parts that never needed Session 60's workaround in the first place are completely unaffected -- confirmed by the fallback branch matching pre-Session-91 behavior exactly when no map exists.

`shell()` and `fillet()` each now: look up `_face_prep_map[uid]`; if present, walk the picked faces/edges, find each one's analytic counterpart via `IsSame()` against the surrogate half of each pair, and operate on the analytic shape using the matched analytic faces/edges -- not the picked, surrogate ones. An unmatched pick is skipped with a printed warning rather than silently appended (Doug's own standard from earlier sessions: loud failure over a silent, wrong result) -- appending a surrogate face to an operation now targeting the analytic shape would just recreate the original Session 79 mismatch bug in a new form.

## `TopTools_ListIteratorOfListOfShape` doesn't exist in this OCP binding

First implementation attempt used this class to iterate `Modified()`'s own `TopTools_ListOfShape` return value -- a reasonable-looking, standard-seeming OCCT C++ iteration pattern that turned out not to exist under this name in `cadquery/OCP`'s bindings (confirmed directly from Doug's own `ImportError`). Fixed by direct Python iteration (`for x in modified:`) instead -- confirmed correct by checking CadQuery's own reference source (`cadquery/occ_impl/shapes.py`), which treats a sibling OCP container type (`TopTools_IndexedMapOfShape`) as natively iterable with no explicit wrapper, the same pybind11-generated convention this binding uses throughout.

## Fillet was the real source, not a second, independent bug

Fixing `shell()` alone did not fix the original symptom -- Doug's retest (fillet a cup's bottom edge, then attempt Shell) still failed, but differently: the picked face matched nothing in `face_pairs` at all, `faces` ended up empty, and `MakeThickSolidByJoin` "succeeded" with nothing designated for removal -- silently producing a fully closed, uniformly-offset shell instead of an open one. Doug noticed the fillet itself had gone missing from the result, undid twice (back to before the fillet was ever applied), and shelled the un-filleted cup directly -- which worked.

That result reframed the whole problem: `fillet()`'s own code has always built its result from `cached[1]`, the surrogate -- meaning a filleted part's *stored, permanent* shape has been surrogate-derived from the moment the fillet runs, regardless of any fix applied to Shell downstream. Every operation after a fillet inherits this, since fillet's own output becomes the document's own stored geometry, which becomes the input to whatever runs next. This was not a second, coincidental bug wearing the same error message -- it was the actual, original source, with Shell only ever the first place it became visible.

Fixed by extending the identical mapping approach to `fillet()`: the same `_face_prep_map` cache (now genuinely needed for both faces and edges, hence the 3-tuple), the same `IsSame()`-based matching, building the fillet result from the analytic shape and analytic edges instead of the surrogate. Confirmed directly: fillet the cup's bottom edge, Shell the top face, no undo needed -- both succeed, in the same session, on the same part.

## Resolved: the apparent STEP-import failure was a corrupt test file, not a real bug

Re-running the exact same routine (fillet, then Shell) that now works cleanly on a natively-extruded cup, but on a STEP-imported pre-shelled OCC Bottle solid, still failed with the identical error message -- diagnosed far enough to confirm the surrogate-mapping machinery never activated at all for this part (`_needs_analytic_workaround` returned False, no uid mismatch, no map-build failure), meaning this failure was completely unrelated to anything this session actually fixed.

Doug identified the real explanation afterward: the specific file used (`pre-shell.stp`) had its own, already-known troubled history -- an earlier session's Shell attempt on it had already failed, followed by a save-then-reload of that same file that *crashed* outright. Its file size (441.2 kB) is more than 3x a known-clean file representing the identical construction stage (`pre3.stp`, bottle fully filleted and necked, ready to shell, 131.1 kB) -- strong, concrete evidence of corruption, not a genuine geometry problem. Confirmed directly: importing `pre3.stp` and shelling it succeeds without issue, on the very same underlying bottle geometry, using this session's own fix.

Session 91's own fix (the analytic/surrogate face and edge mapping in `shell()` and `fillet()`) is considered complete and fully verified as of this resolution -- no further open items from this session.

### Lesson for future development

**A fix that looks locally correct can still be built on borrowed, temporary geometry -- check where the input actually came from, not just whether the operation using it succeeds.** `fillet()`'s use of the display-only surrogate was a genuine, working fix for a real problem (Session 79's face-identity mismatch) at the time it was written. What made it dangerous later wasn't the fix itself -- it was that `fillet()`'s *result* silently became the document's own permanent, stored geometry, carrying the surrogate's own multi-patch structure forward into everything built on top of it afterward. Doug's own undo-twice experiment is the pattern worth remembering: when a fix to operation B doesn't resolve a symptom, and the part in front of you was produced by some earlier operation A, checking whether A's own *result* is actually clean is sometimes more informative than continuing to inspect B in isolation.

A second, smaller lesson from the same session's closing minutes: a test file with its own undocumented, troubled history (an earlier crash, a suspicious file size) can reproduce a real-looking failure that has nothing to do with whatever's actually being tested. Worth checking a suspect file's own provenance -- and cross-checking against an independent, known-clean equivalent -- before concluding a fix is incomplete.

# Session 92: add_component()'s double-counted uid, fixed -- and the throwaway smoke-test utilities retired

A small, deliberately narrow session, in keeping with Doug's own preference for small changes and small commits: one confirmed bug from Session 90, fixed and verified safe; two temporary utilities that had fully served their purpose, removed rather than left as cruft.

## The fix

Session 90 found, but only worked around, a real bug in `add_component()`: its own returned uid never matched what actually ended up stored in `label_dict`. Root cause, confirmed at the time: `self.parse_doc()` -- called partway through `add_component()` -- already calls `get_uid_from_entry(entry)` once for the new component during its own traversal, correctly, storing the true uid in `label_dict`. The very next line called `get_uid_from_entry(entry)` a *second*, redundant time for the same entry -- but that function's own counter had just been reset by `parse_doc()`, so the second call always returned a different, wrong answer, one that was never actually stored anywhere.

Fixed by looking up what `parse_doc()` already, correctly assigned -- searching `label_dict` for the entry matching `entry` (captured early, before `parse_doc()` runs) -- instead of computing a second, independent answer. Guarded with a loud warning and a fallback to the old method in the practically-impossible case the lookup ever fails, rather than risk a silent `None`.

Verified safe before making the change, not just after: neither `extrude()` nor `createEmptyPart()` (the two current, real callers) ever uses `add_component()`'s own return value at all, confirmed by direct inspection of both -- meaning this fix changes behavior for exactly zero currently-working code paths. It exists for the sake of the upcoming, integrated create/modify dialog, which will need a reliable uid back to target the part it just created.

## Cleanup: `test_create_empty_part()` and `test_pull_on_active_part()` removed

Both were explicitly built as throwaway Utility-menu smoke tests during the empty-part feasibility investigation (Sessions 90-91), each labeled at the time as "meant to be deleted" once the real feature existed. `createEmptyPart()` (the real, permanent RMB action) is now that feature's actual replacement for the first; the real Mill/Pull dialog's own "Add material" workflow already confirmed the second's own question (does Pull correctly fill an empty part) directly, during that same investigation. Neither test utility has a future use left. Removed entirely -- both function definitions and their Utility menu registrations -- rather than patched to remove their own now-unnecessary internal workarounds, matching Doug's own stated preference: no code kept around without a future use, tidy and lean, commit often.

### Lesson for future development

**A temporary diagnostic or smoke-test utility is only actually temporary if it gets removed once its question is answered -- otherwise "throwaway" code quietly becomes permanent by default.** Both utilities removed this session did exactly the job they were built for, and nothing about keeping them around afterward would have been actively harmful -- but every session that leaves them in place is a session where a future reader has to work out why a smoke test still exists next to the real feature it was built to test the feasibility of. Cheap to remove immediately once confirmed unnecessary; only gets more awkward to justify removing the longer it's left.

## The `/` guarantee: "once a document exists, `/` is always label 0:1:1:1 -- period, full stop"

A second, larger piece of work landed in this same sitting, prompted directly by retesting the exact workflow that motivated the `add_component()` fix above: creating a second part or assembly after a single-part session had been saved and reloaded. The result wasn't a uid mismatch this time -- it was structural. The new item landed as a *child* of the existing part instead of a sibling under `/`, and the existing part visibly disappeared from the viewport. Tracing it found `create_new_assembly()` sharing the *exact same* unguarded assumption `add_component()` had -- `GetFreeShapes().Value(1)` blindly trusted as always being the `/` root, with no check that it actually was.

Two confirmed bugs, in two different functions, from the same root cause, was the signal to stop patching individual call sites and fix the actual source. Doug named the target plainly: as a CAD user's own mental model of how CoCreate always worked, `/` is the top assembly, full stop -- in OCAF terms, once a document exists at all, the `/` label is always 0:1:1:1, unconditionally, for the lifetime of that document including any number of save/reload cycles. That's a stronger, cleaner guarantee than what the codebase actually provided, and everything downstream (`parse_doc()`, `add_component()`, `create_new_assembly()`, and whatever else shares the same assumption but hasn't been found yet) already silently depended on it being true.

The actual violation traced to `save_step_doc()`'s own "export-side unwrap" (Session 56, refined Session 57): for a session whose root reduced to a chain of `/`-named wrappers around a single real thing, it would descend past every `/` level and write that inner thing as the file's own root instead -- dropping `/` entirely from the saved file. This covered two distinct cases, both violating the same guarantee: a lone part with no assembly around it at all (the case both bugs above trace back to), and a legitimate, named sub-assembly (e.g. `as1`) sitting under redundant, stacked `/` wrappers. The mechanism was a real, working fix for a real problem at the time it was written -- cleaning up legacy files that had accumulated multiple redundant wrapper levels -- but its cost (a saved file silently missing the one label everything else assumes exists) had become a recurring, structural liability rather than a one-time cleanup.

Removed entirely, not special-cased for the single-part scenario alone -- `save_step_doc()` now writes `self.doc` exactly as it exists in memory, unconditionally, every time. `/` survives every save because nothing ever strips it. Verified byte-for-byte that the removal touched only the intended block, nothing else in the function. `rebuild_imported_structure()`, the helper this mechanism called, stays in place -- it's still genuinely used by Import STEP's own, separate unwrap logic, confirmed by checking its other call site directly before assuming it was safe to leave untouched.

Confirmed by Doug's own three-part retest: a single-part session survives save/reload with `/` intact at 0:1:1:1; adding a new assembly afterward correctly lands as a sibling under it, not a child of the existing part; and importing `as1-oc-214.stp` -- the real, complex, multi-level, shared-instance assembly file this whole project has used as its own reference case throughout -- nests correctly under the existing `/` as a new top-level child, with every nested level (rod-assembly, l-bracket-assembly x2 sharing a prototype, nut-bolt-assembly x3 per bracket, all consistent) intact.

One narrow, deliberate exception, unrelated to and unaffected by this fix: a session that has never had anything created in it at all has no real `/` label yet -- one is only ever created lazily, the first time `add_component()` or `create_new_assembly()` actually needs it. The guarantee is "once a document exists," not "before anything has ever happened" -- and Session 90's own `parse_doc()` fallback (for a reload that finds a bare, non-`/` item at the free-shape level) is kept rather than removed, since it remains genuinely useful for STEP files from other tools that were never built around a `/`-named convention at all -- just no longer ever exercised by anything KodaCAD itself produces going forward.

### Lesson for future development

**When the same unguarded assumption is found in a second, independent place, that's the signal to stop patching call sites and go find where the assumption's actual violation originates.** `add_component()`'s bug and `create_new_assembly()`'s bug were never really two bugs -- they were the same missing guarantee, surfacing wherever code trusted "the first free shape is always `/`" without checking. An earlier attempt at fixing this by patching `add_component()` alone (adding migration logic to handle a bare part found where `/` should be) broke basic Extrude and had to be reverted, undiagnosed, under time pressure. Finding the second occurrence here made the better shape of the problem visible: not "which functions need to defensively handle `/` sometimes not existing," but "why does `/` sometimes not exist after a save, when it always does in memory." Fixing that one, upstream cause is what actually closed the bug class -- rather than beginning a third attempt at patching a third downstream symptom.

# Session 93: Pull dialog -- Step 2 of the integrated Create/Modify 3D plan

The empty-part idea (Sessions 90-91's own smoke test and the `/` guarantee work in Session 92) exists to support a larger goal: a single, unified dialog replacing Extrude, the standalone Mill/Pull dialog, and eventually folding in Fillet and Shell, patterned after Creo Elements/Direct's own Pull dialog. This session is Step 2 of that plan (Doug's own staged sequence: 0-smoke test, 1-empty part creation, 2-Method section, 3-axis picking, 4-visual feedback), built directly from Doug's own `Pull_Dialog_Specification.pdf`.

## Scope: additive only, per Doug's own explicit call

The spec describes an end state where `Create/Modify 3D` replaces the existing `Create 3D` and `Modify Active Part` menus entirely. Doug named this himself as a "crystal ball" view of where the work is headed, not what this step should do -- the actual menu swap, and the accompanying tutorial updates every existing tutorial would need, is deliberately deferred to whenever Pull is genuinely feature-complete. This session adds a new `Create/Modify 3D -> Pull` menu item alongside the existing structure, touching nothing else. Every current menu item, dialog, and tutorial is unaffected.

## The new dialog: `pull_dialog.py`

Built against the spec's own 4-section layout precisely: a read-only top section (Active Part / Active Workplane, both bold, matching the Position dialog's own header convention); a "Method" section with Operation (Add/Remove Material), Direction (+W/-W, smart-defaulting the same way the proven Mill/Pull dialog already does), and Mode (Linear/Angular); a lower, unlabeled section that swaps its own contents based on Mode via a `QStackedWidget`; and a single "Done" button, with the spec's own explicit removal of Reverse/Back and Keep WP/Keep Profile -- Doug's own framing: those are Creo's own accumulated usability shortcuts from years of user feedback, not core function, and out of scope until the core dialog actually works.

Linear mode reuses `mill_pull_dialog.py`'s own, already-proven tool-building and boolean logic directly, with one real, deliberate addition: since `createEmptyPart()` means parts now routinely start genuinely empty, Add Material on an empty part skips the degenerate boolean entirely and uses the tool's own shape directly -- the same fix already verified working in the Session 90/91 investigation, carried into what's meant to be its permanent home rather than re-proven from scratch in a throwaway utility.

Angular mode is a deliberate, honest stub, per Doug's own instruction ("stub it in with an under construction warning if needed") -- its own section of the dialog is fully laid out (Angle field, Select Axis button), but both are disabled, a plain note says it's not implemented yet, and Done refuses cleanly with a clear status message rather than attempt a half-built operation. Axis-picking (Step 3) is what turns this from a stub into something real.

Two things visible in the Creo reference screenshots -- a Profiles/Faces toggle, and an "Automatic" operation option -- are deliberately absent, confirmed directly with Doug rather than silently dropped: his own framing was that these are exactly the kind of accumulated, convenience-driven shortcuts Creo picked up over years of user feedback, not core function, and they're staying out until the essential path is solid.

## Two small, real improvements added after initial testing

Confirmed working well in Doug's own retest (Add and Remove material both exercised on a real, imported `as1-oc-214` l-bracket, not just a synthetic empty part), two small usability gaps surfaced and got fixed in the same sitting:

**Auto-activation.** `createEmptyPart()` now calls `setActivePart()` on the newly created part immediately, matching `get_wp_uid()`'s own, already-established workplane-activation convention. This is a direct, concrete payoff of Session 92's `add_component()` fix -- the return value is now trustworthy, which is exactly the use case that fix was written for.

**Smart default naming (partial).** The Create Empty Part prompt now suggests `part_2`, `part_3`, etc. instead of always `part`, mirroring workplane auto-naming in spirit. A real, known limitation surfaced immediately: `add_component()` unconditionally appends `_1` to whatever base name it's given, so accepting the suggested `part_2` actually produces the visible name `part_2_1`, not `part_2`. Flagged directly before implementing, not discovered afterward -- Doug confirmed this has genuinely been a recurring annoyance he'd been silently working around (manually renaming parts to get clean, incremental names) to keep focus on core function rather than raise it as its own, separate distraction. Deliberately left as-is this session -- scheduled as its own, focused Session 94 rather than fixed reactively alongside Pull dialog work, since the real fix likely touches `add_component()`'s own naming convention, affecting every part ever created, not just this one new prompt.

### Lesson for future development

**A user quietly working around a rough edge for multiple sessions, rather than mentioning it, is a real signal worth drawing out deliberately -- "keep the focus on core function" is a reasonable instinct that can also hide a cost that's been accumulating the whole time.** Doug's own words once asked directly: "I have been amending those names in order to get incremental ones, but have resisted mentioning anything up until now in order to keep our focus on base function rather than on superficial cosmetics." That's a genuinely good instinct in general, but it meant a real, recurring tax was being paid silently, session after session, never surfaced until a smaller, adjacent feature (the naming suggestion) happened to touch the same nerve directly. Worth periodically asking "is there anything you've been quietly working around" rather than only ever reacting to what gets volunteered.

# Session 94: collision-aware sibling naming -- the "part_2_1" annoyance, fixed at its actual source

Scheduled directly out of Session 93's own retest: Doug's own goal, stated plainly -- "part-or-assy-name_2" when a sibling named "part-or-assy-name_1" already exists, not "part-or-assy-name_2_1". A real, recurring annoyance he'd been quietly hand-correcting for a while rather than raise as its own distraction from core function.

## Root cause and fix

`add_component()` and `create_new_assembly()` both unconditionally appended `_1` to whatever base name they were given, regardless of what already existed as a sibling under the same parent -- confirmed identical in both functions, the same underlying pattern Session 92's `/` guarantee work already established a precedent for handling: fix the one, shared source, not each call site separately.

New, shared helper: `next_sibling_name(shape_tool, parent_label, base_name)`, in `docmodel.py` alongside the existing `get_label_name`/`set_label_name` naming helpers. Walks `parent_label`'s own existing components, collects which `base_name_N` suffixes are already taken, and returns the lowest available `N`. Deliberately checks siblings under the specific parent only, not the whole document -- two different parents can each have their own `part_1` without colliding, matching ordinary naming expectations.

Both `add_component()` and `create_new_assembly()` now call this instead of hardcoding `_1`, in both cases computed *before* the new component is actually added -- avoiding any risk of the new, still-unnamed label being counted among its own siblings during the check.

## Session 93's own naming-suggestion attempt, removed as now-counterproductive

Session 93's `createEmptyPart()` had already added a "suggest `part_2`" default to the naming prompt, as a first, partial attempt at this same problem from the prompt side alone -- flagged at the time as producing `"part_2_1"` rather than `"part_2"`, precisely because of the bug this session actually fixes. With `add_component()` now computing the correct suffix itself, that suggestion logic became not just unnecessary but actively wrong: accepting `"part_2"` as a *base name* would have made `add_component()` look for existing `part_2_N` siblings, find none, and still produce `"part_2_1"` -- the same bug, one level removed. Removed; the prompt now always suggests the plain base name, and the real fix underneath handles the numbering.

## Confirmed not the same bug, checked directly rather than assumed safe

Before considering this complete, searched the rest of `docmodel.py` for the same unconditional-suffix pattern, per Session 92's own lesson (a pattern found twice is a signal to look for more, not just fix the two already found). Four more `_1` occurrences turned up; all confirmed genuinely different on inspection, not left unchecked:

- Three implement a separate, real rule (Session 17): an occurrence's name must never exactly match its own referred prototype's name, or STEPCAFControl_Writer writes the NAUO's name field blank on export. Different problem, different fix, correctly unrelated to sibling-collision naming.
- One is STEP-import fallback naming, giving a component a real name when the STEP reader only supplied a meaningless auto-generated placeholder ("NAUO1" etc.) -- also unrelated.
- `create_shared_instance()` was checked specifically, given Doug's own lathe-tutorial precedent (`bearing-block-asy_3`) suggested it might already work correctly -- confirmed it does: `f"{ref_name}_{n_users + 1}"` genuinely counts real, existing instances already, not the same unconditional-`_1` bug at all.

## Verified

Doug's own retest: two empty parts created in sequence via RMB `/` -> Create Empty Part, named `part_1` and `part_2` directly, each auto-activated correctly on creation (Session 93's own fix, unaffected by this session's changes). Importing `as1-oc-214.stp` and creating a shared instance of `l-bracket-assembly_2` produced `l-bracket-assembly_3` -- confirming the fix didn't disturb `create_shared_instance()`'s own, separately-correct counting logic.

### Lesson for future development

**A partial fix aimed at a real problem can become actively wrong once the real fix lands -- worth checking, not assuming the earlier attempt is simply superseded and harmless to leave in place.** Session 93's "suggest part_2" prompt logic was a reasonable, honest attempt at the problem with the tools available at the time (the actual naming convention hadn't been touched yet), explicitly flagged as producing the wrong result when it shipped. Once the real fix (this session) changed what `add_component()` itself does with a given base name, that same prompt logic silently flipped from "imperfect workaround" to "actively defeats the real fix" -- without any code *elsewhere* changing at all. Worth deliberately re-checking anything built as a stopgap once its real, underlying fix actually lands, rather than assuming it simply stops mattering.

# Session 95: Angular axis-picking -- Step 3 of the integrated Create/Modify 3D plan, complete

Step 3 of Doug's own staged plan (0-smoke test, 1-empty part, 2-Method section, 3-axis picking, 4-visual feedback): Angular mode's axis-picking, taking it from an honest stub (Session 93) to genuinely working, real-world-tested geometry.

## First working version: single construction-line pick

Built against the spec's own literal instruction ("select a construction line on the active workplane"). Confirmed working on the first real test -- Doug's own words, producing 90 degrees of a donut correctly on the first try. Reused m2d.py's own, proven nearest-construction-entity lookup (the same mechanism Delete Construction Element already uses to resolve a click to a specific cline), reimplemented locally and narrowed to clines only -- no live reference to the a2d toolset instance exists from a dialog, the same architectural constraint mill_pull_dialog.py already documents for itself. The picked line's own (a, b, c) coefficients got converted into a 3D gp_Ax1 via the workplane's own origin/uDir/vDir basis.

## Redesigned to two points, after live testing found a real ambiguity

Doug's own follow-up, after further live use: picking a single existing line gave no way to apply the right-hand rule in advance -- the axis's own direction sign came from the line's coefficients, arbitrary from the user's own point of view, not something the user actually chose. Requested instead: pick two points, first the tail, second toward the intended head, giving explicit, predictable control over which way a positive angle rotates.

Redesigned to reuse position_dialog.py's own proven "2 Points" pattern directly (`_point_pick_callback`'s own engine-path-first logic: a workplane catch -- endpoint, intersection, Ctrl+Shift center -- becomes a world point via uv_to_world; a genuine 3D vertex is the fallback), rather than invent a new picking mechanism. The axis itself uses the exact formula the old, unrelated revolveC() already established: `gp_Ax1(p1, gp_Dir(gp_Vec(p1, p2)))`. The single-cline-pick code (and its own cline-to-axis conversion math) was removed entirely rather than left dormant, once genuinely superseded.

## Hover feedback, reusing an existing mainwindow-native mechanism

Doug's own further request: the "usual hover feedback" as points are picked, matching the snap-engine catch glyph already familiar from ordinary sketch-tool use elsewhere. Checked before building anything new: `_preview_start_meas`/`_preview_move_meas`/`_pick_marker` turned out to already be mainwindow-native (not a2d-toolset-only), already used by radMeasC/angMeasC for their own hover feedback on radius and angle measurement. The dialog now calls this directly -- no reimplementation needed for this part at all, just wiring into what already existed.

## Direction found to be inert for Angular, removed rather than left as a confusing no-op

A third finding from Doug's own continued testing: a deliberate 180-degree pull into the -W half-plane, with Direction left set to +W, proved Direction had no effect on Angular's own result -- not merely redundant, genuinely inert. The reasoning holds up: once the axis has an explicit, user-picked direction (tail -> head), the right-hand rule already fully determines which way a positive angle rotates. There's no second, independent "+W/-W" choice left to make the way there is for Linear, where the same axis vector can push material two genuinely different directions. This also matches Creo's own reference screenshot directly -- its Angular configuration shows no Direction row at all, a correct omission on their part, not an oversight this project had been missing.

Fixed at both levels, not just visually: Direction moved out of the shared Method section entirely and into the Linear page of the Lower Middle section specifically (Angular's own page has no Direction control at all), and the `sign` multiplication was removed from `_on_done`'s angular branch, not merely hidden behind a UI change while the underlying computation kept silently applying it.

### Lesson for future development

**Live testing against real geometry surfaces genuinely different classes of feedback than code review ever can -- an ambiguous design choice, a missing affordance, and a control that silently does nothing all showed up here, each only visible once the feature was actually in front of a person clicking through it.** None of these three findings were bugs in the conventional sense -- the single-cline-pick version worked exactly as designed, and Direction's own sign math was applied exactly as written. What live use surfaced was that the design itself needed to change (single point -> two points, for predictability) and that a control's presence was actively misleading even though its underlying code executed without error. Each was found, explained clearly, and fixed at its actual source in the same session it was raised -- not deferred, not patched superficially at only the visible layer.

# Session 96: the menu swap -- Create/Modify replaces Create 3D and Modify Active Part, old code removed by the roots

The "crystal ball" end state from Doug's own Pull_Dialog_Specification.pdf, deferred since Session 93 until Pull was genuinely feature-complete: Angular landing solidly in Session 95 was the trigger. This session did the actual swap, and removed everything Pull now supersedes -- deliberately, thoroughly, not just unreferenced from the menu.

## The menu itself, and the name

`Create 3D` and `Modify Active Part` are gone. One menu now: `Create/Modify` -- Pull, Fillet, Shell together, matching the spec's own original 3-item structure. The name itself was Doug's own late decision, made while picturing the actual menu bar rather than the spec text: drop the "3D" that the interim `Create/Modify 3D` label carried, since every other item on the bar (File, Edit, Workplane, Position, Utility) is one word, and "3D" wasn't resolving any genuine ambiguity -- there's no 2D-creation menu item anywhere on this bar to confuse it with, and the workflow already establishes what's being modified before this menu is ever opened (RMB-activate a part in the tree first, per the spec's own instructions).

## Removed by the roots, not just unreferenced

Doug's own explicit call: rather than leave `extrude()`, the old `mill()`/`pull()`, `revolve()`, and `mill_pull_dialog.py` as orphaned, unreferenced code once their menu entries were gone, they were deleted outright -- "there is no loss in getting rid of unused code... if we ever want it back again, it's easy to find [via git]."

Eight functions removed from kodacad.py: `extrude`, `extrudeC`, `revolve`, `revolveC`, `mill`, `millC`, `pull`, `pullC` -- 239 lines, confirmed exact against the sum of the three deleted ranges. `require_active_part` sits between two of the deleted blocks and was deliberately kept -- still genuinely used by `fillet()` and `shell()`, both staying; caught by checking its own call sites directly before cutting, rather than assumed safe to remove along with its neighbors.

`revolve` was folded into this cleanup too, though Doug hadn't named it explicitly this time -- flagged directly rather than silently swept in, since the spec's own text only ever named Extrude and Mill/Pull as being replaced. The reasoning: Revolve lived in the same, now-removed `Create 3D` menu, and the spec's own words about it ("if it were actually working") already signal it was never a real, working feature -- Angular Pull is what it was meant to become, properly built and tested this time.

Two stale section-header comments in kodacad.py were also cleaned up while in the area, not left behind as fresh cruft from this same session's own cut: a "3D Geometry creation functions" header that no longer accurately described what remained under it once extrude/revolve were gone, and a genuinely pre-existing, already-orphaned "3D Geometry positioning functons" header (typo included) that introduced an empty section -- nothing at all sat under it, even before this session's own changes. Noticed only because the cut boundaries ran directly past both.

`mill_pull_dialog.py` is removed entirely -- not something deliverable as an edited file the way the others were; Doug needs to `rm` it from the local checkout directly, since removing it from the output folder has no effect on an actual repo.

## Stale references cleaned up, not left dangling

Every comment across the codebase that named a now-deleted function or file was found and fixed, not just the code paths that would actually break: three in mainwindow.py referencing `extrude()` as a live example (two repointed at a current, still-valid example; one marked explicitly historical -- "the old, now-removed extrude()"), one in xde_tree_dialog.py citing a bug "already caught once in mill_pull_dialog.py" (marked historical the same way), and pull_dialog.py's own module docstring, which was doubly stale -- still describing the old "added alongside, not replacing anything yet" interim state from Session 93, and still listing Direction under the Method section even though the Direction-inert-for-Angular fix (Session 95) had already moved it out. Rewritten to describe the actual, current, final state.

## Verification discipline

Every kept segment of kodacad.py was checked byte-for-byte identical to the original before finalizing -- not just spot-checked by eye -- using the same rigor established for the `save_step_doc()` unwrap removal (Session 92). All four touched files were syntax-checked individually before delivery. A final, repository-wide search for every removed function name and for "mill_pull_dialog" confirmed nothing remained beyond the intentional, historically-marked comments.

### Lesson for future development

**Deleting code cleanly means following every reference to it, not just the ones that would cause an error if left alone -- a stale comment doesn't crash, but it actively misleads the next person (or the next session) who reads it as current.** None of the seven comments fixed this session referenced code paths that still executed -- every one of them was purely explanatory prose, the kind of thing a mechanical "does it still import" check would never catch. Doug's own instruction to "rip it out by the roots" turned out to mean more than deleting function bodies: a module's own docstring describing a superseded design, or a neighboring file's comment citing a bug "caught once in" a file that no longer exists, are both roots too -- just ones a compiler can't see.

# Session 97: fillet failing on every edge of the pumpkin's base block -- a stale face-prep map, not a mapping bug

Found while Doug worked through the jack-o'-lantern tutorial (the tutorial-review pass itself, not a code session) -- filleting the pumpkin's base block failed on all 12 picked edges, at both a 130mm and a 30mm radius, immediately after the exact same fillet/shell mechanism had worked correctly all through the OCC Bottle tutorial. Took two wrong turns before finding the real cause -- worth recording honestly, since both wrong turns were reasoned from real, correct facts about OCCT that just didn't happen to be what was actually wrong here.

## First hypothesis (wrong): `Modified()` doesn't report unchanged sub-shapes

`BRepBuilderAPI_NurbsConvert`'s own `Modified()` genuinely only reports sub-shapes it actually altered -- a straight edge or planar face left untouched isn't reported at all, so Session 91's own `edge_pairs`/`face_pairs` (built exclusively from `Modified()`) would have no entry for it. This is real, correct OCCT behavior, and a real gap in Session 91's own fix -- but it wasn't the cause of this particular failure. A shared helper (`_match_analytic_subshape`) was added to both `fillet()` and `shell()`, falling back to a direct `IsSame()` check against `analytic_shape`'s own sub-shapes when the `Modified()`-based lookup finds nothing. Kept in the final code as a reasonable, still-correct defensive improvement, even though it turned out not to be what fixed Doug's actual bug.

## Second hypothesis (also wrong, caught before shipping): different TShape objects, same geometry

Doug's retest still failed, 12 for 12, after the first fix -- ruling out the first hypothesis as *sufficient*, at least. Considered next: maybe `analytic_shape` (captured from a `BRepBuilderAPI_Copy` step before NurbsConvert ever runs) is already a distinct set of objects from whatever the surrogate's own picked edges come from, regardless of whether NurbsConvert changed them -- meaning neither an object-identity check nor its fallback could ever succeed, only a geometric (same-endpoints) comparison could. Rather than ship a third, equally unverified fix, added a diagnostic instead: print `edge_pairs`' own entry count, `analytic_shape`'s own total edge count, and whether each picked edge's endpoints geometrically matched anything in `analytic_shape` at all, IsSame() aside.

## The actual cause: a stale map entry, never invalidated

The diagnostic's own output made the real cause immediately visible, and it wasn't a mapping-logic problem at all: `analytic_shape has 0 edges total`. Two `draw_shape` calls for the exact same uid, one saying `_needs_analytic_workaround=True`, the next saying `False` -- with nothing anywhere in between clearing the `_face_prep_map[uid]` entry the first call had built. `fillet()` found that stale entry, trusted it completely, and matched every picked edge against a shape that had nothing to do with the part currently being filleted.

Doug's own account of the part's construction explained the rest directly: the pumpkin's base started life as an empty part (via `createEmptyPart()`), then Pull gave it its real, flat-faced box geometry. An empty `TopoDS_Solid` has zero surface area at all -- almost certainly a degenerate divide-by-zero-shaped case for whatever area-fraction computation `_needs_analytic_workaround` uses to decide if a shape's curved-surface content crosses its own threshold, spuriously returning `True` for a shape that has no geometry to be curved *or* flat. That first, spurious `True` built a `_face_prep_map` entry around essentially nothing. Once Pull replaced the shape with real geometry, the very next `draw_shape` correctly said `False` -- but nothing had ever been written to clear the entry the *first*, wrong answer had created, so it just sat there, waiting to be wrongly trusted by whatever operation ran next.

Fixed directly: `draw_shape` (mainwindow.py) now clears any existing `_face_prep_map[uid]` entry the moment `_needs_analytic_workaround` returns `False` for that uid. Not a change to any mapping or matching logic at all -- the map itself is correct whenever it exists; the bug was that an old, no-longer-relevant answer was allowed to survive past the point where a newer, correct answer had already superseded it.

Confirmed fixed directly by Doug's own retest, with a third `draw_shape` diagnostic line (`_needs_analytic_workaround=False`) showing the map correctly absent by the time fillet actually ran.

## Known, deliberately not fixed this session: the spurious `True` itself

`_needs_analytic_workaround` returning `True` for a shape with zero faces at all is very likely its own small, separate bug -- worth hardening directly (an explicit check for zero total area, returned as `False` outright, rather than whatever division or comparison currently mishandles it) so the spurious map entry is never created in the first place, rather than relying on this session's own fix to clean it up one step later. Not fixed here -- this session's actual, reported problem is resolved either way, and this is a smaller, separate, lower-stakes cleanup rather than something blocking any current work.

### Lesson for future development

**A failure that looks like a matching-logic problem can be a caching problem instead -- and two well-reasoned, individually correct fixes for the wrong layer of the problem will both fail identically, for reasons that have nothing to do with either fix's own logic.** Both of this session's early attempts were grounded in real, accurate facts about how `BRepBuilderAPI_NurbsConvert` and `TShape` identity actually behave -- neither was a careless guess. What made both wrong was an unstated assumption underneath: that whatever `_face_prep_map` held was necessarily an accurate, current answer for the part being operated on. The diagnostic that actually found the bug didn't test either hypothesis directly -- it stepped back and asked a more basic question (is this map even about the right shape at all) before trusting either theory further. Worth reaching for that kind of check earlier when a second attempt at the same class of fix fails the same way the first one did.

# Session 98: shared instance names colliding after a drag -- reparent_component() was overwriting the prototype's own name

Found the same day as Session 97, in the same tutorial-review pass: a shared instance of "wheel" produced "wheel_1_2" instead of "wheel_2" -- but only after a specific sequence (create wheel, create axle, create a new "wheel-axle-asy" assembly, drag both wheel and axle into it, *then* create the shared instance). A direct retest with no drag involved (create wheel, immediately shared-instance it) worked correctly, which was the first sign the bug lived in the drag step itself, not in the naming logic Session 94 had already fixed.

## Diagnosis

A diagnostic added to `create_shared_instance()` confirmed it directly: `ref_name` -- meant to be the prototype's own name -- came back as `'wheel_1'`, not `'wheel'`. `create_shared_instance()` itself was correct the entire time; it was faithfully reporting a name that had already been corrupted one step earlier.

Traced to `reparent_component()` -- the function behind dragging a part onto a different assembly in the tree. After adding the new component under its new parent, it read `part_name` (correctly, the *occurrence's* own name -- e.g. "wheel_1") and used it twice: once, correctly, to name the new occurrence, and a second time to *also* rename the referred shape -- the prototype itself -- unconditionally, every time, regardless of whether the prototype already had a real, correct name. Dragging "wheel_1" into a new assembly silently renamed the shared prototype from "wheel" to "wheel_1" in the process. The original comment ("so it shows correctly in all viewers") pointed at a real, narrower case worth guarding -- a free root shape being dragged, where the component label and the shape label are literally the same thing and might never have gotten a name of its own -- but the unconditional version clobbered the ordinary, common case right along with it.

## Fix

Narrowed to only set the prototype's own name when it doesn't already have one (`if not get_label_name(new_ref):`), preserving the original defensive intent without destroying an existing, correct name on every reparent.

## Verified

Doug's own retest, twice: the exact failing sequence (wheel, axle, new assembly, drag both in, shared-instance the wheel) now produces "wheel_2" correctly. The chassis tutorial overall confirmed resolved.

## Known, separate, lower priority: a related but distinct naming gap in the lathe tutorial

A different scenario surfaced in the same pass: renaming two sibling occurrences of one shared, pre-existing prototype to the same name (both to "bearing-block-asy") produced the same collided name twice ("bearing-block-asy_1" both times), rather than "_1" then "_2". Traced to a second, independent gap -- `change_label_name()` (the rename function) had its own unconditional `f"{base}_1"` suffix, with no collision check at all, never touched by Session 94's own fix since that only covered `add_component()`/`create_new_assembly()`. Fixed the same way, reusing the same `next_sibling_name()` helper. A further, related oddity Doug noticed -- creating a shared instance afterward produced "_2" again instead of the expected "_3" -- was not chased further this session; explicitly called non-critical ("if it's easy to solve, let's fix it, if not, I can live with it"), and pinning it down further would need a live diagnostic rather than reasoning from the code alone. This fix, along with a new drag-and-drop safeguard (reparenting onto a plain part is now rejected outright, matching a "more serious" issue Doug raised in the same conversation) and folder/file icons distinguishing assemblies from parts in the tree, are staged as Session 99, not yet installed as of this entry.

### Lesson for future development

**A name traveling correctly through one function can still be corrupted by a completely different one earlier in the chain -- the function that reports a wrong answer isn't always the function with the bug.** `create_shared_instance()` had no defect at all; every part of its own logic, checked line by line, did exactly what it was supposed to. The actual bug was in a function with no obvious connection to shared-instance naming at all -- reparenting -- and only became visible because Doug happened to test the exact sequence (create, then drag, then instance) rather than a simpler one (create, then instance) that never touched the broken code path. Worth remembering when a diagnostic clears the function that's actually reporting the symptom: the next question is what else touched the data before it got there.

# Session 99: drag-onto-a-part safeguard, folder/file icons, and a naming fix that turned out to be chasing a pathological test file

Three pieces, of very different weight.

## Reparent-target safeguard (mainwindow.py)

Doug's own report, called the more serious of two issues raised together: he had accidentally reparented a part or assembly onto a plain PART (rather than an assembly) when meaning to drop it elsewhere -- recoverable only via Undo, with no safeguard in place to prevent it happening at all. Checked directly: `moveSelection()`'s own drop handler validated only that the drop target's uid existed at all, never that it was actually capable of holding children.

Fixed by rejecting the whole drop, before any tree-widget manipulation happens, when the target isn't a genuine assembly (or the tree's own synthetic root). Deliberately validated *before* the visual tree move rather than after -- the old code physically moved the tree items first and only checked validity at the XDE level afterward, which would have left the visible tree out of sync with the underlying document on any rejected drop. A status-bar message explains why when a drop is refused.

Confirmed working directly by Doug.

## Assembly/part icons in the tree (mainwindow.py)

A second, related, smaller ask from the same conversation: assemblies and parts look identical in the tree today, and a visual distinction (Doug's own suggestion: something like a folder icon) would help at a glance -- particularly relevant given the safeguard above depends on the user correctly identifying which items *are* assemblies in the first place. Implemented with Qt's own built-in standard icons (`QStyle.StandardPixmap.SP_DirIcon` for assemblies, `SP_FileIcon` for parts) -- no new image assets needed, so no risk of a missing-file lookup failing silently.

Confirmed working directly by Doug ("I love the little folder icons!").

## Shared-instance naming: real causes found and fixed, but not fully resolved -- and rightly abandoned

A different naming collision surfaced in the lathe tutorial, distinct from Session 98's own reparent bug: renaming two sibling occurrences of what Doug believed was one shared prototype to the same name ("bearing-blk-asy") both produced "_1" -- fixed cleanly (`change_label_name()` had its own, separate, unconditional `f"{base}_1"` suffix, never touched by Session 94's fix since that only covered `add_component()`/`create_new_assembly()`; fixed the same way, reusing `next_sibling_name()`).

A second issue on top of that -- creating a *shared instance* afterward produced "_2" again rather than the expected "_3" -- was harder, and the real cause only became clear once Doug shared the actual XDE hierarchy dump: `bearing-blk-asy_1` and `bearing-blk-asy_2` were never occurrences of one shared prototype at all. They pointed at two *separate* prototypes (`0:1:1:5` and `0:1:1:10`) -- independently modeled in Onshape (Doug's own file, built in July) and never deduplicated on export, coincidentally similar enough in structure and naming to look shared. `create_shared_instance()`'s own naming used `GetUsers_s`'s count of users of one specific prototype -- correctly 1, since only `bearing-blk-asy_1` actually pointed at `0:1:1:5` -- producing "_2", which collided with the *other*, structurally unrelated prototype's own occurrence, already separately named "_2" for its own, different reason. Fixed by switching the naming to the same sibling-scoped `next_sibling_name()` helper everything else already uses, checking actual sibling names under the real parent rather than a prototype-specific reference count.

Retested by Doug directly: the fix did not fully resolve what he was seeing -- the third instance still landed as "_2". The reasoning behind the fix is sound and the change is real and correct on its own terms (it does check actual sibling names, not a prototype-scoped count), but something about this specific, pathological file structure -- two independently-authored assemblies with shuffled, non-corresponding component ordering underneath their own coincidentally-matching names -- continues to produce a result neither of us fully traced to the end. Doug's own call, made deliberately rather than reluctantly: further chasing this is diminishing returns on an issue that only exists in a hand-built file that was never meant to model genuine sharing in the first place, not a real KodaCAD bug worth further investigation right now. Left in the codebase as-is -- a real improvement over the prior behavior, not a regression, just not a complete fix for this one file's own particular pathology.

### Lesson for future development

**Not every bug is worth chasing to full resolution, and recognizing that in the moment is as much a skill as finding the bug in the first place.** Two of the three findings in this session were clean, complete, verified fixes. The third had a genuinely correct diagnosis (two separate, non-shared prototypes, confirmed directly from the hierarchy dump) and a genuinely reasonable fix (sibling-scoped naming instead of a prototype-scoped count) that still didn't fully resolve the observed symptom in practice. Doug's own choice to stop there, rather than push for a fully-explained resolution, was the right call given the source: a file whose own structure -- authored outside KodaCAD, never intended to model true sharing -- was actively working against the very abstraction (one shared prototype, cleanly named siblings) the fix was trying to reason about. Diminishing returns are a real, legitimate stopping condition, not a failure to finish.

# Session 100: large-assembly redraw performance -- goBILDA/FTC files, diagnosed and substantially fixed

Doug's own context: as a volunteer FTC robotics mentor, he works with goBILDA parts library files -- large, real-world STEP files (400MB+ for a starter robot) with exquisitely-detailed thread geometry (sometimes corrupt, producing multi-body STEP-reader artifacts), heavily pre-drilled structural parts, and a flat hierarchy he's been improving using the lathe tutorial's own sub-assembly techniques. Two questions, asked together: could the worst-offending parts be tallied by processing time, and could the whole redraw process be triggered less often in the first place.

## Question 1: a timing tally

`_incremental_reconcile` -- the single, shared mechanism behind delete, undo/redo, and (as this session found) some but not all structural create operations -- now times every individual `draw_shape` call within a batch and reports the ten slowest by name and uid. Straightforward, low-risk, additive.

## Question 2: the real, structural answer -- two RMB handlers never adopted the targeted redraw mechanism at all

Doug's own reproduction (creating one empty assembly in a real goBILDA file) showed the entire document being redrawn, not just the one new item -- confirmed directly: `createNewAssembly()` called `self.redraw()` unconditionally ("erase & redraw ALL parts & workplanes"), never `_incremental_reconcile()` at all. `createEmptyPart()` had the identical pattern. Both predate `_incremental_reconcile`'s own introduction and were simply never migrated -- `createSharedInstance()` had already made this exact switch, in Session 77, for the mechanically identical case (add one genuinely new item, everything else untouched), with a comment already explaining precisely why it's safe. Both stale comments (each claiming to "match createSharedInstance," a pattern that function itself had already moved past) were fixed alongside the code. Both handlers now use the same targeted path. Confirmed by Doug: one sweep on creation, not two.

## The inline elapsed-time request, and a genuinely important second finding along the way

Doug's follow-up: the elapsed time needed to appear directly on the same line as the existing `_needs_analytic_workaround` report, not only in an end-of-batch summary -- necessary because the worst stalls (60+ seconds on initial load) happen in `draw_shape` calls that never go through `_incremental_reconcile` at all. Moved the print from mid-function (right after the decision, before any of the actual expensive work) to the end, timing the whole call and reporting both pieces on one line. Then gated the print behind a 0.5s threshold on Doug's own request, so only genuinely slow calls surface at all.

This surfaced something more important than expected: `0:1:1:6:15`, one part in a real goBILDA hardware sub-assembly, took ~60+ seconds on both an initial load and a subsequent, otherwise-unrelated show -- with `_needs_analytic_workaround=True` printed both times, meaning the expensive NurbsConvert/meshing work was being redone in full rather than reusing the display-prep cache, even though nothing structural had changed between the two calls. Added a targeted cache-miss diagnostic (distinguishing "never cached at all" from "was cached, but IsSame() said no") rather than guess at the cause.

## Resolution: the cache is working correctly; the earlier miss did not reproduce

A clean retest -- hide, then show, the same part directly -- showed the cache hitting correctly (`_needs_analytic_workaround=cached`), dropping from several seconds to roughly 1.25-1.4s (the real, remaining cost of building and displaying the AIS object for a mesh-heavy part, not the NurbsConvert/meshing work the cache is actually meant to avoid). A full hide/show of the entire top-level assembly afterward showed the SAME result across the whole subtree -- one part briefly over the 0.5s threshold, everything else silent, versus well over 130 seconds of uncached reprocessing beforehand.

The original miss on `0:1:1:6:15` was not chased to a fully confirmed root cause -- it did not reproduce on a clean, isolated retest, and the earlier occurrence happened in a sequence that also included an unrelated rename action in between. Left as a known, no-longer-observed data point rather than a resolved mechanism: real at the time it was seen, not currently reproducible, and not blocking the substantial, confirmed improvement this session delivered.

## Verified

Doug's own final measurement: hiding and showing the entire top-level assembly of a real goBILDA file now costs on the order of one second total, down from well over two minutes before this session's fixes.

### Lesson for future development

**A user's two questions asked together are sometimes actually one question with two different-sized answers.** "Give me a tally of the slow parts" was answered with straightforward instrumentation. "Can we do this less often" turned out to have a real, structural answer -- two RMB handlers that had simply never been migrated to a fix proven safe for the exact same case three sessions earlier, sitting unnoticed because nothing had gone looking for it until a real, large file made the cost impossible to ignore. The smaller, more visible ask (a tally) led directly to the tool that found the bigger, more valuable one (uncached, full-document redraws on ordinary create operations) -- worth remembering that a request for better visibility into a problem is often also the fastest path to finding what's actually causing it.

# Session 101: reparent and rename both breaking the display-prep cache document-wide -- one confirmed, one found by direct evidence after an earlier claim turned out wrong

A direct continuation of Session 100's own work, on the same real goBILDA file: "not out of the woods yet," Doug's own words, after the create-operation fix from Session 100 turned out not to be the whole story.

## Reparenting: confirmed and fixed directly

Doug's own report: moving four screws and four washers into a new sub-assembly made the app unresponsive for minutes per operation, with no timing summary appearing at all. Checked directly: `moveSelection()` -- the drag-and-drop reparent handler -- called `Context.RemoveAll()` and `redraw()` unconditionally after every reparent, the identical blunt pattern `createNewAssembly()`/`createEmptyPart()` had before Session 100's own fix, and that `createSharedInstance()` had already moved past in Session 77. Switched to the same targeted `_incremental_reconcile()` pattern. The underlying question of why the display-prep cache was ALSO missing broadly during reparents (not just the redraw scope being too wide) was left deliberately unresolved at the time -- flagged honestly as unconfirmed, since `_incremental_reconcile`'s own uid-based "genuinely new" check meant the fix should work regardless of whatever was causing the cache misses. Confirmed by Doug: reparenting went from minutes to fast.

## Rename: an incorrect claim caught by the user's own follow-up test, then found directly

The hide/show cache-miss problem persisted after the reparent fix, and Doug's own new evidence pointed somewhere specific: a huge cache-miss batch for one subassembly's children appeared immediately after renaming a completely different, unrelated subassembly. Four plausible mechanisms were checked directly in the actual code -- `erase_shape()`, `change_label_name()`, `build_tree()`, `adjust_draw_hide()` -- and none appeared to call `parse_doc()`. That included an earlier, wrong claim already made to Doug this session that `change_label_name()` didn't call it. Rather than guess a fifth mechanism, `parse_doc()` itself was made to report its own caller, every time, directly.

Doug's own retest of the exact same identify-then-rename workflow settled it immediately and unambiguously: `[parse_doc] CALLED from docmodel.py:2084 in change_label_name()`, appearing right after every single rename. The earlier claim had been wrong -- a mis-read of the function on a prior pass, not a change in the code. `change_label_name()` called `shape_tool.UpdateAssemblies()` then `self.parse_doc()` unconditionally at its own end, rebuilding `part_dict` for the entire document -- for a change that only ever touches two labels' own names, with no structural change of any kind (no labels added or removed, no references changed, no locations moved).

Fixed by updating `label_dict`/`part_dict` in place for the one or two labels that actually changed, instead of re-parsing the whole document. `UpdateAssemblies()` was kept (it's not the expensive part). Confirmed by Doug: the redraw delay after renaming became negligible.

## Cleanup

Two diagnostics added during this investigation -- the cache-miss detail print in `draw_shape()` and `parse_doc()`'s own caller trace -- were removed once they'd found what they were built to find. The two from Session 100 that Doug is actively using to hunt down the worst-offending parts across the rest of his file -- the `elapsed=` field on each `[draw_shape]` line, and `_incremental_reconcile`'s own top-10 timing summary -- were kept, since they're a live, ongoing tool for his own next phase of work, not a diagnostic for a bug that's since been found.

### Lesson for future development

**An incorrect claim, caught quickly by the person actually running the software, is a completely different (and far better) outcome than the same incorrect claim going unchallenged.** The wrong read of `change_label_name()` earlier this session could have quietly misdirected the whole rename investigation if Doug's own follow-up test hadn't produced evidence that didn't fit it. What made the recovery clean wasn't getting the code read right the second time -- it was refusing to guess a fifth mechanism after the fourth had already turned out uncertain, and instead making the code report the truth about itself directly, unambiguously, rather than trusting another manual read. The caller-trace diagnostic that settled this took a few minutes to write and produced an answer neither more reading nor more reasoning had reached in two prior attempts.

# Session 102: multi-rectangle mill profiles -- a wire-winding bug, and how it turned out to be entangled with a completely different problem

## The bug

Doug's own goal: mill a face down while leaving several rectangular "mesa" plateaus untouched -- one outer boundary profile, several smaller rectangles inside it as holes (areas the milling tool skips). Multiple circular holes worked correctly. A single rectangular hole among circles also worked. Multiple rectangular holes together did not -- the profile edges imprinted visibly on the part, but no material was actually removed.

Four hypotheses were tested directly, in sequence, each ruled out by real evidence rather than assumption:

1. **Ray-casting containment ambiguity between separate, non-nested rectangles** -- the first, reasoned guess, based on a real property of naive point-in-polygon algorithms. Ruled out once real diagnostic data showed the actual structure: one outer rectangle correctly containing several holes, not several separate rectangles being confused with each other.
2. **The multi-hole face itself being malformed** -- confirmed real (the face and everything built from it reported `IsValid=False`), but not yet explained.
3. **A hole only partially, not fully, contained within the outer boundary** -- Doug's own guarantee that none of his profiles crossed, later confirmed directly: no crossings, and full-containment checking (every point of every hole, not just one sample point) came back clean.
4. **Each wire individually malformed** -- checked directly; all five wires, every time, reported `IsValid=True` on their own.

With all four ruled out, Doug's own real-world data supplied the answer directly: the same part, sketched clockwise, failed; the same geometry, sketched counter-clockwise (deliberately, corner to corner, though Doug himself doubted it should matter), succeeded. A direct comparison test -- building the identical face both with and without the code's own hole-reversal step -- confirmed it: reversal made the difference between valid and invalid, but only because the reversal itself was relative to the *outer* boundary's own as-sketched winding, which the code never checked or corrected at all. `BRepBuilderAPI_MakeFace` needs the outer wire wound counter-clockwise, relative to the workplane's own normal, for the resulting face to come out correctly-oriented. The old code always reversed the holes, unconditionally, relative to whatever direction the outer happened to be sketched in -- correct when the outer was already counter-clockwise, silently wrong when it wasn't.

Fixed by computing each loop's own actual winding directly (signed area) and normalizing both sides explicitly: the outer boundary always ends up counter-clockwise, every hole always ends up clockwise, regardless of which direction the user happened to click. Doug's own framing, agreed with directly: this was never something a user sketching by hand should have had to be responsible for -- the application is what turns raw lines into oriented wires, and getting that orientation right is the application's job.

## How this connects to Sessions 100-101 -- and why it existed at all

The part that exposed this bug had its own, separate story, worth recording alongside the fix itself. Onshape has become the de facto CAD standard for FIRST Tech Challenge robotics teams; goBILDA, a major supplier of parts for that community, models threads -- full helical detail, down to real tap and drill geometry -- rather than representing them as simple, correctly-sized holes. Onshape's own STEP translator handles this without apparent issue. OCCT's STEP reader does not: the same file comes in as one main body plus a scatter of tiny, disconnected sliver fragments -- thread geometry that didn't fully resolve across the handoff between two different geometric kernels, all sharing an identical, unhelpful name.

This stayed invisible until it became a downstream, silent failure: a larger KodaCAD assembly including this part, re-exported to STEP and uploaded back to Onshape, made Onshape's own translator struggle for a long time before rejecting the entire model outright -- with no indication of why, or which part was responsible. Session 100's own elapsed-time-per-part reporting -- built to answer a completely different question, "which parts are slow to redraw" -- became the tool that found it: the thread-heavy part was one of the small number that took an inordinate amount of time to process, which was enough to put it on Doug's own suspect list and confirm it as the actual cause.

The fix was to recreate the part cleanly in KodaCAD, without the thread geometry -- simple, tap-drill-diameter holes, since a visual, structural robot model has no real use for helical thread detail, however faithfully modeled. That recreation, sketching the plateau profile for the new, clean part's own top face, is what surfaced the winding bug this session actually fixes. A diagnostic built for redraw performance found a file-corruption problem; fixing that file-corruption problem is what exposed a completely unrelated geometry bug three sessions later.

### Lesson for future development

**A single upstream decision -- in this case, one supplier's choice to model thread geometry in exquisite, unnecessary detail -- can fan out into failures that look, on the surface, like they have nothing to do with each other.** A redraw-performance problem, a silent cross-platform upload rejection with no error message, and a wire-winding bug in a completely different function were three genuinely separate investigations, each solved on its own terms with its own evidence -- and all three trace back to the same root. Worth remembering that tooling built to answer one question can end up answering a very different one later, and that a bug fixed for one reason can be the thing that exposes the next bug down the line, in code that had nothing to do with the original problem at all.

# Session 103: Remove Hole -- a new Create/Modify tool, built smoke-test-first end to end

## Origin

Doug shared a YouTube video from Quaoar (quaoar.su), demonstrating interactive hole removal in a CAD defeaturing context. Investigation found this wasn't an unrelated tool's feature to envy from a distance: Quaoar's own background is in OCCT-based feature recognition and defeaturing algorithms (tied to Analysis Situs, an open-source project built on the same kernel KodaCAD uses), and OCCT itself ships a ready-made algorithm for exactly this -- `BRepAlgoAPI_Defeaturing`, available since OCCT 7.3.0, well within the 7.9.3.1.1 KodaCAD already runs. Not a from-scratch undertaking; an integration one.

## Method: smoke test before UI, every step of the way

Doug's own stated preference, mid-investigation: "If I were doing it myself, I would take a step at a time." That governed the whole build:

1. **Synthetic box with a through hole** -- confirmed the class is importable under this OCP binding and behaves as documented (7 faces -> 6, valid).
2. **A real, picked face from an actual goBILDA part** -- this is where the first real surprise showed up. `IsDone=True` was assumed to mean success; the reported prism/tool were valid but the face selection wasn't complete. Doug's own visual inspection of the pick ("the picks look like they are just half of the cylindrical hole") gave the actual answer directly: a hole's cylindrical surface can be split into multiple face patches (3, on that part) rather than one clean face -- a likely side effect of how the boolean cut that drilled it was originally computed. Fixed by collecting every face sharing the same underlying cylinder (same axis, same radius) rather than passing only the single patch that was clicked.
3. **Synthetic blind hole, built as a clean native cylinder primitive** -- succeeded with the cylindrical face alone, no cap needed. This result turned out to be misleading precisely because it wasn't built the real way.
4. **Real blind hole, on Doug's own hand-built block part** -- failed silently and repeatedly: `IsDone=True` every time, with the actual face count never changing (9 before, 9 after), regardless of whether the blind hole was attempted first or second, on a fresh part or not. A claimed success that didn't match reality, confirmed reproducible and order-independent through direct, repeated testing rather than assumed from one run.
5. **Synthetic blind hole, rebuilt to mirror KodaCAD's own Pull dialog exactly** (sketch a circular face, extrude to a prism, cut it from the block -- not a native cylinder) -- reproduced the identical failure Doug saw on his real part. This isolated the actual variable: not blindness as a concept, but the specific construction path a hole was built through.
6. **The fix, found by Doug re-watching the source video a second time**: Quaoar's own demonstration shows selecting *both* the cylindrical face and the bottom cap face before removal succeeds. Implemented as adjacency detection -- any face sharing an edge with a collected cylindrical face, restricted to faces bounded by exactly one edge (a simple, fully-closed cap) specifically to avoid also collecting the block's own top face, which is adjacent to the cylinder's top edge too but is part of the surrounding geometry, not the feature.
7. **Confirmed on the real part, both orders**: blind hole first (9 -> 7 faces, a genuine two-face reduction -- wall and cap both healed away together) then through hole (7 -> 6, matching every prior successful case). Undo/redo held cleanly through both, in both orders, throughout the whole investigation.

## The tool

`removeHole()` / `removeHoleC()`, registered under Create/Modify alongside Fillet and Shell, following their exact established interaction pattern: select the menu item, pick a cylindrical face, done (no numeric input needed, unlike Fillet's radius). Reuses the same ownership check and analytic/surrogate-mapping pattern Fillet and Shell already established (Session 91), and writes back through the same `dm.replace_shape()` + undo-transaction path every other modify tool uses.

Deliberately scoped narrow, matching Doug's own stated preference: one simple cylindrical hole (blind or through) per operation. Quaoar's own video shows removing other feature types; Doug's own call was that this covers his actual needs for now, and a tool fully understood and proven beats one stretched to cover cases nobody has yet. Explicitly rejects a non-cylindrical pick with a clear status-bar message rather than silently misbehaving on a feature type this version was never built to handle.

A genuine, confirmed built-in safety net survives in the shipped code: a before/after face-count check runs on every operation, immediately before the result is ever written back to the document. It was added mid-investigation specifically because `IsDone=True` turned out not to be trustworthy on its own -- and it stays, since nothing about this algorithm's own reporting has earned back that trust yet.

### Lesson for future development

**"It reported success" and "it actually worked" turned out to be two different claims, and only one of them was being checked.** `BRepAlgoAPI_Defeaturing`'s own `IsDone()` returned `True` on a genuine no-op, twice, consistently, regardless of operation order -- not a crash, not an exception, not even an inconsistent result across retries. Nothing about that failure mode would have been visible without a direct, independent check on the actual output (a face count, computed before the result is trusted and written anywhere) -- the kind of check that's cheap to add and easy to skip, since the API's own success flag looks, on its face, like it should already be exactly that check. The person who found the actual root cause wasn't looking at a stack trace or a diagnostic dump at all; they went back and rewatched a demonstration video a second time, specifically because the first pass hadn't shown them what turned out to be the whole point.

# Session 104: Chamfer -- a close mirror of Fillet, and a documentation surprise that made the real tool simpler than expected

## The ask

Doug's own request: a Chamfer tool matching Fillet's UI exactly -- pick edge(s), type a value, Enter -- prompted by working toward completing the goBILDA servo plate part.

## A documented API assumption, checked and corrected before writing any real code

The official C++ reference docs and a Java binding both describe `BRepFilletAPI_MakeChamfer.Add()` as needing a reference face alongside the edge and distance, even for a simple, symmetric chamfer -- `Add(distance, edge, face)` -- a real, meaningful difference from Fillet's own `Add(radius, edge)`, flagged to Doug honestly before writing anything, along with a plan to confirm it with a synthetic smoke test first rather than assume it either way.

The smoke test's own error message corrected this directly: this specific OCP binding's actual overloads are `Add(E)`, `Add(Dis, E)`, and `Add(Dis1, Dis2, E, F)` -- the three-argument form is for two *different* distances (asymmetric chamfers), not a face requirement for the symmetric case. `Add(Dis, E)` matches Fillet's own signature exactly. The documented C++ API and this OCP binding's actual exposed surface didn't match -- consistent with this project's repeated experience of OCP not mirroring the underlying C++ API one-to-one -- but the outcome was good news for once: simpler than expected, not more complex, and it meant no face-adjacency logic was needed anywhere in the real tool.

## The tool

`chamfer()` / `chamferC()`, registered under Create/Modify beside Fillet. A close, direct mirror of `fillet()`/`filletC()` -- same analytic/surrogate mapping (Session 91's own pattern), same ownership check, same `win.edgeStack` (reused rather than duplicated, since only one edge-picking tool is ever armed at a time), same `dm.replace_shape()` + undo-transaction write-back. The API surprise being a simplification rather than a complication meant this came together as close to a direct copy as any tool has been in this project so far.

## The real, open question -- settled visually, not by a diagnostic

Doug's own prior CAD experience (SolidDesigner) raised something no print statement could answer: whether corner geometry comes out differently depending on how many of a vertex's own edges are chamfered together -- 1, 2, or 3 at a shared corner. This was deliberately left as a second-stage, visual test on a real part rather than guessed at either way. Confirmed directly by Doug, looking at the actual results: OCCT resolves 1, 2, and 3 edges at a corner correctly and distinctly, matching expected CAD-kernel behavior, with no special handling needed on KodaCAD's own side. Also confirmed working on a hole's own edge, and undo/redo held cleanly throughout.

### Lesson for future development

**A verified assumption that turns out wrong is still worth having checked, even when the correction makes the actual work easier rather than harder.** Flagging the reference-face requirement to Doug before writing any code, then finding out via a real error message that it wasn't true under this specific binding, cost one extra smoke-test round -- and saved what would otherwise have been unnecessary face-adjacency logic carried into the real tool for no reason, plus the confusion of code that "worked" while solving a problem that didn't exist. The other half of this session is its own reminder: some questions -- corner geometry, in this case -- were never going to be answered by a check that could pass or fail in a terminal. Knowing which kind of question is in front of you, verifiable-by-test versus verifiable-only-by-looking, decided both halves of how this session actually went.

# Session 105: Remove Isolated Feature -- generalizing hole removal to arbitrary faces, kept deliberately separate from what already works

## Origin

Doug's own follow-up to Session 103's Remove Hole tool, sourced again from Quaoar's own material: `BRepAlgoAPI_Defeaturing` is documented as accepting any list of faces bounding a feature, not just cylindrical ones -- meaning slots, pockets, and arbitrary pocket shapes should be removable the same way, given the right set of faces. Doug's own proposed UI change: instead of executing on a single click (Remove Hole's own model), accumulate picks across multiple faces, then an explicit finish action -- Enter, or a button -- to execute.

## Confirming the mechanism before building anything

Two things checked directly rather than assumed:

**The algorithm's own general-purpose claim.** A synthetic through-slot -- 4 flat wall faces, no cylindrical geometry anywhere -- handed to `BRepAlgoAPI_Defeaturing` all at once. Succeeded cleanly: 10 faces before, 6 after, valid. Confirms the algorithm itself was never the limiting factor; Remove Hole's own cylindrical-specific logic (multi-patch matching, cap detection) was a narrowing choice for that tool, not a constraint of the underlying API.

**The proposed Enter-to-finish mechanism.** Traced directly into `mainwindow.py`'s own `appendToStack()` (the actual Enter handler): it appends whatever's in the line edit -- even an empty string -- and calls the registered callback with an empty list, unconditionally, with no validation or parsing at that level at all. Fillet and Chamfer only *look* like they need a typed number to finish because their own code checks for one afterward; the trigger itself doesn't care. This meant Doug's proposed workflow needed no new low-level UI plumbing -- a callback can already tell "a pick just happened" (non-empty list) apart from "Enter was pressed" (empty list) using existing, proven infrastructure.

## Design choice: a new, separate tool

Doug's own explicit decision: keep Remove Hole exactly as shipped -- single-click convenience, automatic cylindrical multi-patch and cap detection, untouched -- and build the general case as its own tool rather than a mode switch or a merge. Named directly from Quaoar's own terminology: Remove Isolated Feature. The user picks every face bounding the feature manually (no automatic surface-matching of any kind, unlike Remove Hole), then presses Enter. Carries forward the same analytic/surrogate mapping pattern (Session 91) and the same before/after face-count safety check Session 103 already proved necessary -- `IsDone=True` alone still isn't trusted on its own here either.

## A missing line, found by Doug actually using it

First real-world test: worked, but Enter required a manual click into the line edit first before it would register at all. Traced directly to a single missing line -- `filletC()`'s own, established pattern opens with `win.lineEdit.setFocus()`, called on every pick specifically so keyboard focus already sits on the line edit and Enter fires immediately, with no click needed. `removeIsolatedFeatureC()` never had this line in its first version. One-line fix, confirmed immediately: works correctly now on several different slots and round holes both.

### Lesson for future development

**A pattern copied for its logic can still leave behind something that was never really about the logic at all.** The ownership check, the analytic mapping, the face-count safety net -- all the substantive parts of `filletC()`'s own design were carried over deliberately and correctly. The one line that got missed was a UI-focus call that has nothing to do with geometry, defeaturing, or any of the things this session was actually thinking hard about -- which is exactly why it was the one that got dropped. The lesson isn't "copy more carefully"; it's that the parts of an established pattern that feel incidental to the problem at hand are also the parts most likely to get silently skipped, and they're often exactly the parts a user notices first.

---

## Closing reflection: two categories of remaining work

Doug's own framing, offered at the close of this session: KodaCAD's remaining improvements fall into two distinct categories -- functional (CAD capability) and UI (interaction and presentation) -- and functional work may be nearing a natural point of diminishing returns, several sessions running of narrower, more specific tools (Remove Hole, then Chamfer, then Remove Isolated Feature) rather than broad new capability.

One concrete UI question already in view, not yet resolved: working in 2D on a workplane while a 3D part is present on screen currently means unwanted highlighting/selection noise from the 3D geometry, often enough that Doug's own current workaround is to hide the 3D part entirely to quiet it -- but that trade-off cuts against a genuinely useful capability (measuring from a 2D point to a 3D feature) that depends on both being visible and selectable at once. No resolution yet; Doug's own words, "I haven't figured out just what I want yet." Directly related to the selection/highlighting policy question from a few sessions back (pre-selection vs. selection, highlight modes, priority ordering) -- this is a concrete instance of exactly that unsettled policy, not a separate problem.

# Session 106: separating LMB and MMB -- navigation moves off the button the manipulator gizmo was hijacking

## Origin

Doug's own first draft of a "User Interaction Policy" document -- prompted by a specific, concrete worry: LMB currently drives dynamic rotation, and box selection (a planned feature) would need LMB drag too. Rather than wait to discover the collision while building box-select itself, the ask was a broader architecture review: is the current mouse-button and entity-selection architecture sensibly chosen, and is it making optimal use of what's already there, as KodaCAD turns toward UI/UX work as its next phase.

That review surfaced real, code-grounded findings on both fronts. On entity selection: the "restrict detection to the right type, reject by ownership after the fact if scoping isn't feasible" practice Doug's document describes turned out to already be the real, working pattern in `filletC`/`chamferC`/`removeHoleC`/`removeIsolatedFeatureC` -- but `shellC` was found to be missing the ownership check entirely, a live example of exactly the copy-paste drift the document's "promote helper functions" goal is meant to prevent. Flagged, not yet fixed -- left for whenever shell's own turn comes up, rather than folded into this session.

On mouse buttons: `AIS_ViewController` was confirmed to own LMB and MMB entirely, running its stock, untouched default gesture map -- nobody in this codebase had ever called `SetDragActions` or configured a custom binding. RMB was the one precedent: excluded from the controller entirely, specifically because its own default gesture (zoom) collided with KodaCAD's own click-to-FitAll behavior. A second, less obvious collision was found directly in the code: the position/move manipulator gizmo already claims first refusal on every LMB press, before AIS_ViewController ever sees the event -- meaning box-select on LMB would have been a three-way arbitration (gizmo, box-select, rotate), not the two-way conflict Doug had already anticipated.

Doug's own follow-up connected these two findings directly: since the manipulator is gated purely on `event.button() == LeftButton`, moving all navigation to MMB doesn't just reduce friction with the gizmo -- it structurally removes the possibility of the hijack Doug had already experienced firsthand ("if the mouse flies over it, however briefly, it hijacks LMB clicks"), since an MMB drag can never reach either of the manipulator's own gating branches. A genuine, separate benefit, confirmed at the same time: this also brings KodaCAD's own navigation controls into full agreement with Onshape's.

## The work: from "is this even possible" to permanent, defensive code

Checked directly against OCCT's own docs, not assumed: `AIS_ViewController.ChangeMouseGestureMap()` is real, public, and mutable -- exactly the "let OCCT do the work" path Doug's own stated preference called for, rather than hand-rolling navigation. A real, documented risk was found in the same pass: a forum-reported conflict between the gesture map and a *separate* map used for object-dragging, when both are bound to the same button.

Live testing, deliberately incremental after the stakes of touching core, every-session navigation were weighed honestly:

- **A hard, native crash** on the first real attempt -- `terminate`-level, bypassing every `try/except` in the test entirely, with Doug unable to even capture the output before it happened. Diagnosed by shrinking the test to isolated, single-operation steps rather than guessing at the cause, plus switching capture to a redirected-output launch so a fast crash couldn't outrun copy-paste again. Root cause, found by elimination rather than intuition: the gesture map's own key type is a plain `unsigned int`; the crashing version passed the raw `Aspect_VKeyMouse` enum value directly, a type mismatch severe enough to cause undefined behavior at the native binding level instead of a catchable Python exception.
- **The documented drag-map conflict, confirmed in practice** -- after fixing the crash and successfully moving rotation to MMB, LMB still had an effect: snapping to top view, then a broken wiggle on drag, matching the forum report closely. Root cause: a second, untouched gesture map for object-dragging, still bound to LMB by `AIS_ViewController`'s own constructor. Since KodaCAD's own manipulator was already fully custom and never actually used this built-in system, `SetAllowDragging(False)` removed the conflict at its root -- confirmed by Doug afterward: LMB does nothing at all now, click or drag, while selection and the manipulator both still work normally.
- **Modifiers confirmed absent at the infrastructure level, then added** -- Ctrl+MMB and Shift+MMB were shown to behave identically to plain MMB, because `mousePressEvent`/`mouseMoveEvent`/`mouseReleaseEvent` all hardcoded the modifiers argument to `AIS_ViewController` as `0`, regardless of what was actually held. A genuinely separate smoke test confirmed the gesture map itself *can* represent a combined button+modifier key before any real code was touched; a new `_qt_modifiers_to_occt()` helper was then added and wired into all three handlers, replacing the hardcoded `0` with the real, live Qt modifier state.

All of this landed as permanent, startup-level code in `koda_viewport.py` (`_configure_navigation_gestures()`, called once from the constructor) rather than left as a runtime menu toggle, with every individual bind wrapped independently so a wrong guess on one gesture's exact name -- Shift+MMB's zoom binding was the one never directly confirmed by reading a live value back, unlike rotate and pan -- fails with a printed startup warning rather than breaking the app or silently mis-configuring navigation.

## Confirmed working

Rotate (plain MMB), pan (Ctrl+MMB), and zoom (Shift+MMB) all confirmed working by Doug directly. LMB confirmed doing nothing on its own (selection and the manipulator, both handled entirely outside `AIS_ViewController`, both still working normally). The scroll wheel, never touched by any of this work, continues to zoom independently and remains Doug's own preferred method -- MMB-drag zoom was noted as unfamiliar and driven by lateral rather than vertical cursor movement, worth knowing as a quirk of `AIS_MouseGesture_Zoom`'s own behavior rather than anything KodaCAD's own code controls.

## Scope, explicitly

Doug's own framing at the close: this session stands on its own, earned by the LMB/MMB separation alone. The rest of the UI Interaction Policy document -- box selection, the Ctrl+Shift+MMB rotate-around-point gesture, the calculator/line-edit reconciliation, the 2D/3D selection-noise question from Session 105 -- remains a shared map for the general direction of future UI work, not a queue to clear in sequence. The document's own stated purpose was to make sure both Doug and Claude are looking at the same whole picture while chipping away at it, not to commit to bundling everything it names into any one session.

### Lesson for future development

**Every one of this session's real findings came from doing the thing and watching it fail, not from reading the documentation more carefully.** The C++ reference docs describe `ChangeMouseGestureMap()` correctly and completely; they say nothing about the key needing to be a plain int rather than the enum, and nothing about a second, separate drag-map lurking behind it waiting to reassert LMB the moment the first, more obvious binding was fixed. Both were only found by trying the real thing, watching it break in a specific, informative way, and treating that break as data rather than backing off to a purely theoretical plan. A crash that erases its own evidence is still worth chasing down to a specific, isolated cause rather than working around by avoidance -- and a fix that appears to work completely can still be hiding a second, structurally similar problem one layer beneath it.

# Session 107: Position -> Workplane -- repositioning an existing workplane via On Face, and a real data-loss bug caught before it shipped

## Origin

Doug's own written proposal (wp-position.md): a new Position menu item, Workplane, alongside the existing Part/Asy (renamed from "Position Selected," otherwise unchanged), offering five eventual positioning methods for an already-existing workplane. Doug's own explicit call: start with just one method to "pave the way with something basic," rather than build all five at once.

## Choosing the first method: a case where the more obvious answer was the wrong one

Doug's own proposal described two of the five methods -- Dynamic and 2 Points -- as working "just like it does for parts/assemblies," suggesting those as the natural starting point, reusing PositionDialog's own, already-proven code. Investigating that code directly told a different story: `_apply_world_move()`, the function every part/assembly positioning method funnels into, is built entirely around OCAF label machinery (`dm.label_dict`, `dm.set_component_location()`) -- none of which applies to a workplane, which isn't an OCAF label at all, just a plain Python object living in `win.wp_dict`. The resemblance to parts/assemblies was only skin-deep, at the UI-pattern level; the actual positioning math would have needed to be built from scratch either way.

"On Face" turned out to be the genuinely easier starting point, for the opposite reason: `WorkPlane.__init__` already has a `face=`/`faceU=` construction path -- origin at the first face's own center of mass, W along its normal, U along a second face's normal -- proven, native, already-working code, not adapted from anything. A complete, working pick-collection workflow already existed too (`wpOnFace()`/`wpOnFaceC()` in `kodacad.py`, used whenever a *new* workplane gets created this way). Recommended over Doug's own initial instinct, with the reasoning laid out plainly rather than just deferred to; Doug agreed directly once the trace was shown.

## The bug: a first version that looked complete but silently discarded real work

The first implementation of `_apply_on_face()` built a brand-new `WorkPlane` object via the same `face=`/`faceU=` constructor, then replaced the existing entry in `win.wp_dict` at the same uid -- reusing proven math, syntax-clean, seemingly complete. Doug's own first real test caught what this missed: repositioning a workplane that already had a rectangle, a circle, and an arc sketched on it lost all three, with only the H&V construction lines appearing to survive.

Doug's own follow-up correction sharpened the diagnosis further: "we don't know that they survived. A new wp creates new H&V clines" -- confirmed directly (`self.hvcl((0, 0))` runs unconditionally at the end of every `WorkPlane.__init__`). Nothing had survived the reposition at all; the H&V lines were just freshly regenerated defaults, coincidentally resembling what was there before. Building a new object and discarding the old one had thrown away everything the old object carried, not just the pieces that happened to be visibly missing.

Tracing `workplane.py` directly revealed the fix wasn't uniform across the workplane's own geometry types. Construction geometry (`clines`/`ccircs`/`carcs`/`csegs`) is stored as plane-relative `(u,v)` coefficients, never baked into world space -- portable by nature, needing no work at all. Profile geometry (`edgeList`) is the opposite: each `TopoDS_Edge` is built by transforming a local `(u,v)` point through `self.Trsf` at the moment it's drawn (`line()`, `rect()`, `circle()`, `arcc2p()`, `arc3p()` all do this identically) -- the `(u,v)` itself is never stored afterward, only the resulting world-space edge, so it can't be read back or simply carried over unchanged either.

Doug's own analogy settled the model directly: a 2D picture in indelible ink, moved from a table to a wall -- everything stays exactly where it is relative to the paper's own edges and origin; only the paper's position in the room changes. Applied as a single composed delta transform (the new plane's own transform, applied after the old one's inverse) to each existing edge -- mathematically equivalent to recovering each edge's implicit `(u,v)` and re-applying the new transform, without ever needing `(u,v)` as an explicit intermediate value. Doug's own brief pushback mid-explanation -- reading along in real time and double-checking the direction was right before it went further -- confirmed the reasoning matched the paper model exactly, rather than assumed it and moved on.

The fix also changed the overall repositioning model for the better: mutating the existing `WorkPlane` object's own positional attributes in place, rather than building a new one and replacing it. Construction geometry needed zero handling as a direct result -- it was never at risk once the object itself was never discarded.

## Confirmed

Validated on real, demanding use, not just a repeat of the original test: the Jack-O-Lantern tutorial, where a face is sketched on the XY plane, the pumpkin is constructed around it, and the face's own workplane is then repositioned onto the pumpkin's own curved surface to carve it. Confirmed working; tutorial and its screenshots updated to match.

### Lesson for future development

**A fix that compiles cleanly and matches the plan on paper can still be wrong in a way only a real test surfaces -- and the person running that test caught something the code review alone had missed.** The first version of this feature reused proven math, followed an established pattern, and introduced no new geometric computation at all -- and it silently destroyed real, user-created content on its very first genuine use. The bug was found not by more careful code review but by someone actually sketching something and watching it vanish. The correction that followed was also worth its own notice: Doug's mid-explanation check-in wasn't a sign the reasoning was wrong, only a deliberate pause to confirm it before trusting it further -- and both parties being willing to slow down and verify a plan in these terms, before either commits to it in code, is a large part of why the eventual fix held up cleanly on a genuinely harder test the first time it was tried.

# Session 108: box-select for LMB -- a feature that had been waiting on the mouse-policy work to make room for it

## Origin

Doug's own recollection of an earlier assessment -- box-select for fillet edges is "real and feasible... OCCT has rubber-band selection machinery -- moderate effort" -- revisited now that LMB is actually free to use for it, Session 106's own navigation work having moved all of rotate/pan/zoom onto MMB specifically to make this possible. Doug's own, precise specification going in: window selection (fully-contained entities only) on a left-to-right drag, crossing selection (any overlap) on a right-to-left drag -- a real, standard CAD convention, not an invented one.

## Confirmed better than expected, not just as expected

Checked directly against OCCT's own forum archives before writing anything: `AIS_ViewController` already sets `SelectMgr_ViewerSelector::AllowOverlapDetection()` automatically, based on which direction the rubber-band was dragged -- matching Doug's own window/crossing distinction exactly, as native, built-in behavior. Not something to build; something already there. The entry point, confirmed the same way: `AIS_InteractiveContext::SelectRectangle()`.

The actual gesture name needed direct, live verification rather than a guess -- `AIS_MouseGesture_RotateView` having already proven once that a plausible-sounding name can still be the wrong one (Session 106). Inspecting `OCP.AIS` directly confirmed `AIS_MouseGesture_SelectRectangle` genuinely exists (with `AIS_MouseGesture_SelectLasso` turning up alongside it, unused for now but worth knowing about later), along with the full, real `AIS_SelectionScheme` set (`Add`/`Remove`/`Replace`/`XOR`/...).

## The gap that would have made a correct-looking result silently useless

Binding the gesture and dragging a box produced a visible rubber-band immediately, in both directions -- but an early test on a real part showed no visible selection result at all, and it wasn't obvious whether that meant nothing had been selected or just nothing was visible. Investigating directly, rather than assuming either way, found the real issue: `_on_click()` -- the one function every existing tool's own pick-callback ultimately depends on -- is gated specifically on `self._drag_distance < self._drag_threshold`. A box-select drag is, by definition, well past that threshold, so `_on_click()` would never fire for it at all, regardless of whether `AIS_InteractiveContext`'s own selection state was being set correctly underneath. Looking right in the viewport would never have been enough on its own to mean it was actually usable by fillet or anything else.

A direct, standalone query of the context's own current selection (`InitSelected()`/`MoreSelected()`/`SelectedShape()`, the exact same pattern `_on_click()` already used internally) settled the open question cleanly: a window-mode drag around the lower half of a real part's edges correctly reported exactly the four edges that were fully inside the box, both as a raw count and by their own reported shape type.

## The bridge, and why it needed almost no new code

`call_select_callbacks()` was confirmed to take a single shape only, wrapping it into a one-item list internally before handing it to whichever callback is currently registered -- meaning box-select's own result set (several shapes at once) was never going to fit that contract directly. The fix wasn't to change that function at all, but to call it once per selected shape from a new branch in `mouseReleaseEvent` -- a completed LMB drag, past the manipulator's own separate early-exit, can only ever be a finished box-select, since nothing else lives on plain LMB anymore. Delivered this way, several box-selected edges look, to `filletC` and every other existing tool, exactly like several separate individual clicks -- no changes needed to any of their own code, and their own, already-existing status-bar count messages ("Edge N selected...") kept working correctly as a direct, unplanned consequence, rather than needing new status-bar logic built specifically for this.

Confirmed on real, repeated use: whole-part and half-part selections, both drag directions, feeding correctly into Fillet's own existing, unmodified workflow.

## A visual discrepancy, deliberately left alone

Doug's own, precise observation: box-selected edges shaded to a pale beige -- the color of bi-directional tree-selection highlighting -- rather than the bright cyan a normal single-click edge selection produces, even though the underlying selection data itself was confirmed completely correct (real edges, not "the whole part"). Likely explained by `SelectRectangle` running through a different internal highlighting pathway than `Select()` does, though the exact mechanism was never chased down. Left alone deliberately, on Doug's own call -- "nice, but not essential" -- with the existing, per-callback status-bar count serving as the practical substitute for visual confirmation.

## Also landed this session

The status bar's own line-edit field was claiming roughly half the available width purely from `QLineEdit`'s own default size hint, leaving longer status messages truncated. Constrained to a fixed 90px (confirmed by Doug as comfortable for its actual real-world use -- placing a rectangle corner at a value like `-150, -150` still fits) -- `QStatusBar` has no real notion of a percentage split, so capping the one widget that didn't need the room it was taking was the direct equivalent.

Box-select itself landed as permanent, startup-level configuration in the same `_configure_navigation_gestures()` method Session 106 built -- no menu item to trigger anymore, confirmed working before being made permanent, matching that same, now well-established two-stage discipline.

### Lesson for future development

**A rubber-band box appearing exactly where you dragged it is genuinely strong evidence the gesture layer works -- and genuinely no evidence at all about whether the result reaches anything downstream.** The gap here wasn't in OCCT, and it wasn't in the selection logic Doug specified; it was in a single, pre-existing conditional -- `_on_click()`'s own drag-distance gate -- that had every reason to exist for its original purpose (telling a click apart from a rotate) and no way of knowing a second, unrelated purpose would one day depend on it staying open for something that was, by its very nature, always going to be a drag. Confirming the visible result and confirming the functional one turned out to be two separate questions with two separate, necessary answers, and treating a correct-looking screen as proof of the second would have shipped something that looked finished while quietly doing nothing at all for the tool it existed to serve.

# Session 109: a short list of minor fixes, one of which was a real regression from the session before

## Origin

Doug's own short list, all genuinely independent: shellC's missing ownership check (flagged during the UI Interaction Policy review, never fixed until asked for directly), the 3D center-pick glyph's own visibility, and a live report of Pull's Angular-mode axis-picking design (which Doug himself deferred, on reflection that his notes weren't fresh -- revisited nothing further this session). A fourth item emerged only through testing the third: 2-Points positioning silently broken for genuine 3D picks entirely.

## Fix 1: shellC's missing ownership check

The same inline pattern filletC/chamferC/removeHoleC/removeIsolatedFeatureC already use -- collect the active part's own faces via Topology.Topo(...).faces(), reject any picked face that isn't IsSame() as one of them. shellC never had this at all; a stray pick from any other visible part would have silently shelled the wrong geometry. Matched the existing, established pattern rather than extracting a new shared helper this session -- Doug asked for a fix, not a refactor, though the repetition across five near-identical copies is worth returning to deliberately at some point.

## Fix 2: the center-pick glyph's own color

Doug's own report: the 3D Ctrl+Shift circle/arc-center marker, cyan by original design (deliberately matching the 2D sketch engine's own center-mode indicator), was hard to see against typical part colors. Changed to bright orange (RGB 1.0, 0.5, 0.0), on Doug's own suggestion -- a small, deliberate divergence from the 2D engine now, on the 3D side only, confirmed by Doug as a clear improvement.

## Fix 3, attempted: Pull's Angular-mode axis-picking redesign -- deferred, not fixed

Doug's own recollection, from notes jotted down earlier: replace the current two-point axis pick with picking a single line on the workplane instead. Worth surfacing directly before building anything: the code's own comment records that this exact approach was already tried once, and specifically abandoned, because a construction line's own direction is genuinely, mathematically arbitrary -- stored as bare (a, b, c) coefficients, with no "which way it points" encoded at all. A profile edge is different (a real, directed TopoDS_Edge, built from an ordered start point to an end point matching how it was actually drawn), and Doug's own, separate remark -- he'd only ever use profile geometry for anything that needs to double as a real 3D reference, illustrated by a semicircle-plus-diameter-line revolve profile -- suggests that distinction may be exactly what resolves it. Doug's own call: revisit with fresh eyes rather than commit from notes that didn't feel current. No code changed for this item.

## Fix 4 (unplanned): 2-Points positioning silently broken for every genuine 3D sub-shape pick

Discovered only while live-testing fix 3's own axis-picking mechanics on a real assembly (as1-oc-214): Ctrl+Shift-clicking two adjacent bolt-head centers for a 2-Points move produced the orange glyph correctly, then failed outright -- "No catch or vertex there." Doug's own further testing narrowed this immediately and precisely: not circle-centers specifically, ANY genuine 3D vertex pick, at all.

Diagnosed directly rather than guessed at, in stages:
- First hypothesis (position_dialog.py's own vertex-resolution logic) ruled out cleanly: the code path that's SUPPOSED to synthesize a vertex at a circle's center was reached correctly, `_vertex_center_pick_active` was genuinely True, and the mechanism that produces the glyph was confirmed shared with (not separate from) the one meant to feed the actual pick.
- The real finding: the shape actually delivered to `_on_click()` wasn't an edge at all -- it was the whole SOLID. Confirmed with a direct, side-by-side diagnostic: `context.DetectedShape()` (hover, the same call driving the glyph) correctly reported EDGE at the exact cursor position; `context.SelectedShape()` (the actual click result) reported SOLID, at the same instant.
- Root cause: Session 108's own box-select work bound `AIS_MouseGesture_SelectRectangle` to plain LMB -- which, confirmed by testing an explicit `context.Select(True)` call directly, had silently displaced whatever implicit click-to-select behavior `AIS_ViewController` provided before that binding existed. A near-stationary click is, mechanically, still a (vanishingly small) rectangle; its own overlap-based selection logic was resolving differently against a solid than a precise, single-ray pick ever had.

Fixed with one line, in one place: `_on_click()` -- the single handler every tool in the app already funnels plain-click picking through -- now calls `context.Select(True)` explicitly before ever reading the selection state, rather than trusting whichever gesture happened to run underneath it. One fix, landing everywhere plain-click picking is used at once, not just in "2 Points."

Doug's own closing theory -- "I was trying to hold the mouse very very steady, maybe that was the difference" -- was worth correcting directly rather than letting stand: the fix was the explicit `Select()` call, not technique. No amount of steadiness would have helped before that line existed, since the underlying selection was already wrong regardless of how the click itself was performed.

## Fix 5 (Doug's own follow-up, same session): hidden workplanes remained fully detectable

Doug's own, separate, older memory resurfaced directly by this session's testing: catch points on a workplane stayed pickable even after hiding it -- construction-line intersections, circle centers, all of it -- and Doug recalled unexplained "wiggling" catch points from past sessions he was never able to reproduce, now suspected of sharing this same cause.

Root cause, confirmed by reading the code directly rather than assumed: visibility (`hide_list`, checked only by display/redraw code) and snap-catching (`find_snap()`, which searches a workplane's own stored geometry directly, by object reference, with zero visibility awareness at all) were two entirely separate systems that had simply never been connected. Hiding a workplane only ever stopped it from being drawn; the geometry itself, and every catch point on it, remained fully live and searchable the entire time.

Found to span six separate call sites across five files (the 2D sketch engine, general measurement tools, "2 Points" positioning, two spots inside Pull, and the generic hover-marker tracker that produces the catch glyph itself) -- exactly the shape of bug most likely to get a real fix in one place and an accidental gap in another. Fixed at the root instead: `find_snap()` itself gained one new, optional `hidden` parameter, checked first, before touching any stored geometry at all. Each of the six callers -- all of which already had direct access to `win` one way or another -- was given one small, mechanical, one-line addition (compute whether the active workplane's own uid is in `hide_list`, pass it in) rather than six separate copies of the real logic. Confirmed fixed by Doug directly, repeating his own original test.

### Lesson for future development

**The same session that fixes one thing can just as easily break another, and the two are often nowhere near each other in the code.** Session 108's box-select work was thoroughly tested on its own terms -- gesture binding confirmed, selection delivery confirmed, real use on a real part confirmed -- and every one of those confirmations was genuinely true. None of that testing ever happened to include a plain, ordinary click on a part's own sub-shape geometry, because nothing about that session's own goal pointed there. The regression this session found wasn't a gap in how carefully Session 108 was tested; it was a gap in what there was ever a reason to test, given what that session was actually about. Doug's own instinct to keep testing broadly, on unrelated real work, rather than narrowly re-confirming only what was just built, is what actually caught this -- not any specific test that was owed to box-select itself.

# Session 110: an architectural limitation, documented and deliberately deferred

## Origin

Found while testing Session 109's own 2-Points positioning fix (`context.Select(True)`) on a real assembly, not while looking for it directly. Ctrl+Shift-picking to catch a point worked correctly on the active workplane, but a second, equally visible workplane sitting right alongside it couldn't be caught on at all -- not a visibility problem (Session 109's own, separate hidden-workplane fix already covers that), something more structural.

## Finding

Read directly rather than guessed at: every point-pick callback's own engine path -- `position_dialog.py`'s `_point_pick_callback`, and the equivalent logic wherever else a workplane catch point gets resolved -- hard-codes `wp = win.activeWp`. There's no parameter, no fallback, no alternate path; the active workplane is the only one any of these callbacks ever consult, by construction. A second, fully visible, fully un-hidden workplane simply isn't part of the search at all.

## Decision: documented, not fixed

No concrete need for this yet -- Doug's own, consistently-applied principle throughout this project: don't build for a problem not yet had. Confirmed as a real, structural limitation and left exactly as it is, on the record for if and when a real use case for catching on a non-active workplane actually comes up. No code changed for this item.

# Session 111: Section View begins -- the AIS_Plane crash, and the real build underneath it

## Origin

Doug's own reference point throughout: a CAD Assistant screenshot showing a small toolbar of clipping-plane controls -- Off/X/Y/Z/2-planes/3-planes as one exclusive group, plus visibility, capping, and reversed-normal as separate toggles applying on top of whichever mode is active. The whole feature was built toward matching that shape, piece by piece, over many sessions -- this one lays the actual foundation.

## Research first

Confirmed via OCCT docs and forum search, before any code: `Graphic3d_ClipPlane`, and `V3d_View.AddClipPlane`/`RemoveClipPlane`/`ClipPlanes()`, all real and present in this OCP build. `AIS_MouseGesture_SelectLasso` and `AIS_MM_TranslationPlane` also turned up during this same pass, useful later.

## The crash, diagnosed properly

Early smoke testing (`Graphic3d_ClipPlane` create/attach/remove, via a throwaway Utility-menu test, later removed) worked cleanly. The next, natural step -- showing an actual visual plane via `AIS_Plane.SetSize()` -- produced a hard crash with no Python exception at all, nothing to catch, nothing printed. Isolated to that exact call through granular `sys.stdout.flush()` diagnostics narrowing the crash point line by line, then confirmed via the OCCT forum: a documented regression since OCCT 7.7 -- `SetSize()` reads a plane-aspect object from the object's own drawer, and returns NULL there unless `Attributes().SetOwnDatumAspects()` has been called first. Confirmed with a standalone smoke test reproducing the exact failure and the exact fix. Separately confirmed while investigating: `AIS_Plane` has no fill aspect at all, only edges/isolines/arrows -- the wrong class for a filled visual regardless of the crash.

## Switching to a proven path: TopoDS_Face + AIS_Shape

Rather than patch around AIS_Plane's own limitation, switched to a completely different, already-proven construction: build a real `TopoDS_Face` (the exact same `GC_MakeSegment`/`BRepBuilderAPI_MakeEdge`/`MakeWire`/`MakeFace` pattern `workplane.py`'s own `makeSqProfile()` already used successfully elsewhere in this project) and display it as an `AIS_Shape`, gray and semi-transparent. Worked cleanly, first try.

## Making it draggable

Reused `AIS_Manipulator` from the existing Dynamic-positioning machinery rather than building anything new. `attach_manipulator()` extended with a `translate_only_axis` parameter -- when set, disables rotation on every axis and translation on the other two, before `Attach()`/`Display()` are ever called. Confirmed the hard way: these constraints only take effect if applied *before* display, not after -- the gizmo's own parts are built once, at display time, and changing constraints afterward has no visible effect at all.

Live sync between the manipulator's own drag and the real clip plane came next: a shared move/done callback reads the plane's position as it stood at drag-start, applies the manipulator's own accumulated delta, and calls `SetEquation()` plus a redraw. Confirmed live: dragging genuinely moves the cut boundary itself, not just a visual standing in for it.

## Simplification: no visual at all

Doug's own idea, once the mechanism was proven: drop the filled-face visual entirely. CAD Assistant itself has no separate plane visual either -- the manipulator attaches to a minimal `BRepBuilderAPI_MakeVertex` marker at the plane's own center instead. Same drag behavior, genuinely simpler, and this became the permanent design for single-axis modes going forward.

## Permanent architecture landed this session

`set_section_view_mode(mode)` -- the exclusive-group handler, tearing down whatever's active and building the new configuration. `_update_clip_visibility()` -- builds the marker and attaches the constrained manipulator whenever visibility is on. `_clip_plane_drag_update()` -- the live-sync callback. `toggle_section_visibility`/`toggle_section_capping` -- the two independent toggles. `build_section_view_toolbar()` -- the actual Qt panel, Off/X/Y/Z as a real `QButtonGroup`.

### Lesson for future development

**A hard crash with no exception at all is still a diagnosable bug, not a dead end -- it just needs a different tool than a traceback.** `sys.stdout.flush()` calls narrowing the failure to one exact line, then a targeted forum search once the exact call was known, turned an opaque, silent crash into a confirmed, three-year-old, publicly documented OCCT regression with a one-line fix. The instinct to keep narrowing rather than abandon the whole approach at the first sign of "nothing gets printed" is what separated this from a wasted afternoon.

# Session 112: centering on the model, and the X/Z reversal Doug caught by eye

## Origin

The plane built in Session 111 sat at a fixed, origin-centered placeholder position -- only ever looking correctly centered by coincidence, for models that happened to already sit near the world origin. Doug's own comparison against CAD Assistant made clear a real section view centers on whatever's actually displayed.

## Fix: bounding-box center

`_scene_bbox_center()` -- `Bnd_Box` plus `BRepBndLib.Add_s()` across every currently displayed shape, returning the world center of their combined extent, or `(0, 0, 0)` if nothing's shown. Confirmed live against a real, 18-shape assembly (as1-oc-214.stp) -- correct center, correct extents.

## The X/Z reversal

Doug's own, direct observation against the app's default Top-Front-Right isometric startup view: the geometrically "obvious" +X and +Z normals clipped away the *far* side of the model, leaving the *near* side sitting in the way, blocking the view of the actual cut -- backwards from what a section view exists to show. Y's own default normal already clipped the near side correctly and was left alone. `_AXIS_NORMALS` built with X and Z reversed from their plain, geometric direction specifically to match this default view, not because of any deeper principle -- a genuinely empirical fix, caught by looking at the actual result rather than reasoning about it abstractly.

# Session 113: capping color, and hatching's real, structural dead end

## Origin

Doug's own reading of the CAD Assistant screenshot again: a cut surface with a visible color and pattern conveys real information -- which part's material sits at that cross-section -- that a flat, empty cut plane doesn't.

## Capping color: confirmed working cleanly

`SetCapping`/`SetCappingColor` confirmed real, same class as the already-proven `SetOn`/`SetEquation`. `SetUseObjectMaterial(True)` added on Doug's own suggestion -- confirmed via official OCCT reference docs (consistent across versions 7.1 through 8.0) as a real, documented flag controlling whether capping material comes from the object being cut instead of one fixed, plane-wide color. Confirmed live: works automatically for every object a single, global clip plane cuts, no per-object association needed at all -- a clean, one-flag win.

## Hatching: tried, and genuinely, structurally dead

`SetCappingHatch()` confirmed real and callable, confirmed live to have zero visible effect regardless of the style value passed. Researched rather than guessed at further: an official OCCT forum reply stated plainly that native hatch rendering depends on obsolete OpenGL functionality unavailable in modern Core Profile contexts -- not a bug in this code, a real, acknowledged limitation of the mechanism itself, independently corroborated by an unrelated project (CQ-editor) hitting the identical wall and reaching the same conclusion on its own. Removed on Doug's own call: color-from-object alone already delivered the information that mattered, and hatching was a nice-to-have from the start.

## A darker-color idea, raised and deliberately set aside

Doug's own follow-up thought, once hatching was ruled out: cap with a color derived from the part's own color but visibly darker, rather than a fixed gray or a hatch pattern. Genuinely good idea, but a real tension surfaced immediately: `SetUseObjectMaterial` works precisely because OCCT looks up each object's own material internally and automatically -- the moment a *derived*, per-part-but-different color is wanted, that automatic lookup no longer applies, and something would need to inspect each displayed part's own color individually and manage its own cap color per object, real new mechanics rather than a small tweak. Deferred rather than built, given the section-view feature's more pressing, still-incomplete pieces at the time.

# Session 114: proving the 2-plane (X&Y) cut, deliberately in isolation first

## Origin

With single-axis modes working cleanly, Doug's own idea for 2-plane mode: rather than build the full interactive feature at once, prove the underlying combined cut works correctly on its own first, before adding anything visual or interactive on top of it.

## Chaining, confirmed live

`Graphic3d_ClipPlane::SetChainNextPlane` -- confirmed real via the original research, genuinely untested until this session. Represents a logical AND: a point must satisfy *both* planes in the chain to remain visible. Only the head of the chain is ever added to the view directly; the chained plane is implicit. Built two planes (X and Y, same `_AXIS_NORMALS` base directions as single-axis mode), chained them, added just the head. Confirmed live and correct on a real model: a genuine quarter-cut out of the corner, matching CAD Assistant's own look, with capping applying correctly to both cut surfaces at once via the same, already-proven per-object color mechanism.

Deliberately left with no interaction at all this session -- proving the cut itself was the whole point; how to drag two planes at once was an open, and as it turned out genuinely difficult, question for the sessions that followed.

# Session 115: the click-to-attach mechanism -- built, debugged three times over, and ultimately abandoned

## Origin

With the combined cut proven, the real question became how to make *two* planes draggable when the existing manipulator machinery only ever supports one gizmo at a time. Doug's own first idea, closely modeled on CAD Assistant's own interaction: bring back real, visible plane faces (dropped back in Session 111 in favor of the minimal marker), and let the operator click directly on whichever plane they want to move -- a manipulator would appear on that plane, and clicking anything else -- the other plane, a part, empty background -- would make it disappear.

## Why this was judged buildable

The concern going in was whether this needed two simultaneous manipulators, which would have meant rewriting the core, shared mouse-drag detection code Dynamic positioning also depends on -- real, invasive surgery on proven infrastructure. Doug's own refinement resolved this cleanly: at any moment, only *one* manipulator would ever exist, just reattached to whichever plane was most recently clicked -- reusing the existing, single-manipulator machinery completely unchanged. The one genuinely new piece needed was detecting a click on a plane face at all, alongside normal viewport use. Confirmed as buildable, and safely so, by tracing the actual mechanism: `win.registerCallback()` enforces a single, exclusive callback (it calls `clearCallback()` on whatever was previously registered before installing a new one), but the lower-level mechanism it sits on top of -- `_select_callbacks`, a genuine list -- lets a callback be registered permanently, coexisting peacefully with whatever else is active, by going around that exclusivity deliberately.

## Built, then broken three separate ways

**Bug 1 -- wrong callback signature.** The new handler was written expecting a single shape as its first argument; every other callback registered this same way in the codebase (`filletC`, `shellC`, and the rest) takes a *list*. Confirmed directly from Doug's own traceback -- `cb(shape_list, *args)` called against a function defined as `(shape, *args)` -- and fixed to match the established convention.

**Bug 2 -- stale shape reference after a drag.** Worked the first time, then silently stopped responding after Doug dragged both planes to new positions. Root cause: the click-matching logic compared `TopoDS_Shape.IsSame()` against a face reference captured once, at build time -- but `IsSame()` compares both underlying geometry *and* current location, and a dragged face's own location had since changed. No exception was ever thrown; the match just cleanly, silently returned `False`, hidden by the fact that the "no match found at all" code path itself printed nothing. Fixed by re-fetching and re-storing each face's own current shape after every drag update, and by adding visibility to the previously-silent no-match path so a future version of this same failure wouldn't disappear again.

**Bug 3 -- occlusion, the one that couldn't be fixed.** Doug's own precise report: clicking regions of a plane face where a model part sat directly behind it selected the part instead of the face, even though the face was visually in front and only partially transparent. Researched directly: `AIS_InteractiveObject::SetSelectionPriority`/`SelectMgr_EntityOwner::SetPriority` confirmed real (the method actually lives on the owner object, not the shape itself, discovered only after a first guess at the wrong class threw a genuine `AttributeError`) and applied, boosting each face's own priority above the default. Confirmed live that the flag itself took effect -- readback showed the priority change had genuinely applied. Still didn't solve it: clicking through to a part behind the plane still won the pick. Best available explanation, never fully confirmed: OCCT's own depth-based picking most likely governs this outright, with SelectionPriority only ever breaking *ties* at equal depth, not overriding a genuine depth ordering where the opaque part is simply closer to the camera at that exact pixel.

## Abandoned, on Doug's own call

Three real, distinct problems in a row -- a parameter mismatch, a stale-reference bug, and what looked increasingly like a real fight against OCCT's own depth-based picking with no confirmed way to win it -- was read as mounting evidence rather than bad luck. Doug's own summary of the moment: "I think you're right. Let's try the small toolbar switch idea." All of this mechanism -- the visible faces, the persistent click handler, the per-axis drag callback -- was removed from the codebase entirely in the session that followed, once the replacement was built and proven.

### Lesson for future development

**Matching an existing application's own interaction model is not automatically the lowest-risk way to build a feature, even when the underlying capability is proven to exist.** Every individual piece of this mechanism was real and well-researched -- the callback list, SelectionPriority, the owner-object API -- and every bug that surfaced was fixed correctly and confirmed live. What sank the approach wasn't a mistake in the building; it was that the *shape* of the interaction itself -- pick a face among several, some of it occluded by other geometry -- ran headlong into a rendering-pipeline behavior (depth-based selection) that no amount of correct, careful code was going to route around. Recognizing that the pattern of failures was telling a story about the approach itself, not about any one fixable bug, is what let this get abandoned at the right time rather than one round trip too late.

# Session 116: the toolbar-switch replacement

## Origin

Doug's own proposal, replacing the abandoned click-to-attach design: a small, ordinary toolbar switch decides which plane the *existing*, unmodified single-manipulator machinery currently targets, instead of ever detecting which of several 3D faces got clicked. No new click-detection code needed at all.

## The core of it: one shared lookup

`_get_clip_target_plane()` -- for single-axis modes, exactly the same `win._section_clip_planes[0]` lookup that always applied, genuinely unchanged; for XY mode, whichever axis a new Edit-X/Edit-Y toolbar pair currently has selected, looked up in `win._section_clip_planes_by_axis`. Every other piece of the drag machinery -- the marker, the manipulator attach, the live-sync callback -- reused completely as-is, just pointed at this one function instead of a hardcoded index.

## Toolbar changes

"VIS" renamed to "MOVE" -- Doug's own observation: the original name matched CAD Assistant's own design, where a real, visible plane becomes visible when toggled on; once Session 111 dropped that visible-plane approach for a minimal, invisible marker, the name stopped describing what the button actually did (gate whether the plane could currently be dragged, nothing about visibility). The new Edit-X/Edit-Y pair added alongside it, as a second, separate exclusive group only meaningful in XY mode.

Confirmed working live by Doug across the full cycle: attach to X, drag, switch to Y, gizmo relocates correctly, drag Y, switch back -- exactly the design's own stated goal.

# Session 117: the drag-baseline jump bug, and a toolbar reorder

## Origin

Doug's own, carefully reproduced report, after the toolbar switch was otherwise working well: dragging X to a precise position, zooming in with the scroll wheel, then attempting to re-select the manipulator to drag it again -- at which point the real clip plane snapped back to its original, pre-drag position, while the manipulator's own visual stayed exactly where the first drag had left it.

## Diagnosed from a direct trace, not a guess

A diagnostic added to the drag-update callback -- printing the delta received plus a short stack trace on every call -- caught the actual moment live. The telling detail: the second sequence of calls showed small, shrinking deltas (1.62mm down to 0.99mm) ending in a release -- a tiny, almost certainly accidental micro-drag from simply re-grabbing the manipulator, not the original, deliberate drag to the bolt. Root cause: `win._section_clip_drag_orig_pln` -- the "where did this drag start from" baseline -- was captured exactly once, when the manipulator was first attached inside `_update_clip_visibility()`, and never refreshed afterward. A second drag of the same, already-attached manipulator computed its new position as *that original, stale baseline* plus the new, tiny delta -- landing almost exactly back at the start, while the manipulator's own on-screen position, driven by a separate mechanism entirely, simply stayed wherever the first drag had actually left it. Zoom itself was never the trigger at all -- only ever a coincidence of timing between the first successful drag and the second, broken one.

## Fixed by refreshing the baseline, not by touching navigation

A small `_clip_plane_drag_done()` wrapper -- applies the drag update as before, then re-captures the target plane's own, now-current position as the new baseline, so the *next* drag, whenever it happens, starts from the right place. Deliberately only on drag completion, not on every intermediate move event -- the manipulator's own documented contract requires the baseline to stay fixed for the full duration of one, continuous drag (each move's delta is the total accumulated-so-far amount, not incremental), and refreshing it mid-drag would have reintroduced exactly the drift this was meant to prevent.

## Toolbar reorder

Doug's own, separate observation: with CAP sitting physically between MOVE and the EX/EY pair, their functional relationship (which plane MOVE currently drags) read as visually unclear. Reordered so MOVE, EX, and EY sit together as one group, with CAP moved to the end.

### Lesson for future development

**A bug that only shows up on the *second* use of a mechanism, never the first, is a strong, specific signal about where to look -- state that should have been refreshed but wasn't, rather than state that was wrong from the start.** Every earlier test of this feature, across several sessions, had confirmed a single drag worked correctly; nothing about that testing was careless. What none of it happened to include was dragging the *same*, already-attached manipulator a second time without detaching and reattaching it first -- because nothing about the feature's own design suggested that mattered. Doug's own, precise reproduction (drag, zoom, then try again) is what turned a vague "sometimes it jumps" into a diagnosable, one-line fix.

# Session 118: capping appearance -- hatching, white edges, and texture, all tried and all set aside

## Note on numbering

Sessions 110 through 117 -- the entire 2-plane (XY) section-view feature, its abandoned 3D click-to-attach mechanism, the toolbar-switch replacement that took its place, and the manipulator drag-baseline jump bug -- were never written up here. This entry picks up at 118 to match ongoing code-comment numbering rather than leave a silent gap; the earlier sessions remain undocumented and worth a dedicated pass of their own at some point.

## Origin

With the section-view feature otherwise working, Doug's own observation against a CAD Assistant screenshot: color-from-object alone conveys real information (which part's material a cut surface belongs to) but a flat cap still reads as less informative than CA's own hatched look. Three separate approaches were tried, in sequence, each ruled out for a different, concrete reason rather than abandoned on a hunch.

## Attempt 1: native hatching

`Graphic3d_ClipPlane::SetCappingHatch()` confirmed real and callable, but confirmed live to have zero visible effect regardless of style value. Researched rather than re-guessed: an official OCCT forum reply stated plainly that hatch rendering depends on obsolete OpenGL functionality unavailable in modern Core Profile contexts -- not a bug in this code, a real, acknowledged limitation of the mechanism itself. Independently corroborated by an unrelated project (CQ-editor) hitting the identical wall and reaching the same conclusion on its own. Removed entirely, on Doug's own call: color-from-object alone already delivered the information that mattered most, and hatching was a nice-to-have from the start.

## Attempt 2: white edge lines at the cap boundary

Doug's own alternative, once hatching was ruled out: outline each part's own cut-surface region in white, matching how real part edges already render in black elsewhere. `Graphic3d_ClipPlane::CappingAspect()` exposes a `Graphic3d_AspectFillArea3d`, and that class's own `SetEdgeOn()`/`SetEdgeColor()` are real, confirmed via official docs plus a working example from an unrelated project -- and white turned out to already be that class's own default edge color.

Live testing showed the entire cap rendering solid white, though -- color-from-object lost entirely, not layered underneath the edges. Two variants tried: getting the aspect and explicitly calling `SetCappingAspect()` to set it back, and getting the aspect and modifying it in place with no re-set call at all (testing whether `CappingAspect()` already returns a live, mutable reference). Both failed identically. That both a "set it back" and a "don't set it back" version produced the exact same result rules out a call-sequence mistake -- touching this aspect object at all appears to switch the cap into a different rendering path than the one `SetUseObjectMaterial` uses, not something fixable by adjusting how the aspect gets applied. Removed entirely.

## Attempt 3: capping texture, tested off-line first

Texture was the OCCT forum's own stated, sanctioned alternative to hatching -- but rather than build it directly into the working, committed feature, Doug proposed testing it as a genuinely separate, throwaway experiment first: a standalone Utility-menu test building its own, isolated `Graphic3d_ClipPlane`, never touching `_section_clip_planes` or any of the real, committed capping code, freely repeatable without any risk to what was already working. This pattern -- prove a risky mechanism in isolation before it ever touches real code -- is the same discipline this whole feature has followed from the start (see the AIS_Plane/SetSize crash investigation, Session 111), applied here explicitly at Doug's own suggestion rather than by default.

A high-contrast test texture (magenta background, cyan diagonal stripes -- deliberately unlike any real part color) was generated for unambiguous visual results. Four distinct hypotheses were tested in sequence as the texture stubbornly failed to appear, each one genuinely ruled out rather than assumed:

- **Priority conflict** (`ObjectMaterial` and `ObjectTexture` competing for the same slot, material silently winning) -- ruled out by removing `SetUseObjectMaterial` entirely; the cap rendered solid black instead of showing color OR the texture, not the color-wins result the hypothesis predicted.
- **Working-directory / path resolution** -- ruled out directly: the resolved, absolute path was logged and confirmed to exist exactly where expected, still black.
- **Constructor overload mismatch** -- confirmed real and fixed: `Graphic3d_Texture2D`'s file-path constructor expects a `TCollection_AsciiString` specifically, not a bare Python `str`, discovered by inspecting `__init__.__doc__` directly rather than guessing. Still black after the fix.
- **Missing UV/texture coordinates on dynamically-computed cap geometry** -- the remaining, most likely explanation, never tested. A cap isn't pre-existing mesh with real texture coordinates baked in the way an imported part's faces are; it's generated on the fly wherever a plane happens to intersect a solid, and nothing in this investigation established that OCCT assigns it any UV mapping at all. `Graphic3d_TextureParams` looked like a plausible relevant class but was never investigated -- this is where the trail was deliberately left rather than run to ground.

Shelved on Doug's own call at this point: four real hypotheses tested and eliminated is meaningful progress, but the remaining explanation was visibly more speculative than the ones already ruled out, and each further round trip has a real cost. If ever revisited, `Graphic3d_TextureParams` and how OCCT generates (or doesn't) UV coordinates for capping geometry specifically is the concrete next question, not another variation on the texture-loading call itself.

## An unplanned, genuine finding along the way

Doug's own, direct observation: the isolated texture test planes -- which never called `SetCappingColor` at all, only `SetUseObjectMaterial` -- looked distinctly cleaner and crisper than the real feature's own output, which set both together. The docs describe `CappingColor` as simply unused once `UseObjectMaterial` is on, but that's a claim about final color, not necessarily about every aspect of how the surface renders. Tested directly on the real, committed capping function: `SetCappingColor` removed, leaving only `SetCapping`/`SetUseObjectMaterial`. Final state of the feature.

## Final decision

Doug's own, considered call after all three attempts: plain color-from-object, no edges, no texture, no fallback color, is the accepted final appearance. "The part color cap is OK and we don't need to pursue it any more." All exploratory test code (five throwaway Utility-menu functions built across this investigation) removed from `kodacad.py` in the same session this was decided, along with their menu registrations -- nothing exploratory left behind once the question was settled.

### Lesson for future development

**Testing a risky idea in a genuinely separate, isolated object -- not just a separate code path, but an object the real feature's own state never touches -- is what made four failed hypotheses in a row a productive investigation instead of four rounds of breaking and re-fixing a working feature.** Every one of the texture attempts left `_section_clip_planes` and `_apply_section_capping()` completely untouched; had the same experiments been run directly against the real planes, each failed guess would have needed its own careful revert before the next could be tried safely, and the accidental discovery about `SetCappingColor` might easily have been lost in the noise of repeated breakage instead of standing out as the one clear, positive signal in an otherwise negative result.

# Session 119: the two-level toolbar redesign -- Normal View / Section View

## Origin

Doug's own, precise specification, given as a small ASCII layout sketch: two mutually exclusive top-level options, Normal View (default) and Section View, with everything below -- the X/Y/Z/X&Y mode group and the Edit-X/Edit-Y pair -- living inside Section View and grayed out entirely whenever Normal View is selected instead. A genuine restructuring, not a rename: "Off" stops being a sixth, ordinary member of the exclusive mode group and becomes its own, separate, higher-level switch.

## Confirmed achievable with plain Qt first

Before writing anything: a `QButtonGroup` for the top-level pair, Qt's own standard `setEnabled(False)` on a single container widget to gray out everything inside it at once (propagated automatically to every child, regardless of each child's own individual enabled state), and the existing X/Y/Z/XY group reused underneath, unchanged in mechanism. Confirmed feasible directly rather than assumed, then built.

## The state model: one shared value, not a value per row

The real design question was how to make "which plane's own Enable-edit is checked" persist correctly across mode switches, without a separate, per-mode dictionary. Resolved with a single, shared `win._section_clip_active_axis` (None by default), deliberately never touched by switching the mode itself -- only ever set or cleared by the Enable-edit controls. Switching from X to Y leaves `active_axis` sitting at "x" the whole time, simply not matching mode "y" (so nothing shows); switching back to X, it matches again automatically, and X's own manipulator reappears exactly as it was left, with no dictionary lookup needed at all -- `_get_clip_target_plane()` derives everything from this one value plus the current mode.

`set_section_view_mode("off")` -- now called whenever Normal View is selected, to tear the actual clip planes down -- was guarded so it no longer overwrites `win._section_clip_mode` when that happens; without this, the lower group's own last selection would have been silently lost to "off," which isn't even a valid value in that group anymore, every time Normal View was toggled on.

## Confirmed via Doug's own, deliberate test

Check X's own Enable-edit, switch to Y, switch back to X -- confirmed it comes back checked and reattaches the manipulator automatically, without needing to be re-checked, exactly matching the persistence-across-switches design intent rather than just the reasoning behind it.

# Session 120: capping always on, Reverse Normal per-plane, the compact Dir/Edit/Rev table, and remembering where a plane was left

## Origin

Four separate requests arriving together, all genuinely interconnected enough to build as one coherent pass rather than four isolated ones: capping had proven itself enough that Doug wanted it unconditional rather than a toggle; Reverse Normal -- the one control from the original CAD Assistant screenshot never yet built -- needed its own control *per plane*, since wanting only one of two chained planes reversed is a real, named use case, not a hypothetical; the toolbar was getting too wide once Reverse needed its own column alongside Edit; and toggling back and forth to Normal View, or between modes, was resetting a plane's own, already-dragged position every time.

## Always-capped

The simplest piece: `toggle_section_capping` and its own toolbar button removed entirely; `_apply_section_capping()` no longer takes a persistent flag into account at all, it just always applies `SetCapping(True)`/`SetUseObjectMaterial(True)`.

## Reverse Normal, and the state model it needed

`_on_reverse_checkbox_toggled()` flips a plane's own live normal directly (`SetEquation` with the same location, reversed direction) rather than rebuilding the plane from scratch, preserving wherever it currently sits, including an already-dragged position. Deliberately *not* wired as mutually exclusive between X&Y's own X and Y sub-rows, unlike Edit's own pair -- Doug's own, explicit reasoning: it's entirely plausible to want only one of the two reversed and not the other, so no such constraint exists for Reverse at all.

## Position memory: the piece that touched the most existing code

Doug's own request -- toggling Normal/Section View, or switching between modes, shouldn't require re-dragging a plane back to where it was. Solved with two small, shared functions: `_get_plane_geom(mode, axis)` checks a stored-state dictionary (`win._section_plane_state`, keyed by mode then axis) first, restoring a plane's own last-remembered position and normal together as one `gp_Pln`, and only falls back to a fresh build -- centered on the scene's own bounding box, using whatever the current Reverse state says -- the very first time that particular plane is ever activated. `_store_plane_geom()` writes to this same structure, called from exactly two places: after every completed drag, and after every Reverse toggle -- the only two things that ever change a plane's own geometry once built. `set_section_view_mode()` itself was rewritten to pull from this lookup instead of always rebuilding fresh from the bounding-box center on every single call, which is what had been silently discarding position across mode switches all along.

A real bug in this new code was caught and fixed before ever reaching Doug: `_AXIS_NORMALS` moved to module level (needed by the new helper functions too, not just the one function that used to hold it locally) meant it now ran at import time rather than function-call time, and the first draft of `_get_plane_geom()` used `gp_Pln` without importing it in that specific function at all -- `gp_Pln` had never once been imported at module level anywhere in this file, only ever locally, inside whichever function happened to need it. Caught by deliberately tracing the actual import structure rather than trusting that a passing syntax check meant the code would actually run, and fixed before delivery.

## The compact table layout

Doug's own, specific design, given as a second small ASCII sketch: a three-column table -- Dir, Edit, Rev -- replacing the earlier, wordier "Enable X Edit"-style labeled buttons entirely. The Edit and Rev columns became plain `QCheckBox` widgets, no icon or label needed at all once the column header itself says what they are; the Dir column kept its existing icon buttons for actual mode selection. X&Y itself became a Dir-only row with blank Edit/Rev cells, since it isn't a single plane -- its own X and Y sub-planes get real rows directly underneath, each with genuine Edit and Rev checkboxes but a plain, non-clickable label instead of a button in the Dir column, since they aren't independently selectable modes on their own, just the two components of X&Y.

One piece of the first draft was cleaned up before delivery for its own sake, not because it was broken: X&Y's own two Edit checkboxes initially needed connecting to each other as mutual partners, but each one's own partner didn't exist yet at the point the first one needed to be built -- resolved in a first pass by connecting one with no partner and then disconnecting and reconnecting it once both existed, a working but genuinely awkward pattern. Rewritten to build both checkboxes plain first, with no signal connected, and wire both together once both genuinely exist -- same result, no disconnect/reconnect needed at all.

### Lesson for future development

**Confirming that new code parses is not the same as confirming it runs, and the two failure modes look identical from a passing `py_compile` check.** `_AXIS_NORMALS`'s move to module level, and `_get_plane_geom()`'s missing local import, would have syntax-checked cleanly and then thrown a real `NameError` the moment either was actually exercised -- a class of bug that only becomes visible by deliberately tracing which names are in scope where, not by re-running the same check that already passed. Catching this before delivery, rather than from Doug's own terminal output afterward, came from treating "the file compiles" as necessary and clearly insufficient, not as the finish line.

# Session 121: Set Part Color -- revisiting an old estimate honestly, then a real shared-instance bug caught by Doug's own thorough testing

## Origin

Early in KodaCAD2's development, a "Set part color" RMB action had been estimated as small, high-value, low-risk work -- `context.SetColor` plus a `QColorDialog`, with one flagged uncertainty (whether a user-set color would survive `redraw()`'s own full rebuild). Never pursued at the time, always something more urgent. Doug's own question, much later: given how much has changed since, does that old estimate still hold?

## Verifying rather than reflexively confirming

The honest answer required actually looking at the current code, not trusting an assessment made before most of this project's own architecture existed. Confirmed directly: `redraw()` still does a full `RemoveAll()` and rebuild, so the original concern was real -- but `draw_shape()` itself was confirmed to already read `color = part_data["color"]` on every call, meaning the mechanism the old estimate hoped for was genuinely in place, just under a different key than remembered: `dm.part_dict[uid]["color"]`, not `dm.label_dict[uid]['color']` -- the document model had moved on since that early estimate, as expected.

A better template than the original estimate anticipated turned up along the way: `setTransparent()`/`setOpaque()`, two existing RMB actions doing almost exactly this already -- resolve the clicked item via a hardened helper (`_get_clicked_or_current_item()`, itself with its own past bug fix for a stale, deleted-but-still-Python-truthy tree item), confirm it's a real part, update its own style state, then a *targeted* `erase_shape(uid)` + `draw_shape(uid)` rather than a full `redraw()`. Better than the redraw-safety concern the original estimate flagged as its own one uncertain piece, since the established pattern never touches that full-rebuild path at all.

## The persistence question, raised and answered

Checking the actual `color_tool.SetColor` usage elsewhere in `docmodel.py` (the STEP import path, and shared-instance creation) surfaced a real design question the original estimate hadn't addressed: color in this codebase has two separate homes, the Python-side `part_dict` cache `draw_shape()` reads for display, and the XCAF document itself, which is what a STEP export or reload actually reads from. The `setTransparent`/`setOpaque` template only ever touches the first -- correct for transparency, which has no STEP equivalent to preserve, but color is different. Raised directly rather than assumed either way: did Doug want a session-only visual override, or a real, permanent, saved property? Confirmed: permanent, part of the saved file.

## Built

`dm.set_part_color(uid, color)` -- shape-keyed `SetColor`, written to both `XCAFDoc_ColorSurf` and `XCAFDoc_ColorGen` together, matching the exact, already-proven convention `_transfer_color()` uses on the STEP import path (Sessions 52-53: real vendor files were found to store color under either kind, so writing both is what makes it reliably found again regardless of which one a later reader checks first). `color_tool` obtained via `XCAFDoc_DocumentTool.ColorTool_s(self.doc.Main())`, the same, consistent convention used everywhere else in `docmodel.py` that touches color.

`setPartColor()` in `mainwindow.py` -- a new RMB action, "Set Color...", added right alongside Set Transparent/Set Opaque. `QColorDialog.getColor()`, pre-populated with the part's own current color when one exists (`Quantity_Color`'s own `Red()`/`Green()`/`Blue()`, confirmed real via official OCCT docs before use, wrapped in its own try/except so a failed read-back only costs the nicety of a pre-filled picker, never the feature itself).

## Doug's own test surfaces a real bug the design hadn't anticipated

Recoloring one instance of a shared part in `as1-oc-214.stp` ('L-bkt') updated correctly everywhere -- except the *other*, already-displayed instance in the same, live session. Save and reload: both correct. Opened fresh in CAD Assistant: both correct. Only the live session's own second instance stayed stale, and toggling hide/show didn't help either.

That pattern -- correct everywhere a document gets freshly re-read, wrong only in the one place holding an already-built display -- pointed straight at the gap: `part_dict`'s own color cache is kept *per occurrence*, and `set_part_color()` had only ever updated the one `uid` actually clicked.

The first instinct -- find siblings by comparing shapes -- was checked directly against the code before being used, and confirmed wrong: `part_dict[uid]["shape"]` is a genuinely distinct, independently-*located* shape per occurrence (`BRepBuilderAPI_Transform`, applied once per component's own world placement in `parse_components`), never `IsSame()` to another instance of the same shared part even though both trace back to one prototype. Comparing shapes at all was the wrong idea. The reliable signal was already sitting in the data model, unused for this purpose: `label_dict[uid]['ref_entry']`, the shared prototype label's own identity, set once per occurrence and identical across every instance of the same part regardless of where each one sits.

`set_part_color()` rewritten to group by `ref_entry`, update every sibling's own cached color, and return the full list of affected uids, rather than a bare success flag. The RMB handler refreshes every uid in that list, not just the one originally clicked.

Confirmed by Doug: all tests passed, including the original scenario that surfaced the gap.

### Lesson for future development

**A bug that's correct everywhere a document gets freshly re-parsed, and wrong only in the one place holding state built up *before* the change, is a strong, specific signal about where the fix belongs -- and it's worth resisting the pull toward the first plausible-sounding mechanism for finding "the other instances" without checking it against what the code actually does.** Shape comparison felt like the obvious answer and would have been a second, silent bug sitting directly on top of the first, fixing nothing, because two instances of a shared part are never `IsSame()` to each other by construction. The actual fix came from reading `parse_components()` directly rather than reasoning about XCAF in the abstract, and from a key (`ref_entry`) the codebase had already been using correctly, elsewhere, for exactly this same "same underlying part, different occurrence" concept all along.

# Session 122: Unshare -- a real, carefully-built feature, a genuine STEP-export limitation confirmed the hard way, and a deliberate retirement

## Origin

Doug's own, carefully reasoned workflow, arrived at while writing the lathe tutorial: forking a shared assembly to modify it without affecting its siblings requires *two* separate levels of independence, not one -- give the assembly-level occurrence its own, independent prototype first (so it stops being one of several identical instances), then, separately, give whichever specific child needs real geometric changes its own, independent prototype too, leaving every other child still genuinely shared. Confirmed conceptually against Creo E/D's own, equivalent behavior before ever being requested in KodaCAD2.

## Built

`count_shared_siblings(uid)` -- groups by `ref_entry`, the same reliable signal for "same underlying part, different occurrence" Session 121 had already confirmed. `unshare_component(uid)` -- built directly on top of two already-proven precedents rather than designed from scratch: `reparent_component()`'s own remove-then-re-add mechanics, and `rebuild_imported_structure()`'s own way of constructing a genuinely new, independent prototype, kept deliberately shallow for the assembly-level step so a shared child stays exactly as shared as it was before. A new "Unshare" RMB action, checking for real siblings first and reporting plainly when there weren't any, rather than staying silent the way Creo E/D itself does in the same situation.

## Two real, structural bugs, found and fixed properly

**Bug 1 -- wrong parent resolution.** The very first live test, on `as1-oc-214.stp`, failed immediately with an opaque `Standard_NullObject: A null Label has no attribute`. Traced through several rounds of targeted, incremental diagnostics -- not guessed at -- to its actual root cause: `as1_1`, treated throughout as "the document's own root," turned out to itself be a shared-reference component when the document came from an import rather than a natively-built session (Doug's own explanation, once the bug was found: a session built from scratch puts its own top assembly directly at the true root; an imported STEP file adds it as a component underneath instead). `unshare_component`'s own parent-resolution logic read a parent's plain `entry` where it needed to check `ref_entry` first -- exactly the pattern `reparent_component()` already got right, the one place in this new feature that hadn't matched it. Fixed to match.

**Bug 2 -- AddShape silently reusing the same label.** Confirmed structurally sound after Bug 1's fix, until Doug's own, more thorough testing found unsharing a simple part left both "unshared" instances still visibly linked -- modifying one affected the other. Diagnosed directly: `AddShape(old_ref_shape, False)`, handed the exact same, already-registered `TopoDS_Shape` object the original prototype already held, was quietly reusing that same label rather than creating a new one -- confirmed live via a direct `IsEqual` comparison, not assumed. `rebuild_imported_structure()`'s own precedent (no separate copy step) had been leaned on to justify skipping one here too, but that reasoning didn't actually transfer: that function rebuilds *across* documents, where the destination has never seen the source shape before at all; this one hands the same shape back into the *same* document it already lives in, exactly the condition that triggers reuse. Fixed with `BRepBuilderAPI_Copy`, producing a genuinely independent shape before it's ever handed to `AddShape` -- confirmed afterward, directly, both in-session and across a full save/reload, correct on every axis: the right instance modified, the right one left untouched, structure holding on reload.

## A third issue, and the investigation that actually found it

With both structural bugs fixed, Doug's own follow-up testing surfaced something else: nut-bolt-assembly children under the newly-unshared instance came back renamed to bare numbers ("13", "14", "15") after a save/reload, and a modified part's own color came back gray instead of its original green. Both looked, at first, like session-persistence problems -- but chasing them honestly took several wrong turns before landing on the real cause, worth recording faithfully rather than smoothing over:

- First hypothesis: a known STEP-export finding from much earlier work (Session 17) -- a NAUO's own descriptive-name field left blank when an occurrence's name exactly matches its own prototype's name. Applied as a "distinguishing suffix" guard to `unshare_component`'s own naming. Confirmed, later, to have never actually applied here at all -- the names in question were never identical to begin with, so the guard could never have fired.
- Second, a genuinely wrong turn: assumed "save session" meant KodaCAD2's own native BinXCAF (`.xbf`) format, and added diagnostics there -- only to learn directly from Doug that `.xbf` support was never actually implemented at all; the UI's own "Save Session" menu item calls `save_step_doc`, real STEP export, unconditionally. The diagnostic fired on a function that was never being called.
- Once genuinely pointed at the right function, a further, self-inflicted miss: the first ground-truth check *filtered* the written file's own NAUO entities by name -- which is exactly what would hide a blank-named one, since it simply never matches any filter and silently disappears from a filtered list rather than showing up as evidence of the blank.

The real, confirmed finding, once the diagnostic printed every NAUO line unfiltered: the name field genuinely was blank -- `NEXT_ASSEMBLY_USAGE_OCCURRENCE('13','','',#2500,#575,$)` -- and precisely for occurrences whose own relating (parent) product was built this session via `AddShape(empty compound, True)` *and* whose own related (child) product was also referenced by a different, originally-imported parent elsewhere in the same document. Confirmed precisely, not just plausibly: a sibling occurrence under that exact same freshly-built parent, whose own child product was newly-built and genuinely unshared, wrote out its name correctly -- isolating the real trigger to that specific combination, not to "freshly-built parent" alone. A low-risk experiment -- re-setting every name a second time, immediately before the writer's own `Transfer()` call -- produced a byte-for-byte identical result, ruling out anything to do with stale internal state and confirming this as a genuine, structural STEPCAFControl_Writer limitation, not something fixable from this codebase's own side at all.

## The pivot, and why it's not a workaround

Doug's own reconsideration, once the specific trigger was fully understood rather than just worked around blindly: the actual goal was never "unsharing" as a mechanism, it was forking an assembly without affecting its source, and there's a second, already-available way to reach that same goal -- compose `create_new_assembly()` (already proven), `reparent_component()` (already proven), and one new, missing piece, a genuine part-level copy. Built as `copy_part()`, directly on the same, already-confirmed-correct shape-copy step Bug 2's own fix used, and a new "Copy Part" RMB action matching `createSharedInstance()`'s own, established UX exactly -- superimposed on the original, moved into place afterward via the Position dialog.

This isn't a workaround for the confirmed export bug so much as a structure that never creates its actual precondition in the first place: a genuinely independent, top-to-bottom copy has nothing left shared with anything else in the document at any level, so there's no shared child prototype for a different, originally-imported parent to be pointing at simultaneously -- the specific combination the bug depends on simply never arises. Confirmed directly: build, save, reload -- correct, on the first try.

## Retired

`unshare_component()` and `count_shared_siblings()`, the "Unshare" RMB action -- removed entirely, along with the diagnostic and experimental code accumulated while chasing the export bug (a NAUO ground-truth dump, a re-set-names experiment that had already been confirmed not to help). Two genuinely separate, standing fixes discovered along the way were kept rather than retired with the rest: a real bug in `save_step_doc`'s own pre-write diagnostic dump (it only ever walked one level past a reference label, for the same `entry`-vs-`ref_entry` reason as Bug 1 above -- fixed to walk through to a reference's own referred prototype when looking for children), and a real gap in `replace_shape()`'s own color-write call (only ever wrote `XCAFDoc_ColorGen`, the one color-write location in the whole file that didn't also write `XCAFDoc_ColorSurf`, unlike every other one).

### Lesson for future development

**A confirmed, well-diagnosed bug in a third-party library is a different kind of finding than a bug in this codebase's own logic, and deserves a different response: not a deeper patch, but a genuine reconsideration of whether the same goal can be reached by a route that never creates the bug's own precondition at all.** Every fix applied to `unshare_component` itself was correct and confirmed -- the parent-resolution bug, the shape-reuse bug, both real, both properly diagnosed and properly closed. What made this session end in a retirement rather than a fix wasn't running out of ideas; it was recognizing, once the STEP-export limitation was pinned down precisely enough to state its exact trigger condition, that continuing to chase it inside `unshare_component` would only ever be patching around something structurally outside this codebase's own control -- while a different, already-available composition of proven primitives sidestepped the actual precondition entirely, rather than working around its symptom.

# Session 123: line_circ_inters replaced with Geom2dAPI_InterCurveCurve, dead code removed

## Origin

The 09/03 fix to `cline_box_intrsctn` (a 45-degree cline through a ccirc's exact center hitting two opposite box corners, computed via different arithmetic, occasionally failing to dedup as the same float point) recurred: a construction line at 45 degrees through a construction circle again produced no intersection point. Doug noticed `Geom2dAPI_InterCurveCurve` was already imported and in use elsewhere in `workplane.py` (`intersectPts()`, for the same cline/ccirc case) and asked whether the hand-rolled `line_circ_inters` should simply be replaced with it.

## Investigation and fix

Confirmed every call site first: exactly three, all in `snap_engine.py`, all calling `wpm.line_circ_inters(cline_or_arc_circle, circle)` and expecting a list of `(x, y)` tuples back. `line_circ_inters` itself rewritten to build a `Geom2d_Line`/`Geom2d_Circle` from the same `(a, b, c)` and `((xc, yc), r)` inputs and hand the intersection to `Geom2dAPI_InterCurveCurve`, matching `intersectPts()`'s own established pattern for the same primitive rather than inventing a new one. Return type unchanged, so none of the three call sites needed touching. Doug confirmed the original failing construction now finds its intersection point.

## Dead code removed

`cline_box_intrsctn()` was only ever called from the old `line_circ_inters()` body -- confirmed via grep before deleting, not assumed -- so it's removed outright rather than left behind. `seg_circ_inters()` stays; it has two other, unrelated call sites. Per Doug's own stated preference, kept in one commit together with the fix itself, so a future "actually, put it back" is a single, easy revert rather than an archaeology project across two commits.

### Lesson for future development

**A hand-rolled geometry routine that has already failed once on a specific edge case, been patched, and failed again on the same shape of edge case is a strong signal to stop patching and look for whether a proven primitive already sits in the same file solving the same problem.** `Geom2dAPI_InterCurveCurve` was already trusted for cline/ccirc intersection in `intersectPts()`; the fix here wasn't new geometry work, just recognizing that `line_circ_inters()` didn't need its own bespoke box-and-segment reduction when the file already had a battle-tested path to the same answer.

# Session 125: automatic isolated-feature detection, and a unified Defeaturing dialog

## Origin

Doug had already built "Remove Hole" (click a cylindrical face, single-click) and "Remove Isolated Feature" (click every bounding face by hand, then Enter), both via OCP's `BRepAlgoAPI_Defeaturing`. Watching a YouTube video by Sergey Slyadnev ("Quaoar," the architect of Analysis Situs) on automatically detecting isolated features -- cavities, counterbores, bosses -- from a single picked face, Doug asked whether that same automation was feasible here, and whether any other code still called the manual, pick-every-face tool that a change might need to account for.

## Auto-detection, reimplemented independently

Investigated Analysis Situs's own reference docs and source tree (`asiAlgo_RecognizeIsolated`, BSD-licensed but not reproduced verbatim here -- the algorithmic IDEA was reimplemented fresh, against OCP, in this codebase's own conventions) to understand the real mechanism: build the part's face-adjacency graph, remove the picked (seed) face, and collect whichever connected component(s) left behind fully bound one of the seed's own INNER wires (the rim of a hole or a boss's footprint, cut into the seed face's own boundary) -- rather than growing outward face-by-face the way `removeHole`'s own cylinder-matching has to.

Built as `isolated_features.py`, a new, standalone, reusable module -- `build_face_adjacency()`, `connected_components()`, `seed_inner_wires()`, `find_isolated_feature_faces()`. Three OCP calls (`TopExp.MapShapes_s`, `BRepTools.OuterWire_s`, `TopTools_IndexedMapOfShape`) were new to this codebase and unconfirmed against Doug's OCP version at write time, so a standalone smoke test (`smoke_test_auto_isolated_feature.py`, synthetic through-hole/blind-hole/boss/negative cases) was built and run BEFORE any UI wiring -- this project's own established probe-first discipline, not skipped just because no crash seemed likely.

## The smoke test found something real, not a bug in the harness

First run: the boss case (single seed) passed exactly as predicted -- confirming the whole OCP call chain was correct on Doug's system. The through-hole case (single seed) came back with nothing found, and investigating *why* (rather than assuming a broken call) turned up a genuine gap in the single-seed design: a through-hole's cylindrical wall is ALSO adjacent to its own second, unpicked opening, which stays graph-connected to the rest of the part -- so removing only one capping face never lets the wall separate into its own island the way a blind hole's or boss's single-ended feature does. This matches Analysis Situs's own docs wording, "selecting their capping face**s**" (plural), and `Perform()` taking a set of seeds, not one. `find_isolated_feature_faces()` was generalized to accept a list of seed faces; the tool's pick UX changed to match (one capping face for a single-ended feature, both for a through-feature). The blind-hole case's own original failure turned out to be a separate, genuine bug in the TEST's geometry, not the algorithm -- the cylinder axis was placed so the hole opened out the wrong end of the block entirely.

## Wired in, tested against a real part, and a UX gap surfaced

Added as its own menu item, "Auto Isolated Feature," alongside the existing two. Doug ran it against `ANC101.stp` -- Quaoar's own demo part -- and it worked: a single capping-face click correctly found and removed a pocket, two pockets, and nine circumferentially-arranged holes in one pass each. He also confirmed the new tool fired on a single click with no Enter needed, which didn't match what had just been built (multi-pick-then-Enter, mirroring the manual tool) -- traced to Doug's live app still running an EARLIER build of `kodacad.py` from before the through-feature fix, paired with the NEWER, list-accepting `isolated_features.py` (which stayed backward-compatible with a single face) -- and ANC101.stp apparently has no plain through-holes, so every feature on it happened to be single-ended and the mismatch never showed itself as a wrong answer, only as a surprising (but real, from the old code) interaction pattern.

That surfaced the actual design problem directly, working against a real part rather than in the abstract: three defeaturing tools, related in purpose, genuinely different in interaction -- Remove Hole fires on one click, Remove Isolated Feature needs every face picked then Enter, Auto Isolated Feature (once correct) also needs Enter, sometimes after one pick and sometimes after two depending on the feature's own topology. Doug's own read: no naming scheme fixes an inconsistent termination gesture; the interaction itself needed to become consistent.

## Unified Defeaturing dialog, replacing all three

Modeled on `mill_pull_dialog.py`'s own conventions (non-modal `QDialog`, bold full-path breadcrumb header) -- one dialog, a "Method" dropdown (Remove Hole / Manual / Auto), and ONE shared `'✅ Apply'` button ending every mode's pick-and-execute cycle the same way. `Apply` had been deliberately avoided everywhere else in this project (`mill_pull_dialog.py`'s own docstring: "Apply exists nowhere else") -- used here specifically because giving the three modes a homogeneous feel was the actual point, Doug's own call, not a default reached for out of habit. A separate `'⏹ Done'` button ends the whole session rather than a single operation -- the dialog stays open across repeated Apply presses (each one still its own independent undo step, via the same `undo_transaction(dm)` pattern every defeaturing path in this file has always used), matching what Doug had already discovered by hand: a real part can be defeatured down to a bare slab one operation at a time, then undone all the way back.

The three old standalone functions (`removeHole`/`removeHoleC`, `removeIsolatedFeature`/`removeIsolatedFeatureC`, `autoIsolatedFeature`/`autoIsolatedFeatureC`) and their menu entries were removed outright rather than left dead alongside the new dialog -- Doug's own Session 123 stated preference holds here too. Their previously-triplicated tail logic (the `BRepAlgoAPI_Defeaturing` + before/after face-count check + `replace_shape`/redraw/undo sequence, copy-pasted three times across the old functions) was pulled into one shared helper, `_defeaturing_execute()`, called by all three modes instead.

One deliberate risk noted rather than asserted away: this is the first dialog in the project to do live 3D face-picking (`registerCallback`) while staying open, rather than working off a workplane's own 2D profiles the way Mill/Pull does. Using a clicked Apply button instead of Enter-in-a-lineEdit sidesteps the one real risk that raised on paper (Enter-key/lineEdit-focus competing with the dialog for keyboard focus) -- Apply is an ordinary button click, no different from any other dialog control -- but it's still new territory for this codebase and was flagged as such rather than assumed safe by analogy.

### Lesson for future development

**A smoke test's job is to catch real gaps before they reach the UI, and a result that contradicts your prediction is a finding to investigate, not a bug to wave off toward "probably the sandbox."** The through-hole failure could have been misdiagnosed as an OCP-binding problem (three brand-new API calls were genuinely unconfirmed at the time) -- but the boss case passing with the exact same calls ruled that out immediately, and following the actual topology (the wall's OTHER opening staying connected to the rest of the part) led straight to a real, previously-unstated requirement of the algorithm, not a bug in this reimplementation of it. Separately: watching a feature get used against a real part, not just synthetic test geometry, surfaced a genuine UX problem (three inconsistent termination gestures) that no amount of reasoning about the individual tools in isolation had raised -- Doug noticing his own live app behaving differently than expected was the signal that led to the actual fix (a shared Apply button), not a spec written in advance.

# Session 126: Workplane Set / loft research -- does OCCT support CoCreate's "match line"?

## Origin

With the Defeaturing dialog settled, Doug raised a different, longer-range idea: CoCreate used to support a "Workplane Set" -- a group of parallel workplanes, each carrying one cross-section profile, used to loft a shape through all of them (his example: a ship's hull, stem to stern). CoCreate required a "match line" connecting corresponding points across profiles, to control which point lines up with which and avoid an unwanted twist in the lofted surface, and required every profile to have the same number of segments. Doug asked two direct questions: does OCCT have the ability to do this at all, and does OCP wrap that capability so it's reachable from Python?

## Answer: yes, via `BRepOffsetAPI_ThruSections`

Confirmed against the OCCT reference docs and against real, working usage in CadQuery's own GitHub issue tracker (CadQuery/cadquery#652, CadQuery/OCP#87 -- both call `BRepOffsetAPI_ThruSections` directly through OCP) -- not just documentation, but code other people have actually run. The key method is `CheckCompatibility(bool)`: `True` (the default) makes OCCT automatically compute each wire's own origin point and split edges as needed to equalize section counts -- its own built-in twist-avoidance, not requiring a user-drawn match line at all. `False` disables that and uses each wire's vertex order and count exactly as given -- this IS the OCCT equivalent of CoCreate's match line: the vertex you list first on each wire becomes the point that corresponds across sections, and the surface is built to connect them directly rather than auto-computing a correspondence. This also explains CoCreate's equal-segment-count requirement -- it's a real constraint of manual (match-line-style) correspondence, not a CoCreate-specific rule of thumb.

## Smoke test, before anything gets built on this

Per this project's own probe-first discipline (and because this sandbox has no live OCP to run anything against), delivered `smoke_test_loft_thru_sections.py` for Doug to run, rather than any UI. Four cases, each checked against a real, independent ground truth rather than just `Build().IsDone()`:

- **Case 1**: loft between two identical circles -- a known analytic answer, a cylinder, so volume was checked against `pi*r^2*h`.
- **Case 2a/2b**: the actual point of the exercise -- two identical squares, `CheckCompatibility(False)`, built with their 4 corners listed in either the SAME starting order (2a, aligned "match line") or rotated by one position (2b, deliberately misaligned). Checked by counting side faces whose normal is purely vertical: 2a should produce a straight prism (4 vertical faces), 2b a visibly twisted surface (fewer). This is the direct demonstration that vertex order/correspondence, not just section shape, controls twist -- confirming Doug's CoCreate recollection in OCCT's own terms.
- **Case 3**: a simplified hull -- four lens-shaped stations, same segment count and starting-point convention at each (the actual match-line discipline), tapering to a point at bow and stern via `AddVertex()`. Checked with `BRepCheck_Analyzer.IsValid()` (not `IsDone()` alone -- Session 103's own standing finding still applies) and a sane positive volume.
- **Case 4 (negative)**: two profiles with different segment counts, `CheckCompatibility(False)` -- expected to fail, confirming the equal-count requirement is real and enforced in OCCT too.

Doug ran it: Cases 1-3 passed exactly as predicted. Case 4 did NOT fail -- `Build()` completed despite the mismatched counts. This was flagged directly rather than accepted as a pleasant surprise: a successful `Build()` most likely means OCCT fell back to a continuous-parameter correspondence between the two wires rather than genuine point-for-point control, which is a different (and weaker) guarantee than what `CheckCompatibility(False)` with equal counts gives. What Case 4 actually produced geometrically was never inspected, since equal-segment-count was already the standing plan going forward -- left as an open question if it ever matters later, not resolved here.

# Session 127: Workplane Set UI -- one-step "Create Workplane Set" command

## Origin

With the loft math confirmed, Doug thought through how to actually build a set of workplanes to loft between, and looked first at how Creo E/D does it (his own research, summarized from a YouTube training video into a PDF he shared). Creo's own flow is three separate steps: (1) a dialog creates N parallel workplanes at a fixed spacing, (2) a second, separate dialog creates an empty, named Workplane Set, (3) the new workplanes are manually selected as a group in the tree and dragged into the set. Doug's own call: do something similar, but collapse it into one step -- "We could make N workplanes parallel to the active one, spaced apart by distance D and have them all be children of the new wp Set 's1'... I would lean toward keeping this simple and lean. Let's make it work, then make it more deluxe later."

## The gap: workplanes had no grouping concept at all

Investigating `mainwindow.py`'s existing workplane architecture (`wp_dict`, `wp_root`, `get_wp_uid()`, `setActiveWp()`) confirmed every workplane was a flat, direct child of one single "WP" tree root, tracked in one flat dict -- there was no concept of a workplane belonging to anything. Adding Workplane Sets meant introducing exactly one new, minimal grouping layer, not a new geometry type: `wp_set_dict` (`{set_uid: [wp_uid, ...]}`) and `wp_parent_set` (`{wp_uid: set_uid}`), plus a new `create_wp_set()` method that creates the set's own tree node and every member workplane's node beneath it in a single call.

Checked rather than assumed: `sortViewItems()`, `uncheckedToList()`, `syncUncheckedToHideList()`, and the checkbox-cascade logic (`_set_children_check_state`/`_correct_ancestor_checkboxes`) all key off `uid in self.wp_dict`/`uid in dm.part_dict`, not tree nesting depth or parent type -- confirmed by reading each one directly. That meant nesting workplane items one level deeper, under a set's own tree item instead of directly under `wp_root`, needed no changes to any of that machinery; it's generic over tree depth already. The set's own tree item was made checkable too, for free: the existing checkbox-cascade code is itself generic (no type-checking on uid), so checking/unchecking a set's own box cascades to its members and back, with zero set-specific code needed.

`repopulate_2D_tree_view()` (the one place that previously assumed every workplane was a direct child of `wp_root`) was updated to create each set's tree item first, then parent each workplane under its set (via `wp_parent_set`) or `wp_root` directly, matching how it looked before sets existed, for a plain workplane. `deleteItem()` was extended to clean up set membership when a single member workplane is deleted (dropping the set entirely if it empties out), and to support deleting an entire set (with one confirmation), cascading onto each member via the same method rather than duplicating its cleanup logic.

## The dialog

New file `wp_set_dialog.py`, modeled directly on `pull_dialog.py`'s own established conventions (non-modal `QDialog`, bold breadcrumb-style labels, `QLineEdit` for numeric input, single `'✅ Done'` button -- a one-shot creation command, not a multi-operation session, so Defeaturing's Apply/Done split doesn't apply here). Takes N (count) and D (spacing), reads the active workplane's own `origin`/`wDir`/`uDir`, builds N new `WorkPlane` objects translated along `+W` by `D, 2D, ... ND`, and calls the new `create_wp_set()` in one shot. Wired to a new **Workplane -> Set...** menu item, guarded by a new `require_active_wp()` (mirroring the existing `require_active_part()` pattern exactly).

Deliberately left out of this first version, matching Doug's own "simple and lean" instruction: no per-plane spacing list, no alternating direction, no spin angle, and the reference (active) workplane itself is never added to the new set -- only the N new ones are. Each new workplane starts bare/unprofiled, the same starting state every other wp-creation command already leaves; Doug profiles each one by hand afterward.

Doug ran it and confirmed it worked as intended on the first try: N=5 from an active workplane produced workplanes wp2-wp6 correctly nested under a new "s1" node, spaced and oriented correctly, each one later sketched with its own circle profile.

### Lesson for future development

**A UI feature's hardest part is sometimes not the new code but confirming the OLD code doesn't secretly assume something the new feature breaks.** The actual new logic here (`create_wp_set`, the dialog) was small; most of the real work was reading `sortViewItems`/`uncheckedToList`/the checkbox-cascade methods directly to confirm they keyed off uid membership rather than tree shape, before trusting that nesting workplanes one level deeper wouldn't quietly break hide/show or active-item highlighting. Confirming this by reading the code, not by assuming a generic-sounding tree-iteration pattern must be generic, is what made it safe to ship without a live OCP/Qt environment to test against directly.

# Session 128: the Loft command

## Origin

With Workplane Sets working and sketched with profiles, Doug's remaining ask was the one he'd described from the start: "an empty part is created, followed by a loft operation on a workplane set, et Voila! we get a lofted shape." This session wires up the loft math confirmed in Session 126 to the Workplane Sets built in Session 127.

## Extracting wires from a workplane's sketch, without duplicating make_faces()

The loft needs one closed `TopoDS_Wire` per workplane (not a face) -- but the existing profile-detection logic (chaining `edgeList` into closed loops by endpoint adjacency, classifying containment/depth to tell outer boundaries from holes) already existed, inside `make_faces()`, built for Pull. Rather than copy that logic into a second function, `make_faces()` was split into three reusable pieces -- `_chain_profile_loops()`, `_loops_to_wires_and_polys()`, `_classify_loop_depth()` -- with `make_faces()`'s own externally-visible behavior kept bit-for-bit identical (same docstring, same print diagnostics, same error strings), just no longer duplicated. A new `outer_profile_wire()` method reuses the same three pieces and returns the single, depth-0 (top-level) profile wire on a workplane -- ignoring any holes (matches Doug's own "simple and lean" call again: a loft section's hole isn't supported yet) -- with a clear error if there's no profile, an open chain, or more than one top-level profile on that workplane (ambiguous -- which one is "the" section?).

## The command

New `loftWpSet()` in `kodacad.py`, under **Create/Modify -> Loft**. Select a Workplane Set's own tree node (or any workplane that belongs to one) and choose Loft: it collects `outer_profile_wire()` from every member workplane in the set, in the set's own spacing order (already guaranteed correct by `create_wp_set()`'s own creation order), and feeds them to `BRepOffsetAPI_ThruSections(isSolid=True, ruled=False)` with `CheckCompatibility(True)` -- OCCT's own automatic correspondence/twist-avoidance confirmed in Session 126, deliberately chosen over `False` so Doug never has to hand-align a CoCreate-style match line for a first version. Checked the same way Session 103 established and this project has held to ever since: `IsDone()` AND `BRepCheck_Analyzer(shape).IsValid()`, not `IsDone()` alone.

The result always ADDS to the active part, reusing `pull_dialog.py`'s own established empty-part convention exactly: an empty active part becomes the loft shape directly (Doug's own described end state), a non-empty one gets it fused in -- no separate Add/Remove Material choice exposed, since Doug's described workflow never asked for one and a cut-loft is a different, not-yet-requested idea.

Delivered with `smoke_test_wp_set_and_loft.py` before Doug ran anything live -- this sandbox still has no OCP to run it directly. Five cases: three are a straight regression check that the `make_faces()` refactor didn't change its own behavior (single circle; square with a hole; two disjoint circles), one confirms `outer_profile_wire()` handles an empty workplane without crashing, and the last runs the REAL code path end to end -- building workplanes the same way `wp_set_dialog.py` does, sketching circles via `wp.circle()` (the same call the 2D UI itself makes), and lofting them through `BRepOffsetAPI_ThruSections` exactly as `loftWpSet()` does -- checked against the same cylinder-volume ground truth Session 126's raw-OCCT smoke test used, this time through the wired-up feature rather than hand-built wires.

### Lesson for future development

**When a new feature needs a piece of an existing function's internal logic, extracting that piece into its own method -- keeping the original function's own behavior provably unchanged -- beats copy-pasting it, even under time pressure to "just make it work."** `outer_profile_wire()` could have duplicated `make_faces()`'s chaining and containment logic in a few more lines; splitting it out instead means a future fix to how loops get chained or classified (there will be one eventually -- this kind of geometric classification code always eventually meets a case it didn't anticipate) only has to happen once, and the regression cases in this session's smoke test exist specifically to keep that guarantee honest rather than assumed.

# Session 129: Workplane by 3 Points -- workplane-catch picking, and an origin-first point order

## Origin

Having just built Workplane Sets and Loft, Doug noticed a real gap: building a workplane precisely positioned against a feature on a non-block-shaped part (the kind of "organic" shape Loft now makes possible) is exactly what "Workplane by 3 points" is for, but the method had two real usability problems once he actually reached for it this way. First, all 3 picks only ever accepted a genuine 3D vertex on a part -- there was no way to anchor a new workplane off a point already sketched on the CURRENT workplane, even though that's often exactly where the natural reference points live when building scaffolding off an existing feature. Second, the point order itself was counter-intuitive: pt1->pt2 set wDir, pt2 (the MIDDLE pick) was the new origin, and pt2->pt3 set uDir -- origin landing on the second click rather than the first.

## Two changes, both to `wpBy3Pts`/`wpBy3PtsC` in kodacad.py

**Point order**, per Doug's explicit spec: point 1 is now the origin, point 2 sets +W (origin -> pt2), point 3 sets +U (origin -> pt3) -- both directions measured from the SAME origin point now, rather than the old pt1->pt2/pt2->pt3 relay. A small, surgical change to the "Finish" branch's vector math; `gp_Ax3(origin, wDir, uDir)` itself, and everything downstream of it, was already exactly what this needed.

**Workplane-catch picking**: `wpBy3PtsC` previously only ever downcast each picked shape straight to a `TopoDS_Vertex` -- no path existed for a point sketched on the active workplane's own 2D geometry. Rather than invent a new mechanism, this reuses the ENGINE-PATH-FIRST pattern already proven twice in this codebase -- `wpByPtDirC` (Session 63/110) and `position_dialog.py`'s own `_point_pick_callback` (Session 75): try `snap_engine.find_snap()` against the active workplane first (a catch -- endpoint, intersection, Ctrl+Shift center/midpoint -- converted to a world point via `uv_to_world`), and fall back to a genuine 3D vertex pick only if there's no catch there. Previously this fallback-first pattern was used for exactly ONE of several picks in a sequence (wpByPtDir's origin pick, position_dialog's 2-point picks); here it's applied to all 3 of `wpBy3Pts`'s picks, so a new workplane can be built from points on the current workplane, points on the 3D part, or any mix of the two, pick by pick.

No new OCP API surface was introduced -- `gp_Dir`/`gp_Vec`/`gp_Ax3` were already this exact function's own tools, and the workplane-catch mechanism (`screen_to_uv`/`find_snap`/`uv_to_world`) is copied verbatim from code already live and working elsewhere in this app. No standalone smoke test was built for this reason -- unlike the isolated-feature and loft work, where genuinely new/unconfirmed OCP calls needed headless validation before risking the UI, this change recombines already-proven building blocks in a UI-interaction path that can only really be verified by clicking through it live.

### Lesson for future development

**Not every change needs a smoke test -- the probe-first discipline exists for genuinely new or unconfirmed ground, not as a blanket ritual.** This session's change touched only Qt callback plumbing and a vector calculation, reusing an interaction pattern (engine-path-first point picking) already proven correct in two other places in this exact codebase. Treating it with the same up-front synthetic-geometry validation the isolated-feature or loft work needed would have been reaching for a hammer out of habit rather than matching the actual risk.

# Session 129: Section View -- FreeCAD-style independent X/Y/Z checkboxes, replacing the old 2-level mode selector

## Origin

Doug had looked at how FreeCAD implements its own section-view UI and preferred it outright: "I had a look at the way FreeCAD implements the section view UI and I decided I like their way better." KodaCAD2's own section view (Sessions 108-120) had grown into a 2-level design -- a top-level Normal View/Section View switch, then a lower, 5-way MUTUALLY EXCLUSIVE mode selector (Off/X/Y/Z/X&Y, "X&Y" being a fixed, named 2-plane combination). FreeCAD's own version is flatter: 3 independent checkboxes, X/Y/Z, none of them exclusive. None checked is Normal View; any combination of 1, 2, or 3 gives that combination's own section view. Doug asked for exactly this, keeping the existing Dir/Edit/Rev 3-column layout.

## What this actually simplifies, not just the UI

The old design's "X&Y" mode was a special case throughout the code -- its own branch in the mode-building logic, its own label-only sub-rows in the toolbar grid (no selectable Dir button, since X&Y wasn't an independently pickable mode, just 2 components of one), its own hand-wired Enable-X/Enable-Y pair. It also never grew a 3rd checked plane at all -- the old `set_section_view_mode()` docstring said outright "'xyz' (3 planes) is the next step," a gap that was still open. Moving to 3 independent checkboxes doesn't just match FreeCAD's look -- it removes the special case entirely (every row is now structurally identical) and closes that gap for free, since "all 3 checked" falls straight out of the same general mechanism that handles 1 or 2.

The state model got flatter too. The old `_section_plane_state`/`_section_reversed` dicts were keyed by `(mode, axis)` -- e.g. plane X's own remembered position lived at a different key depending on whether X was active alone or as part of "xy." That distinction was never actually meaningful: a given axis's plane is the same plane regardless of which OTHER axes happen to be checked alongside it. Both dicts are now flat, axis-only. `_rebuild_section_clip_planes()` (replacing `set_section_view_mode(mode)`) builds a chain of however many axes are currently checked (0-3) via `SetChainNextPlane` -- the same AND-chaining mechanism Session 114 proved for the old, always-exactly-2-plane "xy" case, generalized to any count instead of hardcoded to 2. `_get_clip_target_plane()` lost its own `mode == "xy"` special case the same way -- `win._section_clip_planes_by_axis` is now simply how every configuration looks up its planes, 1, 2, or 3 alike.

The top-level Normal View/Section View switch disappeared outright -- there's nothing left for it to toggle between that isn't already implied by "are 0 or more than 0 axes checked." `set_section_top_level()` and the `QButtonGroup`-based top-level pair are gone with it.

## Edit's own mutual exclusivity, generalized from 2 to 3

The manipulator mechanism (`attach_manipulator`, `translate_only_axis=2`) only ever supports ONE drag target at a time -- that was already true under the old design, which is why the old "xy" mode's own Enable-X/Enable-Y pair was wired by hand as mutually-exclusive-but-both-can-be-off (not a standard Qt exclusive `QButtonGroup`, which can't go back to zero once one button is checked). That exact pattern -- checking one Edit box unchecks every other currently-checked one, via `blockSignals` so their own handlers don't race to stomp `active_axis` -- generalizes cleanly from "the other 1" to "the other 2," now that all 3 rows always exist rather than only materializing inside the "xy" branch. Rev stays fully independent per axis, unchanged -- Doug's own prior, explicit call (wanting one plane reversed and not another is a real use case) already covered 3 rows just as well as 2.

### Lesson for future development

**A UI simplification that collapses a "fixed named combination" (the old "X&Y" mode) into "any combination of independent toggles" tends to simplify the code underneath it by the same amount, not just the widget layout.** The old design's worst complexity wasn't the toolbar grid, it was every function downstream of it (`_get_plane_geom`, `_get_clip_target_plane`, `_refresh_section_lower_controls`, the toolbar builder itself) having to special-case "xy" as a structurally different mode from "x"/"y"/"z" alone. Once the UI model stopped having a specially-named 2-plane combination at all, that special-casing had nowhere left to attach to, and fell out of every one of those functions in the same pass -- a case where matching the UI to the more general underlying reality (independent planes that can combine) made the implementation shorter, not just the UI cleaner.

# Session 130: Section View -- Rev resets along with Dir

Doug tried the new 3-checkbox layout live and found one loose end: unchecking a row's Dir box correctly cleared and grayed out its Edit box, but Rev -- while also grayed out -- stayed CHECKED underneath, with no way to uncheck it short of re-checking Dir first. Doug's own preference: Rev should reset when Dir turns off, not just become unreachable.

Fixed in `_on_dir_checkbox_toggled()`: unchecking now also clears `win._section_reversed[axis]`, and if that axis already had a remembered plane position (`win._section_plane_state`, Session 120's own memory mechanism), flips its stored normal back to match -- otherwise a later recheck of the same axis would silently come back reversed the instant Rev displayed unchecked, since the stored geometry itself still had the old, reversed normal baked in. Position memory (where the plane was last dragged to) is untouched either way -- Doug asked specifically about Rev, and Session 120's own position-preservation behavior still holds for that.

# Session 131: toolbar polish -- section titles, and "Edit" -> "Pos"

With the Section View checkboxes decluttered (Session 129/130), Doug wanted a cosmetic finishing pass on the right-dock toolbar stack: bold "2D Tools" and "Clipping" titles above each stacked section, for subtle visual separation -- and "Edit" shortened to "Pos" in the Dir/Edit/Rev header, to help keep the whole toolbar narrow.

Both titles are a single bold `QLabel` spanning the panel's own column count, added as row 0 of each panel's existing `QGridLayout` (`build_section_view_toolbar()`'s grid, and the 2D tool panel's grid built inline in `main()`), with every other row's index bumped down by one. Purely cosmetic -- no widget wiring, signal connections, or state changed in either panel. "Pos" is a label-only change too: the checkbox's own tooltip ("Enable dragging the ... plane") and every internal name (`_section_edit_buttons`, `_on_edit_checkbox_toggled`, etc.) are untouched, since nothing about what the control DOES changed, only what its column header says.

## Addendum: centering the titles

Doug's own live-test screenshot (KodaCAD 2.1.0) caught what the description above missed: "the 'Clipping' heading is visibly too far left of center." Cause was simply that `QLabel` defaults to left-aligned text, and nothing in the Session 131 change had called `setAlignment()` -- the title row span (`1, 0, 1, 4` for Clipping; `1, 0, 1, 2` for 2D Tools) only controls how much horizontal space the label occupies, not where its text sits inside that space.

Fix: `_title.setAlignment(Qt.AlignCenter)` on both titles, for the same consistent look Doug was going for in the first place -- `Clipping` over its narrower Dir/Pos/Rev table, and `2D Tools` over its wider icon grid, now both genuinely centered rather than one of them merely reading as "close enough" by accident of a wider, more square layout. `Qt` wasn't yet in scope in either function's local imports (`build_section_view_toolbar()` had no `QtCore` import at all; the 2D tool panel's block only pulled in `QSize`), so `Qt` was added alongside each.

# Session 132: workplane flashing -- hide/show a set, and change the active wp

Doug reported two symptoms: hiding or showing a Workplane Set flashed the viewport repeatedly with a run of "AIS_ViewCube added to corner (RGB axes)." messages on the terminal; and making a different workplane active flashed every workplane (one view-cube message).

## Diagnosis (by reading, no probe needed -- no new OCP API involved)

- **Hide/show a set:** unchecking a set's box unchecks every member wp, and `adjust_draw_hide()` handled each newly unchecked wp by calling a full `redraw()` (`RemoveAll`, redraw every part and wp, re-add the view cube) -- once per member. N members meant N complete teardown/rebuild cycles, and N view-cube messages.
- **Make a wp active:** `setItemActive()` called a full `redraw()` just to change the old and new active wp's border color.
- **Both:** `draw_wp()` also forced a viewer refresh 4 times per workplane (`update=True` on Display/SetColor/SetTransparency/HilightWithColor) plus a `Repaint()` at its end, so every full redraw showed many half-built intermediate frames.

## Fix

- New `_erase_wp(uid)`: removes just that wp's AIS objects, tracked per-uid in `_wp_ais_reg` since Session 63 (same mechanism `deleteItem()` uses). `adjust_draw_hide()` now hides wps with it and refreshes once at the end; the docstring's old claim that per-wp tracking "isn't practical" was out of date.
- `setItemActive()` redraws only the previously active and newly active wp (skipping hidden ones), refreshing once.
- `draw_wp(uid, repaint=True)`: the four immediate-update flags are now False; the final `Repaint()` is skipped when `repaint=False`. `redraw_workplanes()` passes False and does one `Repaint()` for the whole batch, so standalone callers (`wp_set_dialog.py`, `kodacad.py`) are unaffected.
- Default `repaint=True` leaves all other `draw_wp` callers (m2d.py, wp_position_dialog.py) unchanged.

## Not changed

`redraw()` still prints the view-cube message each time it runs; it just runs far less often now.

# Session 133: Loft -- accept the active workplane, ignore parts

Doug found Loft "finicky" about how it identified the set. Two opposite failures, both from reading only the tree's current/clicked item: with a member workplane merely ACTIVE (not freshly selected) it said '"WP" is not a Workplane Set' (the current item was the root node); and after selecting the set and then making the empty part active, it said "'part_1' is not a Workplane Set" -- the tree selection is ephemeral and had moved to the part, which Loft should never have been judging at all.

Fix in `loftWpSet()`: the set now comes from (1) the tree's current/clicked item if that is a set node or a member workplane -- an explicit choice still wins -- else (2) the active workplane's set via `wp_parent_set`. Any other tree item (part, assembly, root) is ignored rather than reported. If neither yields a set, the message now says what to do (make a set workplane active, or select the set). Stale tree-item wrappers after a rebuild are skipped. `require_active_part("Loft")` still applies, since the loft goes into the active part.

One behavior to be aware of: a set left selected in the tree beats the active workplane, so if you select s1 and then make a workplane from s2 active, Loft uses s1.

# Session 134: Save Session defaults to the .stp extension

Doug asked that a Save Session filename typed without a STEP extension automatically get ".stp". QFileDialog on Linux doesn't append an extension from the selected filter, so a bare name was written with none. New module-level `ensure_step_extension(fname)` in docmodel.py: names already ending in .stp or .step (any case, so .STP/.STEP too) are untouched; anything else gets ".stp" appended (including "part.v2" -> "part.v2.stp", rather than guessing which dot-suffix was meant). Called in both STEP writers -- the `DocModel.save_step_doc` method the File menu uses, and the module-level `save_step_doc(doc)` -- right after the cancel check. The dialog filters in both gained `*.STEP` so it matches the accepted list (the Load filter already had it). The .xbf native save already did the same thing for its own extension.

# Session 135: Project Edge -- edge-on circles, and the huge-arc / washed-out-parts bug

Doug's lofted vase (loaded from a saved session): projecting the top end-face's circular edge onto an X-Z workplane, expecting a horizontal line one diameter long, produced oblique dashed lines instead -- and both parts then looked semi-transparent. Delete ALL Construction on the workplane restored them.

## Diagnosis (reading the code; OCP is not installable in the assistant's sandbox, so no headless reproduction)

- Terminal showed no `[proj]` line, which is informative: the "skipped circle: oblique" message would have printed had the edge been a true Circle seen edge-on, and success paths print nothing. The status bar said "carc". The only silent path to a `carc` for this edge is the sample-and-recognize fallback for non-line, non-circle curves -- so after the STEP round trip the loft's end-face circle is evidently a B-spline (consistent with Session-134-era finding that free-form geometry doesn't round-trip exactly; not yet confirmed directly).
- The fallback's straight-line test compared first and last samples. A CLOSED edge's first and last samples coincide, so the test was skipped, and the 3-point circle fit then received nearly collinear samples (an edge-on circle projects onto a line), fit a huge-radius circle, and its "verify all samples" check passed trivially. Result: a `carc` of enormous radius and tiny sweep.
- `WorkPlane.update_border()` fits the border to each carc's FULL-circle bounding box, so the border ballooned; the pane (92% transparent) then sat in front of both parts like frosted glass. That is why the parts looked transparent -- nothing touched part transparency (`transparency_dict` is only set by the RMB action).
- Analytic parts never showed it because their end circles stay true Circle edges, which were skipped (not projected) when edge-on.

## Fix

- m2d.py: new pure helpers `collinear_direction()` (principal-axis straightness test that works for closed edges) and `golden_extreme()`. New `_project_edge_as_segment()`: densely samples the edge's projection; if straight, adds ONE construction segment spanning its full extent, with the extremes refined by golden-section search so a full circle gives exactly its diameter. Used for (a) true Circle edges that are edge-on (|dot| < 1e-4; previously skipped), and (b) the B-spline fallback, replacing its old end-to-end chord test. Genuinely oblique circles (ellipses) are still skipped.
- Circle fit in the fallback now rejects radii over 1000x the sample extent.
- workplane.py: new pure `arc_extent_points()`; `update_border()` uses an arc's own extent (endpoints + axis extremes in its sweep) instead of its full circle when the sweep is under 0.002 rad, so a near-straight arc can never balloon the border. Normal arcs keep the full-circle extent as specified in Session 63.
- Single-edge Project Edge now prints the edge's curve type and result (`[proj] edge curve type: ...`, `[proj] edge -> cseg`), which will confirm the B-spline theory next time.

## Testing

Pure-Python tests with stubbed OCP: full circle edge-on gives 40.000000 for R=20 (also with 1e-8 noise and with the seam at an arbitrary angle), half and quarter arcs give 40 and 20, a tilted circle (0.1 rad) and a square-on circle are correctly NOT treated as straight, a straight diagonal gives its true length, a point is rejected. `arc_extent_points` checked for sweeps through 90 deg and across 0. First run caught a real bug (the "minimum" extreme picked the wrong end); fixed. Not yet exercised against real OCP edges -- needs Doug's run.

## Not changed

The underlying loft-edge-type change on STEP round trip itself (still just a hypothesis, see Session 134 discussion).

## Session 135 addendum: confirmed on real geometry

Doug's run on the reloaded vase session: `[proj] edge curve type: GeomAbs_CurveType.GeomAbs_BSplineCurve` for the lofted part's circular edges, confirming the Session 135 diagnosis that loft edges arrive as B-splines after the STEP round trip. One B-spline circle square-on projected as a full construction circle (`ccirc`), the edge-on end-face circle as a single diameter-length segment (`cseg`), and Project Face Edges on the end faces also worked (2 projected / 0 skipped). No oversized border or washed-out parts.

# Session 136 -- Shared instances not redrawn after Pull / Mill-Pull; color/size probes negative

## Symptom

Doug: lofted a part, made a shared instance, shelled the original (shared instance updated), then cut a hole into the original -- the hole did not appear in the shared instance's display. After save and reload, the hole was in both instances. So the document was right and only the display was stale.

## Cause

Same latent bug class as Session 78. `replace_shape` updates the shared prototype, but each instance has its own AIS object. Loft/fillet/shell go through `_redraw_after_shape_replace` (force-redraws every instance sharing the prototype); Pull (Add/Remove Material) and Mill/Pull only did `erase_shape(uid)` / `draw_shape(uid)` for the one picked uid.

## Fix

- mainwindow.py: new `MainWindow.redraw_after_shape_replace(ref_entry, old_uids)` holding the shared logic (kept on the main window, not imported from kodacad.py, because kodacad runs as a script and importing it would create a second module copy with unset `win`/`dm`).
- kodacad.py: `_redraw_after_shape_replace` now delegates to it.
- pull_dialog.py, mill_pull_dialog.py: capture `ref_entry` and `old_uids` before `replace_shape`, then call `win.redraw_after_shape_replace(...)` instead of `draw_shape(uid)`.

## Investigation: lost beige color and per-save file growth

Probes (`probe_loft_roundtrip.py`, `probe_step_files.py`) could not reproduce either. Color stayed beige through loft, shell, hole, fillets and save/load, including shared instances; file sizes were stable apart from a one-time shift on first reload. Earlier hypotheses (B-spline re-approximation each cycle; color not set in `replace_shape`) were not supported. No fix made; if it recurs, run `probe_step_files.py` on the before/after files.

# Session 137 -- Lost part color: what loft-parts.stp shows, and a tripwire

## Evidence

Doug's saved session `loft-parts.stp` (two shared instances at x=0 and x=60 of one lofted/shelled/holed product, 11 faces) was read as raw text: it contains NO `COLOUR_RGB`, `STYLED_ITEM`, `PRESENTATION_STYLE_ASSIGNMENT` or `SURFACE_STYLE_USAGE` entities at all. So the color was already absent from the XDE document when the file was written -- it was not lost on reading. The display gray (0.72) is only the display-only fallback for "no color found".

## Reasoning

`replace_shape` always writes `part_dict[uid]['color']` (a real color, even the gray fallback) with shape-keyed `SetColor`. A file with zero color entities means that write never landed. Shape-keyed `SetColor` silently does nothing if XDE can't find a label for the shape; the earlier probes never hit that case, so the trigger is some specific operation sequence not yet identified.

## Change (diagnostic + safety net, not yet a confirmed fix)

docmodel.py `replace_shape`: after the two shape-keyed `SetColor` calls, read the color back; if neither kind is found, print `[replace_shape] WARNING: shape-keyed SetColor did NOT take for ref_entry=...` and set both kinds label-keyed on the prototype label. Next time the color vanishes, the terminal should name the operation that did it.

# Session 138 -- Copy of a lofted part: no checkbox/icon, can't be positioned

## Symptom

Doug copied part_2 (a loaded, shared, defeatured loft). Terminal: `[copy_part] 'part_3' created...` then `KeyError: 'is_assy'` in `build_tree`. part_3 appeared in the tree without checkbox or part icon, did not highlight on selection, and Position > Dynamic showed no manipulator. The same sequence with a pulled part worked, so something about the copied loft's referred label is unusual.

## Cause (proximate)

`parse_components` only set `label_dict[uid]['is_assy']` inside `if IsSimpleShape_s(ref_label)` / `elif IsAssembly_s(ref_label)`. The copy's prototype label was neither, so the entry was left without `is_assy`; `build_tree` then raised and the part never got an AIS object or tree item. WHY XDE classifies that label as neither is not yet known.

## Fix + probe

docmodel.py `parse_components`: a referred label that is neither simple nor assembly is treated as a simple part (it holds a real shape), and a line `[parse_components] ... neither simple nor assembly per XDE (IsShape=..., shape type=..., null=...)` is printed so the underlying reason can be identified next time.

# Session 139 -- Defeaturing diagnostics (fillets next to the shelled inner surface)

## Question

Doug: fillets/chamfers adjacent to the inner shelled surface cannot be removed with Defeaturing; ones next to the outer lofted surface can. Expected limitation?

## Answer so far

Not an app rule. Hypothesis (unverified): `BRepAlgoAPI_Defeaturing` must extend neighboring faces to close the gap; for the offset-of-B-spline inner surface in a thin wall it cannot, and it silently skips the feature while reporting `IsDone=True` (earlier logs: faces 11->11).

## Change

kodacad.py: new `_defeaturing_report()`, called from `_defeaturing_execute` right after `IsDone`. Prints how many requested faces the algorithm reports deleted (`IsDeleted`), `HasWarnings`/`HasErrors`, and any warning/error alert keys from `GetReport()`. Every probe is try/except-wrapped; each one that fails says so, which also tells us which OCP calls this binding supports. Behavior of the operation itself is unchanged.

## Session 139 result

Doug's run: outer fillet -- IsDone=True, 1 of 1 requested face reported deleted, faces 11->10 (worked). Inner fillet (next to the shelled inner surface) -- IsDone=True, 0 of 1 deleted, faces 10->10. So OCCT itself declines to remove the inner fillet without reporting any failure; the app is not mishandling the result. `HasWarnings()` and `GetReport()` do not exist on `BRepAlgoAPI_Defeaturing` in this binding, so `_defeaturing_report` now lists the object's diagnostic-capable members instead (to find another route to OCCT's warnings).

## Session 139 conclusion

Member listing on `BRepAlgoAPI_Defeaturing` in this binding: only `Check`, `HasHistory`, `History`, `SetToFillHistory`. No way to read OCCT's warnings, so the reason the inner fillet is skipped cannot be obtained from the algorithm. Listing probe removed; `_defeaturing_report` keeps only the per-face "deleted by the algorithm" line (useful: IsDone=True plus faces-unchanged is now explained as "algorithm declined"). Doug's correction: the 'defeature before shelling' workaround I first suggested is impossible -- the problem fillets/chamfers are the ones on edges of the face that gets shelled, so they can't be removed before the shell exists. There is no known workaround; accepted as a discovered limitation.

# Session 140 -- Pull dialog: "Both" direction and "Total Distance" label

## Request

Doug: in the Pull dialog's Linear mode add **Both** as a third Direction option, splitting the Pull Distance equally between +W and -W, for both Add Material and Remove Material; and relabel "Distance (mm)" as "Total Distance" (clarifies the symmetric split, drops the unit reference).

## Change (pull_dialog.py)

- Direction combo now `+W / -W / Both`. For Both, each profile face is translated half the distance toward -W (`BRepBuilderAPI_Transform` with a `gp_Trsf` translation) and then prismed the full distance toward +W, so the result straddles the workplane symmetrically. The rest of the pipeline (fuse of pieces, empty-part handling, Add/Cut boolean, undo transaction, shared-instance redraw) is unchanged, so it applies to both operations.
- Label is now the fixed text "Total Distance:"; `dist_units_label` and `_refresh_units_label()` (and its call in `_on_done`) removed as dead code. The status summary still names the units.
- Auto direction default when switching operation (Add -> +W, Remove -> -W) is unchanged; Both is only chosen by the user.
- Angular mode is untouched (it has no Direction row).

Not run against real OCP (not installable in the assistant's sandbox); syntax-checked only.

# Session 141 -- Create/Modify > Fuse...

## Request

Doug cut a part into two pieces and the tree still showed one part. Rather than auto-splitting disjoint solids (discussed: true split into sibling parts, shared-instance caveats), he decided to avoid that case: to lengthen a part, copy it, trim the bottom off one copy and the top off the other, and fuse the halves. What's needed is a general way to fuse a tool body into a target (blank), in the Create/Modify menu.

## Change

- New fuse_dialog.py: modal dialog. Target = the Active Part; Tool = combo of the other parts (shared instances of the target excluded); checkbox "Merge seam faces" (default on); Done. Fuse runs in world space (`part_dict` shapes), `BRepAlgoAPI_Fuse` (target empty -> result is the tool). The tool part is consumed: `replace_shape` on the target and `delete_component` on the tool run inside ONE undo transaction. The redraw uses `win.redraw_after_shape_replace`, so shared instances of the target refresh.
- Seam merge: `ShapeUpgrade_UnifySameDomain` on the result (the use case leaves the joint seam splitting same-surface faces); if it raises or yields an invalid shape the plain fuse is kept and the status line says "seam merge skipped".
- Status line also warns if the result has more than one solid (tool didn't touch/overlap the target).
- kodacad.py: "Fuse..." added to the Create/Modify menu after Loft.

Not run against real OCP (not installable in the assistant's sandbox); syntax-checked only. Auto-splitting disjoint solids was NOT implemented (decision: avoid the situation).

## Session 141 addendum: Fuse confirmed; one color-loss data point

Doug's test: as1-oc-214 plate, copied, moved by its width, fused; then the double plate copied, moved by its length, fused again. Worked cleanly with no scars at the joints (seam merge effective). The fused part lost its color across save/reload. NOTE: this is a plain imported plate, not a loft, so color loss is not specific to lofted parts; common factor so far is a part whose shape was replaced (replace_shape) and then saved. Not investigated (Doug: color can be reassigned, not worth chasing). If it is revisited: check the terminal for the Session 137 `[replace_shape] WARNING: shape-keyed SetColor did NOT take` line right after the fuse, and compare before/after files with probe_step_files.py.

# Session 142 -- Color (and name) lost on save after replace_shape: a located prototype

## Evidence

Doug's plate test (as1-oc-214, everything deleted but `plate`, saved `plate.stp`; plate copied, moved, fused, saved `plate2.stp`). Raw-text comparison: `plate.stp` has STYLED_ITEM / COLOUR_RGB and PRODUCT 'plate'; `plate2.stp` has NO color and its prototype PRODUCT carries the writer's placeholder name ('Open CASCADE STEP translator 7.9 1.1.1'). Earlier lost-color `loft-parts.stp` showed the same pair. No `[replace_shape]` warning, so the color was in the document right after the replace -- the writer failed to tie the prototype's attributes (name AND color) to what it wrote.

## Wrong turn

First guess: booleans return a Compound around the solid and the writer can't map a compound. Implemented unwrap-to-bare-solid; Doug's rerun printed `storing SOLID (was COMPOUND)` and the color was STILL lost. Hypothesis rejected and the unwrap removed.

## Clue that survived

The pre-write dump printed the component location as `(0.000, 0.000, 0.000)` before the replace and `(-0.000, -0.000, -0.000)` after it. `replace_shape` did `modshape.Move(part_loc.Inverted())`, which leaves a non-identity Location riding on the shape stored in the prototype label (here, tiny residue; for an instance placed at x=60, a real -60). A located prototype is the one thing earlier probes never had (they ran at identity placement), which is why they never reproduced the loss.

## Change (docmodel.py replace_shape)

- The inverse placement is now BAKED into the geometry (`BRepBuilderAPI_Transform(..., copy=True)`) when the part's location is not identity, so the stored prototype shape has an identity Location. Prints `[replace_shape] storing <type>, stored Location identity=<bool>` every time.
- Color is also set label-keyed on the prototype label in addition to shape-keyed (kept from the previous attempt; cheap).
- Read-back tripwire (Session 137) kept.

Test: repeat copy, move, fuse, save, reload (expect the printed Location identity=True, COLOUR_RGB and PRODUCT 'plate' in the saved file). Also worth rechecking: shell/fillet/pull on an instance placed away from the origin, then save/reload.

## Session 142 confirmation

Doug ran a lofted part through loft1, shell2, share3, pull4, fillet5 in one session, saving after each step, then reloaded the saved files in another session: part names and colors were fine throughout. Together with the plate (copy, move, fuse) test, this confirms the baked-location fix in `replace_shape`.

Side finding: a Loft whose workplanes each contain two circular profiles (inner 5 mm smaller) uses only the outer profile of each (`WorkPlane.outer_profile_wire()`); `BRepOffsetAPI_ThruSections` takes one wire per section, so inner profiles are ignored silently. A hollow loft would need two lofts and a cut (not built; offered to Doug).

# Session 143 -- Create/Modify > Boolean... (Fuse + Subtract)

## Request / decision

Doug wants to try making a hollow lofted body by lofting the outer and inner profile sets as two separate parts and subtracting one from the other (standard CAD practice), partly to see whether inner fillets then become removable by Defeaturing (they weren't on a shelled part; cause uncertain -- offset surface vs thin wall vs OCCT in general). Chosen design: generalize the Session 141 Fuse dialog rather than add a Loft "remove material" switch -- a standalone boolean works on any bodies.

## Change

- fuse_dialog.py replaced by boolean_dialog.py (old file deleted, no remaining references). Dialog "Boolean": Operation (Fuse / Subtract), Tool part, Merge seam faces (default on), Done. Active part = target; tool consumed; one undo step; shared-instance redraw as before.
- Subtract uses `BRepAlgoAPI_Cut(target, tool)` in world space. Guards: empty target; would remove the entire target (no faces left) -> refuse; tool does not overlap the target (volume via `BRepGProp.VolumeProperties_s` unchanged) -> refuse and say so rather than silently consuming the tool; result with more than one solid -> status-line note that the cut split the target.
- kodacad.py menu entry "Fuse..." -> "Boolean...".

Not run against real OCP (not installable in the assistant's sandbox); syntax-checked only. Intersect left out deliberately (easy to add).

## Workflow to try

Outer circles on one workplane set, inner circles on another; Loft each set to its own part; make the outer part active; Boolean... > Subtract with the inner part as the tool; then fillet the edges and try Defeaturing on the inner ones.

## Session 143 result: hollow loft via Boolean Subtract, and what it settled

Doug's test: outer and inner loft parts, inner subtracted from outer (Boolean... > Subtract), result shared and moved, a transverse hole pulled through, fillets on the ends and the hole edges. ALL fillets, including those adjacent to the inner face, were removable with Defeaturing. Conclusion: the earlier failure (Session 139) was specific to the SHELLED inner surface (the shell's offset surface), not to thin walls or lofted B-spline inner surfaces in general. Practical rule: for a hollow lofted body that will need blends removable later, build it as outer loft minus inner loft rather than Shell.

Observation: removing a group of fillets in one Defeaturing pass leaves "scar lines" on the lofted face at the circle of tangency; removing them one at a time leaves no scars. Not investigated. Possible follow-up (not built): run ShapeUpgrade_UnifySameDomain on the defeatured result (as the Boolean dialog's seam merge does).

Doug's decision on the scar lines: no change. He already clears any leftover seam with the second option in the Defeaturing dialog (click the smaller face and the seam is gone), which works well. No automatic same-domain merge is being added to Defeaturing.

# Session 144 -- Lofting tutorial review; Boolean dialog wording

Reviewed Doug's first-draft Lofting tutorial (README + 14 screenshots + `loft-demo.stp`) against the app and the other tutorials' format, and reformatted it (`Tutorial:` title, What you'll need / What this exercises, numbered `Step N --` sections with italic `Exercises:` lines, Notes for whoever runs this next with cross-links). Corrections: typos; menu name is `Create/Modify -> Defeaturing...` (draft said Defeature...); explicit Pull settings (Remove Material, Linear, +W, Total Distance 30); wp1 must be made active again before creating s2; each workplane must be made active before drawing on it; part shows as `inner-loft_1`; the "why not Shell" paragraph now states the tested finding (Session 139/143) instead of "for some reason"; the seam-merge explanation reworded; Step 10 records the one-at-a-time vs group scar-line behavior and the Manual seam cleanup; the Boolean/Pull "Both" tip added. Doug's in-text comment was acted on and removed.

boolean_dialog.py: the note label "The tool part is consumed by the fuse." (wrong for Subtract) is now "The tool part will be consumed by this operation." The tutorial's `imgs/subtract-dialog.png` still shows the old wording and should be retaken.

## Session 145 -- Display-only per-face coloring (tutorial illustrations)

Doug asked for a way to color selected faces to illustrate the Defeaturing
tutorial; chose the display-only version (not saved to STEP).

- mainwindow.py: `face_colors {uid: (displayed_shape, [(face,(r,g,b))])}`;
  `draw_shape` uses `AIS_ColoredShape` only when a uid has valid face colors,
  applying `SetCustomColor` AFTER base color/transparency. Entry is dropped
  automatically when the cached display-prepared shape is no longer the one
  drawn (part modified/moved). New `colorFaces`, `set_face_colors`,
  `clear_face_colors`; RMB item "Color Faces (display only)...".
- face_color_dialog.py (new): non-modal pick/Choose Color/Apply/Clear
  Selection/Clear Face Colors/Done; pick validation like DefeaturingDialog.
- Untested in OCP (not installable in the sandbox); only ast-checked.
  Watch: whether SetCustomColor survives hover/selection highlight, and
  whether erase+draw redraw shows the colors immediately.

- 145b: colored faces lost black boundary edges (AIS_ColoredShape per-face
  drawers don't inherit FaceBoundaryDraw). draw_shape now styles each
  `aisShape.CustomAspects(face)` drawer with black 1.0 solid boundary before
  Redisplay. Untested; if it fails it prints "face-color boundary styling
  failed". Fallback idea: overlay black wire AIS_Shapes of the colored faces.

## Session 146 -- Defeaturing tutorial review; Auto diagnostics

Auto (Defeaturing) test with two picked faces removed only the D-shaped
pocket (3 faces, 86 -> 83), not the open-ended slot: the slot's opening runs
into a face edge, so it is no inner wire of any picked face and Auto has
nothing to grow from (documented behavior, not a bug). kodacad.py: Auto now
prints the seed/inner-wire counts and tells the user to use Manual when no
picked face has an inner loop. Reformatted Doug's Defeaturing tutorial
(Step N sections, Remove Hole mechanism written up, Auto algorithm
corrected to multi-seed, new Step 7 "When Auto can't see a feature", Notes).

## Session 147 -- Active part survives Undo/Redo

Doug: the part is left inactive after Undo/Redo, so tutorials needed a
repeated Set Active. `_refresh_after_history` cleared the active part
(uids are per-parse). It now remembers the active part's full breadcrumb
path first and, after parse/rebuild/reconcile, re-activates it if exactly
one part has that path (if the part no longer exists, e.g. undoing its
creation, nothing is activated). Untested in OCP. Tutorial: Doug's
repeated Set Active steps were correct for the old behavior; with this fix
they are only needed once.

## Session 148 -- Pick dialogs survive Undo/Redo

Doug (Defeaturing tutorial): leaving the dialog open across Undo/Redo
ended face picking; he had to close/reopen it. Cause (inferred from code,
unconfirmed): the undo/redo redraw redisplays parts with the default
selection mode, replacing the dialog's face mode (the dialog only re-armed
after its own Apply). Fix: MainWindow._history_listeners, called at the end
of _refresh_after_history; DefeaturingDialog and FaceColorDialog register
`_after_history`, which clears stale picks and re-arms picking if no other
tool owns the callback. Listener removed on Done/close. Untested in OCP.

## Session 149 -- Workplane profile geometry stored as plain-data prims (step 1 of the .kcad plan)

Design (Doug's choice "B"): profile geometry is stored as plain data
(what the user entered), edges are DERIVED. Motivation: a future saved
workplane format (JSON next to the STEP in a zip, "kcad"), and future
NURBS elements (a spline's entered definition can't be recovered from its
edge). workplane.py: `_elements = [(prim_dict, TopoDS_Edge)]`; prims are
line / circle / arcc2p / arc3p with [u, v] lists; `add_prim` is the single
entry point; `_edge_from_prim` dispatches on `type` (unknown type ->
ValueError, so a new curve type = one new prim + one builder branch);
`edgeList` is now a READ-ONLY tuple property (stray mutation fails
loudly); `profile_prims()` (JSON-ready), `clear_profile()`,
`remove_edge(edge)` (IsSame match), `rebuild_edges()`. rect() = 4 line
prims. m2d.py: delete-all, delete-element and the 2D fillet corner now use
clear_profile()/remove_edge(). wp_position_dialog.py: repositioning no
longer transforms world-space edges by a delta; it calls rebuild_edges()
(prims are plane-relative). No behavior change intended. Step 2 (not
built): wp_io.py + .kcad zip. Untested in OCP.

## Session 150 -- .kcad session files: model + workplanes (step 2)

New `wp_io.py`. A .kcad is a zip: `<name>.stp` (identical to Export STEP) +
`workplanes.json` (plain data only -- no pickle: loading one runs code).
Per workplane: origin/U/W floats, size, min_bounds, clines/ccircs/carcs/
csegs (tuples restored from JSON lists), profile prims (Session 149, edges
derived on load via add_prim), plus sets, uid counters, active wp, hidden
wps. Not saved: wp `face` link, anything keyed by part uid, undo history,
display-only face colors. `format` int: newer-than-known is refused with a
message; read_kcad validates names (members written under their base name
only). write_kcad writes to `<path>.tmp` then os.replace.
docmodel: `save_step_doc(*, fname=None)` (keyword-only so a menu
triggered(bool) can't be taken for a name; returns True/False),
`_load_step(f_path=None)`, `load_stp_at_top(dm, f_path=None)` (returns
True/False). kodacad: `save_session()` (.kcad), `export_step()` (new File ->
Export STEP, plain STEP), `load_session()` accepts .kcad or STEP (a plain
STEP leaves current workplanes alone, as before), shared body
`_load_session_from`. Pure-Python parts (JSON, zip, error paths) were
exercised with stubs in the sandbox; everything touching OCP is untested.

## Session 151 -- Pumpkin shell anomaly: diagnostic added

Doug's pumpkin tutorial (pull -> fillet-ish COMPOUND -> shell, 20 mm): Shell
reports SUCCESS / valid SOLID, but in the X+Y clipped section the cap fills
the whole cross-section (interior looks solid, faint inner-surface line
~20 mm in). Two candidates: (1) display-only (clip capping fills the void)
or (2) wrongly oriented inner shell (filled in the model). Added
Utility -> Check Active Part (kodacad.checkActivePart): validity, counts,
volume, per-shell orientation/volume, and a BRepClass3d_SolidClassifier
test of the bbox center (OUT = hollow is real). Same session: Doug
confirmed .kcad round trip of wp1 and repositioning a workplane onto a face
(rebuild_edges path) work. Untested in OCP.

## Session 152 -- Pumpkin: shelled part looks superimposed on the unshelled one

Doug: after Pull -> Fillet (12 box-selected edges; result stored as
COMPOUND) -> Shell 20, the viewport shows the shelled AND unshelled pumpkin
superimposed (inner edge visible even with one clip plane; section cap
fills the interior). Repeating after Undo gave the same. After Save Session
+ reload (.kcad) only the correct shelled pumpkin shows (reloaded part: 52
faces, hollow section looks right) => the stored model is fine; the
duplicate is a viewport leftover (a displayed object for the pre-shell
shape not removed). Cause not yet found. Added `_display_audit` (prints
displayed-object count / tracked parts / wp objects) before and after
`redraw_after_shape_replace`, to see which step leaves an extra object.
Untested in OCP.

- 152b: [display-audit] result (Doug's Pull -> Fillet -> Shell run): displayed
  count goes N-1 -> N at each step (viewer holds exactly one object for the
  pumpkin after Shell; 1 = view cube) => NO orphaned display object; the
  orphan hypothesis is rejected. Remaining hypothesis: the live shell result
  has inconsistently oriented faces (cap/section fills the cavity) that the
  STEP save/reload normalizes. kodacad: checkActivePart refactored into
  `_report_shape(shape, label)`; shell() now prints it for its INPUT and its
  RESULT automatically.

- 152c: CheckPart on the live shell result: INPUT valid, 1 solid/1 shell/26
  faces, 22.93e6 mm3, center IN. RESULT: valid=False, 1 solid / 2 shells /
  52 faces, volume 7.08e6 (= 22.93e6 - 15.84e6, correct), center OUT
  (cavity real), shell 1 FORWARD (+22.93e6), shell 2 FORWARD with volume
  -15.84e6 (inner shell's flag and face directions disagree). So the model
  is right numerically but flagged invalid, hence the wrong section cap;
  the STEP reader's repair pass explains why reload looked right. Fix:
  `_heal_if_invalid` (ShapeFix_Shape) applied to shell's result; healed
  shape used only if it is valid, else original kept; prints either way.
  Open question: the underlying reason BRepCheck rejects the shell result.

## Session 152d -- pumpkin shell fixed; diagnostics retired
- Doug's test: MakeThickSolid result was valid=False (inner shell flagged FORWARD, faces inward, volume right). `_heal_if_invalid` (ShapeFix_Shape) produced a valid shape and the section view is correct. Heal stays in shell() permanently; it prints only when it acts.
- The HEALED report still shows shell 2 FORWARD / negative volume yet valid=True, so the per-shell volume line in `_report_shape` is not a reliable validity signal; trust `valid=`.
- Root cause (why MakeThickSolid rejects the filleted COMPOUND input) still unknown. If healing ever fails: unwrap the compound to its solid before shelling.
- Retired noise: the `[display-audit]` calls in redraw_after_shape_replace and the automatic INPUT/RESULT `[CheckPart]` reports in shell(). `_display_audit` and `_report_shape` remain; Utility -> Check Active Part still reports on demand.

## Session 153 -- version 2.2.0, README, plain-STEP load keeps workplanes
- version.py -> 2.2.0 (minor: new capability, nothing breaking); README gains "Saving and loading", "What a session does not save", and "Undo and Redo apply to the 3D model only".
- Doug verified: loading a .kcad (with workplanes) and then a plain .stp as a session leaves the .kcad's workplanes in the tree. Intended behavior (wp_state is None -> restore_wp_state not called); documented in the README. Loading a .kcad replaces the workplanes.

## Session 154 -- zero-radius circle poisoned draw_wp
- Symptom (Doug, wp3 built by 3 points off wp1): creating a construction or geometry circle raised `GCPnts_TangentialDeflection::Initialize - Zero Deflection` in `context.Display(aiscirc)`; afterwards the tree's show/hide checkboxes for workplanes stopped working (same exception from `adjust_draw_hide` -> `draw_wp`).
- Cause: a circle of zero radius reached `wp.circle()` and was stored (`ccircs`). Every later `draw_wp` of that workplane re-raised on it, aborting the whole redraw (and `adjust_draw_hide`'s loop). Why the radius was zero on wp3 specifically (center and 2nd pick coinciding? a snap/screen_to_uv quirk on the tilted plane?) is NOT yet known.
- Fix: `wp.circle` refuses radius <= 1e-9 and returns False (prints center and radius); m2d's four circle paths show a status message and print center/2nd pick (`_zero_radius_msg`); `draw_wp` discards degenerate ccircs already stored and wraps each ccirc display in try/except.
- To learn the cause: reproduce on wp3 and read the `[circle] zero radius refused: center=... second pick=...` line.

## Session 155 -- Dynamic move status in the user's units
- Position dialog's Dynamic drag reported "Dragging: N mm from start." regardless of the units setting. `_on_manip_move` now divides by `main_win.unitscale` and shows the unit label (2 places mm, 3 in, 4 ft). Internal values stay mm.
- grep for other showMessage calls hard-coding mm/.2f found none.

## Session 156 -- probe for per-face offsets (probe_offset_faces.py)
- Question (Doug): is there OCCT functionality that offsets chosen faces by different amounts (kernel for a CoCreate-style move face), rather than automating copy/move/fuse workarounds?
- Lead: occt3d/OCCT forum thread -- `BRepOffset_MakeOffset.Initialize(...)` + `SetOffsetOnFace(face, value)` + `MakeOffsetShape()`; the class underlies BRepOffsetAPI_MakeOffsetShape and MakeThickSolid (already used by Shell). Thread is 2013, snippet incomplete (no values for tol/join, nothing on unmoved faces or sign).
- Probe written (NOT yet run; OCP isn't installable in the sandbox): API check, then cases A box top, B box side, C slot walls+round end, C2 slot walls only, D chamfered box -- each at +d/-d, join Intersection/Arc, intersection False/True, vs hand-computed volumes. Also `--step f.stp --list` / `--faces i,j --offset d` for Doug's own parts.
- Sign convention under test: offset is along the solid's OUTWARD face normal, so widening a slot is NEGATIVE.

### Session 156b -- probe run 1 results (Doug, OCP 7.9)
- `SetOffsetOnFace` IS exposed; `Initialize(S,Offset,Tol,Mode,Intersection,SelfInter,Join,Thickening,RemoveIntEdges)` accepted.
- join=GeomAbs_Intersection WORKS; join=GeomAbs_Arc FAILED in every case ("command not done"). The intersection flag made no difference.
- Volumes MATCH hand calculation exactly for: box top face (+/-5), box side face (+/-5), slot plate walls + round end (+/-1). Sign: offset is along the solid's OUTWARD face normal (+ = grow outward / narrow a slot; - widens a slot).
- Chamfer case D: moving the top face +3 / -3 gave 132930 / 100530 -- exactly the analytic value with the tilted chamfer face extended. Neighbours follow correctly.
- C2 (walls only, round end NOT listed) gave volumes identical to C: the tangent round end appears to have moved with the walls (to be confirmed from the radii printed in run 2).
- Cases C, C2, D returned valid results with solids=0 (a shell, not a solid; inputs from Cut/Chamfer are compounds). A Move Face tool must rebuild a solid from the shell (ShapeFix_Solid.SolidFromShell) or unwrap input.
- Run 2 adds: as_solid wrap check, hole resize, two different offsets in one call, compound input, filleted-neighbour case; Arc join and intersection=True dropped.

## Session 157 -- Create/Modify -> Move Face...
- Built on probe_offset_faces.py runs 1-2 (Session 156/156b). New module `face_offset.py` (no GUI): `offset_faces` (BRepOffset_MakeOffset, default offset 0, SetOffsetOnFace per face, join=GeomAbs_Intersection, tol 1e-4), `as_solid` (shell -> ShapeFix_Solid.SolidFromShell), `tangent_chain` (G1-connected faces from the picks, via edge->face map + BRep_Tool.Continuity_s), `sane` (volume > 0 and faces > 0).
- `kodacad.py`: `MoveFaceDialog` + `show_move_face_dialog` (non-modal; pick faces, signed distance in the user's units, Apply / Clear Selection / Done; history-listener re-arm like the other pick dialogs), `_commit_shape` (erase, undo_transaction, replace_shape, redraw -- same tail as Shell/Defeaturing), menu item Create/Modify -> "Move Face..." (Doug asked for the menu bar, not the RMB tree menu).
- Sign: + ADDS material (narrows a slot/hole), - REMOVES it -- kernel's outward-normal sign, stated in the dialog.
- Display-only preview: picked faces orange, tangent-chain followers yellow (via set_face_colors; cleared on Apply/Clear/Done). The chain is OUR estimate shown to the user; OCCT decides what actually moves.
- Guards: exactly one solid required; zero distance refused; IsDone false / exception -> message, nothing changed; invalid result -> _heal_if_invalid, refuse if still invalid; non-positive volume refused.
- UNTESTED in the app (OCP not installable in the sandbox). Not done yet: live preview while dragging, per-face different distances, face-pick toggle-off, tutorial.
- Session 157 result (Doug, 2026-10-18): TESTED on the geneva wheel -- front face moved (thickened); one slot wall picked, the other 2 faces of the tangent chain turned yellow, Apply narrowed the slot; save/load session round-tripped the modified part. Worked first try.

### Session 157b -- Move Face on filleted / chamfered parts (Doug)
- Chamfered top edges, move front face +5 mm: WORKED -- chamfer faces extended to the offset face (as probe case D predicted); volume +224668 mm3.
- Fillets on every top-face edge, pick the top face: the tangent chain (preview, yellow) was the top face + all fillets + all walls tangent to them (incl. slot walls, round ends, outer arcs). Apply with 10 mm FAILED ("could not be turned into a solid"; no exception printed, i.e. the result had no shell).
- Interpretation (likely, not yet confirmed): because OCCT carries the offset across tangent faces, moving a filleted top face is not "raise the top" but "inflate the whole tangent skin by d"; 10 mm exceeds the slot half-width (and may exceed concave radii), so the offset collapses and OCCT returns something that isn't a closed shell. Retest with a small distance (0.5 mm) to confirm the "inflate the skin" behavior. face_offset.offset_faces now prints result type/solid/shell/face counts, and its message names "distance too large" as the usual cause.
- Design implication: the true CoCreate behavior for a face bounded by fillets (move the face, let the fillets re-form) is NOT what this kernel call does. Options for later: Defeaturing -> Move Face -> re-Fillet; or limit the offset to non-tangent boundaries and say so.

## Session 158 -- Move Face: offset runs in a worker process
- Doug: filleted geneva wheel, top face, 0.5 mm -> the whole app CRASHED with nothing in the terminal (a native fault inside BRepOffset_MakeOffset; the same pick at 10 mm merely failed). A native crash can't be caught in Python.
- Fix: `face_offset.offset_faces` now runs the OCCT call in a short-lived subprocess (`face_offset_worker.py`, started with `sys.executable -I`). The shape goes over as a BREP file, faces by index (the worker checks face count and the picked faces' areas match, so it offsets the right faces), the raw result comes back as BREP. Worker exit code != 0 -> "OpenCascade crashed on this offset (the application is fine ...)"; 120 s timeout; if the worker can't even start it falls back to in-process with a printed warning. The crash itself is NOT fixed -- it is contained.
- Costs ~1-2 s per Apply (process start + OCP import). A live preview will need a persistent worker (keep one process alive, restart if it dies).
- Root cause of the crash still unknown. To find it: `uv run python -X faulthandler kodacad.py` prints the Python stack at a native fault; or run the worker by hand on a saved BREP.

## Session 159 -- Move Face crash is NOT in the offset worker; instrumenting
- Doug retried filleted top face at 0.5 mm with the worker in place: the app still died. Terminal shows NO [MoveFace]/[face_offset] line at all (the worker-died message would have printed if the worker had crashed), so the fault is in the PARENT process, before or around the subprocess launch -- or in the preview step (tangent_chain / set_face_colors) -- not (only) in BRepOffset_MakeOffset.
- Added: `faulthandler.enable()` at the top of kodacad.py (prints the Python stack at a native fault) and in the worker; flushed breadcrumb prints at each stage (preview picked/chain size, Apply, writing shape, starting worker, worker exit code, offset returned).
- Next: Doug repeats the pick/Apply and sends the last lines + any "Fatal Python error" stack.

### Session 159b -- crash found: ShapeType() on a NULL shape
- faulthandler pinned it: `face_offset.py` line 255 (`result.ShapeType()` in my own diagnostic print) segfaulted. The worker had exited 0, i.e. the offset itself did NOT crash: OCCT reported IsDone() but returned a NULL shape on the filleted geneva wheel, and calling ShapeType() on a null TopoDS_Shape dereferences a null pointer. The very first crash (before the worker existed) was the same print. The earlier 10 mm "could not be turned into a solid" was the same null result reaching as_solid.
- Fixed: null checks in the worker (`null` flag in its JSON; null never written), in the in-process fallback, after Read_s (return value + IsNull), and before the print in offset_faces. New message NO_RESULT.
- The 157b explanation ("10 mm collapses the slots") is WEAKENED: 0.5 mm also returns null, and it cannot collapse the slots. OCCT's offset simply fails (silently) on this filleted wheel's tangent chain at any distance tried. Why is still unknown.
- Worker isolation stays (cheap insurance; needed for the future live preview).

### Session 159c -- decision: Move Face is for faces WITHOUT bounding blends
- Doug retested: filleted top face now fails cleanly (worker: IsDone() but NULL result -> NO_RESULT message, no crash, nothing changed).
- Decision (Doug): accept the limitation. Workflow for blended faces: Defeaturing removes the fillets/chamfer blends, Move Face, then re-fillet. Dialog text now says so. Non-tangent neighbours (chamfers) and tangent chains that OCCT can handle (slot walls + round end, hole walls) work.
- Next (agreed order): Doug tests more, then (1) visual feedback = live preview of the offset before Apply, (2) unpick-by-clicking-again (NOT built yet, nothing to test), then (3) tutorial + README + version bump (2.3.0 proposed).

## Session 160 -- Unpick (Ctrl+click) for Defeaturing and Move Face
- New `_FacePickMixin` in kodacad.py shared by both dialogs: plain click
  or box-select adds faces; **Ctrl+click on a picked face removes it**
  (a box-select reaches callbacks as N single picks, so a plain
  click-again toggle would misfire on overlapping boxes).
- Picked faces show orange (Defeaturing now too); Move Face adds yellow
  tangent followers. Redraw is deferred by a 60 ms single-shot timer so
  a box-select of N faces redraws once and never mid-selection-loop.
- `MainWindow.set_face_color_groups(uid, groups)`: replace all
  display-only colors and redraw once.
- Correction: the Clear Selection button and Ctrl+click hint were added to Move Face only. The matching edit to Defeaturing silently did not apply; Doug found Ctrl+click enough, so Defeaturing has no button (its unused `_on_clear` method is harmless).
- Untested (OCP not available in the sandbox); Doug to verify.

## Session 161 -- Move Face live preview (ghost)
- New `face_offset_server.py`: PERSISTENT worker process (OCP imported
  once). JSON lines over stdin/stdout; replies go to a private dup of the
  original stdout while C-level stdout is redirected to stderr, so OCCT
  chatter cannot corrupt the protocol. A native OCCT crash only kills it.
- New `offset_preview.py`: `OffsetServer`, a QProcess client. Fully
  asynchronous (GUI never blocks); restarts on the next request after a
  death; 90 s watchdog kills a runaway offset.
- `face_offset.py`: `finish_offset` (post-processing split out of
  `offset_faces`), `face_indices`, `face_areas`, `same_faces`.
- Move Face dialog: distance is now a QDoubleSpinBox (type, Up/Down keys
  or wheel; step 0.1 mm / 0.01 in / 0.001 ft); "Live preview" checkbox;
  350 ms debounce after typing/picking; newest request wins while one is
  in flight. The result is shown as a translucent cyan ghost AIS shape
  registered as never-pick (clicks pass through), with the volume change
  in the user's units. Apply reuses the preview's raw result when the
  picks, distance and shape are unchanged, else recomputes as before.
- Failures (null result, crash, collapse) show a message instead of a
  ghost and are not retried for the same picks+distance.
- Untested (no OCP/Qt in the sandbox).

## Session 162 -- Move Face: extrusion fallback; wheel diagnosis
- Doug's geneva wheel (31 faces, valid, max tol 1e-7) returns a NULL
  offset on its top face (planar, 25 edges: 16 cylinders + 9 planes, all
  C0 neighbours) at every distance, with every retry (3 tolerances, healed
  copy). Base plate offsets fine (0.01 s). Cause inside OCCT unknown.
  The wheel's neighbours are all vertical (cylinders with axis // normal,
  planes // normal) so the move is geometrically an extrusion.
- `face_offset.extrude_fallback`: for planar picks whose neighbours are
  all parallel to the normal, fuse (value>0) or cut (value<0) a prism of
  the face; UnifySameDomain; accepted ONLY if the volume changed by
  exactly area*value. Used by worker and server when OCCT gives nothing;
  both now `sys.path.insert` their own folder to import face_offset.
- Diagnostics: DIAG block + ~/kodacad_offset_input.brep on failure.
- Untested.

## Session 163 -- "Suspect faces" advice in Move Face
- Doug found the cause on the wheel: a leftover 2.7 mm chamfer (narrow
  vertical facet at one slot mouth). One such face anywhere makes OCCT's
  whole-part offset return nothing, for ANY picked face (the front face
  failed too). Removed with Defeaturing, the preview and Apply worked.
- `face_offset.narrow_faces`: faces whose 2*area/perimeter is under 1% of
  the part's bounding-box diagonal (6 narrowest).
- Move Face: when a preview or Apply fails, those faces are shown RED and
  the message names them: "a leftover chamfer or sliver can stop
  OpenCascade offsetting anything on this part. Remove them
  (Defeaturing) and try again." Stale reds are ignored once the shape
  changes. The pick mixin got an `_extra_groups` hook for this.
- Untested.

## Session 164 -- Rad read a HIDDEN workplane's circle
- Doug: measuring the r=20 slot-end edge of the geneva wheel with Rad
  sometimes returned 100. Cause: radMeasC tries the "engine path" first
  (nearest circle on the ACTIVE workplane, within a few pixels of the
  click projected onto that plane) and never checked whether the
  workplane was visible. wp3 (active, hidden) holds an r=100 circle that
  happened to project near the click.
- Fix (mainwindow.py): the three engine paths that use the active
  workplane for picking/hover -- radMeasC, the straight-line measure and
  its hover marker -- now treat the workplane as absent when its uid is
  in `hide_list`. distPtPt already did this via find_snap(hidden=...).
- Untested.

## Session 165 -- L-bracket tutorial part; fallback hardening
- Doug supplied L-brkt.stp (Elegoo Tumbller bracket): 30 faces (9 planes,
  15 cylinders, 6 cones), 3 mm sheet, sharp bend, R20 leg top, 13 mm slot
  with R6.5 ends, 6 countersunk + 4 base holes, R3 base corners.
- Step 1 (move the plain face of the leg +3 mm) failed in OCCT even
  though no cone touches that face; the fallback did not rescue it. After
  Doug deleted the countersinks (on the OPPOSITE face) the move worked:
  OCCT's offset can fail on the whole part because of features elsewhere
  (earlier: a 2.7 mm leftover chamfer). Cause of the fallback miss not yet
  seen in the terminal; it now also tries the opposite face direction when
  the volume check fails.
- Doug's insight: the countersinks reached the slot. Check from the STEP:
  countersink radius at the surface = 1.65 + 2 mm (45 deg) = 3.65 mm; the
  four holes nearest the slot ends are 10.11 mm from a slot-end centre
  (R6.5) => gap 3.61 mm, so each countersink clips the slot edge by
  ~0.04 mm. That leaves very short edges, which is plausibly what stopped
  OCCT's whole-part offset (cf. the wheel's chamfer).
- `narrow_faces` now also reports faces touching very short edges
  (< 0.5% of the bounding-box diagonal); message wording updated.

## Session 166 -- Fallback verified on the L-bracket; now tried FIRST
- With the updated server (Doug's copy had been stale) the extrusion
  fallback rescued the +3 mm move of the bracket's plain leg face (30
  faces, volume 8477.9 -> 12144.7, +3666.8 = area x 3), after five failed
  OCCT attempts. Apply reused the preview result.
- Planar faces whose neighbours are all parallel to the move now try the
  extrusion route FIRST (saves ~0.7 s of failed OCCT attempts in the
  preview and does not depend on OCCT's whole-part analysis); anything it
  declines goes to OCCT's offset as before.
- Short-edge limit for the red suspects raised to 2% of the diagonal.
- BUG found by the red suspects: the fallback's 0.001 mm start overlap
  split each crossed hole wall and left 0.001 mm rings (bracket: 30 -> 34
  faces after thickening the base). margin is now 0 (prism starts exactly
  on the face; Fuse/Cut handle coincident faces, UnifySameDomain merges
  the walls). Doug's bracket must be reloaded -- the slivers are in his
  edited copy.
- Slot narrowing (+1, +2) worked through OCCT's own offset on the bracket;
  widening (-1) returned NULL. Plausible: widening drives the slot ends
  deeper into the countersinks that already clip them (topology change).
  To be tested after the fix with -0.1/-0.5.

## Session 167 - Move Face: clipped warning text; slot widening fails even at -0.1
- Fresh L-bracket: slivers gone (smallest suspect now 0.838 mm, the 4 slot-end countersinks, red). Slot narrowing (+1) works via OCCT; widening fails at -0.1, -0.5, -1 (all 5 OCCT attempts NULL). So it is not the size of the widening.
- Hypothesis (untested): the countersink cones clip the slot-end cylinders; any change of the cylinder radius changes those cone/cylinder intersections and OCCT's offset returns nothing. Test: remove the 4 red countersinks (Defeaturing) and retry -0.5.
- Fix: dialog grew no taller for long warnings, so the suspect advice was clipped. Added `_fit_height` (grow-only) after preview/status text changes.
- Session 167 result: after Defeaturing removed the 4 red countersinks (faces 30 -> 26), slot widening -0.1 (volume -20.75 mm^3) and -0.5 both gave OCCT ghosts. Hypothesis confirmed: the countersink/slot clip was blocking the offset; the red suspect warning pointed at the right faces. Fit-height padding +24 px (last warning line was slightly clipped).

## Session 168 - tangent followers vanished after Defeaturing
- After the 4 countersinks were removed (Defeaturing), Move Face on a slot wall showed no yellow followers ("1 face(s) picked" only); before, "3 more face(s) will move with them". Cause: tangent_chain trusted BRep_Tool.Continuity, which Defeaturing's rebuilt edges no longer carry.
- Fix: when no stored continuity, `_geometric_tangent` compares oriented face normals at 3 points along the edge (cos >= 0.9998). Untested (no OCP in sandbox).
- Open: check the APPLIED result moved the round slot ends with the wall (OCCT decides that itself); preview volume -105.6 mm^3 at -0.5 looks like walls+ends. Planned: added (green) / removed (magenta) delta colouring in the ghost; red stays reserved for suspects.
- Session 168: face_offset._geometric_tangent rewritten (3D points projected onto each face; no pcurves); verified by Doug: slot loop gives 4 tangent edges, yellow followers show after Defeaturing.
- Session 168: Move Face live preview now also draws the DELTA: green = material added (result - part), magenta = removed (part - result), via BRepAlgoAPI_Cut with fuzzy 1e-5, shown in Graphic3d_ZLayerId_Topmost so a thin change inside the solid is visible; erased with the ghost. Untested. Red/orange/yellow stay reserved (suspect/picked/follower).
- Session 168: first delta preview drew whole-part green/magenta garbage on a +3 face move (booleans of result vs original, which share nearly all faces). Now tries 4 boolean settings (no fuzzy, 1e-5, 1e-4, glue shift) and accepts one only if vol(added)-vol(removed) == volume change; otherwise prints "[MoveFace] delta: booleans were inconsistent; not drawn" and shows only the cyan ghost. Untested.
- Session 168: delta preview by BOOLEANS FAILED on the L-bracket slot (-0.5): Cut(result, part) returned the whole result and Cut(part, result) 15642 mm^3 (> part 15585), with or without fuzzy/glue, after baking the part's non-identity location (translation -23.19, 23.64, 0) and with identical bboxes. Cause not found (shapes share almost every face). Replaced by `_new_edges_ais`: result edges with no match in the part (length + midpoint, 1e-3) drawn as heavy lines in Topmost z-layer, green if volume change >= 0 else magenta. Doug: "I like the way that looks"; 24 new edges of 148 for the slot; Apply reused the preview and gave volume -211.235. Booleans and diagnostic prints removed.
- Note: the earlier "-105.6 mm^3 at -0.5" was the wall alone (followers lost after Defeaturing); with followers (geometric tangency) the whole slot moves: -211.2.
- Session 168: change-outline now shows only the STRETCH between old and new position for straight edges. A new straight edge lying on an old straight edge (same line) is drawn only where the old edge doesn't cover it (edge got longer); an old straight edge lying on a new one is drawn only where the new edge doesn't cover it (edge got shorter). Arcs/circles and edges not on any old/new line are drawn whole. Doug disliked full-length perpendicular lines in s1a/s2a/s5preview. Untested.
- Tutorial decisions: step 4 uses the base's 4 holes; box select picks 6 faces because two holes are split into 2 cylinder faces at z=0 (one footnote only); the demo is Ctrl+click on one of the two plain holes (6 -> 5).
- Session 168: trimmed change-outline first did nothing: `BRepAdaptor_Curve` was given the generic TopoDS_Shape from `_explore` (needs `TopoDS.Edge_s`), the exception was swallowed, and all 56 unmatched edges fell through as "not a line" and were drawn whole. Cast fixed it (Doug: "much better"). Collinear tolerance loosened to 2e-3 mm / cos 1-1e-6 (part tolerance ~1.2e-4). Diagnostic edge counts removed; the one-time "straight-edge test failed" warning remains. Lesson: `_explore` returns TopoDS_Shape; cast before passing to adaptors.
- Written: move-face-README.md (7 steps). Pending: Doug's retakes (s1a, s2a, s5preview, step-4 s4a/s4b), README/main README update, version bump 2.2.0 -> 2.3.0.

## Open items for next session (from Doug, 2026-10-20 evening)
- Enter in the Move Face Distance field triggers Apply. Doug recalls other dialogs doing nothing on Enter. Decide ONE rule for all dialogs (survey every dialog first: which treat Enter as default button, which ignore it) and make them consistent.
- Update main README; bump version.py 2.2.0 -> 2.3.0.
- Tutorial confirmed by Doug: step 7 text right; box select works by dragging a rectangle (any direction); Move Face may stay open during Defeaturing, but needs Clear Selection afterwards to pick fresh faces on the changed part.
- Doug (2026-10-20 evening): KodaCAD box select has two modes told apart VERTICALLY: top-to-bottom = window (entirely inside), bottom-to-top = crossing (inside or touching). Tutorial step 5 and notes updated; my earlier "any direction" was wrong.

## Session 169 - Enter key in Defeaturing / Move Face
- Doug's survey: Pull (Linear/Angular) and Boolean use Done only, Enter does nothing; Workplane Set completes on Done or Enter; Defeaturing needs Apply (Enter ignored); Move Face applied on Enter.
- Cause: Qt default button. Move Face's Apply is the first button, so Enter in the Distance box pressed it; Defeaturing ignored Enter only because the keyboard focus is usually in the 3D view while picking. Not a coded difference.
- Decision (Doug): both dialogs treat Enter the same, i.e. Enter does NOT complete the operation. Done: setAutoDefault(False)/setDefault(False) on all buttons of both dialogs. Enter in the Distance box still updates the preview (keyboard tracking). Other dialogs untouched; a full look-and-feel unification is deferred.

## Session 170 - README and version 2.3.0
- version.py: APP_VERSION 2.3.0 with a release note (Move Face, suspect faces, unpick, Enter behavior, Rad hidden-workplane fix, new tutorial).
- README.md: Moving Faces added to the tutorial list and file structure (also lists face_offset*.py and offset_preview.py).
- README.md: added a "Dynamic modeling: change the part, not the history" section under the screenshot (Move Face + Defeaturing, working together) and a bullet in the intro list.

## Session 171 - Animate Mechanism (Geneva drive), first cut
- Doug: a QSlider that actuates a 4-slot Geneva mechanism (pin-wheel + geneva-wheel) through a full revolution, driven by a simple user-editable Python file; prefer OCCT functionality over our own code. theta = 0 means the pin is on the line of centres.
- Design: display-only. `mechanism_dialog.py` rotates each moving part's AIS_Shape with `AIS_InteractiveContext.SetLocation(ais, TopLoc_Location(gp_Trsf rotation about gp_Ax1))`; the XDE document and undo history are untouched; Done restores. Position's `set_component_location` was rejected (removes/re-adds the component, new uid, parse_doc, tree rebuild: far too heavy per tick).
- `mechanisms/geneva4.py` (user-editable): PARTS {tree name: role}, `setup(ctx)` returns shaft axes (centres from part bbox centres via ctx.center), `angles(theta)` returns degrees per role relative to the MODELLED pose (START = crank angle of the model as drawn, default 315 = -45, a guess). Engagement: wheel turns atan2(a sin t, C - a cos t) for |t| <= 90 - 180/N, held at +-180/N otherwise, +360/N per crank revolution; a = C sin(pi/N). Checked without OCP: continuous, monotone, 90 deg per revolution, +-45 at window ends, max wheel/crank speed ratio 2.414 at t=0.
- Menu: Utility -> Animate Mechanism... Not run (no OCP in sandbox). Things to check: part names in part_dict match the tree ('driver_1', 'pin_1', 'geneva-wheel_1'); the displayed AIS shapes are in world coordinates; rotation senses (CRANK_DIR/WHEEL_DIR) and START.
- Mechanism files are Python run in-process; deliberately kept out of .kcad sessions (a session never executes anything on load).
- Session 171 result (Doug): Animate Mechanism worked perfectly on the first click with the DEFAULT geneva4.py (START 315, CRANK_DIR +1, WHEEL_DIR -1, part names, bbox-centre axes all right). The only model fix needed was Defeaturing away the misplaced scallop cutout on the pin-wheel and recutting it centred on the pin (a flaw in the model, not the animation). Goes in the release AFTER 2.3.0 (2.3.0 is already pushed; no git tags have been made yet). Ideas: clearance check at the current angle (BRepAlgoAPI_Common volume / BRepExtrema_DistShapeShape), sweep of a full revolution listing contact angles, README section on mechanism files.

## Session 172 - Animate Mechanism: four-bar linkages, range, Trace
- Doug supplied scott-russell.stp: a PIN-JOINTED four-bar (no slider, so approximate straight line, not the textbook Scott Russell). Read from the STEP text (mm, from inches): ground pivots B (0,0) and A (60.325, 38.1); B-link 38.1 (1.5 in), A-link 27.94 (1.1 in), coupler holes at x = 0, 32.385 (1.275 in), 88.9 (3.5 in), y = 38.1; traced hole = far end of the C-link.
- Offline check (plain Python, no OCP): all link lengths/joints hold to 3e-14 mm over the range; A-link angle range is -45 (dead point: B-link and coupler collinear, exactly the stretched-out limit) to about +109; far hole x = 88.9 at 0, 88.14 at 20, 88.25 at 45 while y goes 38.1 -> 12.1 -> -12.0. Longest stretch within 0.5 mm of a straight line: A-link -7 to +42 deg, 57.4 mm; within 1 mm: -18 to +46.5, 74.9 mm; within 2 mm: -30.5 to +52.5, 94.5 mm.
- Mechanism file contract extended (geneva4.py unchanged and still works): `poses(theta)` -> {role: (angle_deg, (tx,ty,tz))} (rotate about the role's axis point, then translate: needed for a coupler that moves bodily); `RANGE` (slider range); `LOOP = "pingpong"`; `TRACE = {label: (role, (x,y,z))}`, `TRACE_STEP`. `ctx.holes(part, radius)` returns cylinder-face axis points (BRepAdaptor_Surface, GeomAbs_Cylinder) so the file reads pin positions off the model instead of hard-coding them.
- Dialog: Trace button sweeps RANGE, draws the path (orange) and the longest stretch within a tolerance of its chord (green, bold), reports slider angles, length, max deviation and end points. Pure-Python `trace_math.py` (longest_straight_section, path_stats) so it can be tested without OCP.
- New files: `mechanisms/scott_russell.py`, `trace_math.py`. Not run in the app (no OCP in sandbox).
- Session 172 result (Doug): the four-bar worked on the first run ("2 for 2"). Trace on the far hole: slider -6.9 to 42.1 deg, 57.3 mm, max deviation 0.494 mm within 0.5 mm (offline prediction -7 to 42, 57.4 mm). The long trace report was clipped at the bottom of the dialog; added grow-only `_fit_height` (same fix as Move Face).

## Hand-off (Doug away until November, 2026-10-23)
- Everything for Animate Mechanism is written up in MECHANISMS.md (put it in docs/): file format, ctx helpers, Trace, OCCT lessons, ideas not done.
- Uncommitted when Doug left (copy into the repo): mechanism_dialog.py, trace_math.py, mechanisms/scott_russell.py (+ the STEP), kodacad.py (the Utility -> Animate Mechanism... menu entry; already in 2.3.0? NO: added after 2.3.0), DEVELOPMENT_LOG.md, MECHANISMS.md.
- Not yet in version.py / README: Animate Mechanism and the face-outline trimming. Plan: a 2.4.0 entry (Animate Mechanism, Geneva and four-bar examples, Trace) plus a README line.
- Open ideas: save trace to workplane; tolerance table; keep-this-pose; more mechanism files (slider-crank, Chebyshev/Hoeken). Clearance check: not a priority.
- Doug has tagged v2.3.0.

## Session 173 - Feet and meters; workplane label size; crash log (Doug back from vacation, 2026-11-04)
- Doug returned from the Linn Cove viaduct trip and is modelling the viaduct and its construction derrick (a quarter-mile model). He listed three improvements and asked for them one at a time.
- Units: `MainWindow._unitDict` gained "m": 1000.0 (feet, 304.8, was already there but had no menu entry). Utility -> "set Units ->ft" / "->m" (`setUnits_ft`, `setUnits_m`); the Move Face spinner steps 0.001 for ft and m. Doug: feet worked, committed.
- Workplane label ('/w1', lower-left corner, drawn as stroke geometry in the plane): its height was `min(0.05 * pane_min, 12.0)`. The 12 mm cap made it vanish on huge workplanes. Cap removed: height = 5% of the border's short side at any scale.
- Crash log: Doug starts KodaCAD by double-clicking an icon, so a crash closes the terminal with it and the traceback is lost. `faulthandler.enable(file=...)` plus a `sys.excepthook` now write native-crash stacks and uncaught Python exceptions to `kodacad-crash.log` next to kodacad.py (appended; a start-up line each run). Tested outside KodaCAD with a deliberate exception and a deliberate segfault. Added to .gitignore.
- LESSON (mine): the first crash-log kodacad.py was built from `main` after I had switched away from the branch holding the units change, so the delivered file silently dropped the ft/m menu entries. Doug noticed the missing menu items. Fix: re-applied. Rule: before editing a file I have already changed, confirm the working copy still contains my earlier edits (grep for them), and after Doug commits, `git pull` before starting the next change.

## Session 174 - Box select of parts -> tree; move a group into an assembly
- Doug's crash (box-selecting the lower half of the boom after days in one session) could not be reproduced on a fresh load, and the terminal output was gone (hence the crash log above). Likely culprit found by reading the code: after a box select the viewport called the highlight-sync callback once PER SHAPE with no owning AIS object, and each call fell back to scanning every part's sub-shapes with TopExp_Explorer, then searched the whole tree. Cost grows with (selected shapes x parts x faces).
- Fix: a completed box select now makes one report (`call_box_callbacks(ais_list)`) to `MainWindow.onViewportBoxSelect`, which maps each AIS object to its uid through the owner tag (O(1)), walks the tree ONCE, and multi-selects the rows (expanding collapsed assemblies). `display.box_selecting` makes the single-pick sync stand aside during the per-shape loop (operation callbacks still get every shape). Tree -> viewport: `onTreeSelectionChanged` highlights all rows of a multi-selection (ClearSelected + AddOrRemoveSelected per object).
- Doug: with no operation active the selection mode already defaults to part, which is why the two-way highlight works. He made a new assembly, box-selected ~60 parts (the lower half of the boom), dragged one selected row into it and all moved: "Perfect!" The tree's existing drag-and-drop reparenting (`moveSelection` / `dm.reparent_component`) needed no change.
- Design note: selecting FIRST and acting second was kept over a "pick the target assembly first" mode. The tree already handles the move, and the active-assembly concept (Set Active) already exists.

## Session 175 - Group Set Color, group Delete, the pen
- Group color: right-clicking a row inside a multi-selection collapsed it to one row (`setCurrentItem`). `TreeView.contextMenu` now leaves a multi-selection alone when the row is already selected. `setPartColor` applies to every selected part (helper `_apply_color_to_parts`, refreshes each affected uid once so shared instances are right). Doug: changed the whole lower half of the boom.
- Group delete: `DocModel.delete_components(uids)`; `MainWindow._delete_selected`. Not a loop over `delete_component` because uids are `entry.serial` and the serials are reassigned by every `parse_doc()`: deleting one instance of a shared part can renumber the others, and a loop would re-parse the document once per part. The new routine resolves every uid to its component label first, `RemoveComponent`s them all, then removes a referred prototype (with orphaned descendants) only if `GetUsers_s == 0`, then parses once. Uids sharing one component label are removed once. One undo transaction; one confirmation; workplanes and the top-level root are skipped. If any selected part's entry is shared, survivors are redrawn (`redraw_all_survivors`), otherwise the fast path. Doug: 40 boom parts deleted with no surprises; Ctrl+Z restored them all. (CAD Assistant deleted the prototype along with the instance; KodaCAD only removes an orphaned prototype.)
- The pen (Doug: "fill the pen" with a selected part's color instead of guessing in the picker): there was no pen in the code. Added `penColor` and a status-bar swatch (`penLabel`, shows the hex value, text flips black/white by luminance), RMB "Take Color as Pen" (`takeColorAsPen`) and "Paint with Pen Color" (`paintWithPen`, acts on all selected parts). The pen is session-only. Doug: likes it. Not done: using the pen color for new empty parts (they still get DEFAULT_COLOR).
- Transparency for groups: Doug has no need; not done.
- Hand-off items from the 2.3.0 time resolved: Animate Mechanism, MECHANISMS.md and the Animate Mechanism menu entry are in the repo; the 2.4.0 entry and README sections are written (Session 176 below).

## Session 176 - Documentation for 2.4.0
- version.py: 2.4.0 release note (Animate Mechanism, group select/move/color/delete, the pen, ft/m units, label size, crash log); APP_VERSION 2.4.0.
- README.md: intro bullets; right-click list brought up to date (it was missing Copy Part, Set Color, Color Faces, the pen items); new subsections under the Assembly tree: Working on groups of parts, The pen, Units, Animate Mechanism (link to docs/MECHANISMS.md), If KodaCAD crashes; file structure lists mechanism_dialog.py, trace_math.py, mechanisms/ and docs/MECHANISMS.md.
- Open ideas: pen color for new empty parts; Transparent/Opaque and Rename-style actions for groups (not wanted); Animate Mechanism ideas in docs/MECHANISMS.md; a short tutorial for group select/move/delete/pen if wanted; undo coverage of Set Color to be checked (set_part_color is not inside an undo transaction in setPartColor).

## Session 177 - uids renumber when instances are shared: deleting the wrong instances (Doug, 2026-11-06)
- Report (as1-oc-214.stp, which has two l-bracket-assemblies; `l-bracket-assembly_2` is a shared instance of `_1`, so the three nut-bolt-assemblies under each are the same components): select `nut-bolt-assembly_1` in `l-bracket-assembly_1` and Delete. Expected: it disappears from BOTH brackets (they share one definition). Observed: the tree was right, but the viewport was wrong -- the left bracket still showed all three bolts and the right bracket lost two. Terminal: `[reconcile] 4 removed`.
- ROOT CAUSE: a uid is `entry.serial`, and `parse_doc()` issues the serials afresh, in tree order, on every parse. For an unshared item the uid never changes. For a component with several instances (here the bolt_1 / nut_3 rows under all six nut-bolt-assemblies share the same component labels, serials 0-5) deleting one instance renumbers the rest (0-3 afterwards). `_incremental_reconcile` diffed the uid sets, saw serials 4 and 5 vanish, erased THOSE (the right bracket's other two assemblies), and treated 0-3 as "unchanged" although they now meant different instances. The old docstring's claim that the survivor rule is "provably correct for delete" holds only when uids are stable; corrected in the docstring.
- FIX 1 (display): `MainWindow._delete_renumbers_uids(uids)` asks, before a delete, whether the deleted items or anything inside a deleted assembly have more than one instance; if so the reconcile uses `redraw_all_survivors`. Used by both the single delete and the group delete (the group delete's own version only looked at the selected rows, not at the contents of a selected assembly). Doug: with nothing hidden, the corresponding assembly in the other bracket is deleted, and Undo restores both.
- Second failure, found by Doug in the same test: first HIDE the corresponding nut-bolt-assembly in `l-bracket-assembly_2`, then delete -> the wrong assemblies went. `hide_list` holds uids, so after the renumbering the hidden entries pointed at different instances.
- FIX 2 (at the source, Doug: "fix this at a deeper level"): the stable identity of an instance is its PATH, the chain of component-label entries from the top down (two instances of one shared definition sit under different parent components, so their paths differ although their uids' entries match). `DocModel.parse_doc()` is now a wrapper around `_parse_doc_impl()`: it records `{uid: path}` before, re-parses, matches paths afterwards and calls registered listeners with `{old_uid: new_uid or None}` whenever any uid changed meaning (`register_uid_remap_listener`, `_uid_paths`). `MainWindow._on_uid_remap` carries `hide_list`, `transparency_dict`, `activePartUID` (and `activePart`) and `activeAsyUID` over to the same instances, dropping any whose instance is gone. Because it lives in `parse_doc()` it covers every caller: delete, undo/redo, reparent, Create Shared Instance, Position. The single delete now decides "was this the active part/assembly" BEFORE the delete, since afterwards the uids may have been renumbered. Checked offline on a model shaped like as1 (hide bracket 2's `_2`, delete `_1`: the hide stays on bracket 2's `_2` and its bolt and nut; the deleted instance maps to None), using the shipped `_uid_paths` code. Doug's three tests (nothing hidden; one hidden then delete; undo and show/hide afterwards) all passed.
- Known gaps, not fixed: (a) hide an instance, delete that same instance, Undo: it comes back visible (its hide entry was dropped when it was deleted); (b) the display-only face-color caches (`_display_prep_cache`, `_face_prep_map`) are keyed by uid and are not remapped -- they affect only illustrations; (c) no test yet for Create Shared Instance / reparent with hidden shared instances, though they now go through the same remapping.
- LESSON (mine, again): while syncing with the repo at the start of this session I ran `git stash; git pull; git stash drop`, which discarded my own uncommitted edit from the previous turn (Doug had the delivered file and had tested it, but had not committed it, so the repo did not). The failed patch assertion revealed it. Rules: before syncing, `git fetch` and look at what actually differs; never `stash drop` -- use `stash pop`, or copy only the files that changed upstream; and a patch whose `assert` fails is information, read it before re-trying.
- Principle worth keeping: a uid is a NAME ISSUED BY THE LAST PARSE, not an identity. State kept across a parse (hidden, active, transparency, selection) must be keyed by something stable, or carried across via the remap. A future improvement would be to key such state by path in the first place.
- Next: make Set Color undoable (`set_part_color` is not inside an undo transaction), including for a group; optional pen color for new empty parts.

## Session 178 - Set Color made undoable; recoloring no longer draws hidden parts (Doug, 2026-11-06)
- Goal (left over from Session 175): Ctrl+Z should undo Set Color / Paint with Pen Color. Doug decided the pen color will NOT be used for new empty parts; they keep DEFAULT_COLOR.
- Two changes were needed, not one:
  1. RECORD it: `_apply_color_to_parts` now wraps the `dm.set_part_color` calls in `undo_transaction(dm)`. A box-selected group is ONE transaction (one Ctrl+Z). Before, the color write was outside any OCAF command, so Undo skipped it. The redraw stays outside the transaction.
  2. SHOW it: `_refresh_after_history` only force-redraws survivors whose LOCATION changed or whose prototype shape was replaced; a color change alters neither, so the document would revert but the viewport would keep the old color. It now snapshots each part's color (`_color_key`: RGB rounded to 4 places) before `parse_doc()` and force-redraws survivors whose color differs afterwards (reason "color_differs (set color undo/redo)").
- How colors live (worth remembering): `parse_components` reads a part's color from the PROTOTYPE's shape (`get_part_display_color(color_tool, shape_tool, ref_label, ref_shape)`), so every instance of a shared part has one color in the document. `set_part_color` additionally paints the other instances' `part_dict` colors directly (matched by `ref_entry`) so the live session matches; the re-parse after Undo/Redo gets it from the document.
- Doug's tests on as1-oc-214.stp: single part, new part, pen on a new part, undo/redo and save/reload all passed at once. A box-selected group in l-bracket-assembly_1 failed: after Undo the group's parts reverted but the parts in l-bracket-assembly_2 stayed purple.
- Diagnosis: a temporary print in `_refresh_after_history` (old color -> new color per survivor, with counts and example names) showed that after the Undo the DOCUMENT was right for all 16 recolored parts (bolts blue, nuts red, brackets green) and all 16 had been flagged for redraw, so the undo itself was correct (my first suspicion, that the document still said purple, was wrong). Doug then noticed that `l-bracket-assembly_2` was HIDDEN in the tree: setting the color had drawn it anyway.
- ROOT CAUSE: `_apply_color_to_parts` redrew every affected uid, including hidden siblings (the Session 121 sibling refresh), putting visible purple objects on screen for parts that were supposed to be hidden. Undo's reconcile correctly skips hidden uids (`if uid in self.hide_list: continue`), so it never touched them; they only came right when Doug showed them in the tree (which redraws from the document). A pre-existing forward-direction bug, not caused by the undo work.
- FIX: the redraw loop in `_apply_color_to_parts` skips uids in `hide_list` (the new color is already in `part_dict` and the document and is used when the part is shown). Temporary diagnostic removed. Doug's four re-tests (_2 hidden, color _1; undo then show _2 = original; redo then show _2 = new color; everything shown, recolor a group, undo) all passed.
- LESSONS: (a) when a symptom has two plausible halves (document wrong vs display wrong), print before/after state for both rather than reasoning about it -- the print eliminated one half in a single run; (b) the user's observation of UI state (the tree showed _2 as hidden) was the decisive clue, not the code; (c) any code that draws parts directly must honor `hide_list` -- if hidden parts ever show up unexpectedly, look for a `draw_shape` call that doesn't check it (none other found).
- Open: README's pen paragraph does not yet say that Set Color / Paint with Pen Color can be undone (one step per group).

## Session 179 - Crane-model notes: working through Doug's list (2026-11-13)
Doug built the American S-20 crane and took twelve unordered notes. Agreed first batch, one commit each: #5 (click unhides), #1+#2 (workplane names/numbering), #9 (clip-plane gizmo), #7 (open-profile markers).

### #5 - A plain left-click on an assembly unhid its hidden children
- Cause: `treeViewItemClicked` is connected to `itemClicked`, which fires for a click ANYWHERE on the row, not only on the checkbox. It always pushed the clicked row's check state down to every child. An assembly with some hidden children still shows CHECKED (an ancestor is checked if ANY child is, `_correct_ancestor_checkboxes`), so a label click re-checked every child. Doug sometimes left-clicks before right-clicking, which is how it showed up.
- Fix: the row's own state equals the one its children imply (checked if any child checked, else unchecked) unless the checkbox was just toggled. Propagate to children only when it differs. Checked with stand-in items: label clicks on mixed / all-shown / all-hidden assemblies no longer propagate; checkbox toggles still hide-all / show-all; part rows unaffected.

### #1 and #2 - Workplane names that stick; numbering that follows what exists
- #1 cause: `editName` set the new text on the tree row and then called `dm.change_label_name(uid, ...)`, which only knows document labels, so for a workplane (uid 'wp3') it did nothing; `build_tree()` then rebuilt the row from the uid. A workplane name lived nowhere.
- #1 fix: `MainWindow.wp_names` {uid: name} for workplanes AND workplane sets. Tree rows are made by one helper (`_wp_tree_item`) as [name, uid] (column 1, the uid, is what all other code reads; the tooltip shows the uid when a name is shown). RMB Rename works on workplanes and sets (an empty name goes back to the uid); deleting a workplane or set drops its name. Names are saved in the .kcad (`wp_names` in wp_io.collect_wp_state, restored in restore_wp_state; files without it load fine).
- #2 cause: the next-number counters (`_wpNmbr`, `_wpSetNmbr`) only ever went up and were saved as-is.
- #2 fix: `_renumber_wp_counters()` sets each counter to (highest number in use) + 1. Called after a workplane / set is deleted, when saving, and when loading, so older .kcad files with a stale high-water mark are corrected on load too. (Deleting the highest-numbered workplane lets its number be reused by the next new one; nothing else keeps that uid: its AIS registry entry, hide-list entry, set membership and name are all removed on delete.)
- Not done: the '/wp3' label drawn in the viewport at the workplane's lower-left corner still shows the uid, not the name. It is stroke geometry from a small glyph table that only has '/', 'w', 'p' and digits; showing names there needs a larger stroke font.

### #9 - The clipping-plane gizmo should appear among the displayed parts
- Doug: working on the bottom of the crane with the upper part hidden, he had to zoom way out to find the gizmo for adjusting the clipping plane.
- Two causes: (1) `_scene_bbox_center()` (where a clip plane is first placed, and where its gizmo is drawn) looped over ALL of `win.ais_shape_dict`, which also holds the AIS objects of parts that are only HIDDEN (hiding erases them from the viewer but keeps them in the dict), so the 'scene center' was the middle of the whole crane; (2) once an axis had been used, `_get_plane_geom()` restored its remembered plane exactly, wherever it had been left.
- Fix (kodacad.py): `_visible_bbox()` skips uids in `hide_list` and is used by `_scene_bbox_center()`. `_get_plane_geom()` now checks a remembered plane against the visible box with the pure-geometry helper `_recenter_plane_origin()`: a clip plane is infinite, so the point the gizmo is drawn at can be slid along the plane to the middle of what is visible WITHOUT changing the cut (same normal, same offset); if the plane misses the visible parts altogether, the remembered plane is dropped and a fresh one is made at the visible center. Checked offline with crane-like numbers (gizmo high up on a still-valid plane -> moved down to the middle, cut unchanged; plane at 30 m with only the bottom 8 m visible -> stale, recentered; 45-degree planes near/far).
- Caveat: a plane that has been dragged beyond the visible parts is reset to the center the next time any axis is toggled (the planes are rebuilt together). Unchecking Dir was always the way to switch a cut off.

### #7 (open profile) - Mark where an open profile is open
- Doug: when Pull/Mill fails because the profile is open, there was only a text message; finding the gap meant hunting through the sketch.
- `WorkPlane._chain_profile_loops()` already detected the open chain. It now also records `self.open_ends`: the endpoints nothing else touches, found by `_dangling_endpoints()` (every endpoint of a closed profile is shared by exactly two edge ends, so a point with an ODD count is where a chain stops; closed single edges such as circles are skipped). The error message now says how many unconnected ends are marked.
- `MainWindow.show_open_ends(wp)` / `clear_open_ends()` draw them as red circled-X `AIS_Point` markers (never-pick, so they can't be selected). Both Pull and Mill/Pull call show on a 'Profile problem' result, clear at the start of the next Done, and clear when the dialog closes (`done()` override, which also covers Esc and the X button).
- Checked offline with stand-in points: closed square -> 0 ends; square with a gap -> the 2 gap ends; circle + open 'L' -> the L's 2 ends only.
- Not covered: two ends that nearly touch (more than 1e-5 apart) show as two markers, which is what you want to see for a near-miss.

### Boolean: pick the tools, keep or consume - and a minimalist dialog theme
- Doug's note: the Boolean dialog's donor combo listed every part (unusable on the crane), and there was no way to keep the tool. Model: the Creo E/D Unite dialog - small, upper-left of the viewport, Blank pre-filled with the active part, Tools yellow until picked, a Keep Tool check box. Doug also wants the information our dialogs carry moved out of the way, and a uniform 'minimalist' look for the other dialogs.
- New `dialog_style.py` (shared, Qt styling only): `apply_minimal()` (compact stylesheet, small Tool-window frame), `place_top_left()` (viewport's upper-left corner), `icon_bar()` (green check = Done, red cross = Cancel, ? = details), `row_label()`, `set_awaiting()` (the yellow 'pick now' field) and `InfoWindow` (a floating details window the ? button toggles; it opens beside the main window when the screen has room, else over the viewport's lower-right corner, and can then be dragged).
- `boolean_dialog.py` rewritten on it: modeless; Blank = active part (re-read when the dialog is activated); Tools = the tree's selection, watched through `itemSelectionChanged` (viewport box-select already mirrors into the tree, so both ways of picking work; an assembly row picks all its parts; the blank and its shared instances are excluded); several tools allowed (fused/cut one after another, all computed BEFORE the document is touched); Operation combo (Fuse/Subtract); Keep Tool (default OFF = the old consuming behaviour) and Merge Seams. Done = one undo step; with Keep Tool off the tools go via `dm.delete_components()` and, when that can renumber survivors, `_incremental_reconcile(redraw_all_survivors=...)` - the same rule `_delete_selected` follows. The explanatory text (what the operation does, full tool paths) moved to the info window.
- Untested (needs OCP/Qt). Rollout idea: convert Pull, Mill/Pull, Defeaturing, Move Face etc. one at a time with the same three calls (`apply_minimal`, `place_top_left`, `icon_bar`) plus an info window for their long labels.

### Dialog roll-out, step 2: Color Faces in the minimal style
- Doug's comparison table (Creo E/D vs. our old and new dialogs) is the guide; Color Faces is next because it is complete, not a proof of concept. Presentation only - the face-pick, undo-re-arm and apply logic are untouched.
- Layout: check / cross / ? bar on top; rows Part (read-only, tooltip = full path), Faces (yellow until some are picked, then '3 selected') and Color (a swatch button); two small buttons (Clear Picks, Clear Colors); a one-line status. The check mark APPLIES and the dialog stays open, as the old Apply did (more faces can follow); the cross closes. The old explanatory text, the 'display only, not saved to STEP' caveat and the full part path moved to the '?' info window. Placed at the viewport's upper-left like Boolean.
- `dialog_style.py` grew one rule, for flat `QPushButton`s (the first conversion that needed plain buttons).
- Untested (needs Qt/OCP).

### Color Faces works on ANY displayed part; opening it no longer makes a part active
- Doug: the right-click on a part both launched the dialog and made that part active - the only place where a part became active as a SIDE EFFECT (activeness should only ever be set deliberately) - and face colors were limited to that part. Face colors are display-only, so the 'only the active part is modified' policy does not apply (same reasoning as group Set Color).
- `MainWindow.colorFaces()` just opens the dialog (no `setClickedActive()`, no 'set a part active first').
- `FaceColorDialog.faces` is now `{uid: [faces]}`. `_owner_uid()` finds each picked face's part: a single click reports the AIS object it hit (`win._uid_for_ais`, exact, shared-instance safe) and the face is verified against that part's cached display shape; a box-select reports none, so every SHOWN part (not in `hide_list`) is searched, with each part's face list cached on the dialog (re-listed only when its display shape changes). Apply makes one `set_face_colors()` call (one redraw) per part. The Part row became 'Parts' ('3 parts'; tooltip and info window list them with face counts). Clear Colors now clears face colors on EVERY part (Doug: 'it ought to clear all face colors').
- Not changed: face colors are still keyed by uid (the known 'face-color caches are not remapped after a uid renumber' gap; a stale entry is discarded because it is compared with the part's current display shape).
- Doug's observation, recorded: an active part can only be cleared by re-parenting it or by setting another part active.

### Known limitation (not pursued): box-select ignores occlusion
- Doug's test (Color Faces, Nov 16): box-selecting the end of the rod and a nut, drawn top-left to bottom-right, selected 9 faces on 2 parts (all of the nut's faces and the rod's end face), though only about 3 were visible. OCCT's rectangle selection picks every face inside the FRUSTUM swept by the rectangle; unlike a single click, it does no depth test, so faces hidden behind others (or on the far side of the same part) are included. Part-mode box select is unaffected (it selects whole parts). The same applies to every face/edge/vertex box-select in any tool.
- Possible fixes if it is ever wanted: (1) back-face culling (cheap; removes far sides of convex shapes only); (2) true visibility - for each candidate face, probe-pick at a projected sample point and keep the face only if it is the one detected (matches the screen; one pick per face; slivers may be missed), done once in koda_viewport's box branch for face/edge/vertex modes; (3) the same plus a modifier key to select through. Doug's decision: not pursued for now (Color Faces users can click faces instead).

### Dialog roll-out, step 3: Pull in the minimal style
- Doug's decisions: Pull closes after Done (as before); no Keep WP / Keep Prof boxes (the workplane and profile are ALWAYS kept - deleting them later is one click); the Angular axis is always in the profile's workplane, so a plain two-point pick (tail, head) is enough and no 'align gizmo to the active workplane' step is bundled in.
- Presentation only; the pull/revolve, boolean, open-profile marker and undo logic are untouched. Layout follows Creo's Pull: check / cross / ? bar; rows Part, Workplane (read-only; the workplane's NAME if it has one, uid in the tooltip), Operation; Linear/Angular radios on one row; then the part that swaps with the mode - Linear: Direction + Distance, Angular: Axis (read-only field: '' / 'pick point 1' / 'pick point 2' / 'defined', beside a Pick button) + Angle. Required values are yellow until valid (Distance and Angle: a positive number; Axis: both points picked; Part / Workplane yellow when there is no active one). The old descriptive text (what Linear/Angular do, the right-hand rule, why Angular has no Direction, the full part path) is in the '?' info window, which tracks the current mode and operation.
- Small additions: Enter in the Distance or Angle field presses Done (the Pick button is no longer an auto-default button, so Enter can't trigger it); closing the dialog now also stops a half-finished axis pick (callback + hover preview) and closes the info window.
- The Axis row is deliberately local to pull_dialog.py for now. If Position's rotation (or the 3D arrays) need the same two-point axis row, extract it into dialog_style.py then, with its second consumer in hand.
- Noted for the Position conversion: Doug saw that, in Position, switching the method (Dynamic / Mate Align / 2 Points) does not always switch the lower part of the dialog at once (Dynamic's nudge section stays visible), and that the Constraints section shows even in Dynamic.
- Untested (needs Qt/OCP).

### Dialog roll-out, step 4: Defeaturing in the minimal style
- Presentation only (the face picking, the three methods and `_defeaturing_execute` are untouched). Layout: check / cross / ? bar; rows Part (read-only; full path in the tooltip), Method (combo) and Faces (yellow until some are picked, then '3 selected'); a one-line status that shows the method's hint until a face is picked, then any message. The check mark APPLIES and the dialog stays open (as the old Apply button did, for taking a part down feature by feature); the cross is the old Done and ends the session. The check is disabled until a face is picked. The method text, the pick instructions (box-select adds faces, Ctrl+click removes one, picks are orange, each Apply is one undo step) and the full part path live in the '?' info window.
- Placed in the viewport's upper-left; the info window closes with the dialog.
- The shared `_FacePickMixin` was not touched, so Move Face is unaffected and is the next conversion.
- The old explicit 'Enter must not press a button' guard became unnecessary: the icon buttons are QToolButtons, which are never default buttons.
- kodacad.py now imports dialog_style and QGridLayout.
- Untested (needs Qt/OCP).

### The RPN calculator can fill a dialog's numeric field
- Doug: in the early 2D tools the calculator could send a value to the status-bar line edit; dialogs with numeric fields (Pull) should receive calculator values too. Until now the X/Y/Z/T buttons called `MainWindow.valueFromCalc()`, which only pushed the value on `lineEditStack` and fired the active operation's callback with an empty list ('Enter pressed') - a dialog's own QLineEdit never saw it.
- `dialog_style.accept_calc_value(win, edit)` installs a small focus watcher: the field becomes `win._calc_target` (a weakref) when it gets keyboard focus. The status-bar line edit is registered with `claim=False`, so focusing IT clears the target and the 2D tools work exactly as before: whichever input was focused last wins. (Clicking a calculator button does not take focus away from the dialog's own window, so the dialog's last-focused field is still known.)
- `valueFromCalc()`: if the target is visible, enabled and editable, the value goes into it (formatted by `rpnCalculator.fmt`, which also tidies float noise), the dialog is activated with the field focused (so Enter, which presses Done in Pull, can follow) and a status-bar note says so. A field on the inactive page of a stacked widget is not visible, so it is skipped; a dead field is dropped. In every other case the old path runs unchanged.
- Opted in so far: Pull's Distance and Angle. Units: the raw number is inserted, read in the current display units, like the 2D tools' values. Each later dialog opts in with one line per numeric field.
- Untested (needs Qt).

### Dialog roll-out, step 5: Move Face in the minimal style
- Presentation only: the face picking, the offset server, the ghost / delta preview, the red suspect faces and the Apply logic are untouched.
- Layout: check / cross / ? bar; rows Part (read-only), Faces (yellow until picked, then 'n selected') and Distance (the spin box, so Up/Down and the wheel still work, with the unit label beside it); a 'Live Preview' check box and a 'Clear Picks' button on one row; two status lines. The check mark APPLIES and the dialog stays open (as before); the cross is the old Done.
- Doug's requirement: the dialog must NOT grow when a long warning appears. The old word-wrapped labels (and `_fit_height`, now removed) are replaced by single ELIDED lines (`_set_line`, size policy Ignored, full text in the tooltip). The complete status, the preview text, the instructions (orange / yellow / red, Ctrl+click to unpick, not for fillet-bounded faces) and the long suspect-face advice live in the '?' info window; when advice exists the status line says 'Suspect faces are shown red -- see ? for advice.' The advice clears after a successful Apply and after undo/redo.
- Distance is a plain QLineEdit with a QDoubleValidator (like Pull's fields), NOT a spin box. Doug does not use the spin arrows, and the first two attempts to let the RPN calculator fill the spin box's internal line edit did not work (first a dead weakref - the watcher now keeps the wrapper alive - and then still nothing). As a line edit it takes `accept_calc_value` like Pull's fields and gets the yellow 'needs a value' cue (yellow until a non-zero number is typed). `_dist_value()` reads it (0.0 for blank or partial input such as '-' or '3.'); text changes schedule the live preview as the spin box's valueChanged did. Up/Down / wheel stepping is gone.
- `dialog_style.py`: the focus watcher keeps the field's Python wrapper alive (a latent weakref hazard for any field nobody else holds); no spin-box styling rules.
- Untested (needs Qt/OCP).

### To chase: Move Face fails on the slot in the big L-bracket of as1-oc-214
- Doug (Nov 16): Move Face of the slot wall of `l-bracket_1` (in `l-bracket-assembly_2` of as1-oc-214.stp) +1 mm fails: preview 'OpenCascade cannot build this offset (try another distance, or remove fillets first)', Apply moves nothing. The SAME failure with the old (pre-minimal) dialog, so it is not a regression from the dialog conversion. The L-bracket from the Move Face tutorial moves its slot face fine, so something about THIS slot (or this part's shape) is peculiar.
- Terminal facts: 1 picked face = a plane with 1 wire / 4 edges; neighbours: a cylinder across a G1 edge (x2, the slot's round ends - 3 faces follow, shown yellow) and a plane across a C0 edge (x2, the part's top/bottom faces). Every attempt returns NULL: tol 0.0001, 0.001, 1e-5 and the healed retries; 'extrusion: no (not extrusion-compatible)'. The server saves the input to ~/kodacad_offset_input.brep.
- Ideas to try (not yet done): run `probe_offset_faces.py` / the offset server directly on that saved brep and compare with the tutorial bracket; look at the part's validity (BRepCheck) and tolerances, since it came from a STEP file; check whether the slot's edges/faces are slightly off-tangent or the plane/cylinder are not exactly G1 (OCCT's offset is sensitive to that); check whether the 'narrow face' (red) test or a leftover sliver near the slot is involved; try Defeaturing the slot's neighbours or re-creating the slot.

### Position, stage A: a sticky gizmo frame (first of four steps)
- Doug's workflow: create a workplane, anchor the transform gizmo to it ('Align Gizmo to Active Workplane'), type a rotation, Nudge - repeat. Two annoyances: after each move the gizmo jumped back to its default place (`_reattach_manipulator()` re-attaches at the part's default center/orientation, and the alignment was a one-shot `reposition_manipulator()`), and the translation nudge (dX/dY/dZ) was in WORLD axes while the rotation nudge already turned about the gizmo's own axes.
- Plan agreed with Doug (each its own commit): A sticky frame (this); B a Frame row (World / Active Workplane) replacing the Align button; C the minimal-style conversion (new layout built beside the old one behind a temporary switch, so it can be A/B tested); D picked frames (cylinder / circular face / edge), a 'New Workplane' button and a Position menu entry. The Frame concept is the 'axis source' the 3D arrays will reuse. Doug expects the gizmo to be used mainly for ROTATION (2 Points covers pure translations).
- A: `PositionDialog._frame` = (origin, W, U), a snapshot of the workplane taken when the user clicks Align. `_reattach_manipulator()` re-applies it after every re-attach (after a drag, a Nudge, Back), so the gizmo stays on the workplane. Clicking Dynamic again clears it (default gizmo). While a frame is set the Nudge labels read dU/dV/dW and rU/rV/rW, and the TRANSLATION nudge runs along the gizmo's own axes. With no frame set, translation stays in world axes exactly as before (the unaligned gizmo's orientation was never verified to be world-aligned, so that case is deliberately unchanged).
- Untested (needs Qt/OCP). Ideas not yet done: show the frame's workplane name; a 'keep values' option to repeat a nudge.

### Position, stage B: a Frame row replaces the 'Align Gizmo' button
- The workplane method is now a visible, deliberate choice instead of a button buried in the Dynamic section: at the top of the Nudge box, `Frame: [World | Active Workplane]` plus the NAME of the workplane the frame was taken from (shown bold; the active workplane may change afterwards, the frame is a snapshot).
- Revised after Doug's first test (Nov 17): the Frame choice is two RADIO BUTTONS (World / Active Workplane), not a combo box - in this unstyled dialog the combo's text did not draw until the window lost focus (cause not established; the radio buttons used by the Methods box draw fine). `clicked` is used so re-clicking Active Workplane re-reads the current active workplane. Below, 'combo' means this Frame choice.
- Choosing Active Workplane places the gizmo on the workplane's origin and U/V/W at once (no extra button) and it stays there (stage A); choosing World returns the gizmo to its default place. The combo uses `activated`, so choosing the SAME entry again re-reads the CURRENT active workplane (the way to pick up a different workplane). No active workplane: the combo falls back to World with a status message.
- Behaviour change from stage A: (re)starting Dynamic (e.g. after a Mate Align) no longer resets the frame; it re-applies what the Frame row says (World, or a fresh snapshot of the current active workplane). The button `_align_wp_btn` and `_align_manipulator_to_wp()` are gone (replaced by `_read_active_wp_frame()` and `_on_frame_chosen()`).
- Untested (needs Qt/OCP). Next: stage C, the minimal-style layout built beside the old one behind a temporary switch.

### Position, stage C: minimal-style layout with one stacked page per method
- Presentation only: every positioning routine (Mate/Align steps, axis pin/full, 2 Points, Reverse, Back, Frame, the undo transaction) is untouched.
- New layout: check / cross / ? bar; a read-only Object row (the full breadcrumb path); the Methods as three radios (Dynamic | Mate Align | 2 Points); then a `QStackedWidget` with ONE PAGE PER METHOD - Dynamic (Frame radios + the workplane name, dX/dY/dZ and rX/rY/rZ fields, Apply Nudge, Re-Apply), Mate Align (Mate / Align / Align Axis radios + Reverse), 2 Points (a one-line hint) - and a fourth, empty 'Choose a method above' page shown when the dialog opens. Back is always visible at the bottom. The old Constraints box (which used to sit under Dynamic and 2 Points too) and the Done button are gone from the new layout.
- Why a stack: a method switch selects exactly one page (`_show_page`), replacing the scattered `_nudge_box.setVisible(...)` calls (now `_nudge_visible()`, a no-op in the new layout), and the stack is as tall as its tallest page, so the dialog keeps one size whatever the method (the Creo dialog does the same).
- The cross does what the window's X does: `closeEvent` commits the moves already made (Doug: 'if I decide to cancel I just click the X'). The '?' window holds the long text (object path, what each method / constraint / Frame choice does).
- Re-Apply (Doug): remembers the six field texts of the last successful nudge and applies them again with one click (fields are put back, then `_apply_nudge()` runs); its tooltip lists the values. In a workplane frame this repeats the same rotation about the workplane's axis. Texts are kept in display units, so a unit change between the two clicks would change the distance (rotation unaffected).
- The six nudge fields take calculator values (click the field first).
- Choosing the 'Mate Align' method radio from another method is a clean slate (gizmo detached, callback cleared, DOF count reset); the constraint radios start the picking as before. In-dialog status line NOT added: messages still go to the main window's status bar, as in the old dialog.
- The old layout is kept behind `KODACAD_OLD_POSITION_UI=1` for A/B testing and will be deleted in a follow-up commit. `_nudge_box`, `_build_ui_old` and the `_nudge_visible` shim go with it.
- Offline checks: both layouts construct and the Re-Apply path runs with Qt/OCP stubbed; undefined-name scan clean. Untested with real Qt/OCP.

### Position: old layout removed
- Stage C passed Doug's tests (Nov 17), so the old layout is gone: `_build_ui_old`, the Nudge group box, the `_nudge_visible` shim, the `KODACAD_OLD_POSITION_UI` switch and the `QGroupBox` import. `_build_ui` is now the stacked-page layout directly; the module docstring describes it. Positioning logic untouched.
- Untested with real Qt (offline smoke test only).

### View Cube: turn the view only (no Fit All); RMB menu 'Fit'
- Doug: a cube click should show the view from that direction and nothing more (an RMB click already does Fit All), and the RMB menu entry should be 'Fit', not 'Draw > Fit'.
- Cause: `AIS_ViewCube`'s automatic click animation ends in `viewFitAll()` (a protected virtual). `SetFitSelected(False/True)` only chooses 'whole scene' vs 'selection', it cannot turn the fit off.
- Change (`koda_viewport.py`): `vc.SetAutoStartAnimation(False)` (documented as 'the application can act manually based on picking results'). `mouseReleaseEvent` reads the detected owner under the cursor BEFORE the release goes to the view controller (`_detected_cube_owner()`: the detected owner that has `MainOrientation()`), and on a click (not a drag) `_view_cube_click()` does `view.SetProj(owner.MainOrientation())` + `Redraw()`. SetProj changes the direction only; scale and center are untouched. Z is up for the new direction. If anything fails, it prints a message and switches the cube's own animation back on.
- Side effects: the 0.5 s animated swing is gone (the view turns at once), and sides, edges and corners all go through `MainOrientation()`.
- `kodacad.py`: the 'Draw' submenu is gone; `popMenu.addAction("Fit", win.fitAll)`.
- Untested (needs Qt/OCP). Assumptions to verify: the detected owner is still available at mouse release; `MainOrientation()` is exposed in OCP; clicking the cube no longer leaves it highlighted or selected.

### Shell dialog (minimal style)
- Shell had no dialog: pick faces, then type the thickness in the status-bar line and press Enter. Now a `ShellDialog` (kodacad.py, next to Defeaturing / Move Face, built on `_FacePickMixin`): Part (read-only), Faces (`n selected`, yellow when none, Clear button; Ctrl+click removes a face, box-select adds), Thickness (a plain QLineEdit with a validator, in display units, calculator target, yellow until it is > 0), Wall = Inward / Outward radios, status line, check / cross / ? bar. The check mark applies and the dialog stays open (each Apply is one undo step); the cross ends the session - the same convention as Defeaturing.
- Inward is what the old tool did (`MakeThickSolidByJoin` with a NEGATIVE offset: the outside stays, the wall is cut into the inside). Outward is the same call with a POSITIVE offset: the original surface becomes the inside of the wall and the part grows by the thickness (100 mm cube, 5 mm walls: inward = 100 outside / 90 inside; outward = 110 / 100). Doug had never used outward but it is a sign flip.
- A failed shell no longer ends the tool: picks, thickness and direction are kept and the status line says what to try (the cause is printed to the terminal). New helper `_shell_make(workPart, faces, offset)` raises on failure (`IsDone()` is checked explicitly).
- Face handling is the old code's, now shared with Defeaturing: `_defeaturing_workpart` + `_defeaturing_map_picked_faces` (picked NurbsConverted surrogate faces -> analytic faces, Session 91); `_commit_shape` writes the result as one undo step.
- Removed: `shell()` and `shellC()` (the status-bar tool); the menu item is now 'Shell...'. Comments elsewhere that mention shell() are historical.
- Not included (by design): a live preview (a shell on a complex part can take seconds), Creo's Keep Blend / Suppress Features.
- Offline checks: undefined-name scan clean; the apply logic run with the Qt/OCP names stubbed (inward gives offset = -t * unitscale, outward +t, success clears the picks, a failure keeps them). Untested with real Qt/OCP.

## Session 180

### Arrays (#6): design decisions (Doug)
- 3D linear and angular arrays of parts / assemblies, as a dialog launched from the tree's RMB menu ('Create Array...', next to Create Shared Instance and Copy Part): the array source is the clicked component, and an array changes the assembly structure (Create/Modify is for solid-modelling operations on the active part).
- Layout like Position: Linear | Angular radios on top, a common block (Source, Copy | Share, Number) and a stacked lower page per type (Linear: Direction + Offset; Angular: Axis + Angle, with a 'full circle' tick = 360 / Number). 'Angular', not Creo's 'Radial'. Creo's Basename / Owner / One Level / Keep Attr are dropped: new instances go under the SAME parent as the source and are named by `next_sibling_name`.
- Number = the TOTAL including the original (6 angular parts 60 degrees apart = Number 6).
- Share (default) = more instances of one prototype (`create_shared_instance`, parts and assemblies). Copy = independent parts (`copy_part`, SIMPLE PARTS ONLY): the Copy radio is greyed out for an assembly source (a deep, independent copy is a bigger job, left out on purpose). Doug's use: a crane wheel, a hub-to-rim 'spoke + diagonal' A-frame sub-assembly (parts kept unfused, since a fuse cannot be undone in a later session), arrayed around the hub.
- Direction / axis come from the same Frame choices as Position (World | Workplane | Pick).
- Ghost preview of the instances: wanted, but a later commit; each commit stays small. Order: (1) extract the Frame row (this entry), (2) Linear, (3) Angular, then preview.

### Frame row extracted into frame_chooser.py (no behaviour change)
- The World | Workplane | Pick row and its state moved out of `position_dialog.py` into `frame_chooser.FrameChooser` (a QObject owning the three radios, `frame` = (origin, w, u) or None for World, `name`, `picking`), so the array dialogs can use it as their axis source. `frame_triad(frame)` / `FrameChooser.triad()` return (origin, u, v, w) as xyz tuples (World = origin 0 and X / Y / Z; V = W x U), which is what an array needs (direction = U, V or W; axis = U, V or W through the origin).
- What a frame DOES stays with the dialog, through three hooks: `on_changed` (Position: re-attach the gizmo on the frame and relabel the Nudge fields - its old status messages are kept), `on_pick_started` (Position: detach the gizmo while picking, the fix for 'picks need 2+ tries'), `guard` (Position: the row only works with the gizmo attached). An array passes none of the gizmo hooks.
- Position: `_frame` is now a read-only property onto the chooser; `_read_active_wp_frame`, `_on_frame_chosen`, `_start_frame_picking`, `_frame_pick_callback` and the radios moved out; `_start_dynamic_mode` calls `restart()` (World = default, Workplane = a fresh snapshot, Pick = the earlier pick is kept); its status text on a frame change now says the rotation fields turn about the frame's own axes (the old text named rW).
- Offline checks: `frame_triad` (World, a general frame, W = X / U = Y gives V = Z); the chooser's flows with Qt / OCP stubbed (pick, pick then World cancelling it, Workplane with and without an active workplane, Pick kept on restart, guard refusal); Position builds, changes frame, restarts Dynamic. Untested with real Qt / OCP.

### Array step 2: Create Array dialog, Linear (RMB in the tree)
- Tree RMB menu: 'Create Array...' (after Copy Part) -> `MainWindow.createArray` -> `array_dialog.show_array_dialog(win, dm, uid)`; the clicked component is the source (the root and non-components are refused with a status message).
- `array_dialog.ArrayDialog` (minimal style): check / cross / ? bar; Linear | Angular radios (Angular greyed out - step 3); Source (read-only; the tooltip has the full path); Copy | Share radios (Share default; Copy greyed out for an assembly source - `copy_part`'s limit); Number (QIntValidator 2..999, default 3, = TOTAL incl. the original); a QStackedWidget with one page per type - the Linear page has the shared `FrameChooser` row (World | Workplane | Pick), the frame's name, Direction (X Y Z, relabelled U V W for a workplane / picked frame by the chooser's `on_changed` hook) and Offset (QLineEdit + validator, units label, calculator target; negative runs the other way, so there is no Reverse box). Yellow cues: Number < 2, Offset 0. The check mark creates the array as ONE undo step and closes; the cross closes (and cancels a pending frame pick).
- `docmodel.create_array(uid, world_moves, share=True)`: one new component per world-space `TopLoc_Location` delta, placed DIRECTLY at `world_to_local(uid, move * source_world)` under the source's own parent (no superimpose-then-Position round trip), names from `next_sibling_name`, ONE `UpdateAssemblies()` + ONE `parse_doc()` (one uid renumbering) at the end. share=True = `AddComponent` on the SAME referred label (the `create_shared_instance` structure; parts and assemblies); share=False = a `BRepBuilderAPI_Copy` + `AddShape` prototype per item, colour carried over (`copy_part`'s mechanism; simple parts only, an assembly raises). It RAISES on failure so the caller's `undo_transaction` aborts the whole array.
- The caller refreshes like Create Shared Instance: `build_tree()` + `_incremental_reconcile(old_uids)` (only the new uids get drawn).
- `array_math.linear_offsets(n, distance, direction)`: the offsets of items 1..n-1 (k * distance along the unit direction); pure Python, checked offline.
- BUG FIXED (also in the Shell dialog from the previous commit): `QLineEdit.textChanged` passes the new TEXT, and it was connected straight to `_update_status(self, extra="")`, so the typed number became the status line instead of the hint. Both now go through `_edited(self, _text="")`. (Move Face's `_dist_changed` already had the right shape.)
- Offline checks: `array_math`; the dialog's apply logic with Qt / OCP stubbed (Y direction in inches -> mm offsets, a workplane frame's W, negative offset, failure keeps the dialog open and builds nothing, Copy disabled for an assembly, root / unknown refused, Direction relabelling). `docmodel.create_array` itself needs OCP/XCAF and has NOT been run. Untested with real Qt / OCP.

### Array step 3: Angular
- The Angular radio is live. The Frame row and the frame's name moved out of the Linear page into the common block (they serve both types); the two pages are now just Direction + Offset (Linear) and Axis + Angle + 'Full circle' (Angular), and the stack is as tall as the taller one.
- Angular: Axis = one of the frame's axes (X Y Z for World, U V W for a workplane / picked frame; default the third, Z / W). The items turn about that axis THROUGH THE FRAME'S ORIGIN: World = the world origin; Workplane = the workplane's origin; Pick = a point ON the picked axis (a hub's cylinder spins the items about the hub, the crane-wheel case). Angle = the step between neighbours in degrees, right-hand rule (negative turns the other way); a plain QLineEdit + validator, calculator target. 'Full circle' ticked: the Angle field shows 360 / Number (e.g. 6 -> 60) and is disabled; it follows Number as it changes.
- `array_math.angular_angles(n, angle)` -> k * angle for k = 1..n-1; `array_math.full_circle_angle(n)` -> 360 / n. Each angle becomes a world-space `gp_Trsf.SetRotation(gp_Ax1(origin, axis), radians)` delta, handed to `dm.create_array` exactly like the Linear translations (nothing new in docmodel).
- Relabelling by the chooser's hook now covers both radio sets; the status / yellow cues follow the visible page (Offset for Linear, Angle for Angular; Number for both).
- Offline checks: `array_math` (full circle 6 -> 60, angles 90/180/270, negative, n < 2 refused); the dialog with Qt / OCP stubbed (rotation axis through a picked frame's origin along W, 4 items at 90 degree steps, full circle for Number 6 gives 60..300 and 7 gives 51.4286, a zero angle creates nothing, relabelling X Y Z / U V W on both pages, the Linear behaviour from step 2 unchanged). Untested with real Qt / OCP.

### Array step 4: axis arrow + ghost preview (Doug's first Angular test)
- Doug, testing Angular with a picked cylinder frame: 'the gizmo didn't display, so I didn't know whether to choose + or -'. The Frame row has no gizmo (it is an axis SOURCE only), so nothing showed which end of the axis is + or which way a positive angle turns. Fix = a preview, which was planned anyway:
  - AXIS ARROW: a dark-blue arrow (edge + cone, Topmost z-layer, never pickable) from the frame's origin along the chosen Direction / Axis, length 1.5 x the source's bounding-box diagonal (at least 10 mm). The tip is the axis' + end; a positive Angle turns counter-clockwise seen from the tip (right-hand rule). Said in the Angle tooltip and the ? window.
  - GHOSTS: the NEW items (1 .. n-1) as ONE translucent cyan AIS_Shape (Move Face's ghost colour / 0.6 transparency, never pickable). Each item is the source's displayed shapes (`part_dict[leaf]['shape']`, already world-placed, for every leaf under an assembly) moved with `TopoDS_Shape.Moved(delta)` - a Location change, no geometry copied, so it stays cheap. The same world-space deltas feed the preview and the check mark (`_build_moves`, shared), so what the ghosts show is what gets created.
  - Refreshed on every change: Number, Offset, Angle, Full circle, Direction / Axis radios, the Frame row (incl. a new pick), Linear <-> Angular. Zero / missing Number, Offset or Angle: the arrow only, no ghosts. At most `PREVIEW_MAX` = 60 ghosts (status line says so beyond that). Erased on the check mark (before the real items appear), on the cross / window close, and replaced by the next refresh. The preview never raises (a failure prints to the console and the dialog carries on).
  - Not drawn until the dialog is visible (`show_array_dialog` refreshes after `show()`).
- Learning: a dialog that takes its axis from a picked frame must SHOW the axis; the Position gizmo did that for free, the array dialog had to draw its own.
- Offline checks: Qt / OCP stubbed - n-1 `Moved` calls per leaf, arrow + ghost created, the next refresh removes the previous ones, zero offset gives arrow only, 999 items capped at 60 with the note, close and apply both erase, an invisible dialog draws nothing; the earlier Linear / Angular checks still pass. Untested with real Qt / OCP (the cone / edge construction in particular).
- FOLLOW-UP (Doug: 'I was getting used to seeing the gizmo... I would like to see an RGB coloured, non-interactive triad, approximately the gizmo's size and shape'): the single blue arrow became a TRIAD of three arrows at the frame's origin, coloured like the Position gizmo (X / U red, Y / V green, Z / W blue), each an edge + cone, never pickable, Topmost. Length 0.6 x the source's bounding-box diagonal (at least 8 mm); the CHOSEN axis (Direction / Axis radio) is 1.4 x longer with a bigger head and a heavier line, so the sign question ('+ or -?') is answered by the tip of the heavy arrow. Why not the real AIS_Manipulator: it is an interactive handle that must be attached to a shape (a drag would move the part) and its handles win hover / click over the geometry behind it - the same trap as the 2+ tries frame picks. `_axis_ais` became the list `_axis_list`. Untested with real OCP (the same stubbed checks pass: three arrows, erase / replace / cap / close).

### mill_pull_dialog.py retired; Array dialog tidy
- `mill_pull_dialog.py` (the Session 63 combined Mill/Pull dialog) is deleted. Doug checked: the only references left are comments that already call it removed (xde_tree_dialog.py, pull_dialog.py, wp_set_dialog.py, kodacad.py) and old log entries; nothing imports it or calls `show_mill_pull_dialog`. Session 93 had said it was 'removed entirely' but the file itself had stayed in the checkout. The historical comments are left as they are.
- Create Array: the frame-name line under the Frame row is hidden while there is no name (World), instead of leaving an empty line; the dialog resizes (`adjustSize`) when it appears for a Workplane / Pick frame.

### Move Face slot failure: probe_slot_offset.py (Session 180, not yet run)
- No OCP in the cloud workspace (pypi is blocked), so the failure cannot be reproduced there; instead `probe_slot_offset.py` runs on Doug's machine against the saved `~/kodacad_offset_input.brep`: part validity / tolerances / faces by type; every candidate slot wall (plane, 1 wire, 4 edges, a curved neighbour) with its neighbours' type, radius, stored continuity and the LARGEST normal angle along the shared edge (is the G1 real?), and the distance to the opposite parallel wall (does +1 mm close the slot?); then `face_offset.offset_faces` at +1 / +0.5 / +0.1 / +0.01 / -0.1 / -0.5 / -1 mm on the original, a UnifySameDomain copy and a ShapeFix copy.
- Hypotheses it separates: (a) the slot is narrower than 2 x offset, so the +offset collapses its round ends (smaller / negative distances work); (b) the edge is only nearly G1 (normal angle well above 0); (c) the part's tolerances / validity; (d) rebuilding the part (unify / fix) rescues it.
- Side observation from the STEP text: the `l-bracket` product in as1-oc-214.stp has 18 faces, of which only 6 are planes and 12 are rational B-spline surfaces (no CYLINDRICAL_SURFACE entries at all), so the curved faces reach KodaCAD as splines unless something converts them; Doug's terminal said 'cylinder' for the neighbours, so to be checked against the brep.
- RESULT of probe_slot_offset.py on Doug's brep (Nov 19) and slot-foo.kcad: the part is valid (1 solid, 20 faces, tolerances <= 2.6e-5); faces 6 and 8 are the slot's flat walls (planes, 10 mm apart, area 200) with two r = 5 cylinders as round ends across edges that are exactly G1 (largest normal angle 0.00000 deg); 10 planes, 2 cylinders and 8 BSpline faces (area 157.08 each - half-cylinders, apparently hole walls exported as rational splines, see the STEP: the l-bracket's other round faces have no CYLINDRICAL_SURFACE). The offset returns NOTHING at +1, +0.5, +0.1, +0.01, -0.1, -0.5 and -1 mm, on the original and on a UnifySameDomain copy (the -0.5 unified attempt hung and Doug stopped it). Doug's own app tests +0.1 and -1 on the slot failed the same way. So: NOT the slot's geometry, not its width (10 mm), not G1 quality, not validity or tolerance. Suspect: the part as a whole (OCCT's offset analyses every face; Session 162 saw one odd face block any pick).
- probe_slot_offset2.py: tries +/-0.1 mm on EVERY face (table), lists the BSpline faces' degree / poles / rationality, and classifies every edge by the two faces' types, stored continuity and normal angle - to see whether the failure is part-wide and whether the spline edges look unusual.

### as1-oc-214.stp is a weak benchmark for curved-face solid modelling (Doug, Nov 19)
- Doug's follow-up tests: on the ORIGINAL unmodified l-bracket Move Face +1 mm on the outer vertical face works; Defeaturing Remove Hole fails on every hole (a click picks only one semi-hole face; picking both fails and leaves the hole highlighted); the Manual method removes all 4 holes; after that a slot can be cut and faces move normally. In `slot-foo.kcad` (slot added, spline holes kept) EVERY Move Face fails, outer vertical face included, at every distance.
- Cause found in the file itself (counted from the STEP text): the 2008 Datakit / Open CASCADE 6.1 export has 53 faces = 25 planes + 28 rational B-spline surfaces (degree 1 x 3) and NO cylinder, cone, sphere or torus anywhere. Every hole, shank, nut and rod is built from spline halves.
- Written up as tutorials/as1-oc-214/KNOWN_ISSUES.md: what is measured vs suspected, what to keep using the file for (structure, sharing, save/reload, undo/redo) and what to test on KodaCAD-built parts instead (Defeaturing, Move Face, Shell, fillets). Follow-ups listed there, none started; the Move Face failure itself is parked.
- Learning: a long-trusted test file can hide a systematic limitation; test an operation on at least one part with analytic faces before calling a failure a bug.

## Session 181

### Project Edge / Project Face Edges AS GEOMETRY (Doug's Linn Cove viaduct loft)
- Motivation (Doug): loft the 153-segment Linn Cove viaduct (the STEP Claude built Nov 2) as ONE part: a workplane on the end face of every tenth segment (plus the first south face), the segment's face profile projected onto it, the workplanes made a Workplane Set, then Create/Modify -> Loft. Reading the code showed THREE gaps (this commit is the first): (1) the existing Project Edge / Project Face Edges make CONSTRUCTION elements (cseg / ccirc / carc), which a loft or Pull profile never sees (profiles are the geometry edges, `wp._elements`); (2) a Workplane Set can only be made by the Create Workplane Set dialog (it creates NEW parallel workplanes) - dropping existing workplanes onto a set node is refused by the tree ('only assemblies can hold children'); (3) Loft takes ONE outer loop per workplane and ignores holes, so the hollow box girder would come out solid (Subtract of a second, inner loft is the existing workaround; a hollow loft is planned).
- Two new 2D-palette buttons, right below the two construction ones (their icons show the projected shape in dark blue instead of the construction colour): 'Project Edge as Geometry' (icons/proj_edge_g.gif) and 'Project Face Edges as Geometry' (icons/proj_face_g.gif). The icons are the originals with the red / pink fill (the projected CONSTRUCTION lines) recoloured dark blue by a palette change; the green perimeter is the WORKPLANE BORDER and stays green (Doug's correction: first version had it backwards) - Doug may replace them with his own artwork.
- Same projection code, one flag: `_project_edge_onto_wp(wp, edge, verbose, geom=False)`; with `geom=True` a straight edge becomes `wp.line`, a full circle `wp.circle` (constr False), a partial circle `wp.arcc2p(centre, start, end)` from the sampled CCW angles; an edge-on circle / straight spline still becomes one line (`_project_edge_as_segment(geom=True)`); spline edges that fit a circle become circle / arc. Returns 'seg' / 'circ' / 'arc' (construction mode unchanged: 'cseg' / 'ccirc' / 'carc').
- No doubled edges: `_add_geom_seg / _add_geom_circle / _add_geom_arc` skip an element already on the workplane (ends either way round / same centre + radius / same centre + start + end, within 1e-6), so projecting a face twice, or two faces sharing an edge, leaves one edge each. Needed because a profile is chained into loops by endpoint adjacency. The seam-arc -> circle coalescing is for construction only (two arcs chain into a loop fine).
- Handlers are thin wrappers (`projectEdgeGeom / projectEdgeGeomC`, `projectFaceEdgesGeom / projectFaceEdgesGeomC`) around the existing callbacks with `geom=True`; status text says 'as profile geometry'.
- Nothing to do for the Linn Cove segments' flat polygons beyond lines; a face with an inner loop (the box's cell) projects BOTH loops onto the workplane.
- Offline checks (Qt / OCP stubbed, `smoke_proj.py`): straight edge -> one line, the same edge reversed adds nothing, a point-like edge is skipped, full circle -> one circle (twice -> one), quarter arc -> one arcc2p with start (9, 3) and end (7, 5) about (7, 3) (twice -> one), construction mode unchanged, the four handlers register the right callbacks and selection modes. Untested with real OCP / Qt.
- Tooltips (Doug): the two construction buttons now read 'Project Edge as Construction' and 'Project Face Edges as Construction', matching the new '... as Geometry' pair.

### Make Workplane Set (tree RMB) -- step 2 of the viaduct loft
- Gap (2) above: existing workplanes could not be put into a set (the Create Workplane Set dialog makes NEW parallel workplanes; dropping onto a set node is refused). New tree RMB action 'Make Workplane Set': select two or more workplanes (Ctrl/Shift-click), right-click one -> a new set holding exactly those workplanes.
- New `wp_sets.py` (pure bookkeeping on wp_dict / wp_set_dict / wp_parent_set / wp_names, no Qt / OCP): `make_set(...)` returns (set_uid, members, emptied_sets). Members go in CREATION order (order of wp_dict = tree order), whatever order they were clicked in, because Loft runs through a set in list order.
- A workplane already in another set is MOVED; a set left empty is removed with its name (same rule as deleting a workplane). Fewer than two, or a selected non-workplane, is refused with a status-bar message and nothing changes.
- Handler `makeWorkplaneSet` in mainwindow.py: make_set, `_renumber_wp_counters()`, `build_tree()`. wp_io already saves / reloads sets.
- Offline checks (`wp_sets` alone): scrambled click order, refusals change nothing, move out of a set, emptied set removed incl. its name, new uid = highest in use + 1. Untested with real Qt.

### Clue about as1-oc-214.stp: its half-hole edges do not meet exactly (Doug, Nov 19)
- Doug projected the l-bracket's vertical wall onto a workplane with Project Face Edges as Geometry and pressed Pull: 'profile has an OPEN chain (4 unconnected ends marked in red)', the ends at the left and right of the rod hole. He measured the gap between the two ends: 0.000028708 mm (2.87e-5).
- Reading: the hole's two spline half-faces are joined by edges whose ends miss by 2.9e-5 mm -- inside the part's own vertex tolerance (max 2.6e-5 .. 3e-5), so the part is 'valid', but far looser than OCCT's default 1e-7 and than KodaCAD's own chaining tolerance (1e-5). It is a measured fact about the file's stitching, not a projection bug (the projected ends reproduce the file's gap). It is a concrete, plausible contributor to the other as1-oc-214 symptoms (Remove Hole refusing, Move Face failing once the part is edited) -- still SUSPECTED, not proven, for those.
- Fix on our side: `PROFILE_CHAIN_TOL = 1e-4` (workplane.py) replaces the 1e-5 used when chaining profile edges into loops; and when BRepBuilderAPI_MakeWire refuses ends that still differ by more than 1e-7, `_wire_with_tolerance()` joins them with ShapeFix_Wire (FixReorder / FixConnected / FixClosed at that tolerance). The fallback only runs where the old code would have failed, so exact profiles are unchanged. Untested with real OCP.
- Open: probe the other seams of the l-bracket (count edges / vertices whose tolerance exceeds 1e-5) to see whether 2.9e-5 is typical; add the finding to tutorials/as1-oc-214/KNOWN_ISSUES.md.

### Making another workplane active ends the current operation (Doug, Nov 19)
- Doug drew the same square on each of several workplanes with the Rectangle tool left active; after making the next workplane active the tool looked active ('Current Operation: Rectangle') but did nothing until he clicked the tool again - its state still belonged to the previous workplane.
- `setItemActive` (the tree's Set Active / click path) now calls `clearCallback()` when the newly activated workplane differs from the old one and an operation is registered; the status bar says which operation ended. Same workplane re-clicked: nothing ends. Creating a workplane (`get_wp_uid`, `create_wp_set`) and loading a session still call `setActiveWp` directly and are unchanged.
- Untested with real Qt. Not done: keep the tool running and re-bind it to the new workplane (would need each 2D tool to re-read the active workplane; the one-click re-pick is the cheap version).

### Hollow loft (step 3 of the viaduct loft)
- Loft used `outer_profile_wire()` and ignored holes, so a box girder would loft solid. New `WorkPlane.profile_wires()` returns (outer wire, [hole wires], err): one top-level loop plus every loop directly inside it (depth 1), in drawing order. Errors: no profile / open chain / several outer loops (as before) and a new one for an island inside a hole (depth 2+).
- `loftWpSet()` (kodacad.py): lofts the outer profiles into one solid; for each hole index k lofts the k-th hole of every workplane into a 'core' and `BRepAlgoAPI_Cut`s it out, validity-checked after each step. Every workplane must have the SAME number of holes (else 'WP has n hole(s) but WP has m'); holes are matched by drawing order, so draw them in the same order on every workplane. Then the usual add-to-part (an empty part becomes the loft, else fused), one undo step. A set without holes lofts exactly as before.
- New helper `_loft_solid(wires)` (ThruSections solid, CheckCompatibility, validity check) shared by the outer and core lofts.
- Risk to watch: the core's end faces are coplanar with the outer's end faces; OCCT cuts usually cope, a failure shows as 'cutting hole 1: ...' or 'not valid'. If it does, the fallback is to loft the core slightly longer and cut. Untested with real OCP.

### Spin the view about the screen normal + Level View (Doug, Nov 20)
- Motivation: while making the viaduct piers look plumb with the navigation controls Doug wanted a fine 'spin' (CoCreate: drag in a ring near the viewport edge). Nothing in OCP prevents it: the viewport already receives the raw mouse events, and the camera's up vector can be turned about the line of sight.
- Navigation policy (koda_viewport.py): MMB orbits, Ctrl+MMB pans, Shift+MMB zooms, LMB selects, an RMB CLICK is Fit (RMB is not forwarded to AIS_ViewController). The spin is therefore on MMB (first draft said LMB by mistake).
- Spin: a plain MMB press in the outer ring (`SPIN_RING` = 8% of the shorter side, all four edges) starts a spin and is NOT forwarded to the view controller, so it never orbits; dragging turns the picture by the change of the cursor's angle about the view centre (the content follows the cursor, counter-clockwise on screen = counter-clockwise). Mechanism: `spin_view(delta)` rotates `camera.Up()` by +delta about the camera direction (checked by hand: looking along +Y with Z up, delta > 0 tilts up toward +X and the world X axis then appears turned counter-clockwise). A middle CLICK in the ring (no drag) still ends the operation. Closed-hand cursor while spinning. Ctrl/Shift + MMB in the ring keep pan / zoom. The view cube sits in the bottom-right corner, partly inside the ring; an MMB drag started there spins.
- Level View: Utility -> 'Level View (Z up)' (`MainWindow.levelView` -> `KodaViewport.level_view`): sets the up vector to world Z with its component along the view direction removed, keeping the viewing direction. Refused (message) when looking within ~0.8 deg of the Z axis, where up is undefined. The way back after an orbit leaves the model tilted.
- Untested with real OCP / Qt. Things to watch: that the AIS_ViewController's next orbit continues from the rolled camera; whether the ring width suits; whether Redraw after SetUp is enough or a ZFitAll is also wanted.

### Guard rails for Booleans, step 1: safe_boolean + the Boolean dialog (Doug, Nov 20)
- Incident (Nov 20): Doug fused four 8 in round bars into a hoisting frame; the short bars ended at the long bars' centrelines, all centrelines coplanar, ALL bars the SAME diameter. Equal-radius cylinders with crossing axes intersect in a degenerate curve (two ellipses crossing at singular points, surfaces tangent there); OCCT's Boolean ran away, memory use grew until the laptop swapped and the mouse froze (Alt+PrtSc R E I S U O). `journalctl -k -b -1` showed no OOM-killer line (a thrashing machine can freeze without one). Square bars, or unequal diameters, avoid it. The in-process Boolean can neither be watched nor stopped.
- `safe_boolean.run_boolean(op, a, b, parent=win)` ('fuse' | 'cut' | 'common') runs the Boolean in a worker process (`boolean_worker.py`, self-contained, run with -I; shapes travel as BREP files) that the application supervises: busy box (QProgressDialog, shown after 0.5 s) with elapsed time and the worker's resident memory and a CANCEL button (the loop pumps Qt events every 50 ms, so the window stays alive); stops the worker after TIMEOUT = 180 s, or when its resident memory (/proc/<pid>/statm) exceeds MEM_FRACTION = 0.5 of physical RAM (min 1 GB); a native crash kills only the worker. Returns (shape, '') or (None, message); on any failure nothing is changed. The messages name the usual cause (equal-diameter round parts with crossing axes, surfaces that only just touch) and the cure.
- Watching memory from the parent, not RLIMIT_AS: a virtual-size limit fails spuriously for programs with big mappings (OCCT + GL); resident size is what makes the machine swap.
- `supervise(cmd, timeout, mem_limit, cancelled, tick, ...)` is the pure subprocess part (no Qt / OCP). Offline tests (scratchpad): ok, non-zero exit -> 'crashed' (rc kept), sleep -> 'timeout' in 0.5 s, cancel after 3 ticks -> 'cancelled', a process allocating 20 MB / 20 ms against a 200 MB limit -> 'memory' within seconds; `run_boolean` with OCP stubbed and a fake worker: success, failed Boolean, crash, hang.
- Wired in: boolean_dialog.py (Fuse and Subtract, one worker call per tool). Not yet: pull_dialog.py (3 call sites), kodacad.py (hollow-loft cut, loft fuse), face_offset.py's extrusion fallback -- next small commits, then Common if a command uses it. Untested with real OCP; BREP round trip assumed to keep shape locations (check: a Fuse / Subtract of a MOVED part lands where it should).
- Fix after the first run (Doug, Nov 20): the worker died with `AttributeError: 'BRepAlgoAPI_Fuse' object has no attribute 'HasErrors'` -- I had assumed that method exists in OCP's wrapper and never checked it; the offline stubs could not catch it. The worker now reads it inside try/except (informational only); success is `IsDone()` plus a non-null result, as the old in-process code judged it. Lesson: an OCP method name used for the first time must be confirmed on the real OCP (a probe or `dir()`), not assumed from the C++ docs.
- First real run (Doug): fuse worked as before; no Working box because the Boolean took < 0.5 s (the box shows only after that). The several seconds he saw were `draw_shape` of the fused compound ('_needs_analytic_workaround=True elapsed=19.46s'), the redraw after the Boolean, outside the guard rails -- a separate slowness to look at later. Test hook added to boolean_worker.py: environment variable KODACAD_BOOLEAN_TEST_SLEEP=<seconds> delays every Boolean, so the busy box, Cancel and the time limit can be tried without a genuinely slow Boolean (e.g. `KODACAD_BOOLEAN_TEST_SLEEP=8 uv run python kodacad.py`).


### Animate Mechanism: assemblies and paths in PARTS, `describe`, and the crane lift (Doug, Nov 21)
- Idea (Doug, from the Linn Cove viaduct repo's crane-poses): animate the S-20 derrick moving segment 65 with ONE slider through four moves -- lift (the 'Rigging-lower' group incl. the copied lower load lines, which then overlay the upper set), swing of the whole rotor (55 deg CW -> 45 deg CCW more), spin of the load about the hook axis to line up with the truck, lower. No collisions to consider, so a mechanism file is enough; later: export the animation as video.
- `mechanism_dialog.py`: PARTS keys may now be a part name, an ASSEMBLY name (every part beneath it) or a path 'rope-pair_1/rope_1' (tells same-named parts apart: the model has 'rope_1' under two rope pairs); where several keys match, the deepest wins (so 'rotor-asy_1' swings everything and 'Rigging-lower_1' overrides it for the load). `_resolve_parts` builds {uid: role}; `ctx.bbox(key)` is new and `ctx.center(key)` takes the same keys. Optional `describe(theta)` in a mechanism file replaces the 'Angle ... deg' label (a timeline is not an angle). Existing files (geneva4, scott_russell) unchanged in behaviour.
- `mechanisms/crane_lift.py`: slider 0-400 (lift 0-100, swing 100-200, spin 200-300, lower 300-400, smoothstep easing per move), starting from the modelled pose; backwards it is the erection. Roles 'rotor' (rotation about the mast) and 'load' (swing + spin about the hook axis AFTER the swing, as one rotation about the mast plus a translation: p'' = M + R(sw+sp)(p-M) + [R(sw)h - R(sw+sp)h], h = H - M; verified against the step-by-step composition at ten slider values). Mast axis = centre of wheel-asy_1, hook axis = centre of Hook, LIFT measured from the Z extent of Rigging-lower_1/rope-pair_1 (all overridable constants; setup() prints what it measured). SWING_DEG = 45 and SPIN_DEG = 90 are first guesses.
- Known simplifications: the lower load lines twist away from the upper ones during the spin; ropes do not stretch (hence the copied line sets).
- Offline: `_resolve_parts` on a fake tree (assembly roles, deepest wins, path keys, missing keys); the pose maths. Untested with real Qt / OCP.
- Not done: video export (mp4) -- would render each frame to an image and encode (ffmpeg or imageio) -- and the dialog restyle.
- crane_lift.py after Doug's first run (lift perfect): SWING_DEG = 100 (55 deg CW -> 45 deg CCW) on a slower, longer phase (slider 100-300; the timeline is now `PHASES`, RANGE 0-450, lift 0-100, swing 100-300, spin 300-350, lower 350-450); SPIN_DEG = -10; the spin is only for what hangs BELOW the hook block ('Hook' and 'load-asy_1' = lifting frame, cables, segment; new role 'spun'), so the hook block and the load lines no longer wind up; LOWER = LOWER_FRACTION (0.5) of the lift. 'load' (spins=False) and 'spun' checked against step-by-step composition at nine slider values.


### Animate Mechanism: Export video... (Doug, Nov 21)
- Doug: export the animation as a common video format; 1280 x 720 at 30 fps; for the crane go forward and back in a loop (the model starts at the final pose). crane_lift.py SPIN_DEG is now -15 (Doug's value).
- `video_export.py` (no Qt / OCP): `frame_values(lo, hi, units_per_second, fps, hold_seconds, pingpong)` -- 0.5 s hold, up to hi, hold, back down (pingpong, the first frame is not repeated at the end), hold; one slider value per video frame; the playback speed is the same 30 slider units per second that Play uses, overridable by `VIDEO_UNITS_PER_SECOND` in a mechanism file (crane: 450 units -> 15 s each way, 944 frames). `ffmpeg_command(...)`: numbered PNGs -> H.264 yuv420p .mp4 (-crf 18, faststart), scaled to fit and letterboxed to exactly 1280 x 720 with the viewer's grey as bar colour. Checked here with a real ffmpeg: 12 synthetic 1000 x 700 frames -> h264 1280x720 yuv420p 30/1.
- Dialog: 'Export video...' button: save-file dialog (default <mechanism>.mp4), a progress box with Cancel ('Capturing frame n of N'), then 'Encoding the video...', the slider returns to where it was. Each frame: `_apply(theta)`, then `view.Dump(png)` at the viewport's current size (fallback `ToPixMap`); if no file appears the dialog says what failed. Needs ffmpeg on the PATH (Ubuntu: sudo apt install ffmpeg), otherwise says so.
- UNTESTED with real OCP: `View.Dump` is assumed present in this OCP build (the lesson of the HasErrors slip: a new OCP call is to be confirmed on the real thing). The picture comes out at the window size, so do not resize the window during an export; the first video shows whether a sharper, exact-size render (V3d_View.ToPixMap with explicit size / V3d_ImageDumpOptions) is worth adding.

### draw_shape: where do the seconds go? (Doug, Nov 22)
- A fused anchor (`anchor-top_1`, four bars fused) took 19.5 s in draw_shape with `_needs_analytic_workaround=True`; the fuse itself was quick. The bottle-neck Pull / fuse printed nothing because draw_shape prints only when a call takes > 0.5 s: silence = fast.
- Suspects: NurbsConvert of the whole part (it is converted because > 30 % of its area is cylinder / cone faces with a negative V range), the surrogate face / edge maps built right after it, or the `BRepMesh_IncrementalMesh(shape, 0.1, False, 0.5, True)` (0.1 mm deflection on a 15 ft bar, trimmed NURBS patches). No data yet, so no fix: a slow call now also prints a second line `stages: copy, check, nurbs, maps, mesh, rest (display); N faces after conversion`. Next: Doug repeats the slow case and pastes that line.
- First timing (Doug, anchor-top_1 fused from 3 bars + anchor): `stages: copy 0.00, check 0.00, nurbs 2.38, maps 0.01, mesh 17.42, rest 0.22; 10 faces after conversion` = 20.03 s. The time is the pre-mesh `BRepMesh_IncrementalMesh(shape, 0.1, False, 0.5, True)`: 0.1 mm ABSOLUTE deviation on a part about 15 ft long, on rational NURBS surfaces. `probe_mesh_time.py FILE` (new) times that call at 0.1 / 0.3 / 1 / 3 mm on the analytic shape and on its NurbsConvert twin, with triangle counts, to choose a size-relative deviation without changing how small parts look. No fix yet.
- Measured (Doug's `fused-support.stp`: 1 solid, 10 faces, bbox diagonal 7176 mm; NurbsConvert 3.42 s): the ANALYTIC shape meshes in 0.01 s / 2,096 triangles at 0.1 mm (714 at 3 mm); the NurbsConvert'ed twin takes 16.72 s / 695,470 triangles at 0.1 mm, 1.50 s / 219,500 at 0.3, 0.27 s / 60,378 at 1.0, 0.06 s / 18,242 at 3.0. So the cost is the combination of a fixed, very fine absolute deviation and rational NURBS surfaces. Doug's reasoning: 0.1 mm presumably suited typical part sizes; a deviation proportional to part size is the right model, for larger and smaller parts alike.
- Fix: `_mesh_deviation(shape)` in mainwindow.py = MESH_REL (1.5e-4) x bounding-box diagonal, clamped to MESH_MIN 0.001 .. MESH_MAX 2.0 mm (0.1 mm falls back if the size cannot be measured); draw_shape's pre-mesh uses it. Diagonal 7176 mm -> 1.08 mm (the 0.27 s case); 667 mm -> 0.1 mm (unchanged); smaller parts now finer than before, e.g. 200 mm -> 0.03 mm, 10 mm -> 0.0015 mm. Doug: small parts should scale the same way if it costs nothing, so MESH_MIN is 1 micron (not 0.02 mm); well above OCCT's 1e-7 tolerance. The angular deviation stays 0.5 rad, which governs small circles anyway.
- Still open: NurbsConvert itself (2.4-3.4 s) and the 60,000 triangles the converted cylinders still need at 1 mm versus 760 for the analytic shape; the conversion exists only for the STEP-reader pick pathology (negative V range). Not touched.
- Doug's summary, with one correction recorded: the slowness is display preparation, not the fuse; and what is converted is the cylinder WALLS (the analytic-selection workaround converts the whole part when > 30 % of its area is cylinder/cone faces with negative V range -- STEP-loaded geometry), not just the intersection edges.

## 2026-11-22

### Boolean guard rails, step 2: the Pull dialog (Doug)
- (Doug: new log entries are headed by DATE rather than by session number -- easier to match against the git log.)
- `pull_dialog.py`: its three Booleans now run through `safe_boolean.run_boolean` (worker process, busy box with Cancel, time and memory limits): the fuse of several profiles' prisms into one tool, Add Material (fuse part + tool) and Remove Material (cut tool from part). A refused or stopped Boolean says why in the dialog and changes nothing. The empty-part special case (the first prism becomes the part) needs no Boolean and is unchanged. `BRepAlgoAPI` is no longer imported there.
- Left: the hollow loft's cut and the loft's fuse (kodacad.py), `face_offset.py`'s extrusion fallback; Common has no call site.

### Boolean guard rails, step 3: Loft (Doug)
- Pull dialog verified by Doug (all six tests; the worker's 0.1-0.3 s startup is not noticeable).
- `kodacad.py` `loftWpSet()`: the hollow loft's cut of each hole core out of the outer loft, and the fuse of the lofted solid to a non-empty part, now run through `safe_boolean.run_boolean` (busy box, Cancel, time and memory limits). A refused or stopped Boolean reports in the status bar ('Loft failed -- cutting hole k: ...' / 'Loft fuse failed: ...') and changes nothing. Side effect: the loft fuse had no validity check at all before; the worker's success test (IsDone + non-null result) now applies. The existing `BRepCheck_Analyzer` check after each hole cut stays. `BRepAlgoAPI_Cut/Fuse` imports removed from kodacad.py (Defeaturing stays).
- Left: `face_offset.py`'s extrusion fallback; Common has no call site.

### Save as STEP (at origin) from the tree (Doug)
- Doug: loading as1-oc-214 into the same model as the huge boom support, ~1000 ft away, showed that a saved assembly should go back to the origin.
- Tree RMB 'Save as STEP (at origin)...' (`MainWindow.saveItemAsStep`): file dialog (default <item name>.stp), then `DocModel.export_component_step(uid, fname)`. It rebuilds the item's referred definition in a FRESH XCAF document with `rebuild_imported_structure` (the route Load STEP already uses: names, child locations, sharing inside the assembly and colours kept) and writes that document through the normal `save_step_doc`, which gained a keyword-only `doc=` argument (default self.doc; the .kcad and Export STEP paths are unchanged). The component's own placement in its parent is not carried over, so the assembly's own frame lands at the origin; the model is untouched. A part works the same way; '/' is refused (File > Export STEP is for the whole model).
- Origin = the assembly's OWN frame. If its children are themselves located far from that frame inside the assembly, the file will be far from the origin too; only the placement of the assembly in its parent (and above) is dropped.
- Shared parts inside the exported assembly stay shared (memo). Not done: choice of keeping the world position.
- UNTESTED with real OCP (offline: compiles only).
- First real try (Doug, hanger-asy_1): the file held only the PRODUCT header, no geometry. Cause: `UpdateAssemblies()` was not called after the rebuild, so the new document's assembly compound was empty and the writer wrote just the product. Fixed (one line in `export_component_step`); lesson: every code path that builds structure with AddComponent needs it -- the other call sites all have it.

### Re-parent under '/' then delete: instrumentation, not yet a fix (Doug)
- Save as STEP (at origin) verified by Doug after the UpdateAssemblies fix: hanger-asy_1 and as1-oc-214 now sit side by side after loading.
- Report: dragging hanger-asy_1 (inside crane&frame-asy_1 / rotor-asy_1) onto '/' moved it visibly in the tree, but deleting the other things later deleted it too. `label_hierarchy.txt` (before the drop) shows '/' holding three components (the Linn Cove assembly, lofted-to64_1, crane&frame-asy_1); hanger-asy_1's definition is 0:1:1:129, a child of the rotor 0:1:1:123.
- Code reading found no cause: `reparent_component` adds a component under the root's label and removes the old one; the delete cascade (`remove_shape_and_orphaned_descendants`) should keep 0:1:1:129 because it has a user. One real weakness found: `TreeView.moveSelection` moves the tree items visually BEFORE the document is changed, and if the reparent raised, the tree was never rebuilt, so it could show a move that never happened (which would match 'visibly moved, then deleted with its old parent').
- Changes: (1) `reparent_component` returns False on its three early exits and True on success, prints `[reparent] 'name' now under entry X; its definition Y has N user(s)`; (2) `moveSelection` rebuilds the tree from the document after a failure and says so in the status bar; (3) `remove_shape_and_orphaned_descendants` prints `[delete] cascade: <entry> users=N -> removed/kept`. Next: Doug repeats drop + delete and pastes the terminal lines.
- CAUSE FOUND (Doug's second try: hanger-asy_1 dropped on '/' printed nothing in the terminal, though the tree showed it under '/'): the '/' row is the scaffolding item from `create_root_items()` with uid "0", which is not a key of `dm.label_dict`. `moveSelection` moved the tree item visually, then its document step (`... and new_parent_uid in dm.label_dict`) was silently skipped, so the model never changed; the later delete of the old parent removed the hanger because in the document it never left. Dropping onto '/' has therefore never worked (assemblies as targets did). Fix: a drop on "0" is mapped to the document's real root uid (the label_dict entry without a parent); a drop onto a parent the item already has is ignored; any other skipped document step now prints `[reparent] skipped: ...`. The earlier instrumentation stays (reparent line, cascade trace).

## 2026-11-23

### Documentation pass for 2.6.0 (Doug)
- Audit of user-facing docs against the code since v2.5.0, then one text-only commit. No screenshots were retaken; they are owed (Doug, later): as1-oc-214 (bi-dir-hilite, move-nba2), build-as1-oc-214 (b11, b12, b5, b5.5), chassis (chassis), lathe (nudge), lofting (pull-dialog, subtract-dialog, inner-lofted), occ-bottle (pull), move-face (s1a, s1b, s2a, s2b, s3a, s3b1, s3b2, s3c-preview, s3d, s4, s4a, s4b, s5apply, s5preview, s6preview). The title-bar versions in old screenshots are cosmetic.
- README.md: Pull replaces extrude/revolve; new sections on navigating the view and combining/shaping parts (Boolean, Loft, arrays); Save as STEP (at origin); Animate Mechanism incl. video export; file structure rewritten; typos.
- Tutorials: Position Selected -> Part/Asy; the Align Gizmo button -> Frame: Workplane; dialog buttons reworded. The icons differ per dialog: in Pull, Boolean and Position, **✔** is Done and **✖** is Cancel; in Defeaturing, Shell and Move Face, **✔** is Apply and **✖** is Done. Clear Selection -> Clear Picks, Merge seam faces -> Merge Seams, Total Distance -> Distance. Jack and OCC bottle Shell steps rewritten for the Shell dialog.
- New tutorials/extract-roots/README.md. docs/MECHANISMS.md (assembly/path PARTS keys, describe(), crane_lift, video export), TODO.md (.kcad keeps workplanes), docs/TESTING_CHECKLIST.md (renamed Modify section, new 2.6.0 items), as1-oc-214 KNOWN_ISSUES.md (2.87e-5 gap; chaining tolerance 1e-4).
- Not done: docs/UNDO-REDO.md call-site counts (low priority).

### Lofting tutorial: two additions omitted from the 2.6.0 doc pass (Doug)
- Added to tutorials/lofting/README.md (committed after the v2.6.0 tag, deliberately not retagged): (1) an alternative way to build a Workplane Set -- make the workplanes wherever they are needed, in loft order, select them in the tree and use RMB 'Make Workplane Set' (the way the Linn Cove Viaduct was done); (2) lofting into either an empty part or an existing one -- with a non-empty active part the loft is fused to it, so the first workplane can sit on a face of that part (Doug lofted from the abutment back wall).
- Both were already supported in code and were tested by Doug (loft into an empty part and fused to an existing part both worked); only the documentation was missing.

### Lofting tutorial: hollow loft replaces loft-twice-and-subtract (Doug)
- tutorials/lofting/README.md: the loft now takes outer and inner profiles on each workplane, so the second workplane set (s2), the separate inner/outer lofted parts and the Boolean Subtract step are gone. Steps are now 1-9 (Draw the profiles, Loft the hollow part, then Save, Transverse hole, Fillets, Defeaturing, Other tests). The Shell-vs-loft rationale (fillets next to a lofted inner surface defeature cleanly) moved into Step 4. Save step now says .kcad keeps workplanes.
- Screenshots now owed for this tutorial: s1-profiles.png (must show both circles on each workplane), inner-lofted.png (the hollow result), create-empty-inner-loft.png (name `vase`), plus the earlier pull-dialog.png; set-dialog/s1start are unchanged. Unused now: s2-profiles.png, subtract-dialog.png, subtract-done.png (git rm when convenient).
- UNTESTED: Doug to run the tutorial through once and confirm the radii give the same wall and that loft-demo.stp still matches.

## 2026-11-24

### Docs index, concept pages and a link checker (Doug)
- Doug found stale "no native save format" text in the chassis and as1-oc-214 tutorials and, rather than copy the .kcad explanation again, asked for an index (single point of truth).
- New: docs/INDEX.md (entry point, linked from the README below the tutorial list); docs/concepts/ with the first page, sessions-and-files.md (moved from the README's "Saving and loading", which is now a short table plus a link); docs/WRITING_DOCS.md (the rules); tools/check_docs.py (standard library only).
- Link layering, to keep the graph acyclic: README/INDEX -> tutorials -> concepts. Concept pages never link up, and link to other concepts only under a final "Related" heading. check_docs.py enforces this, plus broken links/images/#anchors, concepts and tutorials missing from the INDEX, retired phrases (STALE list), and concept pages over 150 lines.
- Stale text fixed: chassis Step 4, as1-oc-214 intro and Step 1 exercise paragraph, OCC bottle Step 12 (Export STEP, then Load Session); README lofting blurb and File structure.
- Corrections after Doug's review: TESTING_CHECKLIST wrongly said an edit to a part in one import of a file shows in a second import of the same file (each import brings its own prototypes; sharing is only within one file) -- fixed. OCC bottle Step 12 now uses Save Session (.kcad, keeps workplanes). check_docs.py now finds retired phrases wrapped across lines, which exposed two more stale passages (checklist Undo/Redo list, lathe exercises) -- fixed. It still cannot catch a new sentence that is simply wrong.
- Candidate next concept pages: Undo/Redo scope (README section), workplanes and sets, active part, Booleans and guard rails, Position frames, units.

## 2026-11-25

### build-as1-oc-214: Align Axis pick types (Doug)
- Doug found that Align Axis as the second constraint (Step 3) accepts only circular edges, not faces, while as the first constraint (Step 4) it accepts cylindrical faces. This is by design (position_dialog.py, Sessions 35-36): the chained pin step uses edge picking ("pick a hole on the moving part"); standalone Align Axis uses face picking ("pick a cylindrical face..."). Tutorial text corrected by Doug (faces -> edges in Step 3); a note explaining the difference added at the end of Step 3, with a pointer from Step 4.

## 2026-11-26

### move-face tutorial: Step 6 fails after Step 5's hole change (Doug)
- Doug's Step 6 (-1 on the outside face) failed: every offset attempt (three tolerances, plain and healed) ended with a NULL result and the dialog showed no red suspect faces. Doug found that undoing the Step 5 hole change (the +/-0.35 on base holes) makes Step 6 work. (He had also left three of the four holes unpicked in Step 5, where the tutorial unpicks one, so his part differed from the tutorial's.) The offset code has not changed since 2026-11-06, so it is not a regression.
- First guess (wrong): the Step 4 +1 mm slot-narrowing preview had been applied. Not the cause; the "do not Apply" paragraph that guess produced was removed from Step 4.
- Decision (Doug): Step 5 (open up the base holes by 0.35 mm) becomes preview-only -- "Do not click Apply here", Clear Picks instead -- so Step 6 works on the part as it stands. The Applied screenshot imgs/s4b.png is no longer referenced (git rm when convenient). Step 6 keeps a two-line note: if there is no preview, check that Step 5 was not applied; Ctrl+Z if it was.
- Cause not understood: OpenCascade's whole-part offset refuses the upright's face after the base holes change, although they are far from it. Possible follow-up for the offset / move-face-to-congruence work.

### move-face tutorial: Step 7 (tangent skin) removed (Doug)
- Step 7 (move the end face of the base by +3; many yellow faces) gave "No preview" with two red suspect faces (the two remaining countersinks on the upright, smallest size 1.41 mm) even with Step 5 not applied. Rather than keep patching the tutorial around a fragile Move Face, Doug decided to delete Step 7 and return to it once the offset fragility is understood. The tangent-skin lesson survives as a "Tangent faces move together" bullet under Limits (it notes this case currently gives no preview). Unused now: imgs/s6preview.png.
- Doug also removed the volume figure from Step 6 (it did not agree with the dialog's value).
- For the fragility work: the dialog's own advice here was to fix the two red countersinks with Defeaturing; untested whether that makes Step 7 work. Four countersinks were already removed in Step 4, which is the same "clips its neighbour" pattern. Together with the Step 5/6 interaction, this suggests the whole-part offset needs a more local approach (offset only the picked face and its tangent neighbours, then rebuild), or a move-into-congruence method that does not use BRepOffset at all.

### Move Face: live-shape failure found and worked around (Doug + diagnostics)
- Symptom: Move Face gave "No preview" at tutorial Step 7 on a live session, yet the same part reloaded from a saved .kcad worked. The live file's STEP was identical to the reloading fixture (28 faces, same surfaces); only in-memory data differed.
- Diagnostics (patched face_offset_server.py, probe_live_fail.py on the dumped input BREP): OCCT reports `BRepOffset_NoError` while returning a null shape (no usable reason). Not tolerance (max 2e-7). Not the 16 +/-1e7 trimmed lines (text-edited away: still failed). Copy, identity/translate-and-back Transform, dropping the mesh, SameParameter, ShapeFix: all still failed and still carried non-identity face/edge locations (28/28, 148/148). Only a STEP round trip worked (0.03 s), and it is the only variant with all locations flattened. Locations are the best remaining explanation, not proven: the earlier state (32/32 located) offset +1 fine, so locations alone are not enough.
- Separate failure: -0.5 on that earlier state fails even after the round trip: geometric (countersinks clipping the slot, Step 4).
- Fix: face_offset_server.py try_offsets retries once on a STEP-round-tripped copy ("flat"), finding the picked face by area+centre. The one-shot face_offset_worker.py is NOT changed (it prints JSON on stdout; STEP progress text would spoil it). Doug verified the whole tutorial live through Step 7 (+3 mm on the semicircular top of the upright).
- Tutorial: Step 7 restored with the semicircular top of the upright as the pick; the two surviving countersinks are visible in the ghost. Supersedes the earlier "Step 7 removed" and "narrow cones" log notes (those blamed the countersinks, which the diagnostics do not support).
- Open: which operation gives faces/edges their locations (the extrusion fallback uses a face Transform; Defeaturing results were flat); worker path unpatched; the Step 4 claim that a far-away feature can block any pick is less well supported now.

## 2026-11-27

### UI niggles: parallel cline focus, Level View, Units button (Doug)
- Parallel construction line: after the click that creates a line, the viewport had the keyboard focus, so a typed new offset went nowhere (the calculator worked because it pushes values to the tool directly). m2d.py now calls `win.lineEdit.setFocus()` after both "line created" prompts (same fix as `_catch_pt`, Session 63). Other click-to-pick tools were checked by reading only: their prompts do not invite a typed value.
- Level View (Z up) moved from the Utility menu to the viewport RMB menu, directly under Fit (kodacad.py, mainwindow.py docstring, README, TESTING_CHECKLIST).
- The status-bar "Units: mm" label is now a drop-down button (QToolButton, InstantPopup, checked QActionGroup: mm / in / ft / m) that calls `setUnits`. The four Utility -> set Units items and their helper functions are gone. Open dialogs that show a units label only update it when they refresh. Units are not saved in the .kcad (reset to mm on launch).

## 2026-11-28

### Fuse of four equal-diameter bars: a wrong result was accepted silently; volume check added
- Symptom (Doug): four 8 in diameter bars in a flat rectangle (cyl_1 and cyl_4 long, cyl_2 and cyl_3 short; cyl_1 by angular pull, cyl_2 by linear pull, cyl_3 a copy of cyl_2 moved, cyl_4 a copy of cyl_1 moved; cyl_1 and cyl_2 first fused fine at 36 in, then lengthened with Move Face). Fusing cyl_2 into cyl_1: fine. Fusing cyl_2 and cyl_3 (and later all three): cyl_3 vanished, leaving a scar (groove) in cyl_1 where it should have joined. No freeze, and OpenCascade reported success.
- Why it got through: safe_boolean only checked that the worker was done and returned a non-null shape. The guard rails (time limit, memory cap, Cancel) catch a runaway, not a wrong answer.
- Fix: boolean_worker.py now reports the volumes of A, B and the result (BRepGProp) plus the BRepCheck validity; `safe_boolean.check_result()` rejects a result outside the possible range: fuse [max(A,B), A+B], cut [A-B, A], common [0, min(A,B)], with a loose tolerance (0.1 % of A+B). On rejection: message "gave an inconsistent result ... discarded; nothing was changed" and a console line `[safe_boolean] fuse rejected: ...`. The bounds logic was tested offline on ten synthetic cases; the OpenCascade side is untested outside Doug's runs. Patch script: boolean-sanity-check.py.
- Diagnostic (temporary): keep-failed-bool-inputs.py adds a `KEEP-FAILED-S183` block that saves the two inputs of a rejected result as ~/kodacad_bool_fail_a.brep and _b.brep. probe_bool_fail.py (not committed) replays that fuse: as is, with A / B / both put through a STEP round trip, and with fuzzy values 1e-5, 1e-4, 1e-3, each in its own supervised process. Remove the KEEP-FAILED-S183 block by hand once a real failure is understood (a plain `git restore safe_boolean.py` would also drop the sanity check once that is committed).
- NOT reproduced: reloaded from the saved .kcad (fuse-frame.kcad), all four bars fused in one run without a problem. In the original live session, every single pair fused fine in both orders (cyl_1 + cyl_2, cyl_1 + cyl_3, cyl_3 + cyl_1, cyl_4 + cyl_3), so no bar and no pair was bad alone. The failing run was a multi-tool run, where each fuse result is handed straight to the next fuse through BREP files; that run was not repeated before the session was lost. A fresh session rebuilt the same way (Pull, lengthen, position) fused all four without any rejection. The failing state therefore remains unexplained.
- Facts from the saved file: four separate solids, three faces each (so Move Face left no split faces), cyl_3 and cyl_4 placed by translations (2946.4 mm in X and 1422.4 mm in Z), cyl_1 and cyl_2 at identity, all values exact. No sign of a near-miss position.
- Possible, unproven: the Nov 26 finding (a live shape can fail an offset that its Save/Load copy survives) may apply to Booleans too. No Boolean failure was captured to test a STEP-flatten retry on, so none was added.
- Probe lesson: the first probe run used files that did not exist; `BRepTools.Read_s` fails silently and leaves a null shape, which gave "no result" and made the STEP round trip crash. The probe now stops if a file is missing, empty or unreadable.

### The lost live session and the launcher
- The original live session (16 undo steps) vanished while Doug was re-running the failing fuse. kodacad-crash.log held only two old, unrelated exceptions (Utility -> dump doc), no faulthandler trace; the kernel log showed no out-of-memory kill and no segfault. faulthandler writes native crashes to that file, so a silent exit (for example an X or GL error handler calling exit) is possible. Unproven.
- Doug's desktop launcher runs `mate-terminal -- bash -c ...`, which closes the terminal when the program ends. launch-kodacad.sh (repo root) now runs KodaCAD with output tee'd to ~/kodacad-terminal.log, sets PYTHONUNBUFFERED, prints the exit status (139 = segfault, 134 = abort, 137 = killed) and waits for Enter. The launcher's Exec line calls the script.
- log-all-output.py (redirect stdout/stderr to kodacad-crash.log when there is no tty) was NOT applied: it acts only without a terminal, and the launcher has one.
- Utility -> dump doc crashed (stepanalyzer.py called the PythonOCC method `label.GetLabelName()`, which OCP lacks). Instead of fixing it, the vestigial menu item, `dumpDoc()` and the `import stepanalyzer` were removed; stepanalyzer.py itself is now unused.

### Guard-rail coverage (audit answer)
- Fully guarded (separate process, 180 s limit, memory cap, Cancel, plus the new volume check): Boolean dialog Fuse and Subtract, the three Boolean calls in the Pull dialog, the hollow-loft cut and loft fuse in kodacad.py.
- Partly: Move Face runs in a separate process with time limits (90 s preview, 120 s Apply) but has no memory cap and no Cancel.
- Unguarded, in-process: Defeaturing, Fillet and Chamfer, Shell (thick solid), the loft's sections step. The Boolean helpers in OCCUtils/Construct.py are unused.

### Align face (HP SolidDesigner style): status
- Not started. Plan: (1) Move Face reliable (done to the extent above); (2) align to a parallel plane or coaxial cylinder: pick the moving face and a target face, compute the signed gap, feed it to the existing Move Face engine (a "to face" mode in the dialog); (3) a more local engine; (4) tilt onto a non-parallel target and automatic blend remove/re-make. Align inherits Move Face's geometric limits (the -0.5 slot case with clipping countersinks still fails).

### Open
- If a fuse is rejected: run probe_bool_fail.py on the two saved files and note which variant works. Also test a multi-tool run against separate runs.
- Move Face: memory cap and Cancel for the offset worker; where per-face locations come from; the one-shot worker has no `flat` retry.

## 2026-11-29

### Status-bar advice that stays: tried and dropped
- Request (Doug): status-bar advice sometimes vanished before he could read it; make it stay until replaced. Two changes were tried: a QStatusBar subclass that ignores timeouts, and swallowing `QEvent.StatusTip` in `MainWindow.event` (hovering the menubar or a toolbar button makes Qt send an empty status tip, which QMainWindow turns into `showMessage("")` and so erases the advice).
- Dropped after a trial: most tools never post a "success" message, so an old advice (for example "no catch") stayed on screen after several successful steps. Making it work properly means revisiting all ~244 `showMessage` calls. A softer idea (raise short timeouts to a floor of about 15 s) was also written and also dropped. Nothing from this was committed; `mainwindow.py` is as it was.
- If this comes back: decide first what a "successful step" posts, then the hover-tip swallow is safe to add on its own.

## 2026-11-30

### Move Face "To Face": align a face to a target face (parallel, coaxial, tilted)
- What it does: tick **To Face** in the Move Face dialog, click the face to move (orange), press **Pick** (the button reads **Change** once a target is set) and click the target face (cyan; any displayed part, not only the active one). A **parallel plane** or a **coaxial cylinder** gives the distance, filled into the Distance field (still editable), and the usual live preview and Apply follow. A **non-parallel plane** tilts the single picked plane onto the target (below). It is a one-time move, not a constraint: if the target moves later, the face stays where it was put. This is stage 2 of the align-face plan, plus the planar part of stage 4.
- Files: `face_gap.py` (new: `describe_face` reads a face into a plain dict, `gap_one` / `gap_to_face` and `tilt_plan` are pure arithmetic, `draft_to_plane` is the OpenCascade call), `test_face_gap.py` (offline arithmetic checks, no OCP), and the MoveFaceDialog changes in `kodacad.py` (checkbox, Target row, Pick/Change button, `_on_target_pick`, `_recompute_gap`, `_start_tilt`, `_apply_tilt`, help text).
- Sign: the gap is the distance to move the face along its OUTWARD normal, as in Move Face, so + adds material. Plane to parallel plane: `(P_target - P_face) . n_face`. Cylinder to coaxial cylinder: `+/-(R_target - R_face)`, with the sign taken from whether the picked face is convex (a boss) or concave (a hole), found numerically from its outward normal against the radial direction (not from the orientation flag, which STEP imports can reverse).
- Frames: no conversion was needed for a target on another part. A displayed part's faces carry the part's location, `BRep_Tool.Surface_s` applies it, so both faces are read in world coordinates. Face picking is switched on for every displayed part; the target's owner is found by scanning `_display_prep_cache` for the face (`_owner_of_face`). Faces are mapped to their analytic counterparts first (`_defeaturing_map_picked_faces`), because the display shape can be a NURBS copy.
- Scope rule (decided with Doug): To Face is for moves that do NOT change the topology. Test that showed why: a counterbore wall moved inward by exactly the width of the shoulder (gap 10) previews well but fails to apply, because the shoulder face shrinks to zero width and OpenCascade's offset leaves an invalid solid (ShapeFix cannot repair it; the part is left unchanged). Plain Move Face by 5 and by 9.9 worked, 10 failed, so it is the collapse, not To Face. A better way to do this case would be a "replace face" engine (add or cut the missing material, then merge faces); not planned.
- Tilt, how it works: `probe_tilt.py` (not committed) tried two engines on a 40 x 40 x 20 block, tilting the top by 15 degrees (hinge at the edge: material added; hinge mid-face: added and cut). `BRepOffsetAPI_DraftAngle` was valid in every variant, kept 6 faces, gave the exact volume change; half the sign variants landed on the wrong side. The "tool body" way (a prism of the face cut with half-spaces, then fuse and cut) also gave the right volume but 9 to 10 faces until merged. Draft was chosen. Recipe: hinge = line where the two planes meet; D = the in-plane direction perpendicular to the hinge (`n_face x unit(n_face x n_target)`); neutral plane through the hinge with normal D; angle = -theta (theta = angle between the planes). Verified by the checks after the call, which refuse a result that is invalid, has a different number of faces, or whose face did not land on the target plane. One picked plane at a time. A single tilt over 80 degrees is refused ("tilts over 80 degrees are not supported"); a steeper final angle is reached by tilting in steps (Doug went 60, +15, +5, +1 degrees, ending 81 degrees from where the face started).
- Draft runs in the GUI process: no time limit, no memory cap, no Cancel, no volume sanity check beyond `face_offset.sane`.
- Workflow details found in testing:
  - A plain click replaces the pick in To Face mode (Ctrl+click still unpicks; a box-select adds several). Without this, a second click added to the first and the faces needed different distances.
  - The Clear button moved from the 5th row to the Faces row it clears.
  - The target is cleared after every Apply. Before, the next face was silently matched against the old target (a face at about 79 degrees to it gave a nonsense tilt).
  - Stale-target check: compares the part's STORED shape (`dm.part_dict[uid]['shape']`), not the display shape. The display shape is rebuilt after other edits, which gave a false "The target part has changed" the first time after an Apply.
  - Un-ticking To Face drops a pending tilt preview (the ghost and changed-edge lines had stayed, and Apply would still have applied the tilt). A distance preview from a parallel gap legitimately stays, since the Distance field still holds the value.
  - Each pick that hits nothing now prints `[pick] click hit nothing` in the terminal.
- Tests by Doug, all with the dialog:
  - Planes: step block and cross-part block; all four faces of block A aligned to the matching faces of a rotated block B; roles swapped (active part and target part) work the same.
  - Cylinders: coaxial cylinder to cylinder (no topology change) OK. Parallel planes OK. Plain Move Face with To Face unticked OK.
  - Tilts, no holes: 11 degrees; 60, 15, 5, 1 degrees in sequence; balanced cuts (material added on one side, removed on the other); 45 degrees plus a 15 degree transverse slope (the tool reported 36.366 degrees, measured from the face's current orientation; checked by hand from the logged normals); a target plane meeting the face's plane outside the part. A single 81 degree tilt is refused with the message.
  - Faces with holes at a 30 degree tilt: through hole in the middle, blind hole, hole near a corner: all OK. Neighbours: a small step in an adjacent face OK, a curved neighbour OK.
  - Fillet on an edge of the face: refused with "The tilted result was not a valid solid." (draft cannot extend a blend). Move Face already says to remove fillets first with Defeaturing; To Face does not say so yet.
  - Undo and redo many times, no problem; save and reload after a tilt: parts come back with their colours (an earlier colourless reload was not reproduced after the fixes).
- Not tested or not done: a single tilt between 75 and 85 degrees; surface pairs other than plane/plane and cylinder/cylinder (cone, sphere, mixed); tilting several faces at once; a fillet-aware message; guard rails for the draft call.
- Unresolved: on an already open dialog the first click on a face to move sometimes did not respond (it did on a freshly opened dialog). Starting a pick calls `registerCallback`, which clears the callback, resets the selection mode to neutral and sets it to face again each time; a click arriving while the display was still being rebuilt is one guess, unproven. It looked stable after the last patch with a fixed sequence of picks (face, Pick, target). Every pick also printed its `[pick]` line twice in one terminal log; unexplained and harmless with the replace-on-click rule.

## 2026-12-01

### To Face: final checks
- Doug repeated the sequence face, Pick, target many times with the last patch: the dialog responds consistently. Un-ticking To Face after a tilt preview now clears both the cyan target and the ghost of the tilted face. Reloaded sessions show the parts in their saved colours.
- To Face is considered finished for planes and coaxial cylinders (including tilts up to 80 degrees per step, in any direction and about any hinge). Remaining items are listed under "Not tested or not done" in the 2026-11-30 entry.

### Viewport RMB menu: View by Curr WP
- Request (Doug): look straight down the active workplane from the RMB menu, just below Fit. The view cube only turns the view to the six faces and edges of the world, and it is not available during an operation; the RMB menu is.
- The RMB menu is now Fit, View by Curr WP, Level View (Z up). The item looks down the active workplane's W axis (the eye on the +W side, looking toward -W) with V up on the screen, so U is to the right. Only the direction changes: no fit, zoom and pan are kept, as with a click on the view cube. With no active workplane it shows a message and changes nothing.
- How: `KodaViewport.view_along_wp(w_dir, v_dir)` (koda_viewport.py) calls `view.SetProj(w)` (the same call the view cube click uses; its vector points from the target toward the eye) and then sets the camera's up vector to V, the call Level View already uses. `MainWindow.viewByCurrWp` (mainwindow.py) reads `activeWp.wDir` and `activeWp.vDir`. Those are updated when a workplane is repositioned (wp_position_dialog.py copies them from the scratch plane), so a moved or tilted workplane works. U to the right was checked by hand: screen right is direction x up, which comes out as U for a camera looking along -W with V up.
- README (RMB row of the mouse table) and the manual checklist were updated. Doug tried it in the GUI and it works.

### Docs for To Face
- New concept page docs/concepts/aligning-faces.md (what To Face does for planes, cylinders and tilts, using it, how a tilt works, what it will not do), listed in docs/INDEX.md; README has a feature bullet and a "Dynamic modeling" bullet that links to it, and face_gap.py is in the file list.
- Not written yet: a To Face step in the Moving Faces tutorial (needs screenshots) and a line about the target colour in its colour table. The target is drawn opaque cyan, the preview ghost translucent cyan; if that confuses people, the target colour is one constant (`TARGET_RGB` in MoveFaceDialog).

## 2026-12-02

### 2D Translate and Rotate tools (from Pyurcad)
- Request (Doug): bring Pyurcad's Translate and Rotate into the 2D toolbox, just below Slot and 2D Fillet. Each either moves the selected geometry or makes an array of it (a slot rotated about a point, or six slots 60 degrees apart).
- Decisions (Doug): prompts like the other 2D tools, no dialog; the array count is the TOTAL number of items including the original, as in the 3D arrays (1 = just move; 6 at 60 degrees = the original plus 5 copies); geometry elements only (construction lines and circles are left alone); the tool restarts at its first step after each use, like the other tools; a yellow preview.
- Flow: select elements (click, box select; clicking a selected one again un-selects it; they show orange), type the total number if wanted (default 1), Enter. Translate: pick FROM, then TO (the preview follows the cursor). Rotate: pick the centre, type the angle in degrees (counter-clockwise seen looking down the workplane), Enter shows the preview, Enter again applies. Points can also be typed as x,y.
- How: `xform2d.py` is plain Python (moves and rotates the profile prims; test_xform2d.py); `M2D._xf_*` in m2d.py is the tool (one callback for both, driven by a stage), with its own ghost and highlight AIS cleaned up on the first mouse move after the tool ends. The result is checked (every edge built) before the originals are removed. translate.gif and rotate.gif were already in icons/.
- Not undoable (2D edits are outside the undo, docs/UNDO-REDO.md). A stage-driven test with stub objects passed offline; the GUI side (orange highlight, ghost, un-select by clicking again) has not been run.

### Translate / Rotate: first GUI test, three follow-ups
- Doug's first test: Rotate made an array of 6 slots 60 degrees apart on the first try.
- **Crash fixed (segfault, exit status 139):** box-selecting the 5 copies and deleting them with Delete Geometry Element crashed KodaCAD. Likely cause (not reproduced here, but the fix made it go away): a box select delivers the shapes one at a time while the viewer is still walking its list of selected objects, and `delEl` deleted and redrew (`RemoveAll`) in the middle of that walk. `delElC` now only collects shapes during a box select and a zero-delay QTimer deletes them all once afterwards (`_delEl_deferred`). The Translate/Rotate orange highlight had the same hazard and is deferred the same way (`_xf_hi_deferred`). This was a latent bug in Delete Geometry Element; other 2D tools that redraw inside a box select have not been audited.
- **Focus:** after a selection click the viewport kept the keyboard, so the total number could not be typed without clicking in the line edit first. `_xf_refocus` hands focus back once the click has been handled.
- **Status bar and help:** the status messages were too long for a normal window width. They are now short (about 40 to 65 characters), and typing `?` + Enter in the line edit opens a non-modal help window (`_xf_show_help`) with the full explanation. There is no "?" button because these tools have no dialog.
- Patch scripts: translate-rotate.py, box-delete-fix.py, xf-focus-help.py (all applied and committed by Doug).

## 2026-12-03

### Version 2.7.0
- Packaged everything since the v2.6.0 tag (2026-11-23): Move Face To Face, 2D Translate and Rotate, View by Curr WP, Level View and Units moved, the Boolean volume check and the STEP-flatten retry for Move Face, the box-select delete crash fix, the docs index and concept pages. bump-2.7.0.py adds the 2.7.0 block to version.py and sets the version in version.py and pyproject.toml. Part of the reason for doing it now: the Move Face tutorial screenshots should show v2.7.0 in the title bar.
- Doug tried 2D Translate with Number = 2 on the Jack-o-lantern face (copying the right eye to make the left): it worked.
- Doug's corrections to this log: the single 81 degree tilt WAS tested and refused (consistent with the 80 degree limit), so it is not an open item. Guard rails for Defeaturing, Fillet, Chamfer, Shell and the draft are on the back burner: the four-bar fuse that prompted them turned out to be routine and finished before the Cancel button ever appeared.
- Move Face tutorial: still planned, wanting a meaningful example rather than a contrived one; a To Face step and a line about the target colour (opaque cyan; the preview ghost is translucent cyan) are not written yet.

## 2026-12-04

### Help window and help topics for the 2D toolbar
- Idea (Doug): the info windows launched from the dialogs, and the new one for Translate/Rotate (type ? in the line edit), are valuable; give the user a central way to open them, and write one for every 2D tool. Meant as a terse, always-current recipe for someone about to use a tool, or returning to it. Concept pages stay broader, tutorials stay hands-on.
- Decisions (Doug): one re-used window; start with the 2D tools; use Qt's What's This? mode for the click-a-tool step.
- **Where the text lives (SPOT):** one Markdown file per topic in `docs/help/` (35 topics: the 33 2D toolbar tools, End Operation, and "Sketching basics" for what all the tools share). Each file ends with a comment block (`group:`, `order:`, `tool:`); the file name is the topic id. `help_topics.py` (plain Python, tested offline by `test_help_topics.py`) reads them; `docs/help/README.md` has the house style and format. A toolbar button's tool name is its handler's name (`line`, `fillet2d`, ...), which for a callback `lineC` is also what the "Current Operation" label shows.
- **Window:** `help_window.py`: topic list on the left (groups General, 2D construction, 2D geometry, 2D editing), Markdown on the right (QTextBrowser.setMarkdown). Links to other .md files (a concept page, another topic) open in the same window; Back returns. Topics are re-read each time the window opens, so an edited file shows without restarting; a damaged file is reported in the window, not as a crash.
- **Three ways in:** Help -> Help Topics...; `?` + Enter in the line edit while a tool runs (one hook in `MainWindow.appendToStack`, so every tool gets it; it jumps to that tool's topic, and Translate/Rotate's own message box was removed); Help -> What's This? (Shift+F1), then click a toolbar button: `HelpClickFilter` catches the QEvent.WhatsThis that the button receives and opens the window at its topic. If the filter does not fire, Qt's own bubble shows the topic's first paragraph.
- **Layering:** topics may link down to concept pages and tutorials and to each other; concept pages never link to topics; topics never link to README/INDEX. `tools/check_docs.py` enforces this, validates the help blocks, warns about topics over 45 lines, and reports a toolbar button that has no topic.
- Not covered by What's This?: menu items, the tree's right-click menu and the viewport menu (Qt's What's This mode cannot open a context menu). They will be reached through the topic list (Help -> Help Topics...) when their topics are written. Dialog help ("?" in the dialogs) still has its text in code; migrating it into docs/help/ is a possible later step.
- Patch scripts: help-pack (foundation, Translate and Rotate topics) and help-pack-2 (the 2D topics, What's This?, the checker rule).

### Help topics for the model tree and Create Array
- Doug's question: should Create Array (and the other tree right-click commands) also get a menu bar home, perhaps a Structure menu like Creo's Structure/Modeling split? Decision: not now. The commands act on the item right-clicked in the tree; a menu bar entry has no clicked item, and the tree is working well. Doug's Creo screenshots (Assembly and Part buttons, each with New / Copy / Share) match the tree's Create New Assembly / Create Empty Part / Copy Part / Create Shared Instance, so a Structure menu mirroring them can be added later without rework.
- Discoverability goes through help instead: two topics in group "Model tree": `model-tree.md` (one entry per right-click command) and `create-array.md`. Both are in the Help window's list, so the hidden context-menu commands can be found by someone who does not know to right-click.
- The Create Array dialog's `?` window used to build its HTML in array_dialog.py. It now shows `docs/help/create-array.md` through the new `InfoWindow.set_topic()` in dialog_style.py (with the source's name appended), so there is a single text. The other dialogs' `?` windows still hold their text in code; they can move over the same way, one at a time.
- Patch script: help-pack-3.

### Help topics: Workplane menu, Fillet, Chamfer
- Seven new topics in `docs/help/`. Group "Workplanes": `wp-at-origin`, `wp-on-face` (tool `wpOnFace`), `wp-by-3-points` (`wpBy3Pts`), `wp-by-point-and-direction` (`wpByPtDir`), `wp-set` (`makeWpSet`; covers both ways of making a set: Workplane -> Set... for N evenly spaced parallel planes, and the tree's Make Workplane Set for grouping existing planes). Group "3D tools": `fillet`, `chamfer`.
- `?` + Enter reaches On face, By 3 points, Point & Direction, Fillet and Chamfer because their callback names match. At Origin and Set... have no callback, so they are found through Help -> Help Topics... only.
- Verified by Doug in the running app: a negative spacing in Workplane -> Set... builds the planes in the -W direction (now stated in the topic); a too-large fillet radius leaves the part unchanged and the terminal prints "Unable to make Fillet shape. BRep_API: command not done" (now quoted in the Fillet and Chamfer topics).
- `help_topics.GROUP_ORDER` gained "3D tools" (after "2D editing") and "Workplanes" (after "General"). Checklist: Help window section gained the new topics.
- `check_docs.py`: 0 errors. Patch script: help-pack-4.

### The Pull, Boolean, Position and Color Faces `?` windows now read help topics
- Step 2 of the help plan, first half. Each of these dialogs built its `?` text as HTML inside the .py file; the text now lives in `docs/help/` (`pull.md`, `boolean.md`, `position-part-asy.md`, `color-faces.md`) and the dialogs show it through `InfoWindow.set_topic()`, as Create Array already did. One copy of each text, shared with the Help window.
- What the dialog knows at that moment (active part, workplane, picked tools, object name, parts with picked faces) is appended below the topic as a short block, and Boolean's tool list follows the picks while its window is open. Pull's block shows only the part and workplane; the Operation and Linear/Angular choices were never shown there, and the topic does not try to keep up with them.
- One visible change: Pull's window used to show only the Linear or the Angular paragraph. The topic describes both.
- New group "Position" in `GROUP_ORDER`; the 3D tools topics were renumbered to menu order (Pull 1, Fillet 2, Chamfer 3, Boolean 6; slots left for Shell 4, Loft 5, Defeaturing 7, Move Face 8). Boolean's topic uses the dialog's own control names (Subtract, Keep Tool, Merge Seams).
- Not run in Qt here; compiled, `check_docs.py` 0 errors, 48 topics load. Patch script: help-pack-5.
