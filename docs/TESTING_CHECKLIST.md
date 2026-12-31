# Kodacad2 Manual Regression Checklist

Purpose: a quick pass through this after any change touching
`docmodel.py`, `mainwindow.py`, or `kodacad.py`, to catch regressions
before they slip in unnoticed. Each item traces back to a real bug we
hit and fixed at least once -- see `DEVELOPMENT_LOG.md` for the story
behind each one if the "why" isn't obvious.

Check off what you tested; note the date and result for anything that
fails. When a NEW bug gets fixed, add a line here for it so it can't
silently come back.

## STEP Import

- [ ] Import a STEP file containing a multi-part sub-assembly. Every
      part's real name shows in the tree (not blank / not auto-numbered).
      (Session 9)
- [ ] Import the SAME file twice into one session. Both copies show
      correct names, and the two copies are **independent**: each import
      brings its own prototypes, so editing a part inside one copy (say
      filleting an l-bracket) does NOT change the other copy. (Sharing
      happens only *within* one imported file, e.g. the two l-bracket
      assemblies inside as1 -- see Shared Instances below.)

## Session Save / Reload (do this after ANY document-mutating feature)

- [ ] Save a freshly-imported (untouched) component, reload, name and
      position both correct. (Confirms import path alone is sound.)
- [ ] Position a part or assembly that was part of the ORIGINAL loaded
      session file (never separately imported), save, reload -- name
      and position both correct. (Session 19: this case has always
      worked.)
- [ ] Position a part or assembly that came in via "Import STEP" in
      THIS session, save, reload -- name and position both correct.
      (Session 19: `manual-lathe` passes as of Session 19; a hub
      assembly with unusual internal structure -- NAUO1/NAUO2 generic
      names in its own file -- still does NOT pass. Known open issue,
      narrower than the general regression that preceded it.)
- [ ] Move MULTIPLE different parts/assemblies in one session (mix of
      2 Points and Mate/Align), save, reload -- ALL moves survived,
      not just the first.
- [ ] After any of the above, re-check colors survived too (color-
      setting logic changed alongside the naming fixes in Session 16 --
      never independently regression-tested since).

## Tree View / RMB Context Menu

- [ ] RMB on a tree item shows the menu immediately (no prior left
      click required). (Session 11)
- [ ] Set Active, Rename, Set Transparent, Set Opaque, Delete all work
      from RMB, including clicking an action again right after using
      it (not just the first time). (Session 11 for the menu itself;
      Session 16 for the "clicking an already-selected option does
      nothing" class of Qt bug -- same root cause hit again in the
      Position dialog's radio buttons.)
- [ ] Delete a leaf part, an assembly with children, one instance of a
      SHARED part (confirm the other instance survives untouched), and
      a workplane.
- [ ] Click a tree item, then create a new part (extrude/revolve/etc,
      which rebuilds the tree), then immediately RMB -> Set Active /
      Rename / Set Transparent / Set Opaque / Delete WITHOUT clicking
      a tree item again first -- confirm none of these crash with
      "Internal C++ object already deleted" (Session 41: the clicked
      item's underlying Qt object is destroyed by the tree rebuild;
      all 5 RMB handlers now correctly fall back to
      `treeView.currentItem()` in this case instead of using the
      stale reference).

## Shared Instances

- [ ] Two components in the tree that reference the same underlying
      part/assembly DEFINITION (e.g. `l-bracket-assembly_1` and `_2`
      in `as1-oc-214.stp`, which share an inner `l-bracket` part):
      editing/moving the SHARED PART shows up in both places (this is
      correct, expected behavior -- not a bug). Moving one COMPONENT
      INSTANCE's own top-level placement should NOT move the sibling
      instance's placement. (Session 13)
- [ ] Delete one shared instance -- the other instance and the
      underlying shared definition survive intact. (Session 11)
- [ ] Position (2 Points or Mate/Align) a shared instance, save,
      reload -- name and position both survive now (Session 22:
      previously any shared instance -- confirmed with
      `l-bracket-assembly_1`/`_2` -- reverted position and lost its
      name on export, a documented `STEPCAFControl_Writer` limitation
      with "partner shapes" at different locations). Confirm the
      REPOSITIONED instance is now independent -- editing it should NOT
      affect its sibling anymore (deliberate behavior change: a
      repositioned instance intentionally stops sharing geometry with
      any sibling that stays linked to the original, matching "make
      unique" in mainstream CAD tools). Confirm the UNTOUCHED sibling
      still round-trips correctly and is still linked to whatever else
      references the original shared definition.

## Viewport

- [ ] RMB click (not drag) on the viewport does a clean Fit All, no
      residual zoom drift on subsequent mouse movement. (Session 12)
- [ ] LMB rotate and MMB pan still feel normal (these were never
      broken, but worth a sanity check after any `koda_viewport.py`
      change).
- [ ] AIS_ViewCube (Session 38): appears in the corner with visible
      X/Y/Z axes colored red/green/blue. Click a cube face, edge, and
      corner -- each should animate the camera to the corresponding
      standard view. Click the ViewCube while a part is also under
      the cursor location in the 3D scene behind it -- confirm the
      click is consumed by the ViewCube only, not ALSO triggering
      Kodacad's own part-selection logic. Try it during an active
      Dynamic/manipulator session too, to confirm no conflict with
      Session 23's mouse-gesture interception. Confirm it SURVIVES a
      redraw -- load a session file, do a Position move, RMB delete
      something, drag-reparent in the tree -- the ViewCube should
      still be there after every one of these, not just at startup
      (root cause: `redraw()`'s `context.RemoveAll()` wipes the whole
      AIS context, not just part geometry -- fixed by re-adding the
      ViewCube at the end of `redraw()` itself, covering every call
      site that wipes the context, not just the one Doug first
      noticed).

## Position Dialog

(Restyled in the minimal style on 2026-11-17: Frame row World/Workplane/Pick,
icon bar with **✔** = Done, **✖** = Cancel. Older wording below that
mentions "Done"/"Nudge" buttons means those icons/controls.)

- [ ] Pre-select a part/assembly in the tree, open Position -- the
      full breadcrumb path (not just a bare name) shows at the top.
      (Session 16 -- disambiguates shared instances.)
- [ ] 2 Points: neither picked point needs to be on the moving part --
      only the distance between them matters. Try picking both points
      on an unrelated part purely as a reference distance (confirmed
      real workflow, Session 16).
- [ ] Mate/Align Step 1: pick two faces, Mate rotates them to opposed
      normals, Align to parallel. Click Mate (or Align) a SECOND time
      in the same dialog session without switching away first -- it
      must start a new pick sequence, not silently do nothing.
      (Session 16 -- Qt `toggled` vs `clicked` bug.)
- [ ] Reverse re-applies the last Mate/Align move with the opposite
      mode using the SAME picks, without re-prompting.
- [ ] Mate/Align Steps 2 and 3 (Session 33, UNTESTED as of this
      writing): apply Mate or Align a SECOND time on the same item
      (not switching Method in between) -- confirm it rotates WITHIN
      the plane Step 1 already established (about the same axis),
      not a fresh independent flush-rotation that could undo Step 1's
      constraint. Status bar should read "step 2 of 3, 1 DOF left."
      Apply a THIRD time -- should be pure translation along the one
      remaining free direction, status bar reading "fully constrained
      (3 of 3)." Try a 4th Mate/Align attempt at that point -- should
      refuse with a clear message, not silently do something. Test
      Back after 2-3 steps -- confirm it correctly steps back through
      Step 3->2->1->0, not just undoing position while leaving the
      step counter wrong. Test Reverse after Step 2 specifically
      (previously only worked correctly for Step 1). Switch to 2
      Points or Dynamic mid-sequence (after Step 1 or 2), then back to
      Mate Align -- confirm it starts over at Step 1 (Clean Slate),
      not continuing where it left off.
- [ ] Align Axis (Session 35, UNTESTED as of this writing -- per
      Doug's original PDF design, NOT Basicad's standalone version):
      Mate/Align a face first (Step 1), then choose Align Axis
      instead of Mate/Align again -- pick a hole on the moving part,
      then a hole on the fixed part. Confirm it pins the two holes'
      axis-vs-mated-plane intersection points together (translation
      only, no rotation) and status bar reads "step 2 of 3, 1 DOF
      left." Try Align Axis BEFORE Step 1 (fresh Position, no Mate/
      Align yet) -- should refuse with a clear message, not start
      picking. Complete with a final Align (face pick) -- should be
      pure rotation (spin) about the mated axis, pivoting at the
      pinned hole point, not translating the part as a side effect.
      Confirm Reverse is disabled (greyed out) immediately after
      Align Axis's own pin step, since there's no mate/align choice
      to flip there. Confirm Back correctly unwinds Step 3 -> Align
      Axis pin -> Step 1 -> start. Also worth trying: pick a non-
      circular edge (e.g. a straight edge) when Align Axis is
      expecting a hole -- should show a friendly rejection message,
      not crash.
- [ ] Standalone Align Axis (Session 36, UNTESTED as of this writing
      -- "bolt in a hole"): as the FIRST thing in a Position session
      (no prior Mate/Align), choose Align Axis -- should pick
      CYLINDRICAL FACES this time (not circular edges), e.g. a bolt
      shaft's outer surface and a hole's inner wall. Confirm both
      axes become coincident (position AND orientation), status bar
      reading "step 1 of 3, 2 DOF left." Pick a non-cylindrical face
      -- should reject cleanly. Continue with Mate or Align (face
      picks) -- should translate along the now-shared axis only,
      with a 180-degree flip if the current face relationship doesn't
      match Mate vs Align (e.g. clicking Mate when the faces are
      currently same-direction should visibly flip the part, not
      just translate it wrong-way). Reverse should work here (this
      step DOES have a real mate/align choice, unlike the axis
      alignment itself). Finish with a final Align -- pure spin about
      the shared axis. Confirm Back correctly unwinds all 3 steps.
      Also confirm choosing Align Axis mid-sequence (after a normal
      Mate/Align Step 1, i.e. mate_align_step==1) still correctly
      goes to the OTHER Align Axis role (circular-edge pin, Session
      35) rather than this one -- same button, different picking mode
      depending on which step you're on.
- [ ] Back undoes the last applied step and restores the exact prior
      position.
- [ ] Status bar messages are short enough to read in full, not
      truncated by the window width. (Session 20)
- [ ] Save + reload after using Position -- see the Session Save /
      Reload section above; this is the step most likely to reveal a
      regression that looked fine in the live session.
- [ ] Dynamic (Session 23; translate-drag + Nudge CONFIRMED working --
      Doug used this to precisely mate the lathe assembly to the
      plate, centered, using Nudge values computed from the
      calculator's edge-length key. Gizmo-jump-to-sibling and a crash,
      both traced to set_component_location()'s parent-resolution
      logic, fixed in Session 25.): drag a translate arrow, drag a
      rotate ring, both move the part live and show status-bar
      feedback during the drag. Position an ASSEMBLY with multiple
      parts -- confirm the WHOLE thing moves together during the drag,
      not just one part of it. After releasing, use Nudge (dX/dY/dZ +
      rX/rY/rZ + Apply) to add an exact correction on top of the rough
      drag -- rotation nudge specifically has NOT yet been cleanly
      tested (every attempt so far happened to hit the shared-parent
      limitation first; try it on something whose parent is NOT
      shared). Click Back while Dynamic is active -- confirm no stale/
      orphaned gizmo is left on screen and the manipulator still works
      afterward if you drag again. Switch from Dynamic to 2 Points or
      Mate/Align mid-session -- confirm the gizmo disappears cleanly.
      Click Done, or close the dialog, while a gizmo is attached --
      confirm it's removed.

## Create/Modify (fillet, chamfer, shell, pull, loft, Boolean, etc.)

- [ ] Try fillet, chamfer, shell, pull, loft, Boolean, Defeaturing and Move Face with NO
      Active Part set -- each must show a MODAL warning immediately
      (before any edge/face picking starts), not a console-only
      message, and not a crash. (Session 20: crash from catching the
      wrong exception type. Session 21: catching it correctly wasn't
      enough on its own -- the check fired only after a full 12-edge
      fillet's worth of picking was already done; moved to fire at the
      moment the menu item is clicked instead, and made modal so it
      can't be missed.)
- [ ] Set an Active Part, fillet a batch of edges (the OCCT "Bottle"
      tutorial's 12-edge fillet is a good stress case), shell, pull (add
      and remove material) -- all still produce correct geometry and update the
      tree/display correctly.

## Added for 2.6.0 (features since 2.5.0)

- [ ] Pull: set the 8 s test delay (`KODACAD_BOOLEAN_TEST_SLEEP=8`),
      run an Add Material pull on an existing part -- a busy box with
      Cancel appears after about half a second; Cancel leaves the part
      unchanged and KodaCAD responsive. Repeat with Remove Material and
      with Loft cut/fuse.
- [ ] Boolean (Subtract / Add / Intersect, Keep Tool, Merge Seams) gives
      the expected result; a hollow loft (outer minus inner) works.
- [ ] Loft plain and hollow through a Workplane Set.
- [ ] Create Array (Linear and Angular) from the tree RMB menu.
- [ ] Make Workplane Set from the tree RMB menu; Workplane -> Set....
- [ ] Save as STEP (at origin)... on a part and on an assembly that was
      moved: the file opens elsewhere with the item at the origin and
      the full structure (not just a header).
- [ ] Drag an item onto "/" in the tree: it moves under the document
      root, stays there after later deletes, and the terminal prints a
      `[reparent]` line.
- [ ] Move Selected Here: select two parts and an assembly (Ctrl-click
      in the tree, then again with a box in the viewport), right-click
      a different assembly far down the tree. The menu says "Move 3
      Selected Here"; they move, nothing jumps in space, the status bar
      says so, and ONE Ctrl+Z puts everything back. The command is gray
      on a plain part, on `/` with nothing selected, and when the only
      selected row is already inside the target. Selecting an assembly
      and right-clicking one of its own children moves nothing and
      says why. With a shared assembly as the target, every instance of
      it shows the new children. Time it on the 300 MB file: one
      parse at the end, not one per item.
- [ ] Move Selected Here with a BOX selection: hide everything except
      rod-assembly_1 and one nut-bolt-assembly, box-select, right-click
      the target. The menu says "Move 2 Selected Here", the status bar
      reports 2 whole assemblies, and no empty shells are left behind.
      One part picked alone moves alone. Moving a nut-bolt-assembly out
      of l-bracket-assembly_1 removes it from _2 as well (shared
      definition), the status bar says so, and one Ctrl+Z restores both.
- [ ] Picking toggle: Utility -> Accurate Picking is UNticked at startup.
      Load Session of as1-oc-214: it displays, and no part prints a `nurbs`
      stage. Hover a cylinder: it may highlight in the wrong place (the
      known trade-off). Utility ->
      Refine Picking of Visible Parts: the status bar reports N parts, the
      cylinders now highlight correctly, and a second Refine says there is
      nothing to refine.
- [ ] Hide / show an assembly in the tree: the viewer refreshes once, and
      a big assembly prints one `[perf] hide/show` line.
- [ ] Hide an assembly, then show it again: the second show is near
      instant, and the `[perf] hide/show` line counts the parts re-shown
      from kept objects. Hide a part, change its color (or make it
      transparent) while it is hidden, then show it: it has the NEW color.
      Hide a part, move it with the Position dialog, show it: it is in the
      new place. Hover and click a re-shown part: it highlights and
      selects like any other.
- [ ] Load a session with some parts already hidden: the first show of one
      of them builds it (slower); hiding and showing it again is instant.
- [ ] Concentric Constr Circle: pick the circle, then type a radial
      offset at once, without clicking in the line edit first.
- [ ] Empty part color: Create Empty Part, make a workplane with a
      profile, save, reload, then Pull the profile into the part: it has
      the usual new-part color (olive), not gray.
- [ ] Loading box: open a STEP file (also a big one, and several times in
      a row): the "Loading <file> ..." box always shows its text and bar
      while the file is read.
- [ ] Tree defaults: load a session or file with nested assemblies: the
      top-level rows are open and every assembly inside them is collapsed.
      Move an assembly (drag, and Move Selected Here) into another one: it
      arrives collapsed, its sub-assemblies inside it collapsed, and the
      rows you had open or closed elsewhere are unchanged.
- [ ] Moved items keep their state: hide a part and make another
      transparent, hide some parts inside an assembly, then move the part,
      the other part and the assembly (drag, and Move Selected Here). Each
      keeps its checkbox and its transparency, in the tree and the
      viewport, and nothing hidden flashes up while the move runs.
- [ ] Shared prepared shapes: in a session with several visible parts,
      Move Selected Here (and a tree drag) to another assembly. The
      terminal prints a `[cache] reconcile:` line with most parts "shown
      from a shared prepared shape" and few or none "prepared from
      scratch", and the parts look the same and are in the same places.
      Undo (Ctrl+Z) and redo: the same. Two shared instances (as1-oc-214's
      two l-brackets): hover and select each; fillet one: both change.
      With Accurate Picking ticked, repeat a move: parts still pick right.
- [ ] With the section view on, hide and show a part: it is cut like the
      rest. Pose a mechanism with some parts hidden, close it, show them:
      they are where the document puts them.
- [ ] Big file (300 MB), Accurate Picking off: time the load. The terminal
      prints `[redraw] 25/N parts` progress and one `[perf] redraw:` line
      with the total time and the cost of the single viewer update. The
      viewport stays blank until the end.
- [ ] The Session 60 two-can repro (save, reload): with Accurate Picking
      unticked the cans may mis-pick; Refine Picking of Visible Parts, or
      tick it and reload, and every side of both cans highlights again.
- [ ] MMB drag in the outer ring of the viewport spins the view about the
      line of sight; RMB menu -> Level View (Z up) puts Z up.
- [ ] RMB menu -> View by Curr WP (just below Fit): the view turns to look
      straight down the active workplane, U to the right, V up; it works
      during an operation, keeps the zoom and pan, and with no active
      workplane it only shows a message. Try a workplane on a tilted face.
- [ ] Animate Mechanism: `crane_lift.py` plays; Export video... makes an
      .mp4 (needs ffmpeg).

## 2D Translate / Rotate (Dec 2026)
Toolbar: two new buttons just below Slot / 2D Fillet. Geometry elements
only (construction lines and circles are left alone). 2D edits are not
undoable, so try these on a scratch workplane.
- [ ] Translate: click one line (turns orange), click a second, Enter,
      pick FROM, move the cursor (yellow ghost follows), click TO: the
      elements are moved; the tool restarts at the select step.
- [ ] Clicking a selected element again un-selects it; box select picks
      several; clicking something that is not a geometry element is
      ignored.
- [ ] Translate array: type 4, Enter (nothing selected: it waits), select
      a slot (4 pieces), Enter, FROM, TO: the original stays and 3
      copies follow at 1x, 2x, 3x the offset. Total number 1 = move.
- [ ] Typed points: at FROM / TO / center, `x,y` works (in the current
      units).
- [ ] Rotate: select a slot, Enter, pick a center, type 30, Enter: a
      ghost shows it rotated; Enter again applies. Counter-clockwise
      seen looking down the workplane.
- [ ] Rotate array: select a slot, type 6, Enter, center, 60, Enter,
      Enter: six slots, 60 degrees apart. Arcs and circles rotate too.
- [ ] Zero angle / same FROM and TO: a message, nothing changes.
- [ ] End Operation (middle click) at any step: ghost and orange
      highlight disappear (on the next mouse move at the latest).
- [ ] Save / reload: the moved and copied geometry comes back.

## Help window (Dec 2026)
- [ ] Help menu (right end of the menu bar) -> Help Topics...: a window
      opens with the topic list on the left (groups General, 2D
      construction, 2D geometry, 2D editing, each in toolbar order)
      and a welcome text on the right; it stays open while you work.
- [ ] Clicking topics in the list shows each recipe; headings,
      numbered steps and bold render properly. The "See Sketching
      basics" link opens that page in the same window; Back returns.
- [ ] Start Translate, type ? in the line edit and press Enter: the
      window opens (or comes forward) at Translate, and the tool is
      still running with its prompt unchanged. Same for Rotate.
- [ ] Every 2D tool: start it, type ? + Enter: the window shows that
      tool's topic (try Slot, Parallel Construction Line, 2D Fillet,
      Project Face Edges). With no tool running it shows the welcome
      text.
- [ ] Help -> What's This? (then click a tool): the cursor changes to
      an arrow with a ?; clicking a toolbar button opens the Help
      window at that button's topic, and no tool is started. This
      includes End Operation and the four Delete buttons. If a small
      bubble appears instead of the window, the event filter did not
      fire (report it; the bubble holds the topic's first paragraph).
- [ ] Shift+F1 does the same as the menu item.
- [ ] Edit a topic file while KodaCAD runs, close and reopen the window
      (or press ? again): the new text shows.
- [ ] Help topics "The model tree and its right-click menu" and "Create
      Array" (group Model tree) are in the list and read correctly.
- [ ] The Create Array dialog's ? button still shows/hides its details
      window beside the main window; the text is the Create Array
      topic, with the source's name at the bottom.
- [ ] Workplane topics (group Workplanes: At Origin, On face, By 3
      points, Point & Direction, Workplane Sets) and 3D tools (Fillet,
      Chamfer) are in the list. Start Workplane -> On face, By 3
      points, Point & Direction, Fillet and Chamfer in turn and type ?
      + Enter: the window opens at that tool's topic and the tool goes
      on. Check the steps in each topic against what the tool really
      asks for.
- [ ] The ? windows of Pull, Boolean, Position (Part/Asy) and Color Faces
      show the same text as their topics (Help -> Help Topics...), with
      the current part / workplane / tools / object / picked parts
      listed at the bottom. In Boolean the tool list follows your picks
      while the window is open; Pull's block shows only the part and
      workplane (the Operation and Linear/Angular choices are not shown).
- [ ] Move Face's ? window shows the Move Face topic, with the part
      (and any status / preview / advice text) at the bottom. Its link
      "Aligning one face to another" opens the Help window on that page
      (Back returns nowhere; pick any topic to leave it). Check each
      sentence of the topic against what the dialog does, especially the
      To Face paragraph and the colors.
- [ ] Ctrl++ (or Ctrl+=), Ctrl+- and Ctrl+0 zoom the Help window's text
      and a ? window's text (anywhere in that window), and Ctrl+0
      restores the size. In Move Face's ? window click the link
      "Aligning one face to another": the page opens in that same ?
      window and its Back button returns to the Move Face topic (the
      Help window is not involved). Closing and reopening the ? window
      starts on the topic again.
- [ ] The ? windows of Shell and Defeaturing show their topics, with
      the part at the bottom (Defeaturing also names the chosen Method
      and its one-line instruction, which follow the Method choice).
      Loft has no dialog: find its topic through Help -> Help Topics...
      (group 3D tools, in menu order: Pull, Fillet, Chamfer, Shell,
      Loft, Boolean, Defeaturing, Move Face). Check the Loft steps
      against a real hollow loft.
- [ ] Help -> Help Topics... has groups File (Save and Load Session,
      Import and Export STEP), Edit (Undo and Redo), Position (Workplane,
      Part/Asy) and Views (Mouse and view). Read each against the real
      behavior; in Mouse and view check the wheel (zoom), the viewport
      menu items and whether an RMB click ALSO fits the view.
- [ ] Help -> Help Topics... -> Utility -> Calculator: try `5 ENTER 3 *`
      (15); Sin of 30 (0.5); Dist, Len, Rad and Ang once each; send X to a
      dialog's field after clicking in it, and to a 2D tool's prompt.
      Mouse and view: the view cube / Select Mode wording.
- [ ] Damage a topic file (delete its help block): the window says
      which file and why, and KodaCAD does not crash.

## Known Open Issues (not yet fixed -- don't re-report, do check they haven't gotten WORSE)

- **Imported top-level assemblies surviving save/reload -- FIXED
  Session 52, pending real-world verification.** The long-standing
  limitation (Sessions 14-30: an imported assembly-with-children came
  back from save/reload with a blank NAUO name and identity location,
  despite the in-memory document being correct right up to the write)
  was root-caused in Sessions 51-52: XCAFDoc_Editor.Extract_s
  produces label structures STEPCAFControl_Writer cannot generate
  proper NAUOs for, while natively-built label-based structures round
  trip correctly (including through RemoveComponent+AddComponent
  reposition cycles). add_component_from_label now rebuilds imported
  structure natively (rebuild_imported_structure, memo-guarded so
  sharing within an imported file is preserved), validated end-to-end
  by smoke_test_production_fix.py: name, location, AND sharing all
  survived. VERIFY IN THE REAL APP after any change touching this
  path -- and at least once now that the fix is new:
  - Import manual-lathe.stp into an as1-oc-214 session; check every
    nested part name appears correctly in the tree, and colors show.
  - Reposition the imported assembly (Position dialog), save, reload:
    name, location, and nested names must all survive. Cross-check in
    CAD Assistant.
  - Import a file containing an internally-SHARED sub-assembly;
    confirm after save/reload that the shared instances still
    reference ONE product (not silently duplicated).
  - RESOLVED (Session 54): the Session 22 unshare-on-reposition has
    been REMOVED entirely -- smoke_test_shared_reposition.py confirmed
    repositioning one of multiple shared instances round-trips
    cleanly (names, locations, AND sharing preserved) for both leaf
    parts and assemblies-with-children. Repositioning a shared
    instance now keeps it genuinely shared. Regression checks:
    RMB Create Shared Instance on a part and on an assembly, move the
    new instance via the Position dialog, save, reload -- both
    instances must survive with correct locations AND still reference
    ONE underlying product (check in CAD Assistant: one product,
    multiple occurrences). Also: RMB Create New Assembly under as1,
    move a part into it, save, reload -- the new assembly and its
    content must survive. (An EMPTY new assembly may legitimately not
    survive -- populate before saving.)
- Repositioning a child within a shared parent assembly (e.g. moving
  `l-bracket` inside `l-bracket-assembly_2`) PROPAGATES to every
  instance of that parent (`l-bracket-assembly_1` too) -- this is
  intended behavior, not a bug, matching how shape edits already
  propagate to shared instances (confirmed with Doug, Session 31,
  after Sessions 24/25 briefly and incorrectly treated this as
  something to refuse). Test: move a shared child via 2 Points, confirm
  BOTH parent instances show the correction, and it survives save/
  reload.
- The AIS_Manipulator gizmo jumping to a sibling occurrence after
  releasing a drag on a SHARED child (Session 23/24 report) -- FIXED
  (Session 32): `set_component_location`'s uid-recovery took the
  first matching label unconditionally, which for a shared child was
  always whichever parent `parse_doc()`'s tree walk visits first in
  document order (assy_1 before assy_2), regardless of which sibling
  was actually selected. Now prefers the occurrence reached through
  the SAME parent the operation started from. Test: select the L-
  bracket via assy_2 specifically, Dynamic-drag it, confirm the
  dialog's breadcrumb and the gizmo both stay anchored to assy_2
  after releasing, not jump to assy_1. Known remaining limitation:
  only resolves one level of sharing ambiguity -- a shared child
  under a shared grandparent (nested two levels deep) could still hit
  a similar issue, not currently tested.
- The AIS_Manipulator captures LMB drags whenever the cursor has
  HOVERED over it -- not requiring a click on a handle first -- and
  keeps capturing until the cursor moves away without hovering it
  again. CONFIRMED (Session 39) to also happen in Basicad -- a real
  characteristic of the manual `HasActiveMode()`-check pattern both
  codebases share, not a Kodacad-specific porting error. Doug's own
  characterization (Session 39): predictable and avoidable in
  practice once you know it's hover-based, not click-based -- "I
  think I can live with that." Scaling was never actually disabled
  (the old code guessed three wrong attribute names); fixed with the
  confirmed-correct `AIS_MM_Scaling` import -- this part IS a real
  fix, kept. A separate reliability attempt (`DetectedInteractive()`
  as a second gate) correlated with an application crash (no terminal
  output -- likely native-level) and was reverted (Session 39) rather
  than pursued further. Test: hover the manipulator then drag from
  elsewhere -- confirm it captures (expected, live-with-it behavior);
  drag without ever hovering it -- confirm normal camera orbit works
  (not captured). Confirm scaling handles no longer scale.
- Positioning an imported hub assembly (`clamping-hub-assembly.step`)
  does not survive save/reload. DEFERRED (Session 22): confirmed its
  `NAUO1`/`NAUO2` blank names are present in the file's own original
  source, before any Kodacad involvement -- a pre-existing data-
  quality issue in that file, not necessarily the same bug as the
  shared-instance fix above. Whether it's the same root cause (true
  sharing between NAUO1/NAUO2) was never confirmed. Set aside after
  diminishing returns; revisit the open question above before
  assuming it's fixed OR assuming it's a new bug.
- Mate/Align's full 3-2-1 workflow (Steps 1/2/3, with real DOF
  tracking) was built in Session 33 -- UNTESTED as of this writing.
  Until confirmed working, treat the old Session 16 limitation
  ("applying Mate twice in a row does NOT preserve the first mate's
  constraint") as possibly still present.
- "Align Axis" constraint is disabled -- needs its own hole/cylinder
  axis-picking machinery, separate from Mate/Align's face-picking,
  not built yet.

## Save/Import Cycle Idempotency (Session 56)

The '////' accumulating-wrapper fix (Basicad item 30 ported). Run
after any change touching save_step_doc, load_stp_cmpnt, or
add_component_from_label:

- Save a session whose root is '/' with a single assembly child
  (e.g. '/' -> as1_1) -- terminal must print "[save_step_doc]
  unwrapping '/' chain -- exporting 'as1' as the file root", and the
  file opened in CAD Assistant must show as1 at top, no '/'.
- Import a saved SESSION file (root '/') into a live session --
  terminal must print "[load_stp_cmpnt] unwrapping '/' session
  wrapper", and the file's children must land under the current root
  at their saved positions, with NO new '/' level in the tree.
- Full cycle: save -> import into fresh session -> save -> import
  again. The Position dialog path for any part must show exactly one
  leading '/', never '// ...', after any number of cycles.
- Import of a NORMAL (non-session) STEP file (root is a real
  assembly, e.g. as1-oc-214.stp or a vendor part) must behave exactly
  as before -- no unwrap message, structure unchanged.

## Naming Round-Trip (Session 57)

Run after any change touching add_component, change_label_name, or
save_step_doc's export unwrap:

- Create a new part (e.g. 'button') in a session. Tree must show
  'button_1' (occurrence) -- the product carries 'button'. Save,
  open the file in CAD Assistant: the part's name MUST display there.
  (CAD Assistant and FreeCAD display PRODUCT names -- confirmed
  empirically via probe_names.py, Session 57 cont'd. A node showing
  'Open CASCADE STEP translator X.Y' means an UNNAMED product
  reached the writer -- check the terminal for
  [repair_unnamed_products save] prints, which identify the leak.)
- RENAME the top assembly (RMB > Rename on the item under '/'),
  save, reload the session: the new name must survive. Also open the
  saved file in CAD Assistant -- the root must carry the new name.
  (Guards against the Session 56 export-unwrap regression that
  silently discarded top-assembly renames.)
- RENAME the root free shape itself (the '/' item or a root-level
  session name, a 4-part entry) -- must not crash, name must apply.
- probe_names.py <file.step> on any saved session shows all three
  name populations at once (raw PRODUCT names, raw NAUO names,
  reader's tree) -- blank NAUO second fields are the thing to watch
  for.

## RESOLVED (Session 60): the save/reload pick bug (was: the 'button' part)

One specific part in Doug's manual-lathe session -- 'button', history:
shape-add at root, multiple drag-reparents, chopped via mill, exported
through the rebuild-unwrap, product name repaired -- has a nonstandard
document structure: pickable in Kodacad only via rays through its
bottom face, and in CAD Assistant its cylindrical surface picks fine
but highlights the PARENT ASSEMBLY in the tree (unique in the model).
RESOLVED: root cause was OCCT 7.7+'s analytic cylinder selection
(Select3D_SensitiveCylinder) mishandling the STEP reader's
reversed-axis/negative-V cylinder parametrization -- the pickable
wall was built displaced one height below the visible face. Fixed by
display-only NurbsConvert in draw_shape (surfaces become BSplines,
analytic path ineligible, selection falls back to triangulation).
Regression check: create a curved part, save the session, reload,
and hover the curved face from edge-on -- it must highlight. Known
cosmetic: patch-seam edges in highlight wireframes. Full saga in
DEVELOPMENT_LOG Session 60.

## Undo/Redo (Session 61, option (b))

- Each of these, done then Ctrl+Z then Ctrl+Y, must restore/re-apply
  exactly (tree AND viewport): create part, pull (add and remove
  material), rename, delete, create assembly, shared instance,
  drag-reparent, import STEP component, fillet/shell/Boolean/loft.
- Position dialog: several moves + Back steps, then Done -- ONE
  Ctrl+Z afterward must undo the WHOLE placement as a unit. Back
  inside the dialog must still step moves individually.
- Undo past the first operation of a fresh session -> empty document
  must not crash (parse_doc empty-doc guard).
- Load a session -> undo history must be empty (Nothing to undo).
- Known scope: workplanes / 2D sketch state are NOT restored by
  undo (outside the OCAF document).

## Part Rename (Session 61)

- Rename a part (e.g. to 'can'): Kodacad tree shows 'can_1'; save;
  open in CAD Assistant/FreeCAD -- the part MUST display 'can'
  (product renamed too). A stale old name in CA/FC = the occurrence-
  only rename bug is back.
- Rename the top assembly: new name must survive save/reload and
  display in all three viewers (tree shows the _1-suffixed
  occurrence; exported root carries the base name).
- Redo shortcut: BOTH Ctrl+Y and Ctrl+Shift+Z must trigger redo.

## Scaled displays (2026-12-31)

Qt mouse positions are logical pixels; OCCT counts device pixels. A 4K
monitor at 150% or 200% showed the highlighted face offset from the
cursor. Linux at 100% never shows it, so test with a forced scale:

- Start with `QT_SCALE_FACTOR=2 uv run python kodacad.py`, again with
  `QT_SCALE_FACTOR=1.5`, and once with `QT_SCALE_FACTOR=1`.
- Hover over a part: the face under the cursor (and only that face) lights.
- Click a face, an edge and a vertex in a face-pick tool (Workplane > On
  face, fillet): the one under the cursor is picked.
- 2D: the snap marker sits on the nearest catch point, about 12 logical
  pixels from the cursor, and a click lands on it.
- Wheel zoom centres on the cursor. View cube corners and faces respond.
- Position > Dynamic: the gizmo arrows grab where the cursor is.
- No black region; the view fills the window.

## Workplane from two faces (2026-12-31)

- Workplane -> On face: click a face, then the SAME face again; then a face
  parallel to it (the opposite side of a block). Each time the status bar
  asks for a face at an angle, the terminal stays quiet, and the first face
  is kept. Then click an adjacent face: the workplane is made.
- Workplane -> Point & Direction: click a point, a face, then the same face
  (or the opposite one): same message; an adjacent face then works.
- Nothing prints "TOLERANCE" at start-up.
