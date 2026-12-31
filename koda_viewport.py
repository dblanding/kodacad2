"""
koda_viewport.py

Viewport for kodacad2 -- OCP + PySide6 replacement for PythonOCC's qtDisplay.

Uses the same proven initialization pattern as Basicad's assembly_viewer.py
with WA_NativeWindow + WA_PaintOnScreen attributes.

Provides:
  self._display  -- DisplayShim for mainwindow.py compatibility
  self.context   -- AIS_InteractiveContext
  self.view      -- V3d_View
"""

from OCP.AIS import AIS_Shape, AIS_InteractiveContext, AIS_ViewController
from OCP.TopAbs import TopAbs_VERTEX, TopAbs_EDGE, TopAbs_FACE, TopAbs_SHAPE
from OCP.Aspect import Aspect_ScrollDelta
from OCP.Graphic3d import Graphic3d_Vec2i
from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget


class DisplayShim:
    """
    Compatibility shim exposing the PythonOCC display interface
    that mainwindow.py expects from canvas._display.
    """

    def __init__(self, context, view, viewport):
        self.Context = context
        self._view = view
        self._viewport = viewport
        self.selected_shape = None
        self._select_callbacks = []

    def FitAll(self):
        self._view.FitAll()
        self._viewport.update()

    def Repaint(self):
        self.Context.UpdateCurrentViewer()
        self._viewport.update()

    def DisplayShape(self, shape, color=None, transparency=None, update=False):
        try:
            # Convert gp_Pnt to TopoDS_Vertex if needed
            from OCP.gp import gp_Pnt
            if isinstance(shape, gp_Pnt):
                from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
                shape = BRepBuilderAPI_MakeVertex(shape).Vertex()
            ais = AIS_Shape(shape)
            self.Context.Display(ais, False)
            if color:
                if isinstance(color, str):
                    color = self._named_color(color)
                self.Context.SetColor(ais, color, False)
            if transparency is not None:
                self.Context.SetTransparency(ais, transparency, False)
            if update:
                self.Context.UpdateCurrentViewer()
                self._viewport.update()
            return ais
        except Exception as e:
            print(f"DisplayShape failed: {e}")

    def _named_color(self, name):
        color_map = {
            'WHITE': Quantity_Color(1, 1, 1, Quantity_TypeOfColor.Quantity_TOC_RGB),
            'RED':   Quantity_Color(1, 0, 0, Quantity_TypeOfColor.Quantity_TOC_RGB),
            'GREEN': Quantity_Color(0, 1, 0, Quantity_TypeOfColor.Quantity_TOC_RGB),
            'BLUE':  Quantity_Color(0, 0, 1, Quantity_TypeOfColor.Quantity_TOC_RGB),
        }
        return color_map.get(name.upper(),
            Quantity_Color(1, 1, 1, Quantity_TypeOfColor.Quantity_TOC_RGB))

    def _set_selection_mode(self, shape_type, extra_shape_type=None):
        """extra_shape_type activates a SECOND concurrent selection
        mode (Session 64's 3D Ctrl+Shift center-catch: vertex mode
        also wants edges pickable). Session 66 fix: this used to be a
        separate Context.Activate() call made by the CALLER, after
        this method had already run _redeactivate_never_pick() --
        Context.Activate(mode) with no object is the GLOBAL overload,
        so that second, unguarded call silently re-armed every
        never_pick scenery object (2D construction circles, clines,
        csegs, carcs, workplane panes) for edge selection, with
        nothing re-deactivating them afterward. Folding BOTH
        activations in here, with _redeactivate_never_pick() always
        LAST regardless of how many modes were activated, makes that
        bug structurally impossible to reintroduce -- no caller can
        add a second Activate() without going through this method."""
        if shape_type is None:
            self.Context.SetAutoActivateSelection(True)
            try: self.Context.Activate(0)
            except Exception: pass
            self._redeactivate_never_pick()
            return
        mode = AIS_Shape.SelectionMode_s(shape_type)
        try: self.Context.Deactivate(0)
        except Exception: pass
        self.Context.Activate(mode)
        if extra_shape_type is not None:
            try:
                self.Context.Activate(
                    AIS_Shape.SelectionMode_s(extra_shape_type))
            except Exception:
                pass
        self._redeactivate_never_pick()

    # --- never-pick registry (Session 63, Doug's pick-barrier saga):
    # Context.Activate(mode) with no object is GLOBAL -- it re-arms
    # every displayed object, including display-only scenery that was
    # individually Deactivated (the wp pane blocked face picks this
    # way: deactivated at display, re-activated by every tool start).
    # Scenery registers here, and every mode change re-deactivates it.

    def add_never_pick(self, ais):
        if not hasattr(self, "never_pick"):
            self.never_pick = []
        self.never_pick.append(ais)
        try:
            self.Context.Deactivate(ais)
        except Exception:
            pass

    def remove_never_pick(self, ais):
        try:
            self.never_pick.remove(ais)
        except (ValueError, AttributeError):
            pass

    def _redeactivate_never_pick(self):
        for ais in getattr(self, "never_pick", []):
            try:
                self.Context.Deactivate(ais)
            except Exception:
                pass

    def SetSelectionModeVertex(self):
        # Edge selection activated CONCURRENTLY (Doug: Ctrl+Shift
        # should catch the center of a circular 3D edge, same as the
        # 2D engine's center mode) -- via _set_selection_mode's
        # extra_shape_type, so the never-pick safety net covers it.
        # _on_click converts edge picks to a center vertex ONLY
        # while Ctrl+Shift is held, and otherwise discards them so
        # plain vertex-mode behavior is unchanged.
        self._set_selection_mode(TopAbs_VERTEX,
                                 extra_shape_type=TopAbs_EDGE)
        self._viewport._vertex_center_pick_active = True

    def SetSelectionModeEdge(self):
        self._viewport._vertex_center_pick_active = False
        self._set_selection_mode(TopAbs_EDGE)

    def SetSelectionModeFace(self):
        self._viewport._vertex_center_pick_active = False
        self._set_selection_mode(TopAbs_FACE)

    def SetSelectionModeFaceOrEdge(self):
        # Faces AND edges pickable together (Position's picked gizmo
        # frame: cylinder / flat face / circular or straight edge).
        # Same concurrent-mode mechanism as SetSelectionModeVertex.
        self._viewport._vertex_center_pick_active = False
        self._set_selection_mode(TopAbs_FACE, extra_shape_type=TopAbs_EDGE)

    def SetSelectionModeShape(self):
        self._viewport._vertex_center_pick_active = False
        self._set_selection_mode(TopAbs_SHAPE)

    def SetSelectionModeNeutral(self):
        self._viewport._vertex_center_pick_active = False
        self._set_selection_mode(None)

    def register_select_callback(self, callback):
        self._select_callbacks.append(callback)

    def unregister_callback(self, callback):
        if callback in self._select_callbacks:
            self._select_callbacks.remove(callback)

    # Session 173: a completed box-select is also reported ONCE, as the
    # list of selected AIS objects, to these callbacks (the tree sync).
    # While the per-shape callbacks run, box_selecting is True so the
    # single-pick highlight sync can stand aside (it used to run once
    # per shape, each time scanning every part -- very slow on big
    # models).
    box_selecting = False

    def register_box_callback(self, callback):
        if not hasattr(self, "_box_callbacks"):
            self._box_callbacks = []
        self._box_callbacks.append(callback)

    def call_box_callbacks(self, ais_list):
        for cb in getattr(self, "_box_callbacks", []):
            try:
                cb(ais_list)
            except Exception:
                import traceback
                print("Box-select callback error:")
                traceback.print_exc()

    def call_select_callbacks(self, shape, *args):
        self.selected_shape = shape
        # PythonOCC callbacks expected (shapeList, *args) where shapeList
        # is a list of selected shapes. Wrap single shape in a list.
        # Extra args (e.g. the selected AIS object, Session 60) pass
        # through to callbacks that want them; operation callbacks
        # absorb them via their own *args.
        shape_list = [shape] if shape is not None else []
        for cb in self._select_callbacks:
            try:
                cb(shape_list, *args)
            except Exception:
                # str(e) alone can be empty for some exception types
                # (confirmed: this is exactly why "Select callback
                # error: " was printing with nothing after it) -- print
                # a full traceback so the actual failure is visible.
                import traceback
                print("Select callback error:")
                traceback.print_exc()


class KodaViewport(QWidget):
    """
    3D viewport for kodacad2. Uses WA_NativeWindow + WA_PaintOnScreen
    (same as Basicad's assembly_viewer.py) for reliable OCCT rendering.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        # Same attributes as Basicad's proven viewport
        self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._occt_window = None
        self.context = None
        self.view = None
        self._display = None
        self._vc = AIS_ViewController()
        self._configure_navigation_gestures()
        self._press_pos = None
        self._drag_distance = 0.0
        # Hover-move callbacks (Session 62, snap engine step 1).
        # setMouseTracking makes Qt deliver move events with NO button
        # held -- required for hover. Callbacks fire only when no
        # button is down, so drags/orbits are untouched.
        self.setMouseTracking(True)
        self._move_callbacks = []
        # Middle-CLICK ends the current operation (Session 62 --
        # CoCreate/Pyurcad muscle memory, Doug's request). Middle-DRAG
        # still pans via AIS_ViewController; the same press-pos +
        # drag-threshold test that separates LMB click from orbit
        # separates MMB click from pan. The app installs the hook.
        self.on_middle_click = None
        self._drag_threshold = 4.0
        self._rmb_press_pos = None
        # Spin (roll about the screen normal): MMB drag that STARTS in
        # the outer ring of the view (Session 181, Doug). Not forwarded
        # to AIS_ViewController, so it never orbits.
        self._spin_active = False
        self._spin_last = None

        # AIS_Manipulator ("Dynamic" Position method) state -- None
        # when not in dynamic-move mode. Ported from Basicad's
        # main_app.py (proven working there, including the mouse-
        # gesture-ownership handling below), adapted for Kodacad's
        # uid/ais_shape_dict model instead of Basicad's build123d node
        # tree. See docs/DEVELOPMENT_LOG.md, Session 23.
        self._manipulator = None
        self._view_cube = None  # AIS_ViewCube, set in _add_view_cube()
        self._manip_dragging = False
        self._manip_leaf_shapes = []       # every AIS_Shape that must move together
        self._manip_start_trsfs = {}       # id(ais) -> gp_Trsf at drag start
        self._manip_move_callback = None   # called every move: (delta_trsf) -> None
        self._manip_done_callback = None   # called on release: (delta_trsf) -> None

    def paintEngine(self):
        return None  # Required for WA_PaintOnScreen

    def InitDriver(self):
        """Initialize the OCCT viewer. Called after show()."""
        from OCP.Aspect import Aspect_DisplayConnection, Aspect_NeutralWindow
        from OCP.OpenGl import OpenGl_GraphicDriver
        from OCP.V3d import V3d_Viewer

        display_connection = Aspect_DisplayConnection()
        graphic_driver = OpenGl_GraphicDriver(display_connection, False)
        viewer = V3d_Viewer(graphic_driver)
        viewer.SetDefaultLights()
        viewer.SetLightOn()
        viewer.SetDefaultViewSize(1000.0)

        view = viewer.CreateView()
        view.SetBackgroundColor(
            Quantity_Color(0.5, 0.5, 0.5, Quantity_TypeOfColor.Quantity_TOC_RGB))

        # Doug, on Windows: OCP's SetNativeHandle() there only accepts
        # a capsule, not a bare int -- confirmed as a real, known gap
        # (a matching, unanswered Qt Forum thread: someone else hit
        # this exact PySide6+OCP+Windows combination -- see
        # forum.qt.io/topic/156013). PyCapsule_New via
        # ctypes.pythonapi is the standard, general Python technique
        # for wrapping a raw pointer value into a capsule -- NOT
        # something OCP-specific, but this exact call has no live
        # Windows+OCP install anywhere to verify against, so treat
        # this as a first attempt needing your own confirmation, not
        # a settled fix. Linux/macOS path is completely untouched --
        # this only runs on win32.
        import sys as _sys
        if _sys.platform == "win32":
            import ctypes as _ctypes
            _PyCapsule_New = _ctypes.pythonapi.PyCapsule_New
            _PyCapsule_New.restype = _ctypes.py_object
            _PyCapsule_New.argtypes = (_ctypes.c_void_p,
                                       _ctypes.c_char_p,
                                       _ctypes.c_void_p)
            win_handle = _PyCapsule_New(int(self.winId()), None, None)
        else:
            win_handle = int(self.winId())
        occ_win = Aspect_NeutralWindow()
        # Doug, Windows: the black region in the top-left with content
        # squeezed into the bottom-right is a classic HiDPI symptom --
        # OCCT needs the PHYSICAL pixel size of the render surface,
        # not Qt's logical one. devicePixelRatioF() is 1.0 on most
        # Linux/X11 setups (why this worked there without it), but
        # commonly isn't on Windows by default. Harmless no-op
        # wherever the ratio genuinely is 1.0.
        _dpr = self.devicePixelRatioF()
        occ_win.SetSize(max(int(self.width() * _dpr), 1),
                        max(int(self.height() * _dpr), 1))
        occ_win.SetNativeHandle(win_handle)
        view.SetWindow(occ_win)
        if not occ_win.IsMapped():
            occ_win.Map()

        self._occt_window = occ_win
        self.view = view

        context = AIS_InteractiveContext(viewer)
        context.SetDisplayMode(1, False)
        # Session 84, Doug: 3D edge/vertex picking felt much fussier
        # than 2D catch points. Confirmed why -- OCCT's own
        # AIS_InteractiveContext pick tolerance for MoveTo() defaults
        # to 2 pixels, versus SNAP_PIXELS = 12 used throughout the 2D
        # snap engine (snap_engine.py) -- a genuine 6x difference,
        # not a perception. SetPixelTolerance is a real, long-
        # standing OCCT method (confirmed present since v6.9.0)
        # setting this context-wide, not per-object or per-shape-
        # type, so a single call here covers all 3D picking (edges,
        # vertices, faces) uniformly. Guarded -- no live OCP install
        # in this sandbox to run this end-to-end before Doug's own
        # test.
        try:
            import snap_engine
            snap_engine.set_device_pixel_ratio(
                self.devicePixelRatioF())
            context.SetPixelTolerance(snap_engine.SNAP_PIXELS)
        except Exception as pte:
            print(f"[koda_viewport] could not set 3D pixel "
                 f"tolerance to match 2D catch radius ({pte}) -- "
                 f"3D picking keeps OCCT's own default sensitivity")
        self.context = context
        self._display = DisplayShim(context, view, self)
        self._vertex_center_pick_active = False
        self._center_marker = None
        self.register_move_callback(self._center_pick_hover)

        self._add_view_cube()

        view.MustBeResized()
        self.update()

    def _add_view_cube(self):
        """AIS_ViewCube in the corner, with RGB-colored XYZ axes
        (matching CAD Assistant's viewport). Clickable faces (6),
        edges (12), and corners (8) animate the camera to the
        corresponding standard view.

        Ported from Basicad's gui/assembly_viewer.py -- already
        proven working there, including a real gotcha already solved:
        Quantity_Color needs an explicit RGB or named-color
        construction, not a bare float triple (confirmed against the
        actual OCP error message when this was first built). The
        corner-pinning via Graphic3d_TransformPers is copied as-is.

        The RGB axis coloring is new -- Basicad's own version doesn't
        have it. Confirmed via a real OCCT forum thread (a user asked
        exactly this -- "how to change the color of the coordinate
        system near the viewcube" -- and the documented, working
        answer is Prs3d_DatumAspect's per-axis ShadingAspect):
        https://dev.opencascade.org/content/how-change-color-coordinate-system-near-viewcube-or-even-erase-coordinate-system
        """
        self._view_cube = None
        try:
            from OCP.AIS import AIS_ViewCube
            from OCP.Prs3d import Prs3d_DatumAspect, Prs3d_DP_XAxis, Prs3d_DP_YAxis, Prs3d_DP_ZAxis
            from OCP.Graphic3d import (
                Graphic3d_TransformPers,
                Graphic3d_TransModeFlags,
                Graphic3d_Vec2i,
            )
            from OCP.Aspect import Aspect_TypeOfTriedronPosition

            vc = AIS_ViewCube()
            vc.SetSize(80)
            vc.SetBoxFacetExtension(8)
            vc.SetAxesPadding(5)
            vc.SetFontHeight(12)
            vc.SetDrawAxes(True)
            # Session 179 (Doug): a cube click should only turn the
            # view, not also fit everything. AIS_ViewCube's automatic
            # click animation always fits (SetFitSelected only picks
            # 'selection' vs 'whole scene'), so the automatic move is
            # switched off and _view_cube_click() sets the direction
            # itself, leaving scale and center alone. An RMB click
            # still does Fit All.
            vc.SetAutoStartAnimation(False)

            # RGB axes: X=red, Y=green, Z=blue, matching CAD Assistant.
            # DatumAspect() returns null on a freshly-constructed
            # AIS_ViewCube -- confirmed directly (real testing hit this
            # exact "'NoneType' object has no attribute 'ShadingAspect'"
            # error) -- it needs an explicit Prs3d_DatumAspect assigned
            # first via SetDatumAspect(), matching a real, confirmed-
            # working example found on the OCCT forum.
            drawer = vc.Attributes()
            drawer.SetDatumAspect(Prs3d_DatumAspect())
            datum = drawer.DatumAspect()
            # Explicit RGB construction (not a bare Quantity_NOC_* enum
            # passed directly) -- matches the already-proven-working
            # pattern this codebase already uses for the background
            # color, avoiding the enum-vs-object construction ambiguity
            # Basicad's own comment flagged when this was first built.
            red = Quantity_Color(1.0, 0.0, 0.0, Quantity_TypeOfColor.Quantity_TOC_RGB)
            green = Quantity_Color(0.0, 1.0, 0.0, Quantity_TypeOfColor.Quantity_TOC_RGB)
            blue = Quantity_Color(0.0, 0.0, 1.0, Quantity_TypeOfColor.Quantity_TOC_RGB)
            datum.ShadingAspect(Prs3d_DP_XAxis).SetColor(red)
            datum.ShadingAspect(Prs3d_DP_YAxis).SetColor(green)
            datum.ShadingAspect(Prs3d_DP_ZAxis).SetColor(blue)

            # Transform persistence keeps it fixed in the corner
            # regardless of camera orientation/zoom.
            trsf_pers = Graphic3d_TransformPers(
                Graphic3d_TransModeFlags.Graphic3d_TMF_TriedronPers,
                Aspect_TypeOfTriedronPosition.Aspect_TOTP_RIGHT_LOWER,
                Graphic3d_Vec2i(100, 100)
            )
            vc.SetTransformPersistence(trsf_pers)
            self.context.Display(vc, False)
            self.context.UpdateCurrentViewer()
            self._view_cube = vc
            print("AIS_ViewCube added to corner (RGB axes).")
        except Exception as e:
            print(f"(AIS_ViewCube not available: {e} -- falling back to trihedron)")
            self.view.TriedronDisplay()

    def paintEvent(self, event):
        if self.view is not None:
            try:
                self.view.Redraw()
            except Exception as e:
                print(f"paintEvent Redraw error: {e}")

    def _sync_pixel_ratio(self):
        """Re-read the device pixel ratio; refresh the catch radius
        (2D snap and 3D pick) when it changed."""
        try:
            import snap_engine
            dpr = self.devicePixelRatioF()
            if dpr == getattr(self, "_synced_dpr", None):
                return
            self._synced_dpr = dpr
            snap_engine.set_device_pixel_ratio(dpr)
            if self.context is not None:
                self.context.SetPixelTolerance(
                    snap_engine.SNAP_PIXELS)
        except Exception as e:
            print(f"[hidpi] could not sync pixel ratio: {e}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._occt_window is not None and self.view is not None:
            try:
                _dpr = self.devicePixelRatioF()
                self._occt_window.SetSize(int(self.width() * _dpr),
                                          int(self.height() * _dpr))
                self.view.MustBeResized()
                self._sync_pixel_ratio()
                self.update()
            except Exception as e:
                print(f"resizeEvent error: {e}")

    # ── AIS_Manipulator ("Dynamic" Position method) ─────────────────────

    def attach_manipulator(self, leaf_shapes, move_callback=None,
                           done_callback=None, translate_only_axis=None):
        """Attach an AIS_Manipulator gizmo to the first of leaf_shapes
        (the rest move in lockstep during drag -- see mouseMoveEvent).

        move_callback(delta_trsf): called on every mouse-move while
        dragging, with the WORLD-space gp_Trsf delta accumulated so
        far. Used for live status-bar feedback.

        done_callback(delta_trsf): called once when the drag ends
        (mouse release), with the final delta. Used to actually apply
        the move via dm.set_component_location(), same as every other
        Position method.

        translate_only_axis (Session 111, clip-plane dragging): when
        given (0, 1, or 2), ALSO disables rotation on all three axes
        and translation on the other two -- leaving only a single,
        straight-line drag along that one axis. None (the default)
        leaves existing callers (Dynamic part positioning) completely
        unchanged: full rotate + translate, no scaling/plane-
        translation, exactly as before this parameter existed.
        CONFIRMED via live testing that this constraint must be
        applied BEFORE Attach()/Display() -- applying it afterward, as
        a separate, later step, visibly does nothing at all; the
        gizmo's own visual parts are built once, at display time.
        """
        self.detach_manipulator()  # clean up any existing one first

        if not leaf_shapes:
            print("[manipulator] No shapes to attach to")
            return False

        try:
            from OCP.AIS import AIS_Manipulator
        except ImportError:
            print("[manipulator] AIS_Manipulator not available in this OCP build")
            return False

        self._manip_leaf_shapes = list(leaf_shapes)
        self._manip_move_callback = move_callback
        self._manip_done_callback = done_callback

        try:
            manip = AIS_Manipulator()
            manip.SetModeActivationOnDetection(True)

            # Disable scaling handles AND plane-translation handles --
            # translate (axis-constrained) + rotate only. CONFIRMED
            # (previously guessed and wrong): AIS_MM_Scaling is a
            # top-level member of the separate AIS_ManipulatorMode
            # enum, not an attribute of the AIS_Manipulator class --
            # every name in the old try/except guess-loop
            # ("Scaling"/"Scale"/"AIS_MM_Scaling" as attributes of
            # AIS_Manipulator itself) failed silently, so scaling was
            # never actually disabled. This is very likely why the
            # Dynamic gizmo has been seen inducing scaling as well as
            # rotation -- see docs/DEVELOPMENT_LOG.md, Session 39.
            #
            # AIS_MM_TranslationPlane added Session 111 -- found and
            # confirmed while building the section-view clip plane's
            # own draggable gizmo: small, shaded quarter-arc "drag
            # within this plane" handles, cluttering the presentation
            # and interfering with cleanly picking the actual
            # translation arrows. Never disabled here either, so this
            # same clutter has very likely been present on the
            # Dynamic part-positioning gizmo the whole time too --
            # just never diagnosed until the clip-plane work made it
            # obvious.
            from OCP.AIS import AIS_MM_Scaling, AIS_MM_TranslationPlane
            for axis in range(3):
                manip.SetPart(axis, AIS_MM_Scaling, False)
                manip.SetPart(axis, AIS_MM_TranslationPlane, False)

            if translate_only_axis is not None:
                from OCP.AIS import AIS_MM_Rotation, AIS_MM_Translation
                for axis in range(3):
                    manip.SetPart(axis, AIS_MM_Rotation, False)
                    if axis != translate_only_axis:
                        manip.SetPart(axis, AIS_MM_Translation, False)

            manip.Attach(self._manip_leaf_shapes[0])
            self.context.Display(manip, False)
            self.context.UpdateCurrentViewer()
            self.update()
            self._manipulator = manip
            return True
        except Exception as e:
            print(f"[manipulator] attach failed: {e}")
            return False

    def manipulator_position(self):
        """World-space gp_Pnt of the manipulator gizmo's placement --
        the white dot at its center -- or None if no manipulator is
        attached. AIS_Manipulator positions itself at the attached
        object's center by default, which is where the user visually
        expects rotations to pivot (Session 55: a vendor part's LOCAL
        ORIGIN can be arbitrarily far from its geometry, so pivoting
        about the part origin can orbit the part instead of spinning
        it in place)."""
        if self._manipulator is None:
            return None
        try:
            return self._manipulator.Position().Location()
        except Exception as e:
            print(f"[manipulator] could not read position: {e}")
            return None

    def manipulator_axes(self):
        """The manipulator gizmo's current FULL orientation, as
        (origin_xyz, x_dir_xyz, y_dir_xyz, z_dir_xyz) plain-float
        tuples, or None if no manipulator is attached. Session 76:
        added alongside reposition_manipulator() so Nudge's rotation
        can pivot about the gizmo's OWN current axes (whatever they
        currently are -- default center-of-shape orientation, or
        explicitly repositioned e.g. to a workplane) instead of
        always assuming world X/Y/Z. Returned as plain floats, not
        raw gp_Dir/gp_Ax2 objects, matching this project's own
        established discipline of avoiding uncertain OCP object
        round-tripping where simple values suffice."""
        if self._manipulator is None:
            return None
        try:
            ax2 = self._manipulator.Position()
            loc = ax2.Location()
            xd = ax2.XDirection()
            yd = ax2.YDirection()
            zd = ax2.Direction()
            return ((loc.X(), loc.Y(), loc.Z()),
                    (xd.X(), xd.Y(), xd.Z()),
                    (yd.X(), yd.Y(), yd.Z()),
                    (zd.X(), zd.Y(), zd.Z()))
        except Exception as e:
            print(f"[manipulator] could not read axes: {e}")
            return None

    def reposition_manipulator(self, origin_xyz, w_dir_xyz, u_dir_xyz):
        """Explicitly relocate/reorient the attached manipulator
        gizmo -- e.g. to a workplane's own origin and U/V/W axes
        (Session 76, Doug: rotate an assembly about a remote axis by
        placing the gizmo on the workplane, then using Nudge).
        origin_xyz: the new pivot point. w_dir_xyz: the gizmo's new
        main/Z axis (the workplane's own W/normal, for this use case).
        u_dir_xyz: the gizmo's new X axis (the workplane's own U) --
        determines the gizmo's Y axis too (Y = W x X, per gp_Ax2's
        own standard right-handed construction). Returns True on
        success, False if no manipulator is attached or the
        construction fails for any reason (guarded -- this exact
        gp_Ax2 constructor overload has no live OCP install in this
        sandbox to verify against)."""
        if self._manipulator is None:
            return False
        try:
            from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
            origin = gp_Pnt(*origin_xyz)
            w_dir = gp_Dir(*w_dir_xyz)
            u_dir = gp_Dir(*u_dir_xyz)
            ax2 = gp_Ax2(origin, w_dir, u_dir)
            self._manipulator.SetPosition(ax2)
            self.context.UpdateCurrentViewer()
            self.update()
            return True
        except Exception as e:
            print(f"[manipulator] reposition failed: {e}")
            return False

    def detach_manipulator(self):
        """Remove the manipulator gizmo from the viewport."""
        if self._manipulator is None:
            return
        try:
            self.context.Erase(self._manipulator, False)
            self._manipulator.Detach()
            self.context.UpdateCurrentViewer()
            self.update()
        except Exception as e:
            print(f"[manipulator] detach failed: {e}")
        self._manipulator = None
        self._manip_dragging = False
        self._manip_leaf_shapes = []
        self._manip_start_trsfs = {}
        self._manip_move_callback = None
        self._manip_done_callback = None

    # ── Mouse (AIS_ViewController -- crash safe) ────────────────────────

    def _configure_navigation_gestures(self):
        """Doug's own navigation policy, made permanent (Session 106):
        MMB controls all navigation, LMB is reserved for selection
        (including box-select, added Session 108) and the
        position/move manipulator. Confirmed via live smoke testing
        before landing here -- AIS_ViewController's own gesture map,
        reconfigured via ChangeMouseGestureMap(), not a hand-rolled
        reimplementation, per Doug's own stated preference to let
        OCCT do as much of this as possible.

        Two things learned the hard way during that testing, both
        accounted for here:
        - The map's own key type is a plain unsigned int, not the
          Aspect_VKeyMouse enum directly -- passing the raw enum
          caused a hard, native crash, not a catchable Python
          exception. Every key here is explicitly int()-converted.
        - AIS_ViewController keeps a SEPARATE gesture map specifically
          for object-dragging, bound to LMB by its own constructor,
          untouched by ChangeMouseGestureMap() -- a documented OCCT-
          forum conflict where a rejected drag gesture fell back into
          broken, partial rotation, matching what Doug saw directly
          (LMB snapping to top view, then wiggling) before this was
          found. KodaCAD's own manipulator/gizmo is already handled
          entirely outside this controller (first refusal on LMB in
          mousePressEvent, before anything reaches _vc), so
          AIS_ViewController's own built-in object-drag was never
          doing real work here -- SetAllowDragging(False) turns it
          off globally, confirmed by Doug to remove the conflict:
          LMB does nothing at all now, click or drag, while
          selection (handled entirely outside this controller) and
          the manipulator both still work normally.

        Built defensively: each bind is independent and wrapped, so
        a wrong guess on one gesture's exact name fails with a
        printed warning rather than breaking startup or leaving
        navigation silently, partially configured.

        Requires _qt_modifiers_to_occt() (below) to actually be wired
        into the mouse handlers for Ctrl+MMB/Shift+MMB to ever be
        told apart from plain MMB during a live drag -- confirmed by
        Doug's own testing that without it, every MMB+modifier
        combination silently behaved identically to plain MMB.
        """
        from OCP.Aspect import (Aspect_VKeyMouse_LeftButton,
                                Aspect_VKeyMouse_MiddleButton,
                                Aspect_VKeyFlags_CTRL,
                                Aspect_VKeyFlags_SHIFT)
        key_lmb = int(Aspect_VKeyMouse_LeftButton)
        key_mmb = int(Aspect_VKeyMouse_MiddleButton)
        key_mmb_ctrl = key_mmb | int(Aspect_VKeyFlags_CTRL)
        key_mmb_shift = key_mmb | int(Aspect_VKeyFlags_SHIFT)

        # Session 107 fix (Doug's own report: the app couldn't start
        # at all under cadquery-ocp-novtk 8.0.1.0.0 -- "TypeError:
        # Unregistered type: NCollection_DataMap<unsigned int,
        # AIS_MouseGesture, ...>", thrown from THIS exact, previously
        # unprotected call, unconditionally at startup. This one call
        # had been proven safe through extensive testing under
        # 7.9.3.1.1, which is exactly why it was never wrapped like
        # everything after it -- "proven safe under one OCP version"
        # turned out not to mean "safe forever." Now wrapped like
        # everything else in this method.
        try:
            gmap = self._vc.ChangeMouseGestureMap()
        except Exception as e:
            print(f"[nav-gestures] ChangeMouseGestureMap() failed: "
                 f"{e} -- leaving navigation at stock defaults "
                 f"entirely (this OCP version may not support "
                 f"reconfiguring it)")
            gmap = None

        if gmap is not None:
            try:
                rotate_gesture = gmap.Find(key_lmb)
                pan_gesture = gmap.Find(key_mmb)
            except Exception as e:
                print(f"[nav-gestures] couldn't read default "
                     f"bindings: {e} -- leaving navigation at stock "
                     f"defaults")
                gmap = None

        if gmap is not None:
            try:
                gmap.UnBind(key_lmb)
                gmap.Bind(key_mmb, rotate_gesture)
                print(f"[nav-gestures] MMB -> rotate "
                     f"({rotate_gesture})")
            except Exception as e:
                print(f"[nav-gestures] MMB rotate bind failed: {e}")

            # Session 108 (Doug's own idea, confirmed feasible via
            # OCCT's own forum before building anything: AIS_
            # ViewController already sets SelectMgr_ViewerSelector::
            # AllowOverlapDetection() automatically from rubber-band
            # drag direction, left-to-right vs right-to-left --
            # matching Doug's own window/crossing distinction exactly,
            # native behavior needing no separate handling here).
            # Confirmed working end to end on real use, not just in
            # isolation: box-selecting edges feeds correctly into
            # filletC's own existing, unmodified callback -- the
            # actual delivery bridge lives in mouseReleaseEvent
            # (below __init__), walking the resulting selection after
            # a completed LMB drag and calling call_select_callbacks()
            # once per shape, exactly matching what several separate
            # individual clicks already produce.
            try:
                from OCP.AIS import AIS_MouseGesture_SelectRectangle
                gmap.Bind(key_lmb, AIS_MouseGesture_SelectRectangle)
                print("[nav-gestures] LMB -> box-select "
                     "(window/crossing per drag direction)")
            except Exception as e:
                print(f"[nav-gestures] LMB box-select bind failed: "
                     f"{e} -- LMB will do nothing on a drag until "
                     f"this is revisited")

            try:
                gmap.Bind(key_mmb_ctrl, pan_gesture)
                print(f"[nav-gestures] Ctrl+MMB -> pan "
                     f"({pan_gesture})")
            except Exception as e:
                print(f"[nav-gestures] Ctrl+MMB pan bind failed: "
                     f"{e}")

            try:
                from OCP.AIS import AIS_MouseGesture_Zoom
                gmap.Bind(key_mmb_shift, AIS_MouseGesture_Zoom)
                print("[nav-gestures] Shift+MMB -> zoom")
            except Exception as e:
                print(f"[nav-gestures] Shift+MMB zoom bind failed: "
                     f"{e} -- Shift+MMB will behave like plain MMB "
                     f"(rotate) until this is revisited")

        # Independent of the gesture map entirely -- still worth
        # attempting even if ChangeMouseGestureMap() itself failed
        # above, since this addresses a separate problem (the
        # manipulator/drag conflict) via its own, unrelated method.
        try:
            self._vc.SetAllowDragging(False)
            print("[nav-gestures] object-drag gesture disabled")
        except Exception as e:
            print(f"[nav-gestures] SetAllowDragging(False) failed: "
                 f"{e}")

    def _qt_modifiers_to_occt(self, qt_modifiers):
        """Convert Qt keyboard modifiers to OCCT's Aspect_VKeyFlags
        (Session 106, Doug's own navigation policy: Ctrl+MMB pans,
        Shift+MMB zooms). Before this existed, mousePressEvent/
        mouseMoveEvent/mouseReleaseEvent all hardcoded this argument
        to 0 -- AIS_ViewController never learned a modifier was held,
        regardless of what was actually true, confirmed directly by
        Doug's own testing: Ctrl+MMB and Shift+MMB both behaved
        identically to plain MMB (rotate), neither panned nor zoomed,
        until this was wired in."""
        from OCP.Aspect import (Aspect_VKeyFlags_CTRL,
                                Aspect_VKeyFlags_SHIFT)
        result = 0
        if qt_modifiers & Qt.KeyboardModifier.ControlModifier:
            result |= int(Aspect_VKeyFlags_CTRL)
        if qt_modifiers & Qt.KeyboardModifier.ShiftModifier:
            result |= int(Aspect_VKeyFlags_SHIFT)
        return result

    def _qt_buttons_to_occt(self, qt_buttons):
        """Convert Qt mouse buttons to OCCT flags -- LMB/MMB only.

        RMB is deliberately NOT forwarded here. AIS_ViewController's
        default gesture map binds the right button to
        AIS_MouseGesture_Zoom (drag right button = zoom, driven by
        horizontal cursor movement). We use RMB exclusively for our
        own click-to-FitAll gesture (see mouseReleaseEvent), handled
        entirely outside the ViewController. If RMB press/move events
        are fed to _vc, every RMB click also starts OCCT's built-in
        zoom-drag gesture -- even a few pixels of jitter between press
        and release is enough to trigger it -- and then our own
        view.FitAll() call changes the camera scale out from under
        that gesture's cached start-state, leaving the view zooming
        wildly with cursor position afterward. Excluding RMB here
        means it never reaches the ViewController's gesture state
        machine at all.
        """
        result = 0
        if qt_buttons & Qt.MouseButton.LeftButton:   result |= 8192
        if qt_buttons & Qt.MouseButton.MiddleButton: result |= 16384
        return result

    def _dev_xy(self, x, y):
        """Qt logical pixels -> OCCT device pixels (2026-12-31:
        on a scaled display the two differ)."""
        import hidpi
        return hidpi.to_device(x, y, self.devicePixelRatioF())

    def _vec2i(self, pos):
        x, y = self._dev_xy(pos.x(), pos.y())
        return Graphic3d_Vec2i(x, y)

    def _flush(self):
        if self._occt_window is None or self.view is None:
            return
        try:
            self._vc.FlushViewEvents(self.context, self.view, True)
        except Exception:
            pass
        self.update()

    def mousePressEvent(self, event):
        self._press_pos = event.position()
        self._drag_distance = 0.0
        if event.button() == Qt.MouseButton.RightButton:
            self._rmb_press_pos = event.position()

        # Manipulator gets first refusal on LMB -- same "who owns this
        # gesture" pattern as Session 12's RMB fix, this time deciding
        # between the gizmo and AIS_ViewController's rotate instead of
        # between our own click-to-fit and OCCT's built-in zoom.
        if event.button() == Qt.MouseButton.LeftButton and self._manipulator is not None:
            x, y = self._dev_xy(event.position().x(),
                                event.position().y())
            try:
                self.context.MoveTo(x, y, self.view, True)
                is_manip = self._manipulator.HasActiveMode()
            except Exception:
                is_manip = False
            if is_manip:
                try:
                    self._manipulator.StartTransform(x, y, self.view)
                    self._manip_dragging = True
                    self._manip_start_trsfs = {
                        id(ais): ais.LocalTransformation()
                        for ais in self._manip_leaf_shapes
                    }
                    return  # do NOT forward to _vc -- gizmo owns this drag
                except Exception as e:
                    print(f"[manipulator] StartTransform failed: {e}")
            self._manip_dragging = False

        # Plain MMB pressed in the outer ring: spin, not orbit.
        if (event.button() == Qt.MouseButton.MiddleButton
                and not (event.modifiers()
                         & (Qt.KeyboardModifier.ControlModifier
                            | Qt.KeyboardModifier.ShiftModifier))
                and self._in_spin_ring(event.position())):
            self._spin_active = True
            self._spin_last = self._spin_angle(event.position())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        pt = self._vec2i(event.position())
        self._vc.UpdateMouseButtons(pt, self._qt_buttons_to_occt(event.buttons()), self._qt_modifiers_to_occt(event.modifiers()), False)
        self._flush()

    # ── Spin (roll about the screen normal) and Level View ──────────────

    SPIN_RING = 0.08      # ring width: fraction of the shorter side

    def _in_spin_ring(self, pos):
        w, h = self.width(), self.height()
        m = min(w, h) * self.SPIN_RING
        x, y = pos.x(), pos.y()
        return x < m or y < m or x > w - m or y > h - m

    def _spin_angle(self, pos):
        """Angle (radians, counter-clockwise on screen) of `pos` about
        the centre of the view."""
        import math
        return math.atan2(-(pos.y() - self.height() / 2.0),
                          pos.x() - self.width() / 2.0)

    def spin_view(self, delta):
        """Turn the picture counter-clockwise by `delta` radians about
        the line of sight (the camera's up vector turns the other way,
        i.e. by +delta about the view direction). Never raises."""
        if self.view is None:
            return False
        try:
            from OCP.gp import gp_Ax1, gp_Pnt
            cam = self.view.Camera()
            d = cam.Direction()
            up = cam.Up().Rotated(gp_Ax1(gp_Pnt(0, 0, 0), d), delta)
            cam.SetUp(up)
            self.view.Redraw()
            self.update()
            return True
        except Exception as e:
            print(f"[spin] failed: {e}")
            return False

    def level_view(self):
        """Roll the view so world +Z points up on screen, keeping the
        viewing direction (Session 181). Returns False (and does
        nothing) when looking along Z, where 'up' is undefined."""
        if self.view is None:
            return False
        try:
            from OCP.gp import gp_Dir
            cam = self.view.Camera()
            d = cam.Direction()
            dz = d.Z()
            if abs(dz) > 0.9999:
                return False
            # world Z with its component along the view direction removed
            ux, uy, uz = -dz * d.X(), -dz * d.Y(), 1.0 - dz * dz
            cam.SetUp(gp_Dir(ux, uy, uz))
            self.view.Redraw()
            self.update()
            return True
        except Exception as e:
            print(f"[level view] failed: {e}")
            return False

    def view_along_wp(self, w_dir, v_dir):
        """Look straight down a workplane: the eye on the +W side looking
        toward -W, with V up on the screen (so U is to the right).
        w_dir / v_dir are (x, y, z) in world coordinates. Direction only,
        no fit, like a click on the view cube. Returns False on failure."""
        if self.view is None:
            return False
        try:
            from OCP.gp import gp_Dir
            self.view.SetProj(w_dir[0], w_dir[1], w_dir[2])
            self.view.Camera().SetUp(gp_Dir(v_dir[0], v_dir[1], v_dir[2]))
            self.view.Redraw()
            self.update()
            return True
        except Exception as e:
            print(f"[view by wp] failed: {e}")
            return False

    def mouseMoveEvent(self, event):
        if self._press_pos is not None:
            dx = event.position().x() - self._press_pos.x()
            dy = event.position().y() - self._press_pos.y()
            self._drag_distance = (dx**2 + dy**2) ** 0.5

        # Hover (no buttons): snap-engine move callbacks (Session 62).
        # Pure observation -- returns immediately after, leaving all
        # drag/orbit handling below untouched for button-down moves.
        if not event.buttons():
            # iterate a COPY: callbacks may unregister themselves
            # mid-sweep (Session 63)
            for cb in list(self._move_callbacks):
                try:
                    cb(*self._dev_xy(event.position().x(),
                                     event.position().y()))
                except Exception:
                    pass

        if self._spin_active:
            import math
            a = self._spin_angle(event.position())
            d = a - self._spin_last
            d = (d + math.pi) % (2.0 * math.pi) - math.pi   # wrap
            self._spin_last = a
            self.spin_view(d)
            return

        if self._manip_dragging and self._manipulator is not None:
            x, y = self._dev_xy(event.position().x(),
                                event.position().y())
            try:
                self._manipulator.Transform(x, y, self.view)

                # The gizmo only moves the ONE shape it's Attach()-ed
                # to. Work out how far that shape moved since drag
                # start and apply the SAME delta to every other leaf
                # shape in the sub-assembly, so the whole thing moves
                # live instead of just one part of it.
                target_obj = self._manipulator.Object()
                delta_trsf = None
                if target_obj is not None and self._manip_start_trsfs:
                    start_target = self._manip_start_trsfs.get(id(target_obj))
                    if start_target is not None:
                        new_target = target_obj.LocalTransformation()
                        delta_trsf = new_target.Multiplied(start_target.Inverted())
                        for ais in self._manip_leaf_shapes:
                            if ais is target_obj:
                                continue
                            start = self._manip_start_trsfs.get(id(ais))
                            if start is None:
                                continue
                            ais.SetLocalTransformation(delta_trsf.Multiplied(start))
                            self.context.Redisplay(ais, False)

                if delta_trsf is not None and self._manip_move_callback:
                    try:
                        self._manip_move_callback(delta_trsf)
                    except Exception as e:
                        print(f"[manipulator] move_callback failed: {e}")

                self.context.UpdateCurrentViewer()
                self.update()
                return  # suppress orbit/pan while dragging the gizmo
            except Exception as e:
                print(f"[manipulator] Transform failed: {e}")
                self._manip_dragging = False

        pt = self._vec2i(event.position())
        self._vc.UpdateMousePosition(pt, self._qt_buttons_to_occt(event.buttons()), self._qt_modifiers_to_occt(event.modifiers()), False)
        self._flush()

    def _detected_cube_owner(self):
        """The AIS_ViewCube part under the cursor, or None."""
        if self._view_cube is None:
            return None
        try:
            if not self.context.HasDetected():
                return None
            owner = self.context.DetectedOwner()
            if owner is not None and callable(
                    getattr(owner, "MainOrientation", None)):
                return owner
        except Exception:
            pass
        return None

    def _view_cube_click(self, owner):
        """Show the view from the clicked cube side / edge / corner:
        direction only, no fit (see _add_view_cube). If that fails,
        hand the click back to the cube's own animation for next time."""
        try:
            self.view.SetProj(owner.MainOrientation())
            self.view.Redraw()
        except Exception as e:
            print(f"[viewcube] manual orientation failed ({e}); "
                  f"restoring the cube's own animation")
            try:
                self._view_cube.SetAutoStartAnimation(True)
            except Exception:
                pass

    def mouseReleaseEvent(self, event):
        if (self._spin_active
                and event.button() == Qt.MouseButton.MiddleButton):
            self._spin_active = False
            self._spin_last = None
            self.unsetCursor()
            # a middle CLICK (no drag) still ends the operation
            if (self._press_pos is not None
                    and self._drag_distance < self._drag_threshold
                    and self.on_middle_click is not None):
                try:
                    self.on_middle_click()
                except Exception:
                    pass
            self._press_pos = None
            self._drag_distance = 0.0
            return
        if (event.button() == Qt.MouseButton.LeftButton
                and self._manip_dragging and self._manipulator is not None):
            final_delta = None
            try:
                target_obj = self._manipulator.Object()
                if target_obj is not None:
                    start_target = self._manip_start_trsfs.get(id(target_obj))
                    if start_target is not None:
                        final_delta = target_obj.LocalTransformation().Multiplied(
                            start_target.Inverted())
                self._manipulator.StopTransform()
                # CRITICAL (per Basicad's own comment, confirmed the
                # same concern applies here): deactivate the current
                # mode so HasActiveMode() returns False once the cursor
                # moves away -- without this, HasActiveMode() stays
                # True and every subsequent LMB click gets intercepted
                # as a manipulator drag, locking out rotation entirely.
                self._manipulator.DeactivateCurrentMode()
            except Exception as e:
                print(f"[manipulator] StopTransform/Deactivate failed: {e}")
            self._manip_dragging = False
            if final_delta is not None and self._manip_done_callback:
                try:
                    self._manip_done_callback(final_delta)
                except Exception as e:
                    print(f"[manipulator] done_callback failed: {e}")
            self._press_pos = None
            self._drag_distance = 0.0
            self.update()
            return  # suppress the normal LMB click/selection handling

        pt = self._vec2i(event.position())
        # read what is under the cursor BEFORE the release is handed to
        # the view controller (which may change the detection state)
        cube_owner = (self._detected_cube_owner()
                      if event.button() == Qt.MouseButton.LeftButton
                      else None)
        self._vc.UpdateMouseButtons(pt, self._qt_buttons_to_occt(event.buttons()), self._qt_modifiers_to_occt(event.modifiers()), False)
        self._flush()
        if event.button() == Qt.MouseButton.LeftButton:
            if self._press_pos is not None:
                if self._drag_distance < self._drag_threshold:
                    if cube_owner is not None:
                        self._view_cube_click(cube_owner)
                    self._on_click(*self._dev_xy(
                        event.position().x(), event.position().y()))
                else:
                    # LMB is bound to SelectRectangle only (Session
                    # 108) -- no other gesture lives on plain LMB, so
                    # any LMB drag reaching here (past the
                    # manipulator's own, separate early-exit above)
                    # can only be a completed box-select. Same
                    # InitSelected()/MoreSelected()/SelectedShape()
                    # pattern _on_click() already uses; each shape
                    # delivered through call_select_callbacks()
                    # individually -- its own, unmodified, single-
                    # shape contract -- matching what several
                    # separate individual clicks would already
                    # produce, so every existing tool's own callback
                    # (filletC and the rest) needs no changes at all,
                    # including their own, already-existing status
                    # bar count messages.
                    ais_list = []
                    self._display.box_selecting = True
                    try:
                        self.context.InitSelected()
                        while self.context.MoreSelected():
                            shape = self.context.SelectedShape()
                            try:
                                ais_list.append(
                                    self.context.SelectedInteractive())
                            except Exception:
                                pass
                            self._display.call_select_callbacks(shape)
                            self.context.NextSelected()
                    finally:
                        self._display.box_selecting = False
                    # one report for the whole box (Session 173)
                    self._display.call_box_callbacks(ais_list)
        elif event.button() == Qt.MouseButton.MiddleButton:
            if (self._press_pos is not None and
                    self._drag_distance < self._drag_threshold and
                    self.on_middle_click is not None):
                try:
                    self.on_middle_click()
                except Exception:
                    pass
        elif event.button() == Qt.MouseButton.RightButton:
            if self._rmb_press_pos is not None:
                dx = event.position().x() - self._rmb_press_pos.x()
                dy = event.position().y() - self._rmb_press_pos.y()
                rmb_dist = (dx**2 + dy**2) ** 0.5
                if rmb_dist < self._drag_threshold:
                    if self.view is not None:
                        self.view.FitAll()
                        self.view.ZFitAll()
                        self.update()
            self._rmb_press_pos = None
        self._press_pos = None
        self._drag_distance = 0.0

    def wheelEvent(self, event):
        pt = self._vec2i(event.position())
        delta = Aspect_ScrollDelta(pt, event.angleDelta().y() / 120.0)
        self._vc.UpdateMouseScroll(delta)
        self._flush()

    def mouseDoubleClickEvent(self, event):
        event.accept()

    def register_move_callback(self, cb):
        """cb(x, y) on hover moves (no buttons down). Session 62."""
        self._move_callbacks.append(cb)

    def unregister_move_callback(self, cb):
        """Remove a tool-scoped move callback (no-op if absent)."""
        try:
            self._move_callbacks.remove(cb)
        except ValueError:
            pass

    def _edge_circle_center(self, shape):
        """gp_Pnt center if shape is a circular edge, else None.
        Shared by the hover marker and the click resolver so both
        agree on what counts as a valid candidate.

        Session 86, Doug's chassis tutorial: 2-Points positioning
        failed on the axle's end (a long, thin, heavily-cylindrical
        part) but worked on the wheel's rim (a short disc, much less
        cylinder-dominant). Traced to this function ONLY ever
        handling analytic GeomAbs_Circle edges -- exactly the gap
        Rad's own measurement tool (radMeasC, mainwindow.py) already
        solved via a sample-and-verify fallback (Session 74): a
        cylinder-dominant part is a strong candidate for the
        NurbsConvert display workaround (Session 60/61), whose
        circular edges come back GeomAbs_BSplineCurve -- genuinely
        circular, just not analytically typed -- while a short,
        flat-dominant disc like the wheel is much less likely to
        trigger that conversion at all. Ported the identical formula
        (mainwindow.py's _circumcenter_3d) rather than importing
        across modules, to avoid any risk of a circular import
        between koda_viewport and mainwindow."""
        try:
            # Cheap, genuinely safe insurance (Session 66): IsNull()
            # is guaranteed not to crash even on a degenerate/default
            # -constructed shape, unlike everything downstream of it
            # here -- a real safeguard against a segfault needs the
            # malformed pick prevented upstream (the
            # _set_selection_mode fix), since a Python try/except
            # cannot catch a native crash; this is belt-and-suspenders
            # only.
            if shape is None or shape.IsNull():
                return None
            from OCP.TopAbs import TopAbs_ShapeEnum
            if shape.ShapeType() != TopAbs_ShapeEnum.TopAbs_EDGE:
                return None
            from OCP.TopoDS import TopoDS
            from OCP.BRepAdaptor import BRepAdaptor_Curve
            from OCP.GeomAbs import GeomAbs_CurveType
            edge = TopoDS.Edge_s(shape)
            crv = BRepAdaptor_Curve(edge)
            if crv.GetType() == GeomAbs_CurveType.GeomAbs_Circle:
                return crv.Circle().Location()
            # Sample-and-verify fallback -- identical approach and
            # tolerance to Rad's own, proven independently correct
            # there rather than assumed to transfer unchanged.
            n_samples = 7
            f0, f1 = crv.FirstParameter(), crv.LastParameter()
            pts = [crv.Value(f0 + (f1 - f0) * i / (n_samples - 1))
                   for i in range(n_samples)]
            fit = self._circumcenter_3d(pts[0], pts[2], pts[4])
            if fit is None:
                return None
            (cx, cy, cz), fit_r = fit
            import math as _m
            max_dev = 0.0
            for p in pts:
                d = _m.sqrt((p.X() - cx) ** 2 + (p.Y() - cy) ** 2
                           + (p.Z() - cz) ** 2)
                max_dev = max(max_dev, abs(d - fit_r))
            if fit_r > 1.0e-9 and max_dev / fit_r < 1.0e-4:
                from OCP.gp import gp_Pnt
                return gp_Pnt(cx, cy, cz)
            return None
        except Exception:
            return None

    def _circumcenter_3d(self, p1, p2, p3):
        """3D circumcenter/radius of the circle through 3 points, as
        (center_xyz, radius) or None if collinear/degenerate. Ported
        verbatim from mainwindow.py's own, independently-verified
        version (Session 74) -- same formula, same discipline (plain
        float extraction, no gp_Vec/gp_Dir method calls this sandbox
        has no live OCP to verify the signatures of)."""
        ax, ay, az = p1.X(), p1.Y(), p1.Z()
        bx, by, bz = p2.X(), p2.Y(), p2.Z()
        cx, cy, cz = p3.X(), p3.Y(), p3.Z()
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        wx = uy * vz - uz * vy
        wy = uz * vx - ux * vz
        wz = ux * vy - uy * vx
        w2 = wx * wx + wy * wy + wz * wz
        if w2 < 1.0e-20:
            return None  # collinear -- no well-defined circle
        u2 = ux * ux + uy * uy + uz * uz
        v2 = vx * vx + vy * vy + vz * vz
        tx0 = v2 * ux - u2 * vx
        ty0 = v2 * uy - u2 * vy
        tz0 = v2 * uz - u2 * vz
        tx = wy * tz0 - wz * ty0
        ty = wz * tx0 - wx * tz0
        tz = wx * ty0 - wy * tx0
        scale = 1.0 / (2.0 * w2)
        cxr = ax + tx * scale
        cyr = ay + ty * scale
        czr = az + tz * scale
        import math as _m
        radius = _m.sqrt((ax - cxr) ** 2 + (ay - cyr) ** 2
                         + (az - czr) ** 2)
        return ((cxr, cyr, czr), radius)

    def _center_pick_hover(self, x, y):
        """Move callback (Session 63, Doug's reassurance request):
        while vertex-center-pick mode is active AND Ctrl+Shift is
        held AND the cursor is over a circular edge, show a bright
        orange marker at its center (Session 109: changed from cyan,
        too low-contrast against typical part colors to see reliably)
        -- the 3D twin of the 2D engine's center-mode square.
        Registered once, permanently; a no-op the rest of the time."""
        if not getattr(self, "_vertex_center_pick_active", False):
            self._show_center_marker(None)
            return
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import Qt as _Qt
            mods = QApplication.keyboardModifiers()
            center = None
            if (mods & _Qt.KeyboardModifier.ControlModifier
                    and mods & _Qt.KeyboardModifier.ShiftModifier):
                self.context.MoveTo(int(x), int(y), self.view, False)
                if self.context.HasDetected():
                    center = self._edge_circle_center(
                        self.context.DetectedShape())
            self._show_center_marker(center)
        except Exception:
            self._show_center_marker(None)

    def _show_center_marker(self, center_pnt):
        context = self.context
        if center_pnt is None:
            marker = getattr(self, "_center_marker", None)
            if marker is not None:
                try:
                    context.Erase(marker, False)
                    self._display.remove_never_pick(marker)
                except Exception:
                    pass
                self._center_marker = None
                try:
                    context.UpdateCurrentViewer()
                except Exception:
                    pass
            return
        try:
            from OCP.AIS import AIS_Point
            from OCP.Geom import Geom_CartesianPoint
            from OCP.Quantity import (Quantity_Color,
                                      Quantity_TypeOfColor)
            from OCP.Prs3d import Prs3d_PointAspect
            from OCP.Aspect import Aspect_TypeOfMarker
            bright_orange = Quantity_Color(
                1.0, 0.5, 0.0,
                Quantity_TypeOfColor.Quantity_TOC_RGB)  # Doug's own
            # request: the 3D marker used to match the 2D engine's own
            # cyan center-mode indicator exactly, but was hard to see
            # against typical part colors -- deliberately diverges
            # from the 2D engine now, on the 3D side only.
            if getattr(self, "_center_marker", None) is None:
                pnt_ais = AIS_Point(Geom_CartesianPoint(center_pnt))
                drawer = pnt_ais.Attributes()
                asp = Prs3d_PointAspect(
                    Aspect_TypeOfMarker.Aspect_TOM_PLUS, bright_orange, 2.5)
                drawer.SetPointAspect(asp)
                pnt_ais.SetAttributes(drawer)
                context.Display(pnt_ais, False)
                self._display.add_never_pick(pnt_ais)
                self._center_marker = pnt_ais
            else:
                self._center_marker.SetComponent(
                    Geom_CartesianPoint(center_pnt))
                context.Redisplay(self._center_marker, False)
            context.UpdateCurrentViewer()
        except Exception as e:
            if not getattr(self, "_center_marker_warned", False):
                print(f"[center-marker] failed: {e}")
                self._center_marker_warned = True

    def _resolve_vertex_or_center(self, shape):
        """A vertex passes through unchanged. A circular edge becomes
        a synthesized VERTEX at its center, but ONLY while Ctrl+Shift
        is held (mirrors the 2D engine's center-catch modifier);
        otherwise an edge hit is a non-pick. Any other shape (or a
        non-circular edge) is also a non-pick in vertex mode."""
        try:
            from OCP.TopAbs import TopAbs_ShapeEnum
            if shape.ShapeType() == TopAbs_ShapeEnum.TopAbs_VERTEX:
                return shape
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import Qt as _Qt
            mods = QApplication.keyboardModifiers()
            if not (mods & _Qt.KeyboardModifier.ControlModifier
                    and mods & _Qt.KeyboardModifier.ShiftModifier):
                return None
            center = self._edge_circle_center(shape)
            if center is None:
                return None
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
            return BRepBuilderAPI_MakeVertex(center).Vertex()
        except Exception:
            return None

    def _on_click(self, x=None, y=None):
        if self.context is None or self._display is None:
            return
        # Click pixel coords ride along as a THIRD callback arg
        # (Session 62, sketch engine step 3): 2D input tools convert
        # them to workplane UV via the snap engine, so a click lands
        # where the hover marker shows -- including on EMPTY plane
        # space, with no pre-built vertex required. 3D operation
        # callbacks and highlight sync ignore extras via *args.
        click_xy = (x, y) if x is not None else None
        # Session 109 fix (Doug's own report: 2-Points positioning
        # stopped resolving ANY sub-shape pick at all -- not just
        # circle centers, genuine 3D vertex picks too -- always
        # landing on the whole solid instead). Root cause: Session
        # 108's box-select work bound AIS_MouseGesture_SelectRectangle
        # to LMB, which silently displaced whatever implicit click-
        # to-select behavior AIS_ViewController used to provide on a
        # plain click. Confirmed directly: MoveTo's own hover
        # detection (HasDetected()/DetectedShape(), the same call the
        # orange center-pick glyph already relies on) correctly found
        # the right edge/vertex at the exact cursor position, while
        # the context's own selection state disagreed -- two separate
        # OCCT mechanisms, silently out of step since SelectRectangle
        # took over LMB. Fixed by never trusting whichever gesture
        # happened to run; forcing an explicit select from the last
        # detection instead, every time -- standard OCCT: Select()
        # with no args selects everything found in the last MoveTo.
        try:
            self.context.Select(True)
        except Exception as e:
            print(f"[on-click] explicit Select() failed: {e}")
        self.context.InitSelected()
        if self.context.MoreSelected():
            shape = self.context.SelectedShape()
            # Ctrl+Shift center-of-circular-edge (Session 63, Doug:
            # extend the 2D center-catch convention to 3D vertex
            # picks). Vertex mode concurrently activates edges; a
            # circular edge hit is converted to a VERTEX at its
            # center ONLY while Ctrl+Shift is held. Without the
            # modifier, an edge hit in vertex mode is discarded --
            # plain vertex-only behavior is unchanged.
            if getattr(self, "_vertex_center_pick_active", False):
                shape = self._resolve_vertex_or_center(shape)
                if shape is None:
                    self._display.call_select_callbacks(
                        None, None, click_xy)
                    return
            # Also pass the selected AIS InteractiveObject as an extra
            # arg (Session 60 fix): highlight sync matches on AIS
            # object identity, which is robust, rather than on located-
            # shape geometry, which fails because ais_shape_dict holds
            # base shapes while SelectedShape() returns the positioned
            # sub-shape. Operation callbacks absorb it via their *args.
            ais_obj = None
            try:
                ais_obj = self.context.SelectedInteractive()
            except Exception:
                pass
            if ais_obj is None:
                # Fallback via the entity-owner mechanism (Session
                # 69, still open: fillet's edge-mode picks report
                # ownership-check failures SelectedInteractive() was
                # presumed to handle uniformly across selection
                # modes -- unconfirmed for sub-shape modes in this
                # OCP binding). SelectedOwner().Selectable() is
                # OCCT's own lower-level, purpose-built path for
                # exactly this: resolving the AIS object that owns a
                # picked SUB-entity (edge/vertex/face), as opposed to
                # SelectedInteractive()'s general case.
                try:
                    owner = self.context.SelectedOwner()
                    if owner is not None:
                        ais_obj = owner.Selectable()
                except Exception:
                    pass
            self._display.call_select_callbacks(shape, ais_obj, click_xy)
        else:
            self._display.call_select_callbacks(None, None, click_xy)
