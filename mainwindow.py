#!/usr/bin/env python
#
# Copyright 2022 Doug Blanding (dblanding@gmail.com)
#
# This file is part of kodacad2.
# Licensed under the GNU General Public License v3 -- see LICENSE.
#

from collections import defaultdict
import logging
from PySide6.QtCore import Qt, QPersistentModelIndex, QModelIndex, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QMainWindow,
    QTreeWidget,
    QMenu,
    QDockWidget,
    QStyle,
    QToolButton,
    QTreeWidgetItem,
    QFrame,
    QToolBar,
    QAbstractItemView,
    QInputDialog,
    QTreeWidgetItemIterator,
    QMessageBox,
)
from OCP.AIS import AIS_Shape, AIS_Line, AIS_Circle
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_CurveType
from OCP.CPnts import CPnts_AbscissaPoint
from OCP.gp import gp_Vec, gp_Pnt
from OCP.Prs3d import Prs3d_LineAspect
from OCP.Aspect import Aspect_TypeOfLine
from OCP.Quantity import (Quantity_NOC_BLACK,
                          
    Quantity_Color,
    Quantity_NOC_GRAY,
    Quantity_NOC_DARKGREEN,
    Quantity_NOC_MAGENTA1,
)
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Vertex

# from koda_viewport import KodaViewport
# import local version instead (allows changing rotate/pan/zoom controls)
# import myDisplay.qtDisplay as qtDisplay  # For pythonocc-7.4
from koda_viewport import KodaViewport  # For pythonocc-7.5
import rpnCalculator
import move_plan
import ais_retain
import prep_share
import tree_state
from docmodel import DocModel, undo_transaction
from version import APP_VERSION


logger = logging.getLogger(__name__)
logger.setLevel(logging.ERROR)  # set to DEBUG | INFO | ERROR

dm = DocModel()


class TreeView(QTreeWidget):
    """Part & Assembly structure display

    The Part/Assy treeView display is kept in sync with the XCAF data model
    by calling the function build_tree() whenever changes in the data model
    cause the treeView display to become out of date. By first clicking on a
    treeView item, then right clicking, a drop down list of options appears,
    allowing some modifications to be made to the model. Although the treeView
    display currently permits the user to make 'drag & drop' modifications,
    those changes are currently not propagated to the data model.
    """

    def __init__(self, parent=None):
        QTreeWidget.__init__(self, parent)
        self.header().setHidden(True)
        self.setSelectionMode(self.SelectionMode.ExtendedSelection)
        self.setDragDropMode(self.DragDropMode.InternalMove)
        self.setDragEnabled(True)
        self.setDropIndicatorShown(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.contextMenu)
        self.popMenu = QMenu(self)

    def mousePressEvent(self, event):
        # Right-clicking an unselected row makes Qt replace the whole
        # selection with that row BEFORE contextMenu() is called. Save
        # what was selected, for "Move Selected Here".
        if event.button() == Qt.MouseButton.RightButton:
            self._press_uids = [it.text(1) for it in self.selectedItems()]
        QTreeWidget.mousePressEvent(self, event)

    def contextMenu(self, point):
        # Right-clicking should target whatever item is under the
        # cursor, regardless of whether it was left-clicked first.
        item = self.itemAt(point)
        # "Move Selected Here" needs the rows that were selected BEFORE
        # this right-click: clicking an unselected row (the target
        # assembly) collapses the selection to that row, below.
        # (Qt does that on the right-button PRESS, before this handler runs,
        # so mousePressEvent saved the selection in _press_uids. A keyboard
        # menu request has no press: use the current selection then.)
        pressed = getattr(self, "_press_uids", None)
        self._pre_menu_uids = (pressed if pressed is not None else
                               [it.text(1) for it in self.selectedItems()])
        self._press_uids = None
        # Session 173 (Doug): right-clicking a row that is ALREADY part
        # of a multi-selection must keep that selection, so an action
        # (Set Color ...) can apply to the whole group. setCurrentItem()
        # would collapse it to one row. Right-clicking an unselected
        # row still selects just that row, as before.
        if item is not None and not (item.isSelected()
                                     and len(self.selectedItems()) > 1):
            self.setCurrentItem(item)
        # Also overwrite the main window's itemClicked (Session 59):
        # a stale-but-VALID itemClicked from an earlier left-click on
        # a DIFFERENT item passes the shiboken validity check and
        # shadows the currentItem fallback -- so the RMB action
        # silently targeted the old item ("Set Active doesn't work on
        # the 1st try"; the re-click 'fixed' it only because the
        # left-click refreshed itemClicked). The item under the RMB
        # cursor is always the user's intent.
        win = self.window()
        if hasattr(win, "itemClicked"):
            win.itemClicked = item
        # Enable "Move Selected Here" only when it has something to do
        # (move_plan decides; it also names the count in the label).
        act = getattr(self, "move_here_action", None)
        if act is not None:
            try:
                plan = move_plan.plan_move(
                    dm.label_dict,
                    item.text(1) if item is not None else None,
                    self._pre_menu_uids)
                n = len(plan.movers)
            except Exception as e:
                print(f"[move-here] plan failed: {e}")
                n = 0
            act.setEnabled(n > 0)
            act.setText(f"Move {n} Selected Here" if n
                        else "Move Selected Here")
        self.popMenu.exec_(self.mapToGlobal(point))

    def dropEvent(self, event):
        if event.source() == self:
            QAbstractItemView.dropEvent(self, event)

    def dropMimeData(self, parent, row, data, action):
        if action == Qt.DropAction.MoveAction:
            return self.moveSelection(parent, row)
        return False

    def moveSelection(self, parent, position):
        # Get uid info BEFORE the visual move changes the tree
        selection = [QPersistentModelIndex(i) for i in self.selectedIndexes()]
        parent_index = self.indexFromItem(parent)
        if parent_index in selection:
            return False
        new_parent_uid = parent.text(1) if parent else None
        # The '/' row of the tree is the scaffolding item created by
        # create_root_items() (uid "0"), not a document label. Dropping
        # onto it means "make a child of the document's real root '/'";
        # until 2026-11-22 the drop moved the tree item but the
        # document reparent was silently skipped ("0" is not in
        # label_dict), so the model never changed (Doug: hanger-asy_1
        # dropped on '/', then deleted along with its old parent).
        if new_parent_uid == "0":
            root_uid = next((u for u, d in dm.label_dict.items()
                             if not d.get('parent_uid')), None)
            if root_uid is None:
                return False
            new_parent_uid = root_uid
        # Session 99 safeguard (Doug: has accidentally reparented onto
        # a plain PART when meaning to drop onto an assembly, only
        # recoverable via Undo -- nothing here ever checked the
        # target's own type at all). Only a genuine assembly, or the
        # tree's own synthetic root scaffolding ('0'), can hold
        # children -- reject the WHOLE drop before any tree widget
        # manipulation happens, rather than after, so a rejected drop
        # never leaves the visual tree out of sync with the
        # underlying document (the XDE-level reparent used to be the
        # only thing checked, well after the tree items had already
        # been physically moved).
        if new_parent_uid:
            if not dm.label_dict.get(new_parent_uid, {}).get('is_assy'):
                target_name = parent.text(0) if parent else "?"
                main_win = self.parent()
                while (main_win is not None
                       and not hasattr(main_win, "ais_shape_dict")):
                    main_win = main_win.parent()
                if main_win is not None:
                    main_win.statusBar().showMessage(
                        f"Can't drop onto '{target_name}' -- only "
                        f"assemblies can hold children.", 5000)
                return False
        # Capture uid and new parent uid for XDE reparenting after visual move
        # Use both selectedIndexes() and currentItem() to catch the dragged item
        drag_items = []
        # First try selectedIndexes
        for index in selection:
            item = self.itemFromIndex(QModelIndex(index))
            if item is not None:
                drag_items.append((item.text(1), new_parent_uid))
        # Also try currentItem as fallback
        if not drag_items:
            current = self.currentItem()
            if current is not None:
                drag_items.append((current.text(1), new_parent_uid))
        # save the drop location in case it gets moved
        target = self.model().index(position, 0, parent_index).row()
        if target < 0:
            target = position
        # remove the selected items
        taken = []
        for index in reversed(selection):
            item = self.itemFromIndex(QModelIndex(index))
            if item is None or item.parent() is None:
                taken.append(self.takeTopLevelItem(index.row()))
            else:
                taken.append(item.parent().takeChild(index.row()))
        # insert the selected items at their new positions
        while taken:
            if position == -1:
                # append the items if position not specified
                if parent_index.isValid():
                    parent.insertChild(parent.childCount(), taken.pop(0))
                else:
                    self.insertTopLevelItem(
                        self.topLevelItemCount(), taken.pop(0))
            else:
                # insert the items at the specified position
                if parent_index.isValid():
                    parent.insertChild(
                        min(target, parent.childCount()), taken.pop(0))
                else:
                    self.insertTopLevelItem(
                        min(target, self.topLevelItemCount()), taken.pop(0)
                    )
        # After visual tree update, perform XDE reparent with inverse transform
        for drag_uid, new_parent_uid in drag_items:
            if (drag_uid in dm.label_dict and new_parent_uid in dm.label_dict
                    and dm.label_dict[drag_uid].get('parent_uid')
                    == new_parent_uid):
                continue    # already a child of that parent: nothing to do
            if not (drag_uid and new_parent_uid
                    and drag_uid in dm.label_dict
                    and new_parent_uid in dm.label_dict):
                print(f"[reparent] skipped: {drag_uid!r} -> "
                      f"{new_parent_uid!r} is not a document item")
            if drag_uid and new_parent_uid and drag_uid in dm.label_dict:
                if new_parent_uid in dm.label_dict:
                    try:
                        old_uids = set(dm.part_dict.keys())
                        _mw = self.parent()
                        while (_mw is not None
                               and not hasattr(_mw, "ais_shape_dict")):
                            _mw = _mw.parent()
                        _state = (_mw._reparent_snapshot([drag_uid])
                                  if _mw is not None else None)
                        with undo_transaction(dm):
                            moved = dm.reparent_component(drag_uid,
                                                          new_parent_uid)
                        if _mw is not None and _state:
                            _mw._reparent_restore(_state)
                        # Session 101 (Doug's own report: each reparent
                        # made the app unresponsive for minutes, and
                        # the timing summary never appeared at all).
                        # This used to unconditionally clear the whole
                        # AIS context and call redraw() -- "erase &
                        # redraw ALL parts & workplanes" -- the same
                        # blunt pattern createNewAssembly/
                        # createEmptyPart had (fixed earlier this
                        # session) and createSharedInstance had
                        # already moved past in Session 77. The
                        # reparented item's own uid is genuinely new
                        # (a fresh label under its new parent); the
                        # old one is genuinely gone -- exactly what
                        # _incremental_reconcile's own default
                        # handles correctly, without touching anything
                        # else.
                        main_win = self.parent()
                        while main_win is not None and not hasattr(main_win, "ais_shape_dict"):
                            main_win = main_win.parent()
                        if main_win is not None and hasattr(main_win, "ais_shape_dict"):
                            main_win.build_tree()
                            main_win._incremental_reconcile(old_uids)
                            if moved is False:
                                main_win.statusBar().showMessage(
                                    "Move failed -- see the terminal; "
                                    "the model was not changed.", 8000)

                    except Exception as e:
                        import traceback
                        print(f"[reparent] failed: {e}")
                        traceback.print_exc()
                        # The tree items were already moved visually
                        # before the document was touched; rebuild the
                        # tree from the document so it never shows a
                        # move that did not happen (2026-11-22).
                        try:
                            mw = self.parent()
                            while (mw is not None
                                   and not hasattr(mw, "ais_shape_dict")):
                                mw = mw.parent()
                            if mw is not None:
                                mw.build_tree()
                                mw.statusBar().showMessage(
                                    f"Move failed -- {e}", 8000)
                        except Exception as e2:
                            print(f"[reparent] tree resync failed: {e2}")
        return True


def _occt_version_string():
    """Best-effort OCP/OCCT version for the title bar. Primary source
    (Session 58 cont'd): the installed cadquery-ocp PACKAGE version
    via importlib.metadata -- pure Python packaging, no binding
    uncertainty, and it encodes the OCCT version and build (e.g.
    '7.9.3.1.1'). The Standard_Version binding candidates remain as
    fallback; on Doug's build none of them resolved ('graceful
    absence'), which is exactly why the metadata route is primary."""
    try:
        from importlib.metadata import version, distributions
        # Collect ALL ocp-ish candidates, then prefer one whose
        # version looks like an actual OCCT release (major >= 7).
        # Round 4 (Session 59): the name 'ocp' in Doug's pyproject is
        # a thin wrapper package versioned 0.1.4 -- matching it first
        # put a WRONG number in the title bar, which is worse than an
        # absent one. The real binding (cadquery-ocp, 7.9.x) is a
        # dependency underneath it and gets preferred by version
        # shape; if only wrapper-like versions exist, show nothing.
        candidates = []
        for dist_name in ("cadquery-ocp", "cadquery-ocp-novtk", "ocp"):
            try:
                v = version(dist_name)
                if v:
                    candidates.append(v)
            except Exception:
                continue
        try:
            for dist in distributions():
                dname = (dist.metadata["Name"] or "").lower()
                if "ocp" in dname and dist.version:
                    candidates.append(dist.version)
        except Exception:
            pass
        for v in candidates:
            try:
                if int(v.split(".")[0]) >= 7:
                    return v
            except Exception:
                continue
    except Exception:
        pass
    try:
        from OCP.Standard import Standard_Version
    except Exception:
        return ""
    for attr in ("OCC_VERSION_COMPLETE", "Complete_s", "Version_s",
                 "Complete", "Version"):
        try:
            val = getattr(Standard_Version, attr)
            if callable(val):
                val = val()
            s = str(val)
            if s and any(ch.isdigit() for ch in s):
                return s
        except Exception:
            continue
    return ""


# Stick font for the in-plane workplane label (Session 63: the
# AIS_TextLabel was screen-aligned and screen-sized; Doug wants the
# label lying ON the plane, aligned with U, zooming with the model
# -- so it is drawn as stroke GEOMETRY, which cannot do otherwise).
# Each glyph: list of polylines in a 1.0-height em box; advance 0.75.
_WP_LABEL_GLYPHS = {
    "/": [[(0.1, 0.0), (0.5, 1.0)]],
    "w": [[(0.0, 0.6), (0.15, 0.0), (0.3, 0.45), (0.45, 0.0),
           (0.6, 0.6)]],
    "p": [[(0.0, -0.35), (0.0, 0.6)],
          [(0.0, 0.6), (0.4, 0.6), (0.5, 0.5), (0.5, 0.25),
           (0.4, 0.15), (0.0, 0.15)]],
    "0": [[(0.1, 0.0), (0.4, 0.0), (0.5, 0.12), (0.5, 0.88),
           (0.4, 1.0), (0.1, 1.0), (0.0, 0.88), (0.0, 0.12),
           (0.1, 0.0)]],
    "1": [[(0.1, 0.8), (0.3, 1.0), (0.3, 0.0)],
          [(0.1, 0.0), (0.5, 0.0)]],
    "2": [[(0.0, 0.85), (0.1, 1.0), (0.4, 1.0), (0.5, 0.85),
           (0.5, 0.6), (0.0, 0.0)], [(0.0, 0.0), (0.5, 0.0)]],
    "3": [[(0.0, 1.0), (0.5, 1.0), (0.25, 0.55), (0.45, 0.45),
           (0.5, 0.2), (0.4, 0.0), (0.1, 0.0), (0.0, 0.1)]],
    "4": [[(0.35, 0.0), (0.35, 1.0), (0.0, 0.35), (0.5, 0.35)]],
    "5": [[(0.5, 1.0), (0.0, 1.0), (0.0, 0.55), (0.35, 0.55),
           (0.5, 0.4), (0.5, 0.15), (0.35, 0.0), (0.05, 0.0)]],
    "6": [[(0.45, 1.0), (0.1, 0.6), (0.0, 0.35), (0.0, 0.15),
           (0.1, 0.0), (0.4, 0.0), (0.5, 0.15), (0.5, 0.35),
           (0.4, 0.5), (0.05, 0.5)]],
    "7": [[(0.0, 1.0), (0.5, 1.0), (0.15, 0.0)]],
    "8": [[(0.25, 0.55), (0.08, 0.65), (0.05, 0.85), (0.15, 1.0),
           (0.35, 1.0), (0.45, 0.85), (0.42, 0.65), (0.25, 0.55),
           (0.08, 0.42), (0.0, 0.2), (0.1, 0.0), (0.4, 0.0),
           (0.5, 0.2), (0.42, 0.42), (0.25, 0.55)]],
    "9": [[(0.05, 0.0), (0.4, 0.4), (0.5, 0.65), (0.5, 0.85),
           (0.4, 1.0), (0.1, 1.0), (0.0, 0.85), (0.0, 0.65),
           (0.1, 0.5), (0.45, 0.5)]],
}


def _wp_label_shape(text, origin_uv, height, trsf):
    """Build '/wN' as a TopoDS compound of stroke edges lying in the
    workplane (UV coords transformed by trsf). Returns None if
    nothing drawable."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    builder = BRep_Builder()
    comp = TopoDS_Compound()
    builder.MakeCompound(comp)
    n_edges = 0
    pen_u = origin_uv[0]
    base_v = origin_uv[1]
    for ch in text:
        glyph = _WP_LABEL_GLYPHS.get(ch)
        if glyph is not None:
            for stroke in glyph:
                for i in range(len(stroke) - 1):
                    x1, y1 = stroke[i]
                    x2, y2 = stroke[i + 1]
                    g1 = gp_Pnt(pen_u + x1 * height,
                                base_v + y1 * height,
                                0).Transformed(trsf)
                    g2 = gp_Pnt(pen_u + x2 * height,
                                base_v + y2 * height,
                                0).Transformed(trsf)
                    if g1.Distance(g2) < 1.0e-9:
                        continue
                    try:
                        builder.Add(comp,
                                    BRepBuilderAPI_MakeEdge(g1, g2)
                                    .Edge())
                        n_edges += 1
                    except Exception:
                        pass
        pen_u += 0.75 * height
    return comp if n_edges else None


def _clip_line_to_rect(cline, bounds):
    """Clip infinite line ax+by+c=0 to rectangle (u1,v1,u2,v2).
    Returns ((ua,va),(ub,vb)) or None if the line misses it."""
    a, b, c = cline
    u1, v1, u2, v2 = bounds
    pts = []
    eps = 1.0e-9
    if abs(b) > eps:  # crossings with vertical border edges
        for u in (u1, u2):
            v = -(a * u + c) / b
            if v1 - eps <= v <= v2 + eps:
                pts.append((u, v))
    if abs(a) > eps:  # crossings with horizontal border edges
        for v in (v1, v2):
            u = -(b * v + c) / a
            if u1 - eps <= u <= u2 + eps:
                pts.append((u, v))
    # dedupe corner double-hits
    uniq = []
    for p in pts:
        if not any(abs(p[0] - q[0]) < 1.0e-7 and
                   abs(p[1] - q[1]) < 1.0e-7 for q in uniq):
            uniq.append(p)
    if len(uniq) < 2:
        return None
    # take the two most distant
    best = (uniq[0], uniq[1])
    best_d = -1.0
    for i in range(len(uniq)):
        for j in range(i + 1, len(uniq)):
            d = ((uniq[i][0] - uniq[j][0]) ** 2
                 + (uniq[i][1] - uniq[j][1]) ** 2)
            if d > best_d:
                best_d = d
                best = (uniq[i], uniq[j])
    return best


# Pre-mesh deviation for display (Session 181). It used to be a fixed
# 0.1 mm. On a fused 15 ft / 8 in-bar part (7176 mm bounding diagonal)
# the NurbsConvert'ed faces then took 16.7 s and 695,000 triangles
# (probe_mesh_time.py); at 1 mm: 0.27 s, 60,000 triangles. So the
# deviation is now proportional to the part's size, within limits.
MESH_REL = 6.0e-4      # of the bounding-box diagonal (was 1.5e-4)
MESH_MIN = 0.001       # mm (1 micron: parts down to ~7 mm scale alike;
                       # OCCT's own tolerance is 1e-7, stay well above)
MESH_MAX = 2.0         # mm


def _mesh_deviation(shape):
    """Absolute linear deviation (mm) for pre-meshing `shape`:
    MESH_REL x bounding-box diagonal, kept within MESH_MIN..MESH_MAX.
    Falls back to the old 0.1 mm if the size cannot be measured."""
    try:
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box, False)     # geometry, not a mesh
        if box.IsVoid():
            return 0.1
        lo, hi = box.CornerMin(), box.CornerMax()
        diag = ((hi.X() - lo.X()) ** 2 + (hi.Y() - lo.Y()) ** 2
                + (hi.Z() - lo.Z()) ** 2) ** 0.5
        return min(max(MESH_REL * diag, MESH_MIN), MESH_MAX)
    except Exception:
        return 0.1


def _needs_analytic_workaround(shape):
    """True when the Session 60 pick pathology MATTERS for this part:
    pathological curved faces (cylinder/cone with negative V-range --
    the STEP reader's reversed-axis signature that OCCT's analytic
    Select3D_SensitiveCylinder mishandles) make up a significant
    FRACTION of the part's total surface area.

    Session 61 refinement (Doug: initial lathe load still slow --
    every vendor part has holes, and holes carry the same reader
    signature, so 'any pathological face' converted the whole lathe):
    a hole's pickability is irrelevant -- nobody picks a part by its
    holes; the planes carry the picking. The pathology only matters
    when pathological faces DOMINATE the pickable surface: a can's
    wall (~75% of area -> convert), a rod's shaft (~90% -> convert,
    correctly -- its edge-on picking has the same latent defect),
    a plate's holes (~5-15% -> exempt, fast, clean wireframes).

    Threshold 0.30. Tradeoff, documented: a mostly-planar part could
    in principle still have a degraded pathological cylinder that a
    user tries to pick from a hostile angle -- if that ever bites,
    lower the threshold (or return True on any pathological face, the
    pre-refinement behavior). Area via BRepGProp is far cheaper than
    the NurbsConvert+remesh it gates."""
    try:
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopAbs import TopAbs_ShapeEnum
        from OCP.TopoDS import TopoDS
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_SurfaceType
        from OCP.GProp import GProp_GProps
        from OCP.BRepGProp import BRepGProp
        total_area = 0.0
        patho_area = 0.0
        exp = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_FACE)
        while exp.More():
            face = TopoDS.Face_s(exp.Current())
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            area = props.Mass()
            total_area += area
            surf = BRepAdaptor_Surface(face)
            if surf.GetType() in (GeomAbs_SurfaceType.GeomAbs_Cylinder,
                                  GeomAbs_SurfaceType.GeomAbs_Cone):
                if surf.FirstVParameter() < -1.0e-7:
                    patho_area += area
            exp.Next()
        if total_area <= 0.0:
            return True  # degenerate -- convert (safe side)
        return (patho_area / total_area) > 0.30
    except Exception:
        return True  # cannot inspect -> convert (safe side)


class MainWindow(QMainWindow):
    """Main GUI window containing an assy tree view and a 3D display view

    The User controls whether parts displayed in the 3D display view are drawn
    or hidden through the use of check boxes on the tree view display. The list
    of the uid's of all the items currently hidden is held in self.hide_list.
    When tree view items are checked or unchecked, a list of unchecked items is
    compared to self.hide_list. That comparison results in two new lists:
    a list of items to be erased and a list of items to be drawn. The items to
    be erased are erased and the items to be drawn are drawn, and the hide_list
    is then updated.

    When a part is newly created or loaded (step), the doc model (dm) is changed and
    this results in the regeneration of the tree view. As the new tree view
    items are generated, they are shown checked except for the ones that are
    contained in the hide_list. """

    def __init__(self, *args):
        super().__init__()
        self.canvas = KodaViewport(self)
        # Renaming self.canvas._display (like below) doesn't work.
        # self.display = self.canvas._display
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.contextMenu)
        self.popMenu = QMenu(self)
        title = f"KodaCAD {APP_VERSION} "
        occt_ver = _occt_version_string()
        if occt_ver:
            title += f"(Using: OCP {occt_ver} with PySide6)"
        else:
            title += "(Using: OCP with PySide6)"
        self.setWindowTitle(title)
        self.resize(960, 720)
        self.setCentralWidget(self.canvas)
        self.createDockWidget()
        self.wcToolBar = QToolBar("2D")  # Construction toolbar
        self.addToolBar(Qt.RightToolBarArea, self.wcToolBar)
        self.wcToolBar.setMovable(True)
        self.wgToolBar = QToolBar("2D")  # Geom Profile toolbar
        self.addToolBar(Qt.RightToolBarArea, self.wgToolBar)
        self.wgToolBar.setMovable(True)
        self.sectionViewToolBar = QToolBar("Section View")
        self.addToolBar(Qt.RightToolBarArea, self.sectionViewToolBar)
        self.sectionViewToolBar.setMovable(True)
        self.menu_bar = self.menuBar()
        self._menus = {}
        self._menu_methods = {}
        self.centerOnScreen()

        self.calculator = None
        self._calc_target = None   # weakref to the dialog field the
        # calculator's X/Y/Z/T buttons fill (see valueFromCalc)

        self.assy_root, self.wp_root = self.create_root_items()
        self.itemClicked = None  # TreeView item that has been mouse clicked
        # Undo/Redo shortcuts (Session 61); menu items added in kodacad.py
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence.StandardKey.Undo, self, self.editUndo)
        # StandardKey.Redo is Ctrl+Shift+Z on Linux -- bind it AND the
        # Ctrl+Y the Edit menu advertises (Session 61, Doug's report)
        QShortcut(QKeySequence.StandardKey.Redo, self, self.editRedo)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.editRedo)

        # Internally, everything is always in mm
        # scale user input and output values
        # (user input values) * unitscale = value in mm
        # (output values) / unitscale = value in user's units
        self._unitDict = {"mm": 1.0, "in": 25.4, "ft": 304.8, "m": 1000.0}
        self.units = "mm"
        self.unitscale = self._unitDict[self.units]
        # The status-bar Units box is a button: it shows the current
        # units and drops down a menu to change them (Doug, Nov 27;
        # replaces Utility -> set Units).
        self.unitsButton = QToolButton()
        self.unitsButton.setPopupMode(QToolButton.InstantPopup)
        self.unitsButton.setToolTip("Click to change the units")
        self.unitsMenu = QMenu(self.unitsButton)
        self.unitsGroup = QActionGroup(self)
        self.unitsGroup.setExclusive(True)
        for _u, _name in (("mm", "Millimeters (mm)"),
                          ("in", "Inches (in)"),
                          ("ft", "Feet (ft)"),
                          ("m", "Meters (m)")):
            _act = QAction(_name, self)
            _act.setMenuRole(QAction.NoRole)
            _act.setCheckable(True)
            _act.setData(_u)
            _act.setChecked(_u == self.units)
            _act.triggered.connect(
                lambda _checked=False, u=_u: self.setUnits(u))
            self.unitsGroup.addAction(_act)
            self.unitsMenu.addAction(_act)
        self.unitsButton.setMenu(self.unitsMenu)
        self.unitsButton.setText("Units: %s " % self.units)

        self.endOpButton = QToolButton()
        self.endOpButton.setText("End Operation")
        self.endOpButton.clicked.connect(self.clearCallback)
        self.currOpLabel = QLabel()
        self.registeredCallback = None
        self.currOpLabel.setText("Current Operation: %s " %
                                 self.registeredCallback)

        self.lineEdit = QLineEdit()
        self.lineEdit.returnPressed.connect(self.appendToStack)
        # Doug's own report: status bar and line edit were splitting
        # roughly 50/50, purely from QLineEdit's own default size
        # hint -- far more than a short numeric entry (a radius, a
        # distance, an angle) ever needs, and not enough left for
        # longer status messages to display in full. Constrained
        # explicitly so the message area claims the rest.
        self.lineEdit.setMaximumWidth(90)
        # Focusing the status-bar line edit hands the calculator back
        # to the 2D tools (see valueFromCalc / dialog_style).
        import dialog_style
        dialog_style.accept_calc_value(self, self.lineEdit, claim=False)

        status = self.statusBar()
        status.setSizeGripEnabled(False)
        status.addPermanentWidget(self.lineEdit)
        status.addPermanentWidget(self.currOpLabel)
        status.addPermanentWidget(self.endOpButton)
        status.addPermanentWidget(self.unitsButton)
        # Session 173: the 'pen' -- a color picked up from a part
        # (RMB 'Take Color as Pen') that 'Paint with Pen Color' applies.
        self.penColor = None
        self.penLabel = QLabel("Pen: none ")
        self.penLabel.setFrameStyle(QFrame.StyledPanel | QFrame.Sunken)
        self.penLabel.setToolTip("Color picked up from a part: RMB a part "
                                 "-> Take Color as Pen, then RMB -> Paint "
                                 "with Pen Color")
        status.addPermanentWidget(self.penLabel)
        status.showMessage("Ready", 5000)

        self.hide_list = []  # list of part uid's to be hidden (not displayed)
        # Session 176: uids are renumbered by every parse_doc() when
        # instances are shared; keep uid-keyed state on the right ones.
        dm.register_uid_remap_listener(self._on_uid_remap)
        self.floatStack = []  # storage stack for floating point values
        self.xyPtStack = []  # storage stack for 2d points (x, y)
        self.ptStack = []  # storage stack for gp_Pnts
        self.edgeStack = []  # storage stack for edge picks
        self.radStack = []  # Session 74: storage stack for Rad measurement
        self.angStack = []  # Session 74: storage stack for Ang measurement
        self.faceStack = []  # storage stack for face picks
        self.shapeStack = []  # storage stack for shape picks
        self.lineEditStack = []  # list of user inputs

        self.activePart = None  # <TopoDS_Shape> object
        self.activePartUID = 0
        self.transparency_dict = {}  # {uid: part display transparency}
        # {uid: [list of ancestor shapes]}
        self.ancestor_dict = defaultdict(list)
        # 2026-12-24: AisShapeDict also keeps .retained {uid: (ais,
        # stamp)} for parts hidden by ERASING (see ais_retain.py).
        self.ais_shape_dict = ais_retain.AisShapeDict()  # {uid: <AIS_Shape>}
        self._reuse_count = 0  # hidden parts re-shown from a kept object
        # Session 145: DISPLAY-ONLY per-face colors (tutorial
        # illustrations). {uid: (displayed_shape, [(face, (r,g,b)),..])}
        # -- faces are faces of the cached DISPLAY-PREPARED shape, so
        # they are valid only while that shape is still the one drawn;
        # draw_shape drops the entry the moment it is not (part
        # modified/moved). Never written to the XDE doc or STEP.
        self.face_colors = {}
        self._history_listeners = []  # Session 148: called after Undo/Redo
        self._display_prep_cache = {}  # {uid: (src_shape,
        # prepared_shape)} -- Session 61 draw-prep cache
        # 2026-12-17: picking-workaround toggle (Utility menu). When
        # False, draw_shape skips the pathology check and the display-
        # only NurbsConvert (much faster; cylinders from the STEP
        # reader's reversed parametrization may then mis-pick).
        # _prep_gate {uid: bool} records parts whose prepared shape went
        # through the gate (True = converted); a part prepared with the
        # toggle off has no entry, and Refine Picking re-prepares it.
        self.accurate_picking = False   # off by default: big files show
        # much sooner (Doug's 307 MB test: reload 8:20 vs 21:00)
        self._prep_gate = {}
        # 2026-12-25: one prepared (copied + meshed) shape per part
        # DEFINITION (prototype label), shown at each instance's own
        # location. _display_prep_cache is keyed by uid, and a moved part
        # gets a new uid (and parse_doc rebuilds located shapes with new
        # TopLoc datums, which IsSame sees as different), so it missed and
        # the part was copied and meshed again. See prep_share.py.
        self._shape_prep = prep_share.SharedPrepCache()
        self._perf_updates = 0      # viewer updates since last report
        self._perf_update_s = 0.0   # seconds spent in them
        self._face_prep_map = {}  # {uid: (analytic_shape, [(analytic_face,
        # surrogate_face), ...])} -- Session 91: shell()/fillet() were
        # both operating on the NurbsConvert surrogate (multi-patch)
        # geometry, not the original analytic shape -- MakeThickSolidByJoin
        # choking on offsetting across the converted patches' own seams
        # is what "Unable to make Shell shape" traced back to (Doug's own
        # session-60-connection insight). This maps each surrogate face
        # produced by the conversion back to the original, analytic face
        # it came from, via BRepBuilderAPI_NurbsConvert's own Modified()
        # -- built only when the conversion actually runs (see draw_shape),
        # empty/absent otherwise, so parts that never needed the Session
        # 60 workaround are completely unaffected.
        self._syncing_highlight = False  # re-entrancy guard for
        # bidirectional tree<->viewport highlight sync (Session 60):
        # each side's highlight setter fires the other side's
        # selection signal; without this guard they ping-pong forever.
        self._highlighted_uid = None

        self.activeWp = None  # WorkPlane object
        self.activeWpUID = 0
        self.wp_dict = {}  # k = uid, v = wpObject
        self._wpNmbr = 1
        # Workplane Sets (Session 127, Doug's one-step shortcut for
        # CoCreate's lofting concept -- see wp_set_dialog.py): a set
        # is just a tree-grouping of existing wp_dict entries, not a
        # new geometry type. wp_set_dict: {set_uid: [wp_uid, ...]}.
        # wp_parent_set: {wp_uid: set_uid} for wp's that belong to a
        # set -- a plain wp (not in this dict) stays a direct child
        # of self.wp_root, exactly as before sets existed.
        self.wp_set_dict = {}
        self.wp_parent_set = {}
        self._wpSetNmbr = 1
        # Session 179 (Doug, notes #1/#2): user-chosen names for
        # workplanes and workplane sets, {uid: name}. The uid ('wp3',
        # 's1') stays the permanent key everything else uses; a name is
        # only what the tree shows. Saved in the .kcad file (wp_io).
        self.wp_names = {}

        self.activeAsyUID = 0
        self.assy_list = []  # list of assy uid's
        self.showItemActive(0)
        self.setActiveAsy(self.activeAsyUID)

        # Used to show 'Top' assembly in initial tree view but removed
        # it here in order to allow creating it in 'load_step_under_top'
        # dm.parse_doc()
        # self.build_tree()

    def createDockWidget(self):
        self.treeDockWidget = QDockWidget("Assy/Part Structure", self)
        self.treeDockWidget.setObjectName("treeDockWidget")
        self.treeDockWidget.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )
        self.treeView = TreeView()  # Assy/Part structure (display)
        self.treeView.itemClicked.connect(self.treeViewItemClicked)
        # Highlight sync: currentItemChanged fires on mouse AND
        # keyboard navigation (itemClicked is mouse-only), so the
        # viewport tracks arrow-key tree navigation too (Session 60).
        self.treeView.currentItemChanged.connect(self.onTreeCurrentChanged)
        self.treeView.itemSelectionChanged.connect(
            self.onTreeSelectionChanged)
        self.populate_tree_context_menu()
        self.treeDockWidget.setWidget(self.treeView)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.treeDockWidget)

    def centerOnScreen(self):
        """Centers the window on the screen."""
        resolution = QApplication.primaryScreen().availableGeometry()
        self.move(
            int(resolution.width() / 2) - int(self.frameSize().width() / 2),
            int(resolution.height() / 2) - int(self.frameSize().height() / 2),
        )

    def contextMenu(self, point):
        self.menu = QMenu()
        self.popMenu.exec_(self.mapToGlobal(point))

    def add_menu(self, menu_name):
        _menu = self.menu_bar.addMenu("&" + menu_name)
        self._menus[menu_name] = _menu
        return _menu

    def add_function_to_menu(self, menu_name, text, _callable):
        assert callable(_callable), "the function supplied is not callable"
        try:
            _action = QAction(text, self)
            # if not, the "exit" action is now shown...
            # Qt is trying so hard to be native cocoa'ish that its a nuisance
            _action.setMenuRole(QAction.NoRole)
            _action.triggered.connect(_callable)
            self._menus[menu_name].addAction(_action)
        except KeyError:
            raise ValueError("the menu item %s does not exist" % (menu_name))

    def add_toggle_to_menu(self, menu_name, text, checked, _callable,
                           tip=""):
        """Add a checkable menu item; _callable(bool) runs when toggled."""
        assert callable(_callable), "the function supplied is not callable"
        try:
            _action = QAction(text, self)
            _action.setMenuRole(QAction.NoRole)
            _action.setCheckable(True)
            _action.setChecked(bool(checked))
            if tip:
                _action.setStatusTip(tip)
            _action.toggled.connect(_callable)
            self._menus[menu_name].addAction(_action)
            return _action
        except KeyError:
            raise ValueError("the menu item %s does not exist" % (menu_name))

    def closeEvent(self, event):  # things that need to happen on exit
        try:
            self.calculator.close()
        except AttributeError:
            pass
        event.accept()

    #############################################
    #
    # treeView (QTreeWidget) building methods:
    #
    #############################################

    # 2026-12-26: rows that are new to the tree (moved in, or just loaded)
    # start collapsed, with everything inside them; see tree_state.py.
    # False restores the old "new rows start expanded".
    COLLAPSE_NEW_TREE_ROWS = True

    def build_tree(self):
        """Build new tree view from dm.label_dict.

        This method is called whenever dm.doc is modified in a way that would
        result in a change in the tree view. The tree view represents the
        hierarchical structure of the top assembly and its components."""
        import time as _time
        _t0 = _time.monotonic()
        # Capture expand/collapse state BEFORE clearTree() wipes the
        # widget (Session 71, Doug: every refresh returned the whole
        # tree to fully expanded, discarding the user's own collapse
        # choices -- tedious on a large assembly). Keyed by uid (the
        # QTreeWidgetItems themselves don't survive the rebuild, but
        # uid does), restored below; brand-new uids default to
        # expanded, matching the prior always-expanded behavior for
        # content the user has never had a chance to collapse yet.
        expand_state = {}

        def _capture_expand(item):
            uid = item.text(1)
            if uid:
                expand_state[uid] = item.isExpanded()
            for i in range(item.childCount()):
                _capture_expand(item.child(i))
        for _root in (self.assy_root, self.wp_root):
            if _root is not None:
                _capture_expand(_root)
        # Standard Qt practice for rebuilding a QTreeWidget from
        # scratch: disable repaint/layout churn while many items are
        # added one at a time, re-enable once. Without this, each
        # QTreeWidgetItem construction and expandItem() call can
        # trigger its own layout pass -- visible on large models.
        self.treeView.setUpdatesEnabled(False)
        self.clearTree()
        self.assy_list = []
        parent_item_dict = {}  # {uid: tree view item}
        _first_build = not expand_state    # old tree was empty
        _forced_collapsed = set()          # see tree_state.expanded_for
        for uid, dic in dm.label_dict.items():
            # dic: {keys: 'entry', 'name', 'parent_uid', 'ref_entry'}
            entry = dic["entry"]
            name = dic["name"]
            parent_uid = dic["parent_uid"]
            if parent_uid not in parent_item_dict:
                # Session 85, Doug: creating a new assembly directly
                # at the root produced 'assy_root -> /  -> new-assy'
                # instead of 'assy_root -> new-assy' -- an extra,
                # redundant '/' layer. The document's own real root
                # label is, by convention, ALSO named '/' -- when a
                # top-level (parent-less) label is specifically that
                # one, it's the same conceptual thing as assy_root's
                # own '/' scaffolding, not a separate child of it.
                # Both add_component and create_new_assembly's own
                # root-creation logic explicitly reuse any existing
                # root rather than ever creating a second one, so
                # there's at most one genuine top-level '/' to merge
                # this way -- any OTHER top-level label (not named
                # '/') still gets its own normal tree item below.
                if name == "/":
                    parent_item_dict[uid] = self.assy_root
                    continue
                parent_item = self.assy_root
            else:
                parent_item = parent_item_dict[parent_uid]

            # create node in tree view
            item_name = [str(name) if name else "", str(uid)]
            item = QTreeWidgetItem(parent_item, item_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            # Session 99 (Doug: wants assemblies to visually stand out
            # from parts in the tree, at a glance). Qt's own built-in
            # standard icons -- no new image assets needed, and no
            # risk of a missing-file lookup failing silently.
            if dic["is_assy"]:
                item.setIcon(0, self.style().standardIcon(
                    QStyle.StandardPixmap.SP_DirIcon))
            else:
                item.setIcon(0, self.style().standardIcon(
                    QStyle.StandardPixmap.SP_FileIcon))
            if uid in self.hide_list:
                item.setCheckState(0, Qt.CheckState.Unchecked)
            else:
                item.setCheckState(0, Qt.CheckState.Checked)
            item.setExpanded(tree_state.expanded_for(
                uid, parent_uid, parent_item is self.assy_root,
                expand_state, _forced_collapsed, _first_build,
                self.COLLAPSE_NEW_TREE_ROWS))
            parent_item_dict[uid] = item
            # build assy_list
            if dic["is_assy"]:
                self.assy_list.append(uid)
        # Assembly checkbox state, DERIVED bottom-up (Session 71,
        # Doug: an assembly sometimes showed CHECKED while every one
        # of its children was unchecked, requiring an extra click to
        # actually show anything). assy_list was appended in the same
        # parent-before-child order dm.label_dict guarantees, so
        # walking it IN REVERSE processes every assembly only after
        # all of its descendants already have their final state --
        # a valid post-order traversal without a second tree walk.
        # An assembly with no children at all keeps its own
        # hide_list-derived state; nothing to derive FROM otherwise.
        for _auid in reversed(self.assy_list):
            _aitem = parent_item_dict[_auid]
            if _aitem.childCount() == 0:
                continue
            _any_checked = any(
                _aitem.child(_i).checkState(0) == Qt.CheckState.Checked
                for _i in range(_aitem.childCount()))
            if not _any_checked:
                # Display-only correction -- hide_list elsewhere in
                # this codebase is reserved for actual drawable items
                # (parts/workplanes; see uncheckedToList()), and this
                # state is re-derived fresh from children every call
                # anyway, so nothing is lost by not persisting an
                # assembly uid into it (and doing so would make it a
                # target for _incremental_reconcile's OWN hide_list
                # pruning, which only considers part/wp uids valid).
                _aitem.setCheckState(0, Qt.CheckState.Unchecked)
        self.treeView.setUpdatesEnabled(True)
        self.sync_treeview_to_active()
        _dt = _time.monotonic() - _t0
        if _dt > 0.5:
            print(f"[build_tree] {len(dm.label_dict)} items in "
                 f"{_dt:.2f}s")
        # self.syncCheckedToDrawList()

    def clearTree(self):
        """Remove all tree view widget items and replace root item"""
        self.treeView.clear()
        self.assy_root, self.wp_root = self.create_root_items()
        self.repopulate_2D_tree_view()

    def create_root_items(self):
        """Create root items in treeView.

        Tree structure mirrors CoCreate:
            WP          <- workplanes (outside 3D hierarchy)
              wp1
            3D          <- 3D container
              /         <- root of 3D assembly hierarchy
                as1     <- top assembly
                  ...
        """
        wp_root = QTreeWidgetItem(self.treeView, ["WP", "wp0"])
        self.treeView.expandItem(wp_root)
        node_3d = QTreeWidgetItem(self.treeView, ["3D", "3d0"])
        self.treeView.expandItem(node_3d)
        slash_root = QTreeWidgetItem(node_3d, ["/", "0"])
        self.treeView.expandItem(slash_root)
        # Assemblies go under slash_root
        return (slash_root, wp_root)

    def repopulate_2D_tree_view(self):
        """Add all workplane sets and workplanes to 2D section of tree view."""

        # add items to treeView
        # Session 82, Doug: hiding a workplane didn't stick -- it
        # reappeared after every modification. Root cause: this loop
        # unconditionally checked every workplane, never consulting
        # hide_list at all -- unlike the parts/assembly loop above in
        # build_tree(), which already does this correctly. Since
        # build_tree() (and therefore this function, via clearTree())
        # runs after essentially every modification, every rebuild
        # was silently re-showing anything the user had hidden. Same
        # underlying issue Session 71 fixed for assembly checkbox
        # derivation and expand/collapse state -- a rebuild must not
        # discard user-set state -- just never applied to this
        # specific, separate code path before now.
        #
        # Session 127: Workplane Sets are a pure tree-grouping layer
        # on top of the same flat wp_dict -- create each set's own
        # tree item first (still a direct child of wp_root, same as
        # every plain workplane always was), then parent each wp item
        # under its set's item (via wp_parent_set) instead of wp_root
        # when it belongs to one. sortViewItems/uncheckedToList/etc.
        # all key off `uid in self.wp_dict`, not tree depth, so this
        # nesting is otherwise invisible to every existing code path.
        set_items = {}
        for set_uid in self.wp_set_dict:
            set_item = self._wp_tree_item(self.wp_root, set_uid)
            set_item.setFlags(set_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            self.treeView.expandItem(set_item)
            set_items[set_uid] = set_item

        for uid in self.wp_dict:
            parent_item = set_items.get(self.wp_parent_set.get(uid),
                                        self.wp_root)
            item = self._wp_tree_item(parent_item, uid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if uid in self.hide_list:
                item.setCheckState(0, Qt.CheckState.Unchecked)
            else:
                item.setCheckState(0, Qt.CheckState.Checked)

        # Derive each set's own checkbox from its children, same rule
        # _correct_ancestor_checkboxes applies on a live click -- a
        # freshly rebuilt set item otherwise defaults to Unchecked
        # regardless of its members' real state.
        for set_item in set_items.values():
            any_checked = any(
                set_item.child(i).checkState(0) == Qt.CheckState.Checked
                for i in range(set_item.childCount()))
            set_item.setCheckState(
                0, Qt.CheckState.Checked if any_checked
                else Qt.CheckState.Unchecked)

    #############################################
    #
    # treeView item action methods:
    #
    #############################################

    def populate_tree_context_menu(self):
        """Add actions to the treeView's RMB popup menu.

        The menu was created (TreeView.__init__) but never populated,
        so right-clicking a tree item previously showed an empty menu
        and did nothing -- including Delete.
        """
        menu = self.treeView.popMenu
        menu.addAction("Item Info", self.showClickedInfo)
        menu.addAction("Set Active", self.setClickedActive)
        menu.addAction("Rename", self.editName)
        menu.addAction("Create New Assembly", self.createNewAssembly)
        _move_here = QAction("Move Selected Here", self)
        _move_here.triggered.connect(self.moveSelectedHere)
        menu.addAction(_move_here)
        self.treeView.move_here_action = _move_here
        menu.addAction("Create Empty Part", self.createEmptyPart)
        menu.addAction("Create Shared Instance", self.createSharedInstance)
        menu.addAction("Copy Part", self.copyPart)
        menu.addAction("Create Array...", self.createArray)
        menu.addAction("Make Workplane Set", self.makeWorkplaneSet)
        menu.addAction("Save as STEP (at origin)...", self.saveItemAsStep)
        menu.addAction("Set Transparent", self.setTransparent)
        menu.addAction("Set Opaque", self.setOpaque)
        menu.addAction("Set Color...", self.setPartColor)
        menu.addAction("Take Color as Pen", self.takeColorAsPen)
        menu.addAction("Paint with Pen Color", self.paintWithPen)
        menu.addAction("Color Faces (display only)...",
                       self.colorFaces)
        menu.addSeparator()
        menu.addAction("Delete", self.deleteItem)

    def treeViewItemClicked(self, item):
        """Called when treeView item is clicked.

        When a parent item is checked/unchecked, propagate the state
        to all children (Qt6 removed automatic tristate propagation).
        """
        self.itemClicked = item  # store item
        # Propagate checkbox state to all children
        state = item.checkState(0)
        # Session 179 (Doug: a plain LEFT-click on an assembly unhid its
        # hidden children). itemClicked fires for a click ANYWHERE on the
        # row, not only on the checkbox, and an assembly that has some
        # hidden children still shows as CHECKED (any checked child
        # -> checked, see _correct_ancestor_checkboxes), so the
        # propagation below re-checked every child. The row's own state
        # equals the one its children imply unless the CHECKBOX was
        # just toggled, so propagate only in that case.
        if item.childCount() > 0:
            implied = (Qt.CheckState.Checked
                       if any(item.child(i).checkState(0)
                              == Qt.CheckState.Checked
                              for i in range(item.childCount()))
                       else Qt.CheckState.Unchecked)
            toggled = (state != implied)
        else:
            toggled = True
        if toggled and state in (Qt.CheckState.Checked,
                                 Qt.CheckState.Unchecked):
            self._set_children_check_state(item, state)
        # Correct ancestor checkboxes to match their children (Session
        # 71, Doug: an assembly could stay CHECKED after its last
        # child was unchecked, forcing a two-click workaround to show
        # anything). Walks up from whichever item was just touched --
        # cheap (ancestor chain only, not the whole tree) and applies
        # in BOTH directions for consistency: an assembly with zero
        # checked children becomes unchecked; one with at least one
        # checked child (e.g. after re-checking one) becomes checked
        # again. Only build_tree()'s own bottom-up pass needs to walk
        # the FULL tree; live clicks only ever change one lineage.
        self._correct_ancestor_checkboxes(item)
        if not self.inSync():  # click may have been on checkmark.
            self.adjust_draw_hide()

    def _set_children_check_state(self, item, state):
        """Recursively set all children to the same check state."""
        for i in range(item.childCount()):
            child = item.child(i)
            child.setCheckState(0, state)
            self._set_children_check_state(child, state)

    def _correct_ancestor_checkboxes(self, item):
        """Walk up from item's parent, deriving each ancestor's
        checkbox from whether ANY of its own children are checked."""
        parent = item.parent()
        while parent is not None:
            if not (parent.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                break
            any_checked = any(
                parent.child(i).checkState(0) == Qt.CheckState.Checked
                for i in range(parent.childCount()))
            parent.setCheckState(
                0, Qt.CheckState.Checked if any_checked
                else Qt.CheckState.Unchecked)
            parent = parent.parent()

    def inSync(self):
        """Return True if unchecked items are in sync with hide_list."""
        return set(self.uncheckedToList()) == set(self.hide_list)

    def uncheckedToList(self):
        """Return list of uid's of unchecked (part & wp) items in treeView."""
        dl = []
        for item in self.treeView.findItems("", Qt.MatchFlag.MatchContains | Qt.MatchRecursive):
            if item.checkState(0) == Qt.CheckState.Unchecked:
                uid = item.text(1)
                if (uid in dm.part_dict) or (uid in self.wp_dict):
                    dl.append(uid)
        return dl

    def adjust_draw_hide(self):
        """Erase from 3D display any item that gets unchecked, draw when checked.

        An item is a treeView widget item. It may be a part, assy or workplane.
        For our purpose here, we only care if it is a part or wp because those
        are the only types that are displayed in the 3D view window. For parts,
        the display is adjusted incrementally. A newly checked part is drawn and
        a newly unchecked part is erased. However, because workplanes have a
        great many ais_shapes, ais lines, ais_circles and topoDS_shapes (edges &
        border) as well, it isn't practical to keep track of them all just so
        they can be removed incrementally. Also, when a new workplane is created,
        it is set active, so the old active workplane needs to be redrawn with a
        duller border color. Therefore, if there is a change in the hide_list
        involving a workplane, it is best to just clear the display and redraw
        all the workplanes that are not in the hide_list.
        """

        unchecked = self.uncheckedToList()
        unchecked_set = set(unchecked)
        hide_list = list(self.hide_list)
        hide_set = set(hide_list)
        newly_unchecked = unchecked_set - hide_set
        newly_checked = hide_set - unchecked_set
        # Session 132 (Doug: hiding/showing a Workplane Set flashed the
        # viewport repeatedly, with one "AIS_ViewCube added" message per
        # workplane). Unchecking a set unchecks every member wp, and
        # this method used to call a FULL redraw() (RemoveAll + redraw
        # every part and wp + re-add the view cube) once PER wp -- N
        # members meant N complete teardown/rebuild cycles. Every wp's
        # AIS objects are already tracked per-uid in _wp_ais_reg (since
        # Session 63), so a workplane is now hidden by removing just its
        # own objects, exactly like deleteItem() does, and the viewer
        # is refreshed once at the end.
        # 2026-12-17: erase_shape()/draw_shape() used to refresh the
        # viewer once (erase: twice) PER PART, so hiding an assembly of
        # N parts cost 2N full redraws. They now take update=False and
        # the viewer is refreshed once at the end.
        import time as _time
        _t_hs = _time.monotonic()
        _r0 = self._reuse_count
        self._perf_reset()
        changed_wp = False
        n_hid = n_shown = 0
        for uid in newly_unchecked:
            if uid in self.wp_dict:
                self._erase_wp(uid)
                changed_wp = True
            elif uid in dm.part_dict:
                # retain=True: keep the display object (just stop drawing
                # it) so showing the part again is instant.
                self.erase_shape(uid, update=False, retain=True)
                n_hid += 1
        for uid in newly_checked:
            if uid in dm.part_dict:
                self.draw_shape(uid, update=False)  # Draw the shape
                n_shown += 1
            elif uid in self.wp_dict:
                self.draw_wp(uid, repaint=False)  # Draw the workplane
                changed_wp = True
        self.hide_list = unchecked
        if changed_wp or n_hid or n_shown:
            self._viewer_update()
        if n_hid + n_shown > 3:
            print(f"[perf] hide/show: {n_hid} hidden, {n_shown} shown "
                 f"({self._reuse_count - _r0} re-shown from kept objects) "
                 f"in {_time.monotonic() - _t_hs:.2f}s")
        self._perf_report("hide/show")

    def syncUncheckedToHideList(self):
        """Use this method after building a new treeView to make sure items
        that were previously hidden are still unchecked in new treeView."""
        for item in self.treeView.findItems("", Qt.MatchFlag.MatchContains | Qt.MatchRecursive):
            uid = item.text(1)
            if (uid in dm.part_dict) or (uid in self.wp_dict):
                if uid in self.hide_list:
                    item.setCheckState(0, Qt.CheckState.Unchecked)
                else:
                    item.setCheckState(0, Qt.CheckState.Checked)

    def sortViewItems(self):
        """Return dicts of tree view items sorted by type: (prt, ay, wp)"""
        # Traverse all treeView widget items
        iterator = QTreeWidgetItemIterator(self.treeView)
        pdict = {}  # part-types    {uid: item}
        adict = {}  # asy-types     {uid: item}
        wdict = {}  # wp-types      {uid: item}
        while iterator.value():
            item = iterator.value()
            name = item.text(0)
            uid = item.text(1)
            if uid in dm.part_dict:
                pdict[uid] = item
            elif uid in self.assy_list:
                adict[uid] = item
            elif uid in self.wp_dict:
                wdict[uid] = item
            iterator += 1
        return (pdict, adict, wdict)

    def showClickedInfo(self):
        """Show info for item clicked in treeView."""
        item = self.itemClicked
        if item:
            self.showItemInfo(item)
        else:
            print("No item selected. Try first left clicking item then right clicking.")

    def showItemInfo(self, item):
        """Show info for item clicked in treeView."""
        if item:
            name = item.text(0)
            uid = item.text(1)
            if name in ["/", "WP", "3D"]:
                print(f"Root ({name}) tree view item")
            elif uid.startswith("wp"):
                print(f"Workplane: uid: {uid}; name: {name}")
            else:
                entry = dm.label_dict[uid]["entry"]
                ref_ent = dm.label_dict[uid]["ref_entry"]
                is_assy = dm.label_dict[uid]["is_assy"]
                if is_assy:
                    print(
                        f"Assembly: uid: {uid}; name: {name}; entry: {entry}; ref_entry: {ref_ent}"
                    )
                else:
                    print(
                        f"Part: uid: {uid}; name: {name}; entry: {entry}; ref_entry: {ref_ent}"
                    )

    def _get_clicked_or_current_item(self):
        """Returns self.itemClicked if it's still valid, else falls
        back to self.treeView.currentItem() -- the correct version of
        the "self.itemClicked or self.treeView.currentItem()" pattern
        every RMB handler used to use directly.

        self.itemClicked can go stale: if the tree gets rebuilt (e.g.
        createEmptyPart() -> build_tree()) after an item was clicked but
        before an RMB action is taken on it, the underlying C++
        QTreeWidgetItem is destroyed even though the Python reference
        in self.itemClicked is untouched. A dead shiboken wrapper is
        still Python-truthy (`or` doesn't fall through to
        currentItem() the way the old code assumed), so calling
        anything on it -- even .text(0) -- raised "Internal C++
        object already deleted." Confirmed directly (Doug hit this
        immediately after creating a part, which rebuilds the tree,
        then tried to RMB-delete it).
        """
        from shiboken6 import Shiboken
        item = self.itemClicked
        if item is not None and not Shiboken.isValid(item):
            item = None
        return item or self.treeView.currentItem()

    def _find_tree_item_by_uid(self, uid):
        """Return the treeView QTreeWidgetItem whose uid column (1)
        matches `uid`, or None. Session 127: used by deleteItem() to
        recurse onto each member of a Workplane Set being deleted as
        a whole, the same way sortViewItems()/uncheckedToList() already
        walk the whole tree regardless of nesting depth."""
        iterator = QTreeWidgetItemIterator(self.treeView)
        while iterator.value():
            item = iterator.value()
            if item.text(1) == uid:
                return item
            iterator += 1
        return None

    def setClickedActive(self):
        """Set item clicked in treeView Active.
        Falls back to currentItem() so RMB works without prior left-click.
        """
        item = self._get_clicked_or_current_item()
        if item:
            self.setItemActive(item)
            self.treeView.clearSelection()
            self.itemClicked = None
        else:
            print("No item selected.")

    def setItemActive(self, item):
        """Set (part, wp or assy) represented by treeView item to be active."""
        if item:
            name = item.text(0)
            uid = item.text(1)
            print(f"Part selected: {name}, UID: {uid}")
            pd, ad, wd = self.sortViewItems()
            if uid in pd:
                self.setActivePart(uid)
                sbText = f"{name} [uid={uid}] is now the active part"
            elif uid in wd:
                old_uid = self.activeWpUID
                # Session 181 (Doug): a 2D tool left active when another
                # workplane was made active stopped responding (its
                # state belonged to the old workplane) although
                # 'Current Operation' still named it. Ending the
                # operation here avoids that stale state; the tool
                # button is one click away.
                ended = ""
                if uid != old_uid and self.registeredCallback:
                    ended = self.currOpLabel.text().replace(
                        "Current Operation:", "").strip()
                    self.clearCallback()
                self.setActiveWp(uid)
                sbText = f"{name} [uid={uid}] is now the active workplane"
                if ended and ended != "None":
                    sbText += f" ('{ended}' ended -- pick the tool again)"
                # Session 132 (Doug: every workplane flashed when a new
                # one was made active). Only the border COLOR differs
                # between active and inactive, so only the previously
                # active wp and the newly active one need redrawing --
                # not a full redraw() of every part and workplane.
                for wp_uid in (old_uid, uid):
                    if (wp_uid and wp_uid in self.wp_dict
                            and wp_uid not in self.hide_list):
                        self.draw_wp(wp_uid, repaint=False)
                self.canvas._display.Context.UpdateCurrentViewer()
                self.canvas.update()
            elif uid in ad:
                self.setActiveAsy(uid)
                sbText = f"{name} [uid={uid}] is now the active assembly"
            else:
                sbText = f"{name} [uid={uid}] Unable to set active."
            self.statusBar().showMessage(sbText, 5000)

    def showItemActive(self, uid):
        """Update tree view to show active status of (uid)."""
        pd, ad, wd = self.sortViewItems()
        if uid in pd:
            # Clear BG color of all part items
            for itm in pd.values():
                itm.setBackground(0, QBrush(QColor(255, 255, 255, 0)))
            # Set BG color of new active part
            pd[uid].setBackground(0, QBrush(QColor("gold")))
        elif uid in wd:
            # Clear BG color of all wp items
            for itm in wd.values():
                itm.setBackground(0, QBrush(QColor(255, 255, 255, 0)))
            # Set BG color of new active wp
            wd[uid].setBackground(0, QBrush(QColor("lightgreen")))
        elif uid in ad:
            # Clear BG color of all asy items
            for itm in ad.values():
                itm.setBackground(0, QBrush(QColor(255, 255, 255, 0)))
            # Set BG color of new active asy
            ad[uid].setBackground(0, QBrush(QColor("lightblue")))

    def sync_treeview_to_active(self):
        for uid in (self.activePartUID, self.activeAsyUID, self.activeWpUID):
            if uid:
                self.showItemActive(uid)

    def moveSelectedHere(self):
        """RMB on an assembly: move the rows that were selected just
        before the right-click into it. Unlike a drag, the target can
        be anywhere in the tree. One undo step; position is preserved
        (DocModel.reparent_components). What moves is decided by
        move_plan.plan_move (tested offline)."""
        item = self._get_clicked_or_current_item()
        if not item:
            return
        stash = list(getattr(self.treeView, "_pre_menu_uids", []))
        plan = move_plan.plan_move(dm.label_dict, item.text(1), stash)
        if plan.error:
            self.statusBar().showMessage(plan.error, 8000)
            self.itemClicked = None
            return
        target_name = dm.label_dict[plan.target_uid].get("name", "?")
        old_uids = set(dm.part_dict.keys())
        _state = self._reparent_snapshot(plan.movers)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with undo_transaction(dm):
                moved, failed = dm.reparent_components(
                    plan.movers, plan.target_uid)
            self._reparent_restore(_state)
            self.build_tree()
            self._incremental_reconcile(old_uids)
        except Exception as e:
            import traceback
            print(f"[move-here] failed: {e}")
            traceback.print_exc()
            try:
                self.build_tree()
            except Exception as e2:
                print(f"[move-here] tree resync failed: {e2}")
            self.statusBar().showMessage(f"Move failed -- {e}", 8000)
            self.itemClicked = None
            return
        finally:
            QApplication.restoreOverrideCursor()
        if moved:
            msg = f"Moved {len(moved)} item(s) into '{target_name}'."
            n_whole = len({a for _, a in plan.promoted})
            if n_whole:
                msg += (f" ({n_whole} whole assembl"
                        f"{'y' if n_whole == 1 else 'ies'}, because all of "
                        "their parts were selected.)")
            if plan.shared:
                note = "; ".join(plan.shared)
                msg += (" Shared assemblies lose them in every instance: "
                        f"{note}. Ctrl+Z undoes.")
                print("[move-here] moved out of shared assemblies: " + note)
        else:
            msg = "Nothing was moved -- see the terminal."
        if failed:
            msg += f" {len(failed)} could not be moved (see the terminal)."
        self.statusBar().showMessage(msg, 8000)
        self.treeView.clearSelection()
        self.itemClicked = None

    def deleteItem(self):
        """Delete the (workplane, part, or assembly) item clicked."""
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        name = item.text(0)
        uid = item.text(1)
        sel_uids = [it.text(1) for it in self.treeView.selectedItems()]
        if len(sel_uids) > 1 and uid in sel_uids:
            self._delete_selected(sel_uids)
            self.itemClicked = None
            return
        if uid in self.wp_set_dict:
            # Whole Workplane Set node (Session 127): deleting it
            # deletes every workplane it contains, same as dragging a
            # Creo E/D set to the trash would. Reuses this same method
            # per member rather than duplicating the per-wp cleanup
            # below.
            reply = QMessageBox.question(
                self,
                "Delete",
                f"Delete workplane set '{name}' and all {len(self.wp_set_dict[uid])} "
                f"workplane(s) in it?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                for member_uid in list(self.wp_set_dict.get(uid, [])):
                    member_item = self._find_tree_item_by_uid(member_uid)
                    self.itemClicked = member_item
                    self.deleteItem()
                self.wp_set_dict.pop(uid, None)
                self.wp_names.pop(uid, None)
                self._renumber_wp_counters()
                self.build_tree()
                print(f"Workplane set {name} deleted.")
            self.itemClicked = None
            return
        elif uid in self.wp_dict:
            del self.wp_dict[uid]
            self.wp_names.pop(uid, None)
            if uid in self.hide_list:
                self.hide_list.remove(uid)
            # Session 127: clean up Workplane Set membership too, so
            # deleting one wp out of a set doesn't leave a dangling
            # uid in wp_set_dict/wp_parent_set. An emptied set is
            # dropped entirely rather than left behind as an empty,
            # permanent tree node.
            set_uid = self.wp_parent_set.pop(uid, None)
            if set_uid is not None and set_uid in self.wp_set_dict:
                members = self.wp_set_dict[set_uid]
                if uid in members:
                    members.remove(uid)
                if not members:
                    del self.wp_set_dict[set_uid]
                    self.wp_names.pop(set_uid, None)
            # Incremental: the AIS objects for THIS workplane are
            # already tracked per-uid in _wp_ais_reg -- remove
            # exactly those, nothing else in the viewer is touched.
            context = self.canvas._display.Context
            for ais in self._wp_ais_reg.pop(uid, []):
                try:
                    context.Remove(ais, False)
                except Exception:
                    pass
            context.UpdateCurrentViewer()
            self.canvas.update()
            self._renumber_wp_counters()
            self.build_tree()
            print(f"Workplane {name} deleted.")
            if uid == self.activeWpUID:
                self.activeWp = None
                self.activeWpUID = 0
        elif uid in dm.label_dict:
            reply = QMessageBox.question(
                self,
                "Delete",
                f"Delete '{name}' from the assembly?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                # delete_component can cascade (orphaned nested-
                # assembly children removed too) and calls
                # parse_doc() internally -- snapshot the uid set now,
                # reconcile the diff after.
                old_uids = set(dm.part_dict.keys())
                # Must be asked BEFORE the delete (uses label_dict).
                shared = self._delete_renumbers_uids([uid])
                # (compared BEFORE the delete: afterwards the uids may
                # have been renumbered -- see _on_uid_remap)
                was_active_part = (uid == self.activePartUID)
                was_active_asy = (uid == self.activeAsyUID)
                with undo_transaction(dm):
                    deleted = dm.delete_component(uid)
                if deleted:
                    if was_active_part:
                        self.activePartUID = 0
                        self.activePart = None
                    if was_active_asy:
                        self.activeAsyUID = 0
                    self.build_tree()
                    self._incremental_reconcile(
                        old_uids, redraw_all_survivors=shared)
                    print(f"{name} deleted.")
                else:
                    print(f"Failed to delete {name}.")
        else:
            print(f"'{name}' cannot be deleted.")
        self.itemClicked = None

    def _reparent_snapshot(self, movers):
        """Hidden / transparent state of the items about to be moved and
        of everything below them (call BEFORE the move)."""
        return tree_state.snapshot(dm.label_dict, movers, self.hide_list,
                                   self.transparency_dict)

    def _reparent_restore(self, records):
        """Give the moved items the state recorded by _reparent_snapshot
        (call AFTER the move, before the tree is rebuilt and the viewer
        reconciled). A move changes an item's instance path, so the uid
        remap in _on_uid_remap has dropped that state by now."""
        if not records:
            return
        hidden, transp = tree_state.restore(
            dm.label_dict, getattr(dm, "reparent_new_entries", {}), records)
        for u in hidden:
            if u not in self.hide_list:
                self.hide_list.append(u)
        self.transparency_dict.update(transp)

    def _on_uid_remap(self, mapping):
        """DocModel.parse_doc() renumbered some uids: carry the hidden
        list, transparency, and the active part/assembly over to the
        SAME instances (matched by path), dropping any whose instance
        is gone. mapping = {old_uid: new_uid or None}."""
        def follow(u):
            return mapping[u] if u in mapping else u
        self.hide_list = [n for n in (follow(u) for u in self.hide_list)
                          if n is not None]
        self.transparency_dict = {
            n: v for n, v in ((follow(u), v) for u, v
                              in self.transparency_dict.items())
            if n is not None}
        if self.activePartUID in mapping:
            new = mapping[self.activePartUID]
            if new is None:
                self.activePartUID = 0
                self.activePart = None
            else:
                self.activePartUID = new
                if new in dm.part_dict:
                    self.activePart = dm.part_dict[new]["shape"]
        if self.activeAsyUID in mapping:
            self.activeAsyUID = mapping[self.activeAsyUID] or 0

    def _delete_renumbers_uids(self, uids):
        """True if deleting these uids can RENUMBER other uids
        (Session 176, Doug's as1-oc-214 report).

        A uid is 'entry.serial', and parse_doc() hands the serials out
        again in tree order. When a deleted component, or anything
        inside a deleted assembly, has several instances (its label
        entry appears under more than one uid -- e.g. the three
        nut-bolt-assemblies of a l-bracket-assembly that is itself
        shared), removing one instance shifts the serials of the
        rest. The 'a uid present before and after is unchanged' rule
        in _incremental_reconcile is then WRONG: it erased the wrong
        instances and left the deleted one on screen. Callers use
        this to ask for redraw_all_survivors instead."""
        counts = {}
        children = {}
        for u, info in dm.label_dict.items():
            counts[info.get('entry')] = counts.get(info.get('entry'), 0) + 1
            children.setdefault(info.get('parent_uid'), []).append(u)
        stack = list(uids)
        seen = set()
        while stack:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            info = dm.label_dict.get(u)
            if info and counts.get(info.get('entry'), 0) > 1:
                return True
            stack.extend(children.get(u, []))
        return False

    def _delete_selected(self, sel_uids):
        """Delete every selected tree part/assembly in ONE undoable step
        (Session 173). Only the instances are removed; a prototype shape
        goes too only when nothing else uses it (dm.delete_components).
        Workplanes and the top-level root in the selection are skipped."""
        uids = [u for u in sel_uids
                if u in dm.label_dict and dm.label_dict[u].get('parent_uid')]
        skipped = len(sel_uids) - len(uids)
        if not uids:
            self.statusBar().showMessage(
                "Nothing in the selection can be deleted this way.", 5000)
            return
        note = (f"\n({skipped} selected item(s) such as workplanes or the "
                f"top-level root are not included.)" if skipped else "")
        reply = QMessageBox.question(
            self, "Delete",
            f"Delete {len(uids)} selected items from the assembly?\n"
            f"Ctrl+Z undoes the whole group." + note,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        old_uids = set(dm.part_dict.keys())
        # Shared parts: deleting one instance can renumber the others
        # (uids are 'entry.serial'), so then survivors must be redrawn.
        shared = self._delete_renumbers_uids(uids)
        with undo_transaction(dm):
            n = dm.delete_components(uids)
        if self.activePartUID not in dm.part_dict:
            self.activePartUID = 0
            self.activePart = None
        if self.activeAsyUID and self.activeAsyUID not in dm.label_dict:
            self.activeAsyUID = 0
        self.build_tree()
        self._incremental_reconcile(old_uids, redraw_all_survivors=shared)
        self.statusBar().showMessage(f"{n} items deleted.", 6000)

    def setTransparent(self):
        """Set treeView item clicked transparent"""
        item = self._get_clicked_or_current_item()
        if item:
            uid = item.text(1)
            if uid in dm.part_dict:
                self.transparency_dict[uid] = 0.6
                self.erase_shape(uid)
                self.draw_shape(uid)
            self.itemClicked = None
        else:
            print("No item selected. Try first left clicking item then right clicking.")

    def setOpaque(self):
        """Set treeView item clicked opaque"""
        item = self._get_clicked_or_current_item()
        if item:
            uid = item.text(1)
            if uid in dm.part_dict:
                self.transparency_dict.pop(uid)
                self.erase_shape(uid)
                self.draw_shape(uid)
            self.itemClicked = None
        else:
            print("No item selected. Try first left clicking item then right clicking.")

    def colorFaces(self):
        """RMB: open the display-only Color Faces dialog (Session 145).
        Session 179 (Doug): the dialog colors faces of ANY displayed
        part, so opening it no longer makes the clicked part active
        (an active part is only ever set deliberately)."""
        from face_color_dialog import show_face_color_dialog
        show_face_color_dialog(self)

    def set_face_colors(self, uid, faces, rgb):
        """Add (or, rgb=None, remove) display-only colors for faces of
        uid's displayed shape, then redraw that part."""
        cached = self._display_prep_cache.get(uid)
        if cached is None:
            return False
        disp = cached[1]
        cur = self.face_colors.get(uid)
        entries = list(cur[1]) if cur is not None and cur[0].IsSame(disp) \
            else []
        for f in faces:
            entries = [e for e in entries if not e[0].IsSame(f)]
            if rgb is not None:
                entries.append((f, rgb))
        if entries:
            self.face_colors[uid] = (disp, entries)
        else:
            self.face_colors.pop(uid, None)
        self.erase_shape(uid)
        self.draw_shape(uid)
        return True

    def set_face_color_groups(self, uid, groups):
        """Replace ALL display-only face colors of uid with `groups`, a
        list of (faces, rgb), then redraw ONCE (Session 160: the pick
        highlights of Move Face / Defeaturing need orange picks plus
        yellow followers; three separate set/clear calls meant three
        ~1 s redraws on a big part). An empty `groups` clears."""
        cached = self._display_prep_cache.get(uid)
        if cached is None:
            return False
        entries = []
        for faces, rgb in groups:
            for f in faces:
                entries = [e for e in entries if not e[0].IsSame(f)]
                entries.append((f, rgb))
        if entries:
            self.face_colors[uid] = (cached[1], entries)
        else:
            self.face_colors.pop(uid, None)
        self.erase_shape(uid)
        self.draw_shape(uid)
        return True

    def clear_face_colors(self, uid):
        if uid in self.face_colors:
            self.face_colors.pop(uid, None)
            self.erase_shape(uid)
            self.draw_shape(uid)

    def _apply_color_to_parts(self, targets, occt_color):
        """Set occt_color on every uid in targets (permanently, in the
        document) and refresh each affected display once."""
        # Session 178: ONE undoable step for the whole group (a color
        # change used to be outside any OCAF command, so Ctrl+Z skipped
        # it). The redraw is outside the transaction, as usual.
        affected = []
        with undo_transaction(dm):
            for tuid in targets:
                affected.extend(dm.set_part_color(tuid, occt_color))
        refreshed = set()
        for auid in affected:
            if auid in refreshed:
                continue
            refreshed.add(auid)
            # Session 178 (Doug: both L-bracket assemblies turned purple
            # although _2 was hidden): a HIDDEN part must not be drawn.
            # Its new color is already in part_dict / the document, and
            # is used when it is shown again.
            if auid in self.hide_list:
                continue
            self.erase_shape(auid)
            self.draw_shape(auid)
        if len(targets) > 1:
            self.statusBar().showMessage(
                f"Color set on {len(targets)} parts.", 5000)

    def _set_pen(self, color):
        """Make color (a Quantity_Color) the pen and show its swatch."""
        self.penColor = color
        r, g, b = color.Red(), color.Green(), color.Blue()
        qc = QColor.fromRgbF(r, g, b)
        text = "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 0.55 \
            else "#ffffff"
        self.penLabel.setText(f"Pen: {qc.name()} ")
        self.penLabel.setStyleSheet(
            f"background-color: {qc.name()}; color: {text};")

    def takeColorAsPen(self):
        """RMB: 'fill the pen' with the clicked part's color."""
        item = self._get_clicked_or_current_item()
        self.itemClicked = None
        uid = item.text(1) if item else None
        if uid not in dm.part_dict:
            self.statusBar().showMessage(
                "Right-click a PART to take its color.", 5000)
            return
        color = dm.part_dict[uid].get("color")
        if color is None:
            self.statusBar().showMessage(
                f"'{dm.part_dict[uid].get('name', uid)}' has no color of "
                f"its own to take.", 5000)
            return
        self._set_pen(color)
        self.statusBar().showMessage(
            f"Pen color taken from '{dm.part_dict[uid].get('name', uid)}'.",
            5000)

    def paintWithPen(self):
        """RMB: color the clicked part (or every selected part) with the
        pen color."""
        item = self._get_clicked_or_current_item()
        self.itemClicked = None
        if self.penColor is None:
            self.statusBar().showMessage(
                "The pen is empty: RMB a part -> Take Color as Pen first.",
                6000)
            return
        uid = item.text(1) if item else None
        if uid not in dm.part_dict:
            self.statusBar().showMessage(
                "Right-click a PART to paint it.", 5000)
            return
        self._apply_color_to_parts(self._selected_part_uids(uid),
                                   self.penColor)

    def _selected_part_uids(self, clicked_uid):
        """uids of the PARTS to act on for a right-click on clicked_uid
        (Session 173): all selected tree parts when the clicked row is
        one of a multi-selection, otherwise just the clicked row.
        Assemblies and workplanes in the selection are skipped."""
        sel = [it.text(1) for it in self.treeView.selectedItems()]
        if clicked_uid in sel and len(sel) > 1:
            uids = [u for u in sel if u in dm.part_dict]
            if uids:
                return uids
        return [clicked_uid]

    def setPartColor(self):
        """RMB: open a color picker and set the clicked part's own
        color -- permanently, via dm.set_part_color(), which writes
        into the XCAF document itself, not just applied for the
        current display (Doug's own confirmation, Session 121: wanted
        as a real, saved property, surviving reload and showing up
        correctly in any other STEP-compliant application, the same
        way as1-oc-214.stp's own, originally-authored colors do).

        Broadly the same shape as setTransparent()/setOpaque() --
        resolve the clicked part, confirm it's a real part, apply,
        then a targeted erase_shape()+draw_shape() rather than a full
        redraw() -- with two real differences transparency's own,
        purely visual, session-only setting never needed: the
        document-level SetColor call itself, and refreshing EVERY uid
        dm.set_part_color() reports as affected, not just the one
        clicked. That second part matters for shared parts
        specifically (Session 121, Doug's own report on as1-oc-214.
        stp's 'L-bkt'): recoloring one instance is correct in the
        document immediately, and any other instance's own SEPARATE,
        already-displayed AIS_Shape in this live session needs its own
        explicit refresh too, or it keeps showing its old color until
        something else happens to redraw it.

        Pre-populates the dialog with the part's current color when
        one exists, read back via Quantity_Color's own Red()/Green()/
        Blue() (confirmed real, official OCCT docs) -- wrapped in its
        own try/except so a failure here only costs the nicety of a
        pre-filled picker, never the ability to set a color at all."""
        item = self._get_clicked_or_current_item()
        if item:
            uid = item.text(1)
            if uid in dm.part_dict:
                targets = self._selected_part_uids(uid)
                initial = QColor()
                current = dm.part_dict[uid].get("color")
                if current is not None:
                    try:
                        initial = QColor.fromRgbF(
                            current.Red(), current.Green(), current.Blue())
                    except Exception as ce:
                        print(f"[setPartColor] reading current color "
                             f"failed ({ce}) -- picker opens without "
                             f"a pre-filled value")
                from PySide6.QtWidgets import QColorDialog
                qcolor = QColorDialog.getColor(
                    initial, self, "Set Part Color")
                if qcolor.isValid():
                    from OCP.Quantity import (Quantity_Color,
                                              Quantity_TypeOfColor)
                    occt_color = Quantity_Color(
                        qcolor.redF(), qcolor.greenF(), qcolor.blueF(),
                        Quantity_TypeOfColor.Quantity_TOC_RGB)
                    # Session 121 fix: set_part_color() returns EVERY
                    # uid affected -- the clicked one plus any sibling
                    # occurrences of the same shared part -- not just
                    # a success flag. All of them need their own
                    # display refreshed, or a shared part's OTHER
                    # instance(s) stay visibly stale in this live
                    # session even though the document itself, and
                    # therefore a save/reload, is already correct for
                    # all of them.
                    # Session 173: every selected part (just the clicked
                    # one when there is no multi-selection); each uid is
                    # refreshed once even if shared instances overlap.
                    self._apply_color_to_parts(targets, occt_color)
            self.itemClicked = None
        else:
            print("No item selected. Try first left clicking item then right clicking.")

    def createNewAssembly(self):
        """RMB: create a new, empty assembly under the clicked item
        (which must be an assembly, or the tree's own top-level '/').
        Session 54; Session 85 (Doug): the top-level '/' is the
        tree's own permanent UI scaffolding (create_root_items), not
        a real document label -- its uid ('0') was never in
        label_dict at all in a fresh, empty session, since nothing
        has been parsed into the document yet to discover. That made
        it impossible to create a first-ever assembly without
        Doug's own workaround (load a session with SOME assembly
        that already has children, delete the children, then use
        that now-empty-but-already-recognized label as the target).
        """
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        target_uid = uid
        if uid not in dm.label_dict:
            if uid == "0":
                # The tree's own synthetic '/' root (create_root_items'
                # slash_root, always uid '0') -- not a real label yet
                # in a fresh session. None signals dm.create_new_assembly
                # to create the root itself first if it doesn't exist,
                # mirroring add_component's own proven mechanism.
                target_uid = None
            else:
                print(f"'{item.text(0)}' cannot hold a new assembly.")
                self.itemClicked = None
                return
        name, OK = QInputDialog.getText(
            self, "Create New Assembly",
            "Enter a name for the new assembly:", text="assembly")
        if OK and name:
            old_uids = set(dm.part_dict.keys())
            with undo_transaction(dm):
                created = dm.create_new_assembly(target_uid, name)
            if created:
                # Session 100 (Doug's own report: creating one empty
                # assembly redrew the ENTIRE document -- confirmed,
                # this used to call self.redraw() unconditionally,
                # "erase & redraw ALL parts & workplanes", regardless
                # of the fact that only one, genuinely new, empty
                # assembly was actually added). Switched to the same
                # targeted _incremental_reconcile pattern
                # createSharedInstance already proved safe for this
                # exact case (Session 77): adding exactly one
                # genuinely new component while everything else stays
                # untouched -- the new assembly's uid is genuinely
                # new, so it gets drawn; nothing else does. The old
                # comment here ("matching createSharedInstance") was
                # itself stale -- createSharedInstance had already
                # moved on to this same fix, never reflected here.
                self.build_tree()
                self._incremental_reconcile(old_uids)
        self.treeView.clearSelection()
        self.itemClicked = None

    def createEmptyPart(self):
        """RMB: create a new, empty part directly under the top-level
        '/' (the clicked item must be '/' -- either the tree's own
        synthetic scaffolding in a fresh session, uid '0', or a real,
        already-populated '/' label). Session 90's own planning: Step
        1 of the empty-part-creation feature, following Session 90's
        smoke test that confirmed the underlying idea works (an empty
        TopoDS_Solid placeholder, later filled in via Pull's own
        "Add Material" logic, survives Set Active, hide/show, and
        save/reload).

        Deliberately only targets '/' directly, matching this
        codebase's own, long-established workflow (README: "The new
        part appears under `/` in the tree... Drag the new part onto
        the target assembly") -- new parts are created at the top
        level first, then dragged into whichever assembly they belong
        in, if any. Unlike createNewAssembly, no parent_uid=None
        special-casing is needed here: add_component() itself always
        targets the root directly and already bootstraps it
        internally if it doesn't exist yet (the same mechanism the
        old, now-removed extrude() always relied on), so there's no
        equivalent gap to work around.

        Session 93 update: auto-activates the new part (matching
        get_wp_uid()'s own workplane-activation convention) using
        add_component()'s own return value directly -- safe since
        Session 92 fixed it to actually match what's stored in
        label_dict, which is exactly the use case that fix was for.

        Session 94: the name prompt always suggests the plain base
        name ("part") -- add_component() itself now computes the
        correct, collision-aware suffix (see next_sibling_name() in
        docmodel.py), so a second "part" sibling becomes "part_2"
        directly, not "part_2_1" (Session 93's own attempt at solving
        this from the prompt side alone).
        """
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        if uid != "0" and dm.label_dict.get(uid, {}).get('name') != '/':
            print(f"'{item.text(0)}' cannot hold a new part -- "
                 f"RMB click '/' instead.")
            self.itemClicked = None
            return
        # Session 94: the prompt itself always suggests the plain
        # base name now -- add_component()'s own next_sibling_name()
        # computes the correct, collision-aware suffix automatically.
        # (Session 93's own "suggest part_2 here" attempt is gone:
        # accepting that suggestion as a BASE name would have made
        # add_component() look for existing 'part_2_N' siblings,
        # find none, and still produce 'part_2_1' -- the exact bug
        # being fixed this session, just one level removed.)
        name, OK = QInputDialog.getText(
            self, "Create Empty Part",
            "Enter a name for the new part:", text="part")
        if OK and name:
            from OCP.TopoDS import TopoDS_Solid
            from OCP.BRep import BRep_Builder
            from kodacad import DEFAULT_COLOR
            empty_shape = TopoDS_Solid()
            BRep_Builder().MakeSolid(empty_shape)
            old_uids = set(dm.part_dict.keys())
            with undo_transaction(dm):
                new_uid = dm.add_component(empty_shape, name, DEFAULT_COLOR)
            # Session 100 -- same fix as createNewAssembly just above,
            # and the same reasoning createSharedInstance already
            # established (Session 77): adding exactly one genuinely
            # new component, everything else untouched, is precisely
            # what _incremental_reconcile's own default handles
            # correctly. The old comment here ("Same full-refresh
            # rationale as createNewAssembly") was itself stale in
            # the same way -- pointing at a pattern that's now fixed
            # rather than the reasoning that replaced it.
            self.build_tree()
            self._incremental_reconcile(old_uids)
            # Auto-activate (Doug: "like a new workplane") -- Session
            # 92's add_component() fix is what makes trusting this
            # return value safe.
            self.setActivePart(new_uid)
        self.treeView.clearSelection()
        self.itemClicked = None

    def createSharedInstance(self):
        """RMB: create a shared instance of the clicked part or
        assembly, superimposed on the original -- move it via the
        Position dialog. Session 54."""
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        if uid not in dm.label_dict:
            print(f"'{item.text(0)}' cannot be instanced.")
            self.itemClicked = None
            return
        old_uids = set(dm.part_dict.keys())
        with undo_transaction(dm):
            instanced = dm.create_shared_instance(uid)
        if instanced:
            # Session 77, Doug: full redraws are tedious on a large
            # assembly, and this one -- adding exactly one genuinely
            # new component while everything else stays untouched --
            # is precisely the case _incremental_reconcile's default,
            # fast survivor-skip path (already proven for delete)
            # handles correctly with no special flag needed: the new
            # instance's uid is genuinely new, so it gets drawn;
            # nothing else does.
            self.build_tree()
            self._incremental_reconcile(old_uids)
        self.treeView.clearSelection()
        self.itemClicked = None

    def saveItemAsStep(self):
        """RMB: save the clicked assembly (or part) and everything
        beneath it as its own STEP file, placed at the ORIGIN
        regardless of where it sits in the model (2026-11-22, Doug:
        as1-oc-214 loaded into the same model as a part 1000 ft away
        -- a saved assembly should come back at the origin). The model
        is not changed."""
        import os
        import re
        from PySide6.QtWidgets import QFileDialog
        from docmodel import ensure_step_extension
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        info = dm.label_dict.get(uid)
        self.itemClicked = None
        if info is None or not info.get('parent_uid'):
            self.statusBar().showMessage(
                "Pick an assembly or part below '/' (use File > Export "
                "STEP for the whole model).", 6000)
            return
        stem = re.sub(r'[^A-Za-z0-9_.-]+', '_', info.get('name') or 'part')
        fname, _ = QFileDialog.getSaveFileName(
            self, f"Save '{info.get('name')}' as STEP",
            f"./{stem}.stp", "STEP files (*.stp *.STP *.step *.STEP)")
        if not fname:
            return
        fname = ensure_step_extension(fname)
        try:
            ok, msg = dm.export_component_step(uid, fname)
        except Exception as e:
            ok, msg = False, f"{type(e).__name__}: {e}"
        if ok:
            self.statusBar().showMessage(
                f"Saved '{info.get('name')}' at the origin: "
                f"{os.path.basename(fname)}", 8000)
        else:
            self.statusBar().showMessage(f"Save as STEP failed -- {msg}",
                                         8000)

    def copyPart(self):
        """RMB: create a genuinely independent copy of the clicked
        part -- superimposed on the original -- move it via the
        Position dialog. Session 123 (Doug's own reconsidered
        workflow, after Session 122's confirmed, structural STEP-
        export limitation around unsharing: rather than keep chasing
        that specific bug, build the same "fork without affecting the
        source" result a different way -- Create New Assembly plus
        Reparent plus this, the one missing piece). Same shape as
        createSharedInstance() throughout, right down to the
        incremental-reconcile refresh -- this is also just one
        genuinely new component added, nothing else touched -- with
        the one real difference (dm.copy_part() building an
        independent prototype rather than referencing the existing
        one) living entirely in the document-model method itself.

        Deliberately scoped to simple parts only, matching Doug's own
        stated request -- dm.copy_part() itself rejects assemblies
        explicitly, so this handler doesn't need its own, separate
        guard for that."""
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        if uid not in dm.label_dict:
            print(f"'{item.text(0)}' cannot be copied.")
            self.itemClicked = None
            return
        old_uids = set(dm.part_dict.keys())
        with undo_transaction(dm):
            copied = dm.copy_part(uid)
        if copied:
            self.build_tree()
            self._incremental_reconcile(old_uids)
        self.treeView.clearSelection()
        self.itemClicked = None

    def createArray(self):
        """RMB: 3D array (linear, later angular) of the clicked part or
        assembly -- opens the Create Array dialog (Session 180)."""
        item = self._get_clicked_or_current_item()
        if not item:
            print("No item selected. Try first left clicking item then right clicking.")
            return
        uid = item.text(1)
        if uid not in dm.label_dict:
            print(f"'{item.text(0)}' cannot be arrayed.")
            self.itemClicked = None
            return
        import array_dialog
        array_dialog.show_array_dialog(self, dm, uid)
        self.itemClicked = None

    def makeWorkplaneSet(self):
        """RMB: group the SELECTED workplanes into a new Workplane Set
        (Session 181). Select two or more workplanes in the tree
        (Ctrl/Shift-click), right-click one of them. The members go in
        creation order -- the order a Loft will use. A workplane that
        was in another set is moved out of it. See wp_sets.py."""
        import wp_sets
        uids = [it.text(1) for it in self.treeView.selectedItems()]
        if not uids:
            it = self._get_clicked_or_current_item()
            uids = [it.text(1)] if it else []
        try:
            set_uid, members, emptied = wp_sets.make_set(
                self.wp_dict, self.wp_set_dict, self.wp_parent_set,
                self.wp_names, uids)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 8000)
            print(e)
            self.itemClicked = None
            return
        self._renumber_wp_counters()
        self.build_tree()
        self.itemClicked = None
        msg = (f"Made {self._wp_display_name(set_uid)} from "
               f"{len(members)} workplanes (loft order: "
               f"{', '.join(self._wp_display_name(u) for u in members)}).")
        self.statusBar().showMessage(msg, 10000)
        print(msg)

    def editName(self):
        """Edit name of treeView item clicked"""
        item = self._get_clicked_or_current_item()
        if item and (item.text(1) in self.wp_dict
                     or item.text(1) in self.wp_set_dict):
            # Session 179 (Doug, note #1): a workplane / set name used
            # to be set on the tree row only, which build_tree() then
            # rebuilt from the uid -- so it never stuck. Names now live
            # in self.wp_names (and in the saved session).
            uid = item.text(1)
            current = self._wp_display_name(uid)
            kind = "workplane set" if uid in self.wp_set_dict else "workplane"
            newName, OK = QInputDialog.getText(
                self, "Rename",
                f"Enter new name for {kind} {uid}\n"
                f"(empty = back to {uid})", text=current)
            if OK:
                newName = newName.strip()
                if newName and newName != uid:
                    self.wp_names[uid] = newName
                else:
                    self.wp_names.pop(uid, None)
                self.build_tree()
            self.treeView.clearSelection()
            self.itemClicked = None
            return
        if item:
            name = item.text(0)
            uid = item.text(1)
            prompt = "Enter new name for part %s" % name
            newName, OK = QInputDialog.getText(
                self, "Input Dialog", prompt, text=name)
            if OK:
                item.setText(0, newName)
                print(f"UID= {uid}, name = {newName}")
                self.treeView.clearSelection()
                self.itemClicked = None
                with undo_transaction(dm):
                    dm.change_label_name(uid, newName)
                self.build_tree()
        else:
            print("No item selected. Try first left clicking item then right clicking.")

    #############################################
    #
    # Administrative and data management methods:
    #
    #############################################

    def _wp_display_name(self, uid):
        """What the tree shows for a workplane / set: its own name if
        the user gave it one, otherwise the uid ('wp3')."""
        return self.wp_names.get(uid, uid)

    def _wp_tree_item(self, parent_item, uid):
        """A tree row for a workplane or set: [name, uid]. The uid in
        column 1 is what every other code path reads; the tooltip keeps
        the uid visible when the row shows a name instead."""
        item = QTreeWidgetItem(parent_item, [self._wp_display_name(uid), uid])
        if uid in self.wp_names:
            item.setToolTip(0, uid)
        return item

    def _renumber_wp_counters(self):
        """Next workplane / set numbers = highest one IN USE + 1
        (Session 179, Doug: after deleting all but WP1 and saving, new
        workplanes kept counting from the old high-water mark). Called
        after a deletion, before saving, and after loading (so older
        .kcad files are corrected too)."""
        def top(uids, prefix):
            nums = [int(u[len(prefix):]) for u in uids
                    if u.startswith(prefix) and u[len(prefix):].isdigit()]
            return max(nums) if nums else 0
        self._wpNmbr = top(self.wp_dict, "wp") + 1
        self._wpSetNmbr = top(self.wp_set_dict, "s") + 1

    def get_wp_uid(self, wp_objct):
        """ Assign (and return) a new uid to a new workplane.
            Add item to treeview (2D)
            Make wp active
            Add to self.wp_dict.
        """
        uid = "wp%i" % self._wpNmbr
        self._wpNmbr += 1
        self.wp_dict[uid] = wp_objct
        # Add treeView item
        item = self._wp_tree_item(self.wp_root, uid)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(0, Qt.CheckState.Checked)
        # Make new workplane active
        self.setActiveWp(uid)
        return uid

    def create_wp_set(self, wp_objct_list):
        """Create a new Workplane Set tree node ('s1', 's2', ...) and
        add each WorkPlane object in wp_objct_list as one of its
        children -- all in one step (Session 127, Doug's explicit
        1-step shortcut for CoCreate's Workplane Set concept, vs. Creo
        E/D's multi-step create-parallel-wps-then-drag-into-a-set
        flow -- see wp_set_dialog.py). The LAST workplane added is
        made active, same end state as get_wp_uid() leaves after
        creating a single workplane.

        Returns (set_uid, [wp_uid, ...]).
        """
        set_uid = "s%i" % self._wpSetNmbr
        self._wpSetNmbr += 1
        self.wp_set_dict[set_uid] = []

        set_item = self._wp_tree_item(self.wp_root, set_uid)
        set_item.setFlags(set_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        self.treeView.expandItem(set_item)

        wp_uids = []
        for wp_objct in wp_objct_list:
            uid = "wp%i" % self._wpNmbr
            self._wpNmbr += 1
            self.wp_dict[uid] = wp_objct
            self.wp_set_dict[set_uid].append(uid)
            self.wp_parent_set[uid] = set_uid
            item = self._wp_tree_item(set_item, uid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked)
            wp_uids.append(uid)

        if wp_uids:
            self.setActiveWp(wp_uids[-1])
        return set_uid, wp_uids

    def appendToStack(self):
        """Called when <ret> is pressed on line edit"""
        if self.lineEdit.text().strip() == "?":
            # ? + Enter: the Help window, at the running tool's topic
            self.lineEdit.clear()
            self.showHelp()
            return
        self.lineEditStack.append(self.lineEdit.text())
        self.lineEdit.clear()
        cb = self.registeredCallback
        if cb:
            cb([])  # call self.registeredCallback with arg=empty_list
        else:
            self.lineEditStack.pop()

    def showHelp(self, tool=None):
        """Open the Help window. With no tool given it jumps to the
        topic of the running operation, if there is one. (A menu
        action passes a bool; that counts as no tool.)"""
        if not isinstance(tool, str):
            import help_topics
            tool = help_topics.tool_name_of_callback(
                self.registeredCallback)
        try:
            if getattr(self, "_help_win", None) is None:
                from help_window import HelpWindow
                self._help_win = HelpWindow(self)
            self._help_win.show_for_tool(tool)
        except Exception as e:
            self.statusBar().showMessage(
                f"The Help window could not be opened: {e}", 8000)

    def setActivePart(self, uid):
        """Change active part status in a coordinated manner."""
        self.activePartUID = uid
        if uid and uid in dm.part_dict:
            self.activePart = dm.part_dict[uid]["shape"]
            self.showItemActive(uid)
        else:
            if uid and uid not in dm.part_dict:
                print(f"[setActivePart] uid {uid} not in part_dict")
            self.activePart = None

    def setActiveWp(self, uid):
        """Change active workplane status in coordinated manner."""
        # modify status in self
        self.activeWpUID = uid
        self.activeWp = self.wp_dict[uid]
        # show as active in treeView
        self.showItemActive(uid)

    def setActiveAsy(self, uid):
        """Change active assembly status in coordinated manner."""
        # modify status in self
        self.activeAsyUID = uid
        if uid:
            # show as active in treeView
            self.showItemActive(uid)

    def valueFromCalc(self, value):
        """Receive value from calculator.

        Session 179 (Doug): if a dialog's numeric field was the last
        input focused (dialog_style.accept_calc_value), the value goes
        into THAT field -- the dialog comes forward with the field
        focused so Enter / the check mark can follow. Otherwise the
        old behaviour: the value joins lineEditStack and the active
        operation's callback is called with an empty list."""
        tgt = self._calc_target() if self._calc_target else None
        try:
            usable = (tgt is not None and tgt.isVisible()
                      and tgt.isEnabled() and not tgt.isReadOnly())
        except RuntimeError:   # the field's C++ object is gone
            usable = False
            self._calc_target = None
        if usable:
            tgt.setText(rpnCalculator.fmt(value))
            try:
                tgt.window().activateWindow()
                tgt.setFocus()
            except Exception:
                pass
            self.statusBar().showMessage(
                f"Calculator value {rpnCalculator.fmt(value)} sent to "
                f"the dialog.", 3000)
            return
        cb = self.registeredCallback
        if cb:
            self.lineEditStack.append(str(value))
            cb([])  # call self.registeredCallback with arg=empty_list
        else:
            print(value)

    def clearLEStack(self):
        """Clear lineEditStack"""
        self.lineEditStack = []

    def clearAllStacks(self):
        self.lineEditStack = []
        self.floatStack = []
        self.xyPtStack = []
        self.edgeStack = []
        self.faceStack = []
        self.ptStack = []
        self.radStack = []
        self.angStack = []

    def install_highlight_sync(self):
        """Register the always-on viewport->tree highlight callback.
        Called once after the display exists (Session 60). Kept
        SEPARATE from registerCallback's operation-callback slot:
        operations (mate, Pull's axis pick, ...) temporarily own
        selection and must not be disturbed, so onViewportSelect
        no-ops whenever an operation callback is active."""
        try:
            self.canvas._display.register_select_callback(
                self.onViewportSelect)
            self.canvas._display.register_box_callback(
                self.onViewportBoxSelect)
        except Exception as e:
            print(f"[highlight_sync] could not register: {e}")

    def onTreeCurrentChanged(self, current, previous):
        """Tree -> viewport highlight. Guarded against the
        ping-pong: setting viewport selection fires onViewportSelect,
        which would set the tree, which fires this again."""
        if self._syncing_highlight:
            return
        uid = current.text(1) if current is not None else None
        self._syncing_highlight = True
        try:
            self._highlight_viewport(uid)
        finally:
            self._syncing_highlight = False

    def onViewportSelect(self, shape_list, *args):
        """Viewport -> tree highlight. Real callback signature is
        (shape_list, ais_obj) -- the first fix was mis-declared as
        (shape) and received the LIST, matching nothing (Session 60).
        No-op while an operation callback owns selection."""
        if self.registeredCallback is not None:
            return
        if self._syncing_highlight:
            return
        if getattr(self.canvas._display, "box_selecting", False):
            return   # a box select is reported once, by onViewportBoxSelect
        ais_obj = args[0] if args else None
        uid = self._uid_for_ais(ais_obj)
        if uid is None and shape_list:
            # Fallback: match by shape geometry if no AIS object
            uid = self._uid_for_selected_shape(shape_list[0])
        self._syncing_highlight = True
        try:
            if uid is not None:
                item = self._tree_item_for_uid(uid)
                if item is not None:
                    self.treeView.setCurrentItem(item)
                    self.treeView.scrollToItem(item)
            else:
                self.treeView.setCurrentItem(None)
            self._highlighted_uid = uid
        finally:
            self._syncing_highlight = False

    def onViewportBoxSelect(self, ais_list):
        """Viewport -> tree for a box select (Session 173): every part
        touched by the box is selected in the tree (Ctrl/Shift-style
        multi-selection), so the tree's own drag-to-assembly, delete
        etc. can act on the whole group. Stands aside while an
        operation owns the selection, like onViewportSelect."""
        if self.registeredCallback is not None:
            return
        if self._syncing_highlight:
            return
        uids = []
        seen = set()
        for ais_obj in ais_list:
            uid = self._uid_for_ais(ais_obj)
            if uid is not None and uid not in seen:
                seen.add(uid)
                uids.append(uid)
        if not uids:
            return
        # ONE walk of the tree, not one search per part
        items = {}
        for item in self.treeView.findItems(
                "", Qt.MatchFlag.MatchContains | Qt.MatchRecursive):
            items[item.text(1)] = item
        self._syncing_highlight = True
        try:
            self.treeView.clearSelection()
            last = None
            for uid in uids:
                item = items.get(uid)
                if item is None:
                    continue
                par = item.parent()
                while par is not None:      # reveal parts in collapsed assemblies
                    par.setExpanded(True)
                    par = par.parent()
                item.setSelected(True)
                last = item
            if last is not None:
                from PySide6.QtCore import QItemSelectionModel
                self.treeView.setCurrentItem(
                    last, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
                self.treeView.scrollToItem(last)
            self._highlighted_uid = uids[-1]
        finally:
            self._syncing_highlight = False
        n = len(uids)
        self.statusBar().showMessage(
            f"{n} part{'s' if n != 1 else ''} selected -- drag them in the "
            f"tree onto an assembly, or right-click for more.", 8000)

    def onTreeSelectionChanged(self):
        """Tree -> viewport for a MULTI-row selection (Session 173).
        A single row is handled by onTreeCurrentChanged."""
        if self._syncing_highlight:
            return
        uids = [it.text(1) for it in self.treeView.selectedItems()]
        uids = [u for u in uids if u in self.ais_shape_dict]
        if len(uids) < 2:
            return
        display = getattr(self.canvas, "_display", None)
        if display is None:
            return
        context = display.Context
        self._syncing_highlight = True
        try:
            context.ClearSelected(False)
            for uid in uids:
                context.AddOrRemoveSelected(self.ais_shape_dict[uid], False)
            context.UpdateCurrentViewer()
            self.canvas.update()
        except Exception as e:
            print(f"[highlight_sync] multi highlight failed: {e}")
        finally:
            self._syncing_highlight = False

    def _uid_for_ais(self, ais_obj):
        """Reverse-map a selected AIS InteractiveObject to its uid.
        PRIMARY: reads the owner tag SetOwner() attached at display
        time (draw_shape) -- O(1), and correct even when two
        occurrences share an underlying TopoDS_Shape (shared-instance
        assemblies: the AIS OBJECT is unique per occurrence even when
        the geometry isn't). FALLBACK: the original shape-identity
        scan, kept for two reasons -- (1) if the OCP binding's
        SetOwner doesn't accept a plain str the way hoped (unverified
        -- OCP isn't installed in the dev sandbox), draw_shape's own
        guard already degrades gracefully and prints once, and this
        fallback keeps the app FUNCTIONAL (if ambiguous for shared
        parts) rather than breaking selection entirely; (2) parts
        drawn before this fix shipped (a long-running session that
        hasn't reloaded) won't have the tag yet.

        The old scan's own docstring assumption -- 'each part's
        AIS_Shape wraps a distinct base shape' -- is exactly what
        broke on Doug's large model: shared-instance assemblies
        (mirrored/duplicated parts) violate it constantly, and the
        fingerprint was one-way tree<->viewport highlighting (tree-
        to-viewport uses an unrelated code path and kept working;
        viewport-to-tree, this function, silently matched whichever
        uid happened to iterate first)."""
        if ais_obj is None:
            return None
        try:
            owner = ais_obj.GetOwner()
            if owner is not None:
                candidate = None
                try:
                    # Case 1: pybind11 auto-downcast the Transient
                    # handle to its real runtime subtype already.
                    candidate = owner.ToCString()
                except AttributeError:
                    try:
                        # Case 2: it didn't -- explicit downcast,
                        # same pattern as this project's TopoDS._s
                        # downcasts elsewhere.
                        from OCP.TCollection import (
                            TCollection_HAsciiString)
                        candidate = TCollection_HAsciiString.DownCast_s(
                            owner).ToCString()
                    except Exception:
                        candidate = None
                if candidate in self.ais_shape_dict:
                    return candidate
        except Exception:
            pass
        try:
            target = ais_obj.Shape()
        except Exception:
            return None
        for uid, ais in self.ais_shape_dict.items():
            try:
                if ais.Shape().IsSame(target):
                    return uid
            except Exception:
                continue
        return None

    def _highlight_viewport(self, uid):
        """Highlight exactly the AIS shape for uid (clear others).
        Uses the AIS context's own hilight so it coexists with normal
        selection colours."""
        display = getattr(self.canvas, "_display", None)
        if display is None:
            return
        context = display.Context
        try:
            context.ClearSelected(False)
            ais = self.ais_shape_dict.get(uid) if uid else None
            if ais is not None:
                context.SetSelected(ais, False)
            context.UpdateCurrentViewer()
            self.canvas.update()
            self._highlighted_uid = uid
        except Exception as e:
            print(f"[highlight_sync] viewport highlight failed: {e}")

    def _uid_for_selected_shape(self, shape):
        """Reverse-map a picked TopoDS_Shape to its uid via
        ais_shape_dict. The picked shape is a sub-shape (face/edge) or
        the whole shape; match by identifying which AIS_Shape's shape
        contains/equals it."""
        if shape is None:
            return None
        from OCP.TopoDS import TopoDS_Shape
        for uid, ais in self.ais_shape_dict.items():
            try:
                if ais.Shape().IsEqual(shape):
                    return uid
            except Exception:
                continue
        # Sub-shape pick: match by ancestry (the picked face/edge
        # belongs to one part's shape)
        for uid, ais in self.ais_shape_dict.items():
            try:
                from OCP.TopExp import TopExp_Explorer
                from OCP.TopAbs import TopAbs_ShapeEnum
                exp = TopExp_Explorer(ais.Shape(), shape.ShapeType())
                while exp.More():
                    if exp.Current().IsSame(shape):
                        return uid
                    exp.Next()
            except Exception:
                continue
        return None

    def _tree_item_for_uid(self, uid):
        """Find the tree item whose column-1 text is uid."""
        for item in self.treeView.findItems(
                "", Qt.MatchFlag.MatchContains | Qt.MatchRecursive):
            if item.text(1) == uid:
                return item
        return None

    def editUndo(self):
        """Undo the last committed transaction (Session 61)."""
        if dm.doc.GetAvailableUndos() < 1:
            self.statusBar().showMessage("Nothing to undo", 3000)
            return
        try:
            dm.doc.Undo()
        except Exception as e:
            # Session 86, Doug's chassis tutorial: Redo threw a raw,
            # uncaught Standard_DomainError deep inside OCAF's own
            # transaction replay after a full undo-then-redo cycle
            # (root cause not yet found -- genuinely internal to
            # OCAF's Redo(), not bracketable the way a multi-line
            # Python function is). This guard is a safety net, not a
            # fix for that -- but an uncaught exception here shouldn't
            # ever crash-adjacent print a raw traceback regardless of
            # what caused it.
            print(f"[editUndo] Undo failed ({e}). Undo/redo history "
                 f"may now be unreliable for this session -- saving "
                 f"and reloading is the safest recovery.")
            self.statusBar().showMessage(
                "Undo failed -- see terminal for details", 4000)
            return
        self._refresh_after_history("Undo")

    def editRedo(self):
        """Redo the last undone transaction (Session 61)."""
        if dm.doc.GetAvailableRedos() < 1:
            self.statusBar().showMessage("Nothing to redo", 3000)
            return
        # DIAGNOSTIC (Session 86, still open): Doug's chassis
        # tutorial hit 'Standard_DomainError: This label has already
        # such an attribute' here, after undoing an entire ~14-step
        # session back to the start and then redoing. Printed before
        # the call in case a later reproduction narrows down which
        # specific redo step (by position/count) is the one that
        # fails, rather than only knowing it happens somewhere in a
        # full-history redo.
        print(f"[editRedo] attempting redo -- available redos: "
             f"{dm.doc.GetAvailableRedos()}, available undos: "
             f"{dm.doc.GetAvailableUndos()}, HasOpenCommand: "
             f"{dm.doc.HasOpenCommand()}")
        try:
            dm.doc.Redo()
        except Exception as e:
            print(f"[editRedo] Redo failed ({e}). Undo/redo history "
                 f"may now be unreliable for this session -- saving "
                 f"and reloading is the safest recovery.")
            self.statusBar().showMessage(
                "Redo failed -- see terminal for details", 4000)
            return
        self._refresh_after_history("Redo")

    def _loc_differs(self, loc_a, loc_b):
        """True if two TopLoc_Location objects represent a genuinely
        different transform. Compared via PLAIN NUMERIC transform-
        matrix components (translation + rotation, all 12 values of
        the 3x4 matrix) -- NOT shape/object identity, the comparison
        that made the earlier IsSame()-based caching attempt
        unreliable (Session 65: 'failing 100% of the time in this
        codebase's actual usage'). That failure was specific to
        OCCT's shape-identity fragility across a re-parse; plain
        floats have no equivalent ambiguity. Session 77: built to
        make undo/redo's redraw targeted for the common case (a
        series of position changes) without touching the separate,
        still-accepted risk for shape-REPLACEMENT undos (fillet/
        Mill/Pull) that don't necessarily change location -- see
        _refresh_after_history's own comment for that boundary.
        Any comparison failure (missing location, unexpected type,
        anything) is treated as 'differs' -- the SAFE direction,
        forcing a redraw rather than risking a wrongly-skipped stale
        part."""
        try:
            ta = loc_a.Transformation()
            tb = loc_b.Transformation()
            for r in (1, 2, 3):
                for c in (1, 2, 3, 4):
                    if abs(ta.Value(r, c) - tb.Value(r, c)) > 1.0e-9:
                        return True
            return False
        except Exception:
            return True

    @staticmethod
    def _color_key(color):
        """Comparable form of a part's Quantity_Color (or None)."""
        if color is None:
            return None
        try:
            return (round(color.Red(), 4), round(color.Green(), 4),
                    round(color.Blue(), 4))
        except Exception:
            return None

    def _refresh_after_history(self, verb):
        """Full state refresh after Undo/Redo. Cached uids can dangle
        (labels may be re-created under new entries), so active-part
        state is cleared; the draw-prep cache self-invalidates by
        shape identity and needs no clearing. NOTE (scope, logged):
        workplanes and 2D sketch state live OUTSIDE the OCAF document
        and are not affected by Undo/Redo."""
        # Session 147: remember the active part by its full breadcrumb
        # path (uids are per-parse and unstable) so it can be made
        # active again after the refresh if it still exists, instead of
        # forcing a manual Set Active after every Undo/Redo.
        _active_path = None
        if self.activePartUID:
            try:
                _active_path = dm.get_full_path_name(self.activePartUID)
            except Exception:
                _active_path = None
        self.activePartUID = 0
        self.activePart = None
        self.activeAsyUID = 0
        self.itemClicked = None
        # Snapshot BEFORE parse_doc() re-reads the document -- OCAF's
        # undo can restructure the label tree, so before/after uid
        # diffing is the only reliable signal for what changed. Also
        # snapshot each survivor's location (plain TopLoc_Location
        # reference, cheap) so it can be compared after parse_doc()
        # re-reads -- see _loc_differs and Session 77's log entry.
        old_uids = set(dm.part_dict.keys())
        old_locs = {uid: dm.part_dict[uid].get('loc') for uid in old_uids}
        # Session 178: colors too -- Undo/Redo of a color change leaves
        # uid, location and shape alone, so nothing else would notice.
        old_colors = {uid: self._color_key(dm.part_dict[uid].get('color'))
                      for uid in old_uids}
        dm.parse_doc()
        self.build_tree()
        # Session 77, Doug: redraw_all_survivors=True (Session 70)
        # was correct but blunt -- on a 99-part document, undoing a
        # SERIES of position moves cost 20+ seconds, redrawing every
        # part in the document to correctly update the handful that
        # actually moved. Targeted alternative: compare each
        # survivor's location before/after via _loc_differs (plain
        # numeric comparison, not shape identity) and force-redraw
        # only the ones that actually changed.
        #
        # KNOWN, ACCEPTED, UNCHANGED BOUNDARY (Session 70's original
        # risk, NOT solved by this fix, NOT made worse by it either):
        # an operation that replaces a surviving uid's SHAPE in place
        # without necessarily changing its LOCATION (fillet/shell's
        # dm.replace_shape) would show identical locations before and
        # after -- _loc_differs correctly reports 'unchanged' for
        # that uid, same outcome the old redraw_all_survivors=True
        # path was specifically built to avoid. This fix targets the
        # POSITION-change case (Doug's actual current scenario --
        # undoing a series of moves) without attempting to also solve
        # the separate shape-replacement case, which still needs the
        # deeper OCAF delta introspection Session 70 deferred.
        new_uids = set(dm.part_dict.keys())
        survivors = old_uids & new_uids
        changed_survivors = set()
        # Session 100 (Doug's own question: why do so many seemingly-
        # unrelated parts get redrawn together on one undo/redo?) --
        # tagging each uid with its OWN, specific reason as it's
        # added, rather than merging everything into one opaque set,
        # so _incremental_reconcile's own summary can report real,
        # printed evidence instead of anyone guessing at it.
        redraw_reasons = {}
        for uid in survivors:
            old_loc = old_locs.get(uid)
            new_loc = dm.part_dict.get(uid, {}).get('loc')
            if old_loc is None or new_loc is None:
                changed_survivors.add(uid)  # can't prove unchanged
                redraw_reasons[uid] = "loc_missing (can't prove unchanged)"
            elif self._loc_differs(old_loc, new_loc):
                changed_survivors.add(uid)
                redraw_reasons[uid] = "loc_differs (genuine move)"
        # Session 178: a survivor whose COLOR differs before/after was
        # recolored (or un-recolored) by the Undo/Redo: redraw it.
        for uid in survivors:
            if uid in changed_survivors:
                continue
            if old_colors.get(uid) != self._color_key(
                    dm.part_dict.get(uid, {}).get('color')):
                changed_survivors.add(uid)
                redraw_reasons[uid] = "color_differs (set color undo/redo)"
        # Session 78, Doug: the KNOWN boundary above -- fillet/shell
        # replacing a shape without moving it -- is now closed, not
        # just documented. replace_shape (docmodel.py) records the
        # STABLE entry of every prototype it touches into
        # dm._shape_replaced_entries. Resolve each recorded entry
        # against the JUST-REFRESHED label_dict (uids are per-parse,
        # unstable -- the entry is what's trustworthy across the
        # parse_doc() a few lines above) and force-redraw every
        # CURRENT instance sharing that prototype -- covers every
        # shared instance too, the same fix just applied directly in
        # fillet()/shell() for the forward (non-undo) case.
        #
        # Session 80 -- REAL REGRESSION FOUND AND FIXED, confirmed
        # by Doug's own tutorial run: this list used to be CLEARED
        # after being consulted once, on the theory that a later,
        # unrelated undo/redo shouldn't keep re-forcing the same
        # uid's redraw. That reasoning breaks the moment more than
        # one shape-replacing operation happens before the FIRST
        # undo ever runs (exactly Doug's sequence: 12 fillets, Pull,
        # a second fillet, Shell -- all before undoing anything).
        # Every one of those appends its own entry; the first undo
        # correctly consulted the list and force-redrew the bottle --
        # then wiped it clean, leaving every SUBSEQUENT undo/redo
        # step with nothing left to consult, even though the bottle's
        # shape kept genuinely changing at each step. The uid never
        # changes across these operations and neither does its
        # location, so nothing else was left to catch it -- the
        # display froze on the first undo's result, permanently,
        # regardless of how many more undo/redo clicks followed.
        # Fixed by no longer clearing the list at all -- it persists
        # for the life of the session, growing only when new
        # replace_shape calls happen. Every undo/redo now force-
        # redraws every recorded entry's current instances,
        # unconditionally -- a small amount of possibly-redundant
        # redraw work (re-drawing a part that may already be
        # correct) traded for guaranteed correctness regardless of
        # how many shape-replacing operations preceded the first
        # undo. The list only ever holds a handful of short entry
        # strings even across a long session -- not a real cost.
        replaced_entries = getattr(dm, '_shape_replaced_entries', [])
        for entry in replaced_entries:
            newly_tagged = {
                u for u, info in dm.label_dict.items()
                if info.get('ref_entry') == entry
                and u in dm.part_dict} - changed_survivors
            changed_survivors |= newly_tagged
            for u in newly_tagged:
                redraw_reasons[u] = "shape_replaced (fillet/shell)"
        self._incremental_reconcile(old_uids,
                                    force_redraw_uids=changed_survivors,
                                    reason_map=redraw_reasons)
        if _active_path:
            try:
                _matches = [u for u in dm.part_dict
                            if dm.get_full_path_name(u) == _active_path]
                if len(_matches) == 1:   # unambiguous only
                    self.setActivePart(_matches[0])
            except Exception as ae:
                print(f"[{verb}] could not restore active part: {ae}")
        # Session 148: non-modal pick dialogs (Defeaturing, Color
        # Faces) register here so they can re-arm face picking -- the
        # redraw above re-activates the default selection mode on the
        # redisplayed parts, which silently ended their picking.
        for _cb in list(getattr(self, '_history_listeners', [])):
            try:
                _cb()
            except Exception as he:
                print(f"[{verb}] history listener failed: {he}")
        n_undo = dm.doc.GetAvailableUndos()
        n_redo = dm.doc.GetAvailableRedos()
        self.statusBar().showMessage(
            f"{verb} complete ({n_undo} undo / {n_redo} redo available)",
            4000)

    def registerCallback(self, callback):
        currCallback = self.registeredCallback
        if currCallback:  # Make sure a callback isn't already registered
            self.clearCallback()
        self.canvas._display.register_select_callback(callback)
        self.registeredCallback = callback
        self.currOpLabel.setText("Current Operation: %s " %
                                 callback.__name__[:-1])

    def clearCallback(self):
        if self.registeredCallback:
            self.canvas._display.unregister_callback(self.registeredCallback)
            self.registeredCallback = None
            self.clearAllStacks()
            self.currOpLabel.setText("Current Operation: None ")
            self.statusBar().showMessage("")
            self.canvas._display.SetSelectionModeNeutral()
            # Session 74: stop the ported hover-preview mechanism too
            # (Rad/Ang's marker) -- general safety net so switching
            # tools or ending the operation mid-sequence can never
            # leave an orphaned marker or move callback behind,
            # matching m2d.py's own '_preview_stop(), always' rule.
            self._preview_stop_meas()

    #############################################
    #
    # 3D Display Draw/Hide methods:
    #
    #############################################

    def fitAll(self):
        """Fit all displayed parts and wp's to the screen"""
        self.canvas._display.FitAll()

    def levelView(self):
        """Viewport RMB menu -> Level View: roll the view so world Z is up on
        screen (Session 181)."""
        if self.canvas.level_view():
            self.statusBar().showMessage("View leveled (Z up).", 4000)
        else:
            self.statusBar().showMessage(
                "Level View: not possible while looking along Z.", 5000)

    def viewByCurrWp(self):
        """Viewport RMB menu -> View by Curr WP: look straight down the
        active workplane's W axis, U to the right, V up."""
        wp = self.activeWp
        if wp is None:
            self.statusBar().showMessage(
                "View by Curr WP: there is no active workplane.", 5000)
            return
        w = (wp.wDir.X(), wp.wDir.Y(), wp.wDir.Z())
        v = (wp.vDir.X(), wp.vDir.Y(), wp.vDir.Z())
        if self.canvas.view_along_wp(w, v):
            self.statusBar().showMessage(
                "Looking down the workplane (U right, V up).", 4000)
        else:
            self.statusBar().showMessage(
                "View by Curr WP: could not set the view.", 5000)

    def redraw_after_shape_replace(self, ref_entry, old_uids):
        """After dm.replace_shape() (which calls parse_doc()), rebuild
        the tree and redraw the modified part AND every other instance
        sharing the same prototype (each instance has its own AIS
        object; the document data is already right for all of them).
        Session 136/78. ref_entry/old_uids MUST be captured BEFORE
        replace_shape: uids are entry+serial and the serial changes
        on every parse_doc()."""
        # Session 152d: the _display_audit() calls that used to bracket
        # this were retired once they disproved the orphaned-object theory.
        # The method is kept below; call it here again if needed.
        self.build_tree()
        if ref_entry:
            force = {u for u, info in dm.label_dict.items()
                     if info.get('ref_entry') == ref_entry
                     and u in dm.part_dict}
        else:
            force = set()
        self._incremental_reconcile(old_uids, force_redraw_uids=force)

    def _display_audit(self, where):
        """Session 152 diagnostic: how many interactive objects the
        viewer is displaying right now, versus the part AIS objects we
        track. Looking for an operation that leaves an extra (orphaned)
        object on screen -- e.g. the pre-shell shape still drawn
        under the shelled one. Prints; changes nothing."""
        try:
            from OCP.AIS import AIS_ListOfInteractive
            lst = AIS_ListOfInteractive()
            self.canvas._display.Context.DisplayedObjects(lst)
            try:
                n = len(lst)
            except TypeError:
                n = lst.Size()
            n_wp = sum(len(v) for v in
                       getattr(self, "_wp_ais_reg", {}).values())
            print(f"[display-audit] {where}: displayed={n} "
                  f"tracked_parts={len(self.ais_shape_dict)} "
                  f"wp_objects={n_wp}")
        except Exception as e:
            if not getattr(self, "_audit_warned", False):
                print(f"[display-audit] unavailable: {e}")
                self._audit_warned = True

    def _incremental_reconcile(self, old_uids, redraw_all_survivors=False,
                               force_redraw_uids=None, reason_map=None):
        """Reconciles the viewer against dm.part_dict AFTER an
        operation that already called dm.parse_doc() (delete and
        undo/redo both do) -- diffing old_uids (captured by the
        caller BEFORE the operation) against the current part_dict
        keys. Neither delete nor undo/redo gives a clean 'only this
        uid changed' signal on its own: delete can cascade through
        orphaned nested assemblies, and OCAF undo can restructure
        the label tree -- so before/after diffing is the reliable
        technique. Only genuinely removed/new/changed parts touch
        the viewer; everything else keeps its existing AIS object
        untouched, avoiding the RemoveAll()+rebuild-everything cost
        a full redraw() pays regardless of what actually changed.

        SURVIVOR RULE (confirmed by Doug's own diagnostic data, not
        guessed): a uid present in BOTH old_uids and new_uids is
        assumed UNCHANGED and never touches the viewer. An earlier
        version tried to verify this via cached[0].IsSame(current
        shape) -- OCCT's XCAF/TNaming layer is documented to keep
        shape identity stable for untouched labels, which is what
        makes IsSame()-based caching sound in principle, but Doug's
        measurement showed it failing 100% of the time in this
        codebase's actual usage (55 redrawn, 0 skipped, on a delete
        that only removed ONE part) -- so it was providing zero
        signal while costing the FULL redraw cost anyway. Removed.

        This rule is correct for delete ONLY IF the uids stay put.
        (Session 176 correction: it is NOT provable in general. uids
        are 'entry.serial' and parse_doc() re-issues the serials, so
        deleting one instance of a shared component renumbers the
        others and the survivors are no longer what they were. Callers
        check _delete_renumbers_uids() and pass redraw_all_survivors.)
        For an unshared delete, delete_component can only remove
        entries, never modify a surviving sibling's geometry. It carries ONE KNOWN, ACCEPTED RISK for undo/redo:
        if an operation replaces a part's shape IN PLACE while
        keeping its uid (Mill/Pull's dm.replace_shape does exactly
        this), undoing/redoing it will leave that part's OLD geometry
        displayed until something else forces a redraw, because its
        uid survives in both old_uids and new_uids and this rule
        skips it. Accepted deliberately rather than silently: if this
        bites in practice, the fix is a small, targeted one (Mill/
        Pull-family operations could report their OWN touched uid
        explicitly), not a reason to keep paying the full-model cost
        for every ordinary delete.

        (Session 70: the accepted risk above was CONFIRMED, not
        hypothetical -- Doug's own GetAvailableUndos() measurement
        showed OCAF genuinely recording a delta for fillet's
        replace_shape (1 -> 2), yet the bottle's geometry stayed
        stale after Undo, because its uid survived in both sets and
        the rule (correctly, by its own logic) skipped it. Rather
        than try to detect 'did this survivor's shape actually
        change' -- IsSame() is confirmed UNRELIABLE for this in this
        codebase's own usage, so there is no cheap, trustworthy
        per-uid signal available without deeper OCAF delta
        introspection (a bigger, separate task, left for later if
        undo/redo speed on large models becomes its own problem) --
        redraw_all_survivors gives callers that know their operation
        can replace a SURVIVING uid's shape in place (undo/redo, via
        _refresh_after_history) an explicit way to say so. Delete
        continues to use the fast, provably-safe default.)

        (Session 77: redraw_all_survivors is the RIGHT tool when the
        caller genuinely has no idea which survivors changed (undo/
        redo). It is the WRONG tool when the caller knows EXACTLY
        which ones did -- using it for a Position-dialog assembly
        move redrew the ENTIRE document (95 parts, 15-20+ seconds)
        to correctly update 4. force_redraw_uids is the targeted
        alternative: a specific set of uids to redraw regardless of
        survivor status, for callers (like a moved assembly's own
        descendants -- their world position changed via their
        ancestor, but their own uid never changed) who know precisely
        which subset needs it, without paying to re-examine
        everything else in the document.)

        (Session 65 postscript: this same uid space is also where
        self.hide_list needs reconciling -- it held stale uids
        across undo/redo with nothing ever pruning it, causing tree/
        viewport checkbox desync. Folded in here since it's the same
        underlying problem: state keyed by uid, unrefreshed when the
        uid space changes.)

        reason_map (Session 100, Doug's own two questions -- a timing
        tally for the worst offenders, and understanding why so many
        seemingly-unrelated parts get redrawn together on a single
        structural operation): an optional {uid: reason_string} dict
        a caller can supply alongside force_redraw_uids, so the
        summary below can report WHY each uid was redrawn -- genuinely
        new, a real location change, a location that couldn't be
        compared at all (conservative "redraw it" fallback), or a
        shape-replacement (fillet/shell) -- real, printed evidence
        instead of reasoning about it blind."""
        import time as _time
        _t0 = _time.monotonic()
        context = self.canvas._display.Context
        if not self.registeredCallback:
            self.canvas._display.SetSelectionModeNeutral()
            context.SetAutoActivateSelection(True)
        new_uids = set(dm.part_dict.keys())
        valid_uids = new_uids | set(self.wp_dict.keys())
        stale = [u for u in self.hide_list if u not in valid_uids]
        for u in stale:
            self.hide_list.remove(u)
        self._perf_reset()
        _t_removed0 = _time.monotonic()
        removed = old_uids - new_uids
        for uid in removed:
            ais = self.ais_shape_dict.pop(uid, None)
            if ais is not None:
                try:
                    context.Remove(ais, False)
                except Exception as re:
                    print(f"[reconcile] Context.Remove failed for "
                         f"{uid}: {re}")
            self._display_prep_cache.pop(uid, None)
        _dt_removed = _time.monotonic() - _t_removed0
        _t_survivors0 = _time.monotonic()
        _n_skipped = 0
        _n_redrawn = 0
        _redrawn_uids = []
        _draw_timings = []  # (elapsed_seconds, uid, name)
        genuinely_new = new_uids - old_uids
        if redraw_all_survivors:
            to_redraw = new_uids
        else:
            to_redraw = genuinely_new | (
                set(force_redraw_uids) & new_uids
                if force_redraw_uids else set())
        for uid in to_redraw:
            if uid in self.hide_list:
                continue
            _t_draw0 = _time.monotonic()
            self.draw_shape(uid, update=False)
            _dt_draw = _time.monotonic() - _t_draw0
            name = dm.part_dict.get(uid, {}).get('name', '?')
            _draw_timings.append((_dt_draw, uid, name))
            _n_redrawn += 1
            _redrawn_uids.append(uid)
        _n_skipped = len(new_uids) - len(to_redraw)
        _dt_survivors = _time.monotonic() - _t_survivors0
        _t1 = _time.monotonic()
        self._viewer_update()
        _dt_total = _time.monotonic() - _t0
        _dt_repaint = _time.monotonic() - _t1
        self._prune_shape_prep_cache()
        self._perf_report("reconcile")
        if removed or stale:
            print(f"[reconcile] {len(removed)} removed, "
                 f"{len(stale)} stale hide_list entr"
                 f"{'y' if len(stale) == 1 else 'ies'} pruned")
        # Session 100 (Doug: "I didn't see the timing tally" -- a
        # small sample file redrew its ENTIRE document fast enough
        # that the time-only threshold below never fired at all,
        # even though redrawing everything for a one-part change is
        # exactly the wasteful behavior worth surfacing). Also fires
        # on a suspiciously large FRACTION of the document redrawn,
        # regardless of how fast it happened -- catches the same
        # problem on small files, not just slow ones.
        _wasteful_fraction = (_n_redrawn / len(new_uids)
                              if new_uids else 0)
        if _dt_total > 0.5 or (_n_redrawn > 5
                               and _wasteful_fraction > 0.5):
            print(f"[reconcile] TIMING: total {_dt_total:.2f}s -- "
                 f"removed-loop {_dt_removed:.2f}s, "
                 f"survivor-loop {_dt_survivors:.2f}s "
                 f"({_n_redrawn} redrawn, {_n_skipped} skipped as "
                 f"unchanged), repaint {_dt_repaint:.2f}s")
            if _n_redrawn > 1:
                print(f"[reconcile]   redrawn (not just the deleted "
                     f"uid's siblings -- these should have been "
                     f"SKIPPED if truly unchanged): {_redrawn_uids}")
            if _draw_timings:
                _draw_timings.sort(reverse=True)
                print(f"[reconcile] TIMING: top "
                     f"{min(10, len(_draw_timings))} slowest "
                     f"draw_shape calls this batch:")
                for _dt_one, _uid, _name in _draw_timings[:10]:
                    print(f"[reconcile]   {_dt_one:.2f}s -- "
                         f"{_name!r} ({_uid})")
            if reason_map:
                _reason_counts = {}
                for uid in _redrawn_uids:
                    r = ("genuinely_new" if uid in genuinely_new
                        else reason_map.get(uid, "force_redraw "
                                            "(no reason given)"))
                    _reason_counts[r] = _reason_counts.get(r, 0) + 1
                print(f"[reconcile] TIMING: why each uid was "
                     f"redrawn: {_reason_counts}")

    def redraw(self):
        """Erase & redraw all parts & workplanes except those in hide_list."""
        context = self.canvas._display.Context
        if not self.registeredCallback:
            self.canvas._display.SetSelectionModeNeutral()
            context.SetAutoActivateSelection(True)
        context.RemoveAll(False)
        self.ais_shape_dict.retained.clear()  # all gone from the viewer
        # Redraw all parts except those hidden
        # 2026-12-17: draw_shape(update=False) -- one viewer update at
        # the end instead of one per part; progress goes to the terminal.
        import time as _time
        _t_rd = _time.monotonic()
        self._perf_reset()
        _todo = [u for u in dm.part_dict if u not in self.hide_list]
        for _i, uid in enumerate(_todo, 1):
            self.draw_shape(uid, update=False)
            if len(_todo) > 50 and _i % 25 == 0:
                print(f"[redraw] {_i}/{len(_todo)} parts, "
                     f"{_time.monotonic() - _t_rd:.0f}s")
        # Redraw workplanes except those hidden
        self.redraw_workplanes()
        # RemoveAll() above wipes EVERYTHING in the context, not just
        # part/workplane geometry -- the AIS_ViewCube (Session 38)
        # lives in the same context and was only ever added once, at
        # startup, with nothing restoring it after any of the many
        # places that call redraw() (session load, Position moves,
        # RMB delete, etc. -- not just session load, which is just
        # where this was first noticed). Re-add it every time.
        self.canvas._add_view_cube()
        # Prune draw-prep cache entries for parts that no longer exist
        for stale in [u for u in self._display_prep_cache
                      if u not in dm.part_dict]:
            del self._display_prep_cache[stale]
            self._prep_gate.pop(stale, None)
        self._prune_shape_prep_cache()
        self._viewer_update()
        if len(_todo) > 10:
            print(f"[perf] redraw: {len(_todo)} part(s) in "
                 f"{_time.monotonic() - _t_rd:.1f}s (viewer update "
                 f"{self._perf_update_s:.2f}s); accurate picking "
                 f"{'on' if self.accurate_picking else 'off'}")
        self._perf_report("redraw")

    
    def redraw_workplanes(self):
        """Redraw all workplanes except those in self.hide_list"""

        for uid in self.wp_dict:
            if uid not in self.hide_list:
                self.draw_wp(uid, repaint=False)
        # One refresh for the whole batch (standalone callers such as
        # wp_set_dialog.py relied on draw_wp's per-wp repaint before).
        self.canvas._display.Repaint()

    def _erase_wp(self, uid):
        """Remove every AIS object displayed for workplane uid (tracked
        in _wp_ais_reg) without touching anything else in the viewer.
        Does not refresh the viewer -- caller does that once."""
        context = self.canvas._display.Context
        for ais in getattr(self, "_wp_ais_reg", {}).pop(uid, []):
            try:
                context.Remove(ais, False)
            except Exception:
                pass
            self.canvas._display.remove_never_pick(ais)

    def draw_wp(self, uid, repaint=True):
        """Draw the workplane with uid. repaint=False skips this
        method's own final Repaint() so a caller drawing several
        workplanes (or one wp among other changes) can refresh the
        viewer exactly once afterwards (Session 132: the per-wp
        repaints were the visible flashing)."""
        context = self.canvas._display.Context
        if uid:
            wp = self.wp_dict[uid]
            # ERASE-BEFORE-REDRAW (Session 63, Doug's double-border
            # report): draw_wp used to only ADD -- identical objects
            # stacked invisibly until the auto-fit border changed
            # size between redraws and exposed the accumulation as a
            # 'second workplane'. Every AIS this method displays is
            # registered per-uid and removed at the next redraw.
            if not hasattr(self, "_wp_ais_reg"):
                self._wp_ais_reg = {}
            for old_ais in self._wp_ais_reg.get(uid, []):
                try:
                    context.Remove(old_ais, False)
                except Exception:
                    pass
                self.canvas._display.remove_never_pick(old_ais)
            _reg = self._wp_ais_reg[uid] = []
            try:
                wp.update_border()  # auto-fit (Session 63)
            except Exception as ube:
                print(f"[draw_wp] border auto-fit failed: {ube}")
            border = wp.border
            if uid == self.activeWpUID:
                borderColor = Quantity_Color(Quantity_NOC_DARKGREEN)
            else:
                borderColor = Quantity_Color(Quantity_NOC_GRAY)
            aisBorder = AIS_Shape(border)
            _reg.append(aisBorder)
            # (update flags below are False -- Session 132: each True
            # forced an immediate viewer refresh, 4 per workplane,
            # showing half-built states; one refresh happens at the end)
            context.Display(aisBorder, False)
            # NON-PICKABLE (Session 63, Doug's 'pick barrier' report):
            # the translucent pane was a selectable face, competing
            # with part faces behind it in face-selection mode --
            # highlight flicker, and sometimes the pane's rectangular
            # highlight winning outright. The pane is scenery, not an
            # entity; it never participates in selection.
            self.canvas._display.add_never_pick(aisBorder)
            context.SetColor(aisBorder, borderColor, False)
            # 0.92: barely-there interior, CoCreate-like (Session 63)
            transp = 0.92  # 0.0 <= transparency <= 1.0
            context.SetTransparency(aisBorder, transp, False)
            drawer = aisBorder.DynamicHilightAttributes()
            context.HilightWithColor(aisBorder, drawer, False)
            # Explicit BORDER OUTLINE (Session 63, Doug: the CoCreate
            # pane has a visible boundary line; ours never did -- the
            # translucent fill was the only cue, invisible against
            # some backgrounds). Thin dark rectangle at the pane
            # edge, non-pickable.
            try:
                bo = getattr(wp, 'border_bounds', None)
                if bo is not None:
                    owire = wp.makeRectProfile(bo[0], bo[1],
                                               bo[2], bo[3])
                    ais_outline = AIS_Shape(owire)
                    _reg.append(ais_outline)
                    context.Display(ais_outline, False)
                    try:
                        from OCP.Quantity import Quantity_NOC_TEAL
                        _oc = Quantity_Color(Quantity_NOC_TEAL)
                    except Exception:
                        _oc = Quantity_Color(Quantity_NOC_DARKGREEN)
                    context.SetColor(ais_outline, _oc, False)
                    # Session ~90, Doug: widened from 2.0 -- his own
                    # CoCreate reference screenshots (wp1, wp2) both
                    # show a noticeably more substantial frame than a
                    # thin 2px stroke. This is the one number to
                    # adjust if it still isn't wide enough, or is now
                    # too wide -- purely cosmetic, no other effect
                    # (the outline was already marked never-pick, so
                    # width has zero bearing on selection either way).
                    context.SetWidth(ais_outline, 4.0, False)
                    self.canvas._display.add_never_pick(ais_outline)
            except Exception as oe:
                if not getattr(self, "_wpoutline_warned", False):
                    print(f"[draw_wp] border outline failed: {oe}")
                    self._wpoutline_warned = True
            # '/w#' label at the border's lower-left corner --
            # drawn as STROKE GEOMETRY lying in the plane (Session
            # 63: AIS_TextLabel was screen-aligned and screen-sized;
            # Doug wants it square with the wp and zooming with the
            # model, which model-space geometry cannot fail to do).
            try:
                bbnds = getattr(wp, 'border_bounds', None)
                if bbnds is not None:
                    pane_min = min(bbnds[2] - bbnds[0],
                                   bbnds[3] - bbnds[1])
                    # Session 173: the old 12 mm cap made the label vanish on
                    # huge models (a quarter-mile bridge); now it is always
                    # 5% of the pane, so it looks the same at any scale.
                    lh = max(2.5, 0.05 * pane_min)
                    lorig = (bbnds[0] + 0.6 * lh, bbnds[1] + 0.6 * lh)
                    lshape = _wp_label_shape(f"/{uid}", lorig, lh,
                                             wp.Trsf)
                    if lshape is not None:
                        ais_label = AIS_Shape(lshape)
                        _reg.append(ais_label)
                        context.Display(ais_label, False)
                        context.SetColor(
                            ais_label,
                            Quantity_Color(Quantity_NOC_BLACK), False)
                        context.SetWidth(ais_label, 1.5, False)
                        self.canvas._display.add_never_pick(ais_label)
            except Exception as le:
                if not getattr(self, "_wplabel_warned", False):
                    print(f"[draw_wp] wp label failed: {le}")
                    self._wplabel_warned = True
            clClr = Quantity_Color(Quantity_NOC_MAGENTA1)
            # Clines CLIPPED to the border (Session 63, Doug: Creo
            # doesn't display clines beyond the pane edge; ours ran
            # to infinity -- they always had, via AIS_Line of an
            # infinite Geom_Line). Each cline is drawn as a finite
            # dashed edge spanning the border rectangle. The line
            # remains mathematically infinite in the engine; only
            # the DISPLAY is clipped. A cline that misses the border
            # entirely (possible for angled clines, which don't
            # constrain the auto-fit) simply isn't drawn.
            bb = getattr(wp, 'border_bounds', None)
            for cline in wp.clines:
                seg = _clip_line_to_rect(cline, bb) if bb else None
                if seg is None:
                    continue
                try:
                    from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge
                                                    as _MkCL)
                    g1 = gp_Pnt(seg[0][0], seg[0][1],
                                0).Transformed(wp.Trsf)
                    g2 = gp_Pnt(seg[1][0], seg[1][1],
                                0).Transformed(wp.Trsf)
                    if g1.Distance(g2) < 1.0e-9:
                        continue
                    aisline = AIS_Shape(_MkCL(g1, g2).Edge())
                    drawer = aisline.Attributes()
                    asp = Prs3d_LineAspect(
                        clClr, Aspect_TypeOfLine.Aspect_TOL_DASH, 1.0)
                    drawer.SetLineAspect(asp)
                    drawer.SetWireAspect(asp)
                    aisline.SetAttributes(drawer)
                    _reg.append(aisline)
                    context.Display(aisline, False)
                    context.SetColor(aisline, clClr, False)
                    self.canvas._display.add_never_pick(aisline)
                except Exception as cle:
                    print(f"[draw_wp] cline display failed: {cle}")
            # Construction ARCS (Session 63): finite, dashed
            # magenta -- csegs' logic applied to circles
            for ca in getattr(wp, 'carcs', ()):
                try:
                    from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge
                                                    as _MkAE)
                    geomCirc = wp.convert_circ_to_geomCirc(
                        (ca[0], ca[1]))
                    ais_ca = AIS_Shape(
                        _MkAE(geomCirc, ca[2], ca[3]).Edge())
                    cadrawer = ais_ca.Attributes()
                    caasp = Prs3d_LineAspect(
                        clClr, Aspect_TypeOfLine.Aspect_TOL_DASH, 1.0)
                    cadrawer.SetLineAspect(caasp)
                    cadrawer.SetWireAspect(caasp)
                    ais_ca.SetAttributes(cadrawer)
                    _reg.append(ais_ca)
                    context.Display(ais_ca, False)
                    context.SetColor(ais_ca, clClr, False)
                    self.canvas._display.add_never_pick(ais_ca)
                except Exception as cae:
                    print(f"[draw_wp] carc display failed: {cae}")
            # Construction SEGMENTS (Session 63): finite, dashed
            # magenta like clines -- the projected-edge entity
            for cs in getattr(wp, 'csegs', ()):
                try:
                    from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge
                                                    as _MkE)
                    # (gp_Pnt now module-level -- a function-local
                    # import here made gp_Pnt local to ALL of
                    # draw_wp, unbinding it for the label and cline
                    # blocks that run earlier. Doug's terminal
                    # diagnosed it verbatim.)
                    g1 = gp_Pnt(cs[0][0], cs[0][1], 0).Transformed(wp.Trsf)
                    g2 = gp_Pnt(cs[1][0], cs[1][1], 0).Transformed(wp.Trsf)
                    if g1.Distance(g2) < 1.0e-9:
                        continue
                    ais_cs = AIS_Shape(_MkE(g1, g2).Edge())
                    csdrawer = ais_cs.Attributes()
                    csasp = Prs3d_LineAspect(
                        clClr, Aspect_TypeOfLine.Aspect_TOL_DASH, 1.0)
                    csdrawer.SetLineAspect(csasp)
                    csdrawer.SetWireAspect(csasp)
                    ais_cs.SetAttributes(csdrawer)
                    _reg.append(ais_cs)
                    context.Display(ais_cs, False)
                    context.SetColor(ais_cs, clClr, False)
                    self.canvas._display.add_never_pick(ais_cs)
                except Exception as cse:
                    print(f"[draw_wp] cseg display failed: {cse}")
            # RETIRED (Session 62, sketch engine step 4): the
            # pre-built intersection-point markers (wp.intersectPts()
            # displayed as vertex-selectable '+' glyphs) are gone --
            # the snap engine computes intersections ON THE FLY and
            # the orange catch square carries the feedback role. All
            # 2D collectors now take engine input; the legacy vertex
            # path survives only as a fallback that these markers no
            # longer feed. wp.intersectPts() itself remains available
            # in workplane.py.
            # Session 154: a degenerate (zero-radius) construction circle
            # makes context.Display raise "Zero Deflection", which used
            # to abort draw_wp for this workplane on EVERY redraw (the
            # tree checkboxes stopped working). Discard such circles and
            # never let one bad entity stop the rest from drawing.
            for _bad in [c for c in wp.ccircs if not (c[1] > 1.0e-9)]:
                print(f"[draw_wp] discarding degenerate construction "
                      f"circle {_bad!r} on {getattr(wp, 'name', '?')}")
                wp.ccircs.discard(_bad)
            for ccirc in list(wp.ccircs):
              try:
                aiscirc = AIS_Circle(wp.convert_circ_to_geomCirc(ccirc))
                # (was aisline.Attributes() -- the LAST cline's
                # drawer, a NameError on any wp with circles but no
                # clines; latent forever because creation always made
                # clines, exposed the moment they were retired)
                drawer = aiscirc.Attributes()
                # asp parameters: (color, type, width)
                asp = Prs3d_LineAspect(clClr, Aspect_TypeOfLine.Aspect_TOL_DASH, 1.0)
                drawer.SetLineAspect(asp)
                aiscirc.SetAttributes(drawer)
                _reg.append(aiscirc)
                context.Display(aiscirc, False)  # (see comment below)
                self.canvas._display.add_never_pick(aiscirc)
                # 'False' above enables 'context' mode display & selection
              except Exception as cce:
                print(f"[draw_wp] ccirc {ccirc!r} display failed: {cce}")
            for edge in wp.edgeList:
                # BOLD BLACK geometry (Session 62, Doug: Creo E/D
                # draws geometry in bold black and it reads far
                # better than white -- Pyurcad's white-on-black
                # doesn't translate to this canvas)
                ais_geom = self.canvas._display.DisplayShape(edge)
                if ais_geom is not None:
                    _reg.append(ais_geom)
                    # (local Quantity import removed -- it shadowed
                    # module-level Quantity_NOC_BLACK function-wide,
                    # unbinding it for the label block that runs
                    # earlier; same scoping bug as gp_Pnt)
                    try:
                        context.SetColor(ais_geom,
                                         Quantity_Color(
                                             Quantity_NOC_BLACK), False)
                        context.SetWidth(ais_geom, 3.0, False)
                    except Exception:
                        pass
            if repaint:
                self.canvas._display.Repaint()

    def draw_shape(self, uid, update=True, accurate=None):
        """Draw the part (shape) with uid.

        update=False leaves the viewer refresh to the caller (loops over
        many parts refresh once at the end). accurate=None follows the
        Utility > Accurate Picking toggle; True/False overrides it."""
        context = self.canvas._display.Context
        if uid:
            import time as _time
            _t0 = _time.monotonic()
            _gate_off = False  # True when the toggle skipped the gate
            if accurate is None:
                accurate = self.accurate_picking
            _needs_wa = None  # stays None on the cache-hit path --
            # only ever computed below, inside the cache-miss branch
            # ERASE-BEFORE-REDISPLAY (Session 70, Doug's fillet/undo
            # scars report). draw_shape has ALWAYS only ever ADDED --
            # it creates a fresh AIS_Shape and overwrites
            # ais_shape_dict[uid] without first removing whatever
            # was PREVIOUSLY displayed for this uid. Masked for the
            # project's entire history because every prior call site
            # either used a full redraw() (context.RemoveAll() first,
            # wiping the slate before this ever mattered) or genuinely
            # displayed a uid for the first time. Session 70's
            # redraw_all_survivors fix is the first code path to call
            # draw_shape() repeatedly for the SAME uid with no
            # RemoveAll() in between (undo then redo, back to back) --
            # exposing this for real: each call left the PRIOR AIS
            # object orphaned and still displayed, invisible to
            # ais_shape_dict and therefore to erase_shape/hide-show
            # too. Overlapping near-identical surfaces (filleted vs.
            # not) is exactly what produces 'scars at the tangencies'.
            # Identical fix already proven for draw_wp earlier this
            # session -- same disease, same cure, different function.
            # 2026-12-24: a part that was hidden by erasing is shown
            # again from the object kept for it, when nothing it was
            # built from has changed (no rebuild: seconds -> instant).
            if self._reshow_retained(uid, context):
                if update:
                    self._viewer_update()
                return
            _prior_ais = self.ais_shape_dict.pop(uid, None)
            if _prior_ais is not None:
                try:
                    context.Remove(_prior_ais, False)
                except Exception:
                    pass
            if uid in self.transparency_dict:
                transp = self.transparency_dict[uid]
            else:
                transp = 0.0
            part_data = dm.part_dict[uid]
            shape = part_data["shape"]
            color = part_data["color"]
            try:
                # THE SAVE/RELOAD PICK FIX (Session 60; perf pass
                # Session 61). Root cause: OCCT 7.7+ analytic
                # selection for cylindrical faces
                # (Select3D_SensitiveCylinder from surface placement +
                # V-range, ignoring triangulation) mishandles the
                # STEP reader's reversed-axis/NEGATIVE-V-range
                # cylinder parametrization -- the pickable wall gets
                # built displaced one height below the visible face.
                # Fix: display-only NurbsConvert makes such faces
                # ineligible for the analytic path; selection falls
                # back to triangulation.
                #
                # Session 61 performance pass (Doug: visibly slower
                # lathe display): (1) SELECTIVE -- convert only when
                # the measured pathology is present (cylinder/cone
                # face with negative V-range, the reader's signature);
                # fresh/canonical parts skip conversion entirely, and
                # get their clean highlight wireframes back (no patch
                # seams). If a pick regression ever reappears on a
                # part this trigger skipped, broaden
                # _needs_analytic_workaround. (2) CACHED -- the
                # prepared (converted+meshed) shape is kept per uid,
                # keyed by source-shape identity (IsSame), so redraws
                # reuse it; a changed/moved part self-invalidates and
                # re-prepares alone.
                _stg = {}                  # stage timings (s), shown if slow
                _tm = _time.monotonic()
                cached = self._display_prep_cache.get(uid)
                _hit = cached is not None and cached[0].IsSame(shape)
                if _hit and accurate and uid not in self._prep_gate:
                    # Prepared while the toggle was off (never went
                    # through the pathology check): prepare it again.
                    _hit = False
                _shared = None
                if not _hit:
                    # 2026-12-25: another instance of the same part
                    # definition may already be prepared and meshed.
                    _shared = self._shared_prep_get(uid, shape, accurate)
                if _hit:
                    shape = cached[1]
                elif _shared is not None:
                    self._display_prep_cache[uid] = (shape, _shared)
                    shape = _shared
                    if accurate:
                        self._prep_gate[uid] = False   # checked, no convert
                    else:
                        _gate_off = True
                        self._prep_gate.pop(uid, None)
                    self._face_prep_map.pop(uid, None)
                    _stg["shared"] = _time.monotonic() - _tm
                else:
                    # COPY BEFORE ANY DISPLAY-PREP MUTATION (the
                    # actual fix for Doug's 2.6x STEP-save point
                    # bloat). shape here is part_data["shape"] --
                    # the SAME object backing this label inside
                    # dm.doc. BRepMesh_IncrementalMesh below does
                    # NOT return a new shape; it attaches
                    # triangulation directly to whatever shape it's
                    # given, IN PLACE. For the common case (no
                    # NurbsConvert -- 'fresh/canonical parts skip
                    # conversion entirely' per the comment below),
                    # shape was never reassigned, so meshing ran
                    # directly on the document's own stored geometry
                    # -- every part ever displayed before a save
                    # picked up a permanent mesh, written out as
                    # extra CARTESIAN_POINT entities identical
                    # topology, 2.6x the points, confirmed by Doug's
                    # entity-count diagnostic (solid/face/surface
                    # counts exactly unchanged; point count alone
                    # exploded). An explicit, independent copy here
                    # -- unconditional, before EITHER branch below --
                    # guarantees display prep can never mutate dm.doc
                    # again, regardless of which branch runs or
                    # whether some future OCCT algorithm shares
                    # sub-shape identity with its input.
                    # src_shape MUST stay the ORIGINAL part_data["shape"]
                    # reference -- it's the cache-identity key compared
                    # (via IsSame()) against a FRESH part_data["shape"]
                    # read on every future call (line ~1931 above). If
                    # this captured the COPY instead, no future read of
                    # part_data["shape"] would ever IsSame()-match it
                    # (a copy is never IsSame its source) -- the cache
                    # would miss on every single redraw, silently
                    # undoing Session 61's whole caching mechanism.
                    src_shape = shape
                    try:
                        from OCP.BRepBuilderAPI import \
                            BRepBuilderAPI_Copy
                        shape = BRepBuilderAPI_Copy(shape, True, True).Shape()
                    except Exception as cpe:
                        if not getattr(self, "_copy_warned", False):
                            print(f"[draw_shape] display-prep copy "
                                 f"failed ({cpe}) -- display-prep "
                                 f"mutations may leak into the saved "
                                 f"document")
                            self._copy_warned = True
                    _stg["copy"] = _time.monotonic() - _tm
                    _tm = _time.monotonic()
                    if accurate:
                        _needs_wa = _needs_analytic_workaround(shape)
                        self._prep_gate[uid] = bool(_needs_wa)
                    else:
                        # Toggle off: skip the area check and the
                        # NurbsConvert (2026-12-17).
                        _needs_wa = False
                        _gate_off = True
                        self._prep_gate.pop(uid, None)
                    _stg["check"] = _time.monotonic() - _tm
                    _tm = _time.monotonic()
                    if _needs_wa:
                        analytic_shape = shape  # the copy, pre-conversion --
                        # this is what shell()/fillet() should operate on
                        try:
                            from OCP.BRepBuilderAPI import \
                                BRepBuilderAPI_NurbsConvert
                            nurbs_op = BRepBuilderAPI_NurbsConvert(
                                shape, True)
                            shape = nurbs_op.Shape()
                            _stg["nurbs"] = _time.monotonic() - _tm
                            _tm = _time.monotonic()
                            # Session 91: build the surrogate-face ->
                            # analytic-face map right here, while nurbs_op
                            # (the operation object itself, not just its
                            # .Shape() result) is still alive -- Modified()
                            # is only available on the operation object.
                            # One analytic face can produce SEVERAL
                            # surrogate faces (a full 360-degree cylindrical
                            # face becomes multiple NURBS patches, which is
                            # exactly the "quadrant lines" Doug noticed
                            # visually) -- a list of pairs, not a dict,
                            # since matching a picked face back against
                            # this needs IsSame() comparison, not Python
                            # hashing (OCP-wrapped shapes aren't guaranteed
                            # to hash/compare the way distinct Python
                            # objects normally would).
                            try:
                                from OCP.TopExp import TopExp_Explorer
                                from OCP.TopAbs import (
                                    TopAbs_FACE, TopAbs_EDGE)
                                from OCP.TopoDS import TopoDS
                                face_pairs = []
                                fexp = TopExp_Explorer(
                                    analytic_shape, TopAbs_FACE)
                                while fexp.More():
                                    analytic_face = TopoDS.Face_s(
                                        fexp.Current())
                                    modified = nurbs_op.Modified(
                                        analytic_face)
                                    # TopTools_ListIteratorOfListOfShape
                                    # doesn't exist in this OCP binding
                                    # (confirmed directly from Doug's own
                                    # ImportError) -- direct Python
                                    # iteration instead, matching how
                                    # CadQuery's own OCP-based code
                                    # treats sibling container types
                                    # (TopTools_IndexedMapOfShape) as
                                    # natively iterable, no explicit
                                    # iterator wrapper needed.
                                    for surrogate_shape in modified:
                                        surrogate_face = TopoDS.Face_s(
                                            surrogate_shape)
                                        face_pairs.append(
                                            (analytic_face, surrogate_face))
                                    fexp.Next()
                                # Session 91 continued (Doug's own
                                # undo-twice-then-succeeds discovery):
                                # fillet() builds its result from
                                # cached[1] (the surrogate), not the
                                # analytic shape -- meaning a filleted
                                # part's shape is ALREADY surrogate-
                                # derived from the moment the fillet
                                # runs, permanently, regardless of any
                                # fix downstream. fillet() needs this
                                # SAME mapping, but for edges -- same
                                # Modified() mechanism, same reasoning,
                                # different sub-shape type.
                                edge_pairs = []
                                eexp = TopExp_Explorer(
                                    analytic_shape, TopAbs_EDGE)
                                while eexp.More():
                                    analytic_edge = TopoDS.Edge_s(
                                        eexp.Current())
                                    modified = nurbs_op.Modified(
                                        analytic_edge)
                                    for surrogate_shape in modified:
                                        surrogate_edge = TopoDS.Edge_s(
                                            surrogate_shape)
                                        edge_pairs.append(
                                            (analytic_edge, surrogate_edge))
                                    eexp.Next()
                                self._face_prep_map[uid] = (
                                    analytic_shape, face_pairs, edge_pairs)
                                _stg["maps"] = _time.monotonic() - _tm
                            except Exception as fme:
                                if not getattr(self, "_facemap_warned",
                                              False):
                                    print(f"[draw_shape] face-map build "
                                         f"failed ({fme}) -- shell/fillet "
                                         f"will fall back to the surrogate "
                                         f"shape for this part")
                                    self._facemap_warned = True
                        except Exception as ce:
                            if not getattr(self, "_nurbs_warned", False):
                                print(f"[draw_shape] nurbs convert "
                                      f"failed (analytic-selection bug "
                                      f"may reappear on reloaded curved "
                                      f"faces): {ce}")
                                self._nurbs_warned = True
                    else:
                        # Doug's own report: a part built through
                        # several successive operations can qualify
                        # for the workaround at one point in its
                        # construction (some curved geometry present)
                        # and stop qualifying later (that geometry
                        # since removed or replaced, e.g. down to a
                        # plain box) -- with nothing here to say so,
                        # a STALE _face_prep_map[uid] entry from the
                        # earlier state survived indefinitely, and
                        # fillet()/shell() would trust it completely,
                        # matching picked edges/faces against geometry
                        # that had nothing to do with the current
                        # part. Confirmed directly: a diagnostic showed
                        # _needs_analytic_workaround flipping from True
                        # to False across two draw_shape calls for the
                        # SAME uid, with the stale map's own
                        # analytic_shape reporting zero edges at all.
                        # Clearing it the moment it's no longer needed
                        # is the actual fix -- not a mapping-logic
                        # problem, a cache-invalidation one.
                        self._face_prep_map.pop(uid, None)
                    _tm = _time.monotonic()
                    try:
                        from OCP.BRepMesh import BRepMesh_IncrementalMesh
                        BRepMesh_IncrementalMesh(
                            shape, _mesh_deviation(shape), False, 0.5,
                            True)
                    except Exception as me:
                        if not getattr(self, "_mesh_warned", False):
                            print(f"[draw_shape] pre-mesh failed: {me}")
                            self._mesh_warned = True
                    _stg["mesh"] = _time.monotonic() - _tm
                    self._display_prep_cache[uid] = (src_shape, shape)
                    if not _needs_wa:   # converted shapes are not shared
                        self._shared_prep_put(uid, src_shape, shape,
                                              accurate)
                _fc = self.face_colors.get(uid)
                if _fc is not None and not _fc[0].IsSame(shape):
                    del self.face_colors[uid]   # stale: part changed
                    _fc = None
                if _fc is not None and _fc[1]:
                    from OCP.AIS import AIS_ColoredShape
                    aisShape = AIS_ColoredShape(shape)
                else:
                    aisShape = AIS_Shape(shape)
                # Tag the AIS object with its OWN uid directly
                # (selection-sync fix). Reverse-lookup used to match
                # by SHAPE IDENTITY (ais.Shape().IsSame(...)) -- an
                # assumption that breaks the instant two parts share
                # an underlying TopoDS_Shape, which shared-instance
                # assemblies do routinely (Doug's large Diffy model:
                # many mirrored/duplicated parts). A direct owner tag
                # is unambiguous per AIS OBJECT (unique per
                # occurrence, even when the geometry isn't).
                # DEFENSIVE: SetOwner's C++ signature expects a
                # Handle(Standard_Transient); whether the OCP binding
                # accepts a plain Python str could not be verified in
                # this sandbox (OCP isn't installed here). Guarded so
                # a binding mismatch degrades to the OLD shape-scan
                # lookup (still correct for non-shared parts) instead
                # of crashing draw_shape for every part -- and prints
                # once so a failure is immediately visible rather
                # than silently falling back forever.
                try:
                    # Doug's terminal gave the exact answer: OCP's
                    # SetOwner wants a Standard_Transient handle, not
                    # a bare str. TCollection_HAsciiString is a real
                    # Transient subclass built for exactly this.
                    from OCP.TCollection import TCollection_HAsciiString
                    aisShape.SetOwner(TCollection_HAsciiString(uid))
                except Exception as oe:
                    if not getattr(self, "_setowner_warned", False):
                        print(f"[draw_shape] SetOwner(uid) failed "
                             f"({oe}) -- selection-sync falls back "
                             f"to the shape-identity scan, which is "
                             f"ambiguous for shared-instance parts")
                        self._setowner_warned = True
                self.ais_shape_dict[uid] = aisShape
                context.Display(aisShape, False)
                if color:
                    context.SetColor(aisShape, color, False)
                if transp > 0:
                    context.SetTransparency(aisShape, transp, False)
                if _fc is not None and _fc[1]:
                    # Custom colors AFTER the base color/transparency
                    # so context.SetColor cannot override them.
                    try:
                        from OCP.Quantity import (Quantity_Color as _QC,
                            Quantity_TypeOfColor as _QT)
                        for _f, (_r, _g, _b) in _fc[1]:
                            aisShape.SetCustomColor(
                                _f, _QC(_r, _g, _b,
                                        _QT.Quantity_TOC_RGB))
                    except Exception as fe:
                        print(f"[draw_shape] face colors failed: {fe}")
                # Black face boundary edges
                from OCP.Aspect import Aspect_TypeOfLine
                from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor
                drawer = aisShape.Attributes()
                drawer.SetFaceBoundaryDraw(True)
                black = Quantity_Color(0.0, 0.0, 0.0,
                    Quantity_TypeOfColor.Quantity_TOC_RGB)
                drawer.FaceBoundaryAspect().SetColor(black)
                drawer.FaceBoundaryAspect().SetWidth(1.0)
                drawer.FaceBoundaryAspect().SetTypeOfLine(
                    Aspect_TypeOfLine.Aspect_TOL_SOLID)
                # Session 145b: AIS_ColoredShape gives every custom-
                # colored face its OWN drawer, which does not inherit
                # the part's face-boundary setting -- colored faces lost
                # their black outline. Style each per-face drawer too.
                if _fc is not None and _fc[1]:
                    try:
                        for _f, _c in _fc[1]:
                            _cd = aisShape.CustomAspects(_f)
                            _cd.SetFaceBoundaryDraw(True)
                            _cd.FaceBoundaryAspect().SetColor(black)
                            _cd.FaceBoundaryAspect().SetWidth(1.0)
                            _cd.FaceBoundaryAspect().SetTypeOfLine(
                                Aspect_TypeOfLine.Aspect_TOL_SOLID)
                    except Exception as be:
                        print(f"[draw_shape] face-color boundary "
                              f"styling failed: {be}")
                context.Redisplay(aisShape, False)
            except Exception as e:
                print(f"draw_shape error for {uid}: {e}")
            # Session 100 (Doug: wants the elapsed time as an added
            # field on this same line, not only in an end-of-batch
            # summary -- _incremental_reconcile's own top-10 tally
            # only ever sees batches THAT function itself drives;
            # the initial load of a large file never goes through it
            # at all). Moved from mid-function (right after the
            # decision, before any of the actual expensive work) to
            # here, so the SAME line reports both the decision and
            # how long the whole call actually took -- printed once
            # the work is done, not when it started. _needs_wa stays
            # None on the cache-hit path (fast; never recomputed).
            _dt_shape = _time.monotonic() - _t0
            if _dt_shape > 0.5:
                _wa_str = ("off" if _gate_off else
                          "cached" if _needs_wa is None
                          else str(_needs_wa))
                print(f"[draw_shape] uid={uid!r} "
                     f"_needs_analytic_workaround={_wa_str} "
                     f"elapsed={_dt_shape:.2f}s")
                # Session 181: WHERE the time went (a fused anchor took
                # 19.5 s to draw). Stages that did not run are absent;
                # 'display' is everything after the mesh (AIS object,
                # Display, colours, Redisplay).
                try:
                    from OCP.TopExp import TopExp_Explorer as _TE
                    from OCP.TopAbs import TopAbs_FACE as _TF
                    _ex, _nf = _TE(shape, _TF), 0
                    while _ex.More():
                        _nf += 1
                        _ex.Next()
                except Exception:
                    _nf = -1
                _acc = sum(_stg.values())
                _stages = ", ".join(f"{k} {v:.2f}s"
                                    for k, v in _stg.items())
                print(f"[draw_shape]   stages: {_stages or 'cached'}; "
                     f"rest (display) {max(_dt_shape - _acc, 0.0):.2f}s; "
                     f"{_nf} faces after conversion")
        if update:
            self._viewer_update()

    def _shared_prep_key(self, uid):
        """The part definition (prototype label entry) uid refers to; it
        does not change when a component is moved. None if unknown."""
        info = dm.label_dict.get(uid)
        return info.get("ref_entry") if info else None

    def _shared_prep_get(self, uid, shape, accurate):
        out = self._shape_prep.get(self._shared_prep_key(uid), shape,
                                   accurate)
        self._shared_prep_warn()
        return out

    def _shared_prep_put(self, uid, src_shape, prepared, accurate):
        self._shape_prep.put(self._shared_prep_key(uid), src_shape,
                             prepared, accurate)
        self._shared_prep_warn()

    def _shared_prep_warn(self):
        err = self._shape_prep.pop_error()
        if err and not getattr(self, "_shared_warned", False):
            print(f"[cache] shared prepared shapes: {err} -- parts are "
                  f"prepared one by one instead")
            self._shared_warned = True

    def _prune_shape_prep_cache(self):
        """Forget shared shapes of part definitions that are gone."""
        self._shape_prep.prune(
            {i.get("ref_entry") for i in dm.label_dict.values()})

    def _viewer_update(self):
        """Refresh the viewer, and tally what it cost (_perf_report)."""
        import time as _time
        _t = _time.monotonic()
        self.canvas._display.Context.UpdateCurrentViewer()
        self.canvas.update()
        self._perf_updates += 1
        self._perf_update_s += _time.monotonic() - _t

    def _perf_reset(self):
        """Start a new viewer-update tally (call at the start of a batch)."""
        self._perf_updates = 0
        self._perf_update_s = 0.0
        self._shape_prep.reset_tally()

    def _perf_report(self, label):
        """Print, then reset, the viewer-update tally if it was notable."""
        n, s = self._perf_updates, self._perf_update_s
        self._perf_updates = 0
        self._perf_update_s = 0.0
        if n >= 5 or s >= 0.5:
            print(f"[perf] {label}: {n} viewer update(s) took {s:.2f}s")
        h, m, r = self._shape_prep.tally()
        self._shape_prep.reset_tally()
        if h + m >= 3 or r:
            print(f"[cache] {label}: {h} part(s) shown from a shared "
                  f"prepared shape (no copy, no mesh), {m} prepared from "
                  f"scratch, {r} not shareable")

    def erase_shape(self, uid, update=True, retain=False):
        """Erase the part (shape) with uid. update=False leaves the
        viewer refresh to the caller (loops refresh once at the end).

        retain=True (the tree's hide) only ERASES the display object and
        keeps it, with a stamp of what it was built from, so that
        draw_shape can show it again without rebuilding it. The default
        removes it, as before: every caller that is about to redraw the
        part from changed data wants that."""
        if uid in self.ais_shape_dict:
            context = self.canvas._display.Context
            aisShape = self.ais_shape_dict[uid]
            if retain:
                context.Erase(aisShape, update)
                self.ais_shape_dict.retained[uid] = (
                    aisShape, self._ais_stamp(uid))
                return
            self.ais_shape_dict.retained.pop(uid, None)
            # This did the job prior to PyOCC 7.6
            context.Remove(aisShape, update)
            # Added to get 'hide' working in PyOCC 7.6
            context.Erase(aisShape, update)

    def _ais_stamp(self, uid):
        """What the part's display object is built from (ais_retain)."""
        pd = dm.part_dict.get(uid)
        if pd is None:
            return None
        return ais_retain.make_stamp(
            pd.get("shape"), pd.get("color"),
            self.transparency_dict.get(uid, 0.0),
            self.face_colors.get(uid))

    def _reshow_retained(self, uid, context):
        """Show uid again from the display object kept when it was
        hidden. True if that worked; False means draw_shape must build
        the part as usual (which also removes the old object)."""
        rec = self.ais_shape_dict.retained.pop(uid, None)
        if rec is None:
            return False
        status = None
        try:
            status = context.DisplayStatus(rec[0])
        except Exception as e1:
            try:
                status = rec[0].DisplayStatus()
            except Exception:
                if not getattr(self, "_status_warned", False):
                    print(f"[reshow] cannot read an object's display "
                         f"status ({e1}) -- hidden parts are rebuilt "
                         f"when shown, as before")
                    self._status_warned = True
        ok, _why = ais_retain.can_reuse(
            rec, self.ais_shape_dict.get(uid), self._ais_stamp(uid),
            status, self.accurate_picking, uid in self._prep_gate)
        if not ok:
            return False
        try:
            context.Display(rec[0], False)
        except Exception as e:
            print(f"[reshow] Display failed for {uid}: {e}")
            return False
        self._reuse_count += 1
        return True

    def setAccuratePicking(self, on):
        """Utility > Accurate Picking toggled (2026-12-17). Affects
        parts drawn from now on; Refine Picking handles the ones shown."""
        self.accurate_picking = bool(on)
        if on:
            msg = ("Accurate picking ON for parts drawn from now on. "
                   "Use Utility > Refine Picking to convert the parts "
                   "already shown.")
        else:
            msg = ("Accurate picking OFF: parts drawn from now on skip "
                   "the cylinder-pick workaround (faster; curved faces "
                   "may mis-pick). Utility > Refine Picking converts "
                   "the visible parts later.")
        self.statusBar().showMessage(msg, 12000)

    def refinePicking(self):
        """Utility > Refine Picking of Visible Parts: re-prepare every
        visible part that was drawn with accurate picking off, this time
        with the pick workaround. Hidden parts are left alone."""
        import time as _time
        todo = [u for u in dm.part_dict
                if u not in self.hide_list and u not in self._prep_gate]
        if not todo:
            self.statusBar().showMessage(
                "Nothing to refine: every visible part is already "
                "prepared for accurate picking.", 6000)
            return
        _t0 = _time.monotonic()
        self._perf_reset()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for i, uid in enumerate(todo, 1):
                self.draw_shape(uid, update=False, accurate=True)
                if len(todo) > 50 and i % 25 == 0:
                    print(f"[refine] {i}/{len(todo)} parts, "
                         f"{_time.monotonic() - _t0:.0f}s")
            self._viewer_update()
        finally:
            QApplication.restoreOverrideCursor()
        n_conv = sum(1 for u in todo if self._prep_gate.get(u))
        dt = _time.monotonic() - _t0
        print(f"[perf] refine: {len(todo)} part(s) in {dt:.1f}s, "
             f"{n_conv} needed the pick workaround")
        self._perf_report("refine")
        self.statusBar().showMessage(
            f"Refined {len(todo)} part(s) in {dt:.0f} s; "
            f"{n_conv} needed the pick workaround.", 10000)

    #############################################
    #
    # 3D Measure functions...
    #
    #############################################

    def launchCalc(self):
        """Launch Calculator"""
        if not self.calculator:
            self.calculator = rpnCalculator.Calculator(self)
            self.calculator.show()

    def setUnits(self, units):
        """Set units of linear distance (Default is 'mm')"""
        if units in self._unitDict.keys():
            self.units = units
            self.unitscale = self._unitDict[self.units]
            self.unitsButton.setText("Units: %s " % self.units)
            for _a in self.unitsGroup.actions():
                _a.setChecked(_a.data() == self.units)

    def _clear_pick_highlight(self):
        """Clear the OCCT selection highlight (Session 74, Doug's
        report: a measured/rejected edge or geom line stayed visibly
        highlighted until the NEXT click). Same pattern already used
        by _highlight_viewport. Called when a measurement tool
        restarts itself (chaining to the next pick) so the OLD
        pick's highlight doesn't linger and read as ambiguous state."""
        try:
            context = self.canvas._display.Context
            context.ClearSelected(False)
            context.UpdateCurrentViewer()
        except Exception:
            pass

    # ---- Hover-preview marker mechanism, ported from m2d.py's
    # identically-behaving _preview_start/_preview_stop/_preview_move
    # (Session 74, Doug: 'Ang' should give the same yellow-square
    # anticipatory hover feedback the parallel-construction-line
    # tool already gives while shopping for a straight element).
    # mainwindow has no live reference to the a2d/M2D instance
    # (confirmed earlier this session), so this is a genuine port,
    # not a wrapper -- self.win.canvas -> self.canvas, self.display
    # -> self.canvas._display (confirmed identical: kodacad.py
    # constructs M2D(win, display) where display IS win.canvas._display).
    # Deliberately a FAITHFUL, full port (multi-shape/style support
    # included) rather than a stripped-down one-off, since Rad's
    # circle marker (a separately flagged, still-open follow-up from
    # earlier this session) needs the identical machinery -- both
    # measurement tools are wired to it in this same pass.

    # ---- Open-profile markers (Session 179, Doug's note #7) --------
    def show_open_ends(self, wp):
        """Mark, in red, the unconnected ends of an open profile on wp
        (found by WorkPlane._chain_profile_loops when a Pull/Mill
        fails with an open chain). Cleared by clear_open_ends()."""
        self.clear_open_ends()
        pts = list(getattr(wp, "open_ends", []) or [])
        if not pts:
            return
        try:
            from OCP.AIS import AIS_Point
            from OCP.Geom import Geom_CartesianPoint
            from OCP.Quantity import (Quantity_Color,
                                      Quantity_TypeOfColor)
            from OCP.Prs3d import Prs3d_PointAspect
            from OCP.Aspect import Aspect_TypeOfMarker
            ctx = self.canvas.context
            red = Quantity_Color(
                1.0, 0.0, 0.0, Quantity_TypeOfColor.Quantity_TOC_RGB)
            made = []
            for p in pts:
                ais = AIS_Point(Geom_CartesianPoint(p))
                drawer = ais.Attributes()
                drawer.SetPointAspect(Prs3d_PointAspect(
                    Aspect_TypeOfMarker.Aspect_TOM_O_X, red, 5.0))
                ais.SetAttributes(drawer)
                ctx.Display(ais, False)
                self.canvas._display.add_never_pick(ais)
                made.append(ais)
            self._open_end_markers = made
            ctx.UpdateCurrentViewer()
        except Exception as e:
            print(f"[open-ends] markers failed: {e}")

    def clear_open_ends(self):
        made = getattr(self, "_open_end_markers", None) or []
        self._open_end_markers = []
        if not made:
            return
        try:
            ctx = self.canvas.context
            for ais in made:
                try:
                    ctx.Erase(ais, False)
                    self.canvas._display.remove_never_pick(ais)
                except Exception:
                    pass
            ctx.UpdateCurrentViewer()
        except Exception as e:
            print(f"[open-ends] clear failed: {e}")

    def _uvpnt(self, wp, u, v):
        return gp_Pnt(u, v, 0).Transformed(wp.Trsf)

    def _pick_marker(self, wp, pt):
        """The catch-square glyph at an arbitrary wp point -- shown
        while awaiting an entity pick, on the candidate, at the
        exact point the click would resolve to."""
        try:
            from snap_engine import SNAP_PIXELS
            half = abs(self.canvas.view.Convert(SNAP_PIXELS)) * 0.5
            from OCP.BRep import BRep_Builder
            from OCP.TopoDS import TopoDS_Compound
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
            builder = BRep_Builder()
            comp = TopoDS_Compound()
            builder.MakeCompound(comp)
            u, v = pt
            corners = [(u - half, v - half), (u + half, v - half),
                       (u + half, v + half), (u - half, v + half)]
            for i in range(4):
                g1 = self._uvpnt(wp, *corners[i])
                g2 = self._uvpnt(wp, *corners[(i + 1) % 4])
                builder.Add(comp,
                            BRepBuilderAPI_MakeEdge(g1, g2).Edge())
            return comp
        except Exception:
            return None

    def _marker_straight_meas(self, wp, uv):
        """Marker on the nearest straight element (cline/cseg/geom
        line), for Ang's hover feedback."""
        coef = self._nearest_straight(wp, uv, self._snap_tol_meas())
        if coef is None:
            return None
        try:
            import workplane as wpm
            p = wpm.proj_pt_on_line(coef, uv)
        except Exception:
            return None
        mk = self._pick_marker(wp, p)
        return (mk, "geom") if mk is not None else None

    def _marker_circle_meas(self, wp, uv):
        """Marker on the nearest circle/arc element, for Rad's hover
        feedback (closes the follow-up flagged earlier this session:
        ccirc/carc measurement was confirmed correct, only missing
        this visual confirmation)."""
        import math as _m
        circ = self._nearest_circle_ent(wp, uv, self._snap_tol_meas())
        if circ is None:
            return None
        pc, r = circ
        dc = _m.hypot(uv[0] - pc[0], uv[1] - pc[1])
        if dc < 1.0e-9:
            return None
        p = (pc[0] + (uv[0] - pc[0]) * r / dc,
             pc[1] + (uv[1] - pc[1]) * r / dc)
        mk = self._pick_marker(wp, p)
        return (mk, "geom") if mk is not None else None

    def _snap_tol_meas(self):
        try:
            from snap_engine import SNAP_PIXELS
            return abs(self.canvas.view.Convert(SNAP_PIXELS))
        except Exception:
            return 1.0

    def _preview_start_meas(self, owner_cb, builder, style="geom"):
        self._preview_stop_meas()  # single registration, always
        self._prevm_owner = owner_cb
        self._prevm_builder = builder
        self._prevm_style = style
        self._prevm_ais_list = []
        try:
            self.canvas.register_move_callback(self._preview_move_meas)
        except Exception:
            pass

    def _preview_stop_meas(self):
        try:
            self.canvas.unregister_move_callback(self._preview_move_meas)
        except Exception:
            pass
        try:
            self._preview_erase_shapes_meas()
            self.canvas._display.Context.UpdateCurrentViewer()
        except Exception:
            pass
        self._prevm_owner = None
        self._prevm_builder = None

    def _preview_erase_shapes_meas(self):
        context = self.canvas._display.Context
        for ais, _style in getattr(self, "_prevm_ais_list", []):
            try:
                context.Erase(ais, False)
            except Exception:
                pass
            try:
                self.canvas._display.remove_never_pick(ais)
            except Exception:
                pass
        self._prevm_ais_list = []

    def _preview_move_meas(self, x, y):
        try:
            if (getattr(self, "_prevm_builder", None) is None
                    or self.registeredCallback is None):
                self._preview_stop_meas()
                return
            if self.registeredCallback != getattr(
                    self, "_prevm_owner", None):
                self._preview_stop_meas()
                return
            # Session 164: a HIDDEN workplane's circles/lines must not
            # capture picks (Doug: Rad kept reading wp3's hidden r=100
            # circle instead of the part's r=20 edge).
            wp = (None if self.activeWpUID in self.hide_list
                  else self.activeWp)
            if wp is None:
                return
            from snap_engine import screen_to_uv
            uv = screen_to_uv(self.canvas.view, x, y, wp.gpPlane)
            if uv is None:
                return
            result = self._prevm_builder(wp, uv)
            default_style = getattr(self, "_prevm_style", "geom")
            if result is None:
                pairs = []
            elif isinstance(result, list):
                pairs = [p for p in result if p and p[0] is not None]
            elif isinstance(result, tuple):
                pairs = [] if result[0] is None else [result]
            else:
                pairs = [(result, default_style)]
            context = self.canvas._display.Context
            cur = getattr(self, "_prevm_ais_list", [])
            cur_styles = [s for (_a, s) in cur]
            new_styles = [s for (_s, s) in pairs]
            if not pairs:
                if cur:
                    self._preview_erase_shapes_meas()
                    context.UpdateCurrentViewer()
                return
            if cur_styles == new_styles:
                for (ais, _s), (shape, _s2) in zip(cur, pairs):
                    ais.SetShape(shape)
                    context.Redisplay(ais, False)
            else:
                self._preview_erase_shapes_meas()
                from OCP.AIS import AIS_Shape
                from OCP.Quantity import (Quantity_Color,
                                          Quantity_TypeOfColor)
                new_list = []
                for shape, style in pairs:
                    ais = AIS_Shape(shape)
                    context.Display(ais, False)
                    try:
                        self.canvas._display.add_never_pick(ais)
                    except Exception:
                        pass
                    try:
                        context.SetColor(
                            ais,
                            Quantity_Color(
                                1.0, 1.0, 0.0,
                                Quantity_TypeOfColor.Quantity_TOC_RGB),
                            False)
                        context.Deactivate(ais)
                    except Exception:
                        pass
                    new_list.append((ais, style))
                self._prevm_ais_list = new_list
            context.UpdateCurrentViewer()
        except Exception as e:
            if not getattr(self, "_prevm_warned", False):
                print(f"[preview] disabled after error: {e}")
                self._prevm_warned = True
            self._preview_stop_meas()

    def distPtPt(self):
        """Measure distance between 2 selectable points on model or workplane"""
        if len(self.ptStack) == 2:
            p2 = self.ptStack.pop()
            p1 = self.ptStack.pop()
            vec = gp_Vec(p1, p2)
            dist = vec.Magnitude()
            dist = dist / self.unitscale
            self.calculator.putx(dist)
            self._clear_pick_highlight()
            self.distPtPt()
        else:
            self.registerCallback(self.distPtPtC)
            # How to enable selecting intersection points on WP?
            self.canvas._display.SetSelectionModeVertex()
            statusText = "Select 2 points to measure distance."
            self.statusBar().showMessage(statusText)

    def distPtPtC(self, shapeList, *args):
        """Callback (collector) for distPtPt.

        Session 63 (answering the old comment in distPtPt itself --
        'How to enable selecting intersection points on WP?'):
        ENGINE INPUT FIRST -- a catch on the active workplane
        (intersection/endpoint, or Ctrl+Shift center/midpoint)
        becomes a measurable world point via uv_to_world; the 3D
        VERTEX pick remains as fallback for measuring between part
        vertices. Both yield world gp_Pnts, so a wp catch and a 3D
        vertex can be measured AGAINST EACH OTHER. No catch and no
        vertex -> the click is declined with a hint, never a
        traceback."""
        pt = None
        # 1. Engine path: catch on the active workplane
        try:
            click_xy = args[1] if len(args) > 1 else None
            wp = self.activeWp
            if (click_xy is not None and click_xy[0] is not None
                    and wp is not None):
                from snap_engine import (screen_to_uv, find_snap,
                                         uv_to_world, SNAP_PIXELS,
                                         current_snap_mode)
                uv = screen_to_uv(self.canvas.view, click_xy[0],
                                  click_xy[1], wp.gpPlane)
                if uv is not None:
                    try:
                        tol = abs(self.canvas.view.Convert(SNAP_PIXELS))
                    except Exception:
                        tol = 1.0
                    hidden = self.activeWpUID in self.hide_list
                    snap = find_snap(wp, uv, tol, current_snap_mode(),
                                     hidden=hidden)
                    if snap is not None:
                        pt = uv_to_world(wp.gpPlane, snap[1][0],
                                         snap[1][1])
        except Exception as se:
            print(f"[distPtPt] engine path failed: {se}")
        # 2. Fallback: a genuine 3D vertex pick
        if pt is None:
            for shape in shapeList:
                if shape is None:
                    continue
                try:
                    vrtx = TopoDS.Vertex_s(shape)
                    pt = BRep_Tool.Pnt_s(vrtx)
                    break
                except Exception:
                    continue
        if pt is None:
            self.statusBar().showMessage(
                "No catch or vertex there -- click a workplane catch "
                "or a part vertex.", 3000)
            return
        self.ptStack.append(pt)
        if len(self.ptStack) == 1:
            self.statusBar().showMessage(
                "Point 1 set. Select the second point.")
        if len(self.ptStack) == 2:
            self.distPtPt()

    def edgeLen(self):
        """Measure length of a part edge or geometry profile line"""
        if self.edgeStack:
            edge = self.edgeStack.pop()
            edgelen = CPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(edge))
            edgelen = edgelen / self.unitscale
            self.calculator.putx(edgelen)
            self._clear_pick_highlight()
            self.edgeLen()
        else:
            self.registerCallback(self.edgeLenC)
            self.canvas._display.SetSelectionModeEdge()
            statusText = "Pick an edge to measure."
            self.statusBar().showMessage(statusText)

    def edgeLenC(self, shapeList, *args):
        """Callback (collector) for edgeLen"""
        logger.debug("Edges selected: %s", shapeList)
        logger.debug("args: %s", args)  # args = x, y mouse coords
        for shape in shapeList:
            edge = TopoDS.Edge_s(shape)
            self.edgeStack.append(edge)
        if self.edgeStack:
            self.edgeLen()

    def radMeas(self):
        """Session 74: measure radius of a 2D construction/geometry
        circle or arc, or a 3D circular/arcuate edge."""
        if self.radStack:
            radius = self.radStack.pop()
            self.calculator.putx(radius)
            self._clear_pick_highlight()
            self.radMeas()
        else:
            self.registerCallback(self.radMeasC)
            self.canvas._display.SetSelectionModeEdge()
            self._preview_start_meas(self.radMeasC,
                                     self._marker_circle_meas,
                                     style="geom")
            self.statusBar().showMessage(
                "Pick a circle, arc, or circular edge to measure.")

    def radMeasC(self, shapeList, *args):
        """Callback (collector) for radMeas.

        Engine path first (a 2D ccirc/carc/geometry circle on the
        active workplane -- radius is stored directly in the
        workplane's own data, no geometric computation needed); 3D
        circular/arcuate edge as fallback, via BRepAdaptor_Curve
        (GeomAbs_Circle covers both full circles and arcs -- an arc
        is just a circle curve with FirstParameter/LastParameter
        bounding the arc portion)."""
        radius = None
        # 1. Engine path: 2D circle/arc on the active workplane
        try:
            click_xy = args[1] if len(args) > 1 else None
            # Session 164: a HIDDEN workplane's circles/lines must not
            # capture picks (Doug: Rad kept reading wp3's hidden r=100
            # circle instead of the part's r=20 edge).
            wp = (None if self.activeWpUID in self.hide_list
                  else self.activeWp)
            if (click_xy is not None and click_xy[0] is not None
                    and wp is not None):
                from snap_engine import screen_to_uv, SNAP_PIXELS
                uv = screen_to_uv(self.canvas.view, click_xy[0],
                                  click_xy[1], wp.gpPlane)
                if uv is not None:
                    try:
                        tol = abs(self.canvas.view.Convert(SNAP_PIXELS))
                    except Exception:
                        tol = 1.0
                    circ = self._nearest_circle_ent(wp, uv, tol)
                    if circ is not None:
                        radius = circ[1] / self.unitscale
        except Exception as se:
            print(f"[radMeas] engine path failed: {se}")
        # 2. Fallback: a genuine 3D circular/arcuate edge
        if radius is None:
            for shape in shapeList:
                if shape is None:
                    continue
                try:
                    edge = TopoDS.Edge_s(shape)
                    curve = BRepAdaptor_Curve(edge)
                    if curve.GetType() == GeomAbs_CurveType.GeomAbs_Circle:
                        radius = curve.Circle().Radius() / self.unitscale
                        break
                    # Doug's report + this codebase's own comment
                    # confirm rod-family (cylinder-dominant) parts
                    # get NurbsConverted for DISPLAY (Session 60/61's
                    # analytic-pick workaround) -- picked edges then
                    # come from that converted copy, whose circular
                    # edges are GeomAbs_BSplineCurve, not
                    # GeomAbs_Circle, even though they're genuinely
                    # circular. Rather than resolve back to the
                    # original analytic shape (a real correspondence
                    # problem, deliberately not attempted -- same
                    # call made for fillet's ownership check earlier
                    # this project), sample points along the curve
                    # and verify circularity directly -- works
                    # whether the cause is NurbsConvert OR a curve
                    # that was natively B-spline-represented in the
                    # source file to begin with, without needing to
                    # know which.
                    n_samples = 7
                    f0, f1 = curve.FirstParameter(), curve.LastParameter()
                    pts = [curve.Value(f0 + (f1 - f0) * i
                                       / (n_samples - 1))
                          for i in range(n_samples)]
                    fit = self._circumcenter_3d(pts[0], pts[2], pts[4])
                    if fit is not None:
                        center_xyz, fit_r = fit
                        import math as _m
                        max_dev = 0.0
                        for p in pts:
                            d = _m.sqrt(
                                (p.X() - center_xyz[0]) ** 2
                                + (p.Y() - center_xyz[1]) ** 2
                                + (p.Z() - center_xyz[2]) ** 2)
                            max_dev = max(max_dev, abs(d - fit_r))
                        if fit_r > 1.0e-9 and max_dev / fit_r < 1.0e-4:
                            radius = fit_r / self.unitscale
                            break
                except Exception:
                    continue
        if radius is None:
            self._clear_pick_highlight()
            self.statusBar().showMessage(
                "No circle/arc there -- click a workplane circle/arc "
                "or a circular part edge.", 3000)
            return
        self.radStack.append(radius)
        self.radMeas()

    def _circumcenter_3d(self, p1, p2, p3):
        """3D circumcenter/radius of the circle through 3 points, as
        (center_xyz, radius) or None if collinear/degenerate.
        Standard vector formula, computed with plain floats from
        .X()/.Y()/.Z() extraction -- no gp_Vec/gp_Dir method calls,
        same discipline as angMeas's cross-product fix (avoids
        relying on an OCP constructor/method signature this sandbox
        has no live install to verify)."""
        ax, ay, az = p1.X(), p1.Y(), p1.Z()
        bx, by, bz = p2.X(), p2.Y(), p2.Z()
        cx, cy, cz = p3.X(), p3.Y(), p3.Z()
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        # w = u x v (perpendicular to the triangle's plane)
        wx = uy * vz - uz * vy
        wy = uz * vx - ux * vz
        wz = ux * vy - uy * vx
        w2 = wx * wx + wy * wy + wz * wz
        if w2 < 1.0e-20:
            return None  # collinear -- no well-defined circle
        u2 = ux * ux + uy * uy + uz * uz
        v2 = vx * vx + vy * vy + vz * vz
        # t = w x (v2*u - u2*v), scaled by 1/(2*w2) -- VERIFIED
        # numerically (not just derived) against a hand test case
        # before shipping: the OTHER cross-product order (X x w)
        # gives a WRONG, non-equidistant result. Cross products
        # anti-commute; getting the order backwards is an easy,
        # silent way to be wrong by exactly a sign.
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

    def _nearest_circle_ent(self, wp, uv, tol):
        """Nearest CIRCLE element (ccirc, carc, geometry circle) as
        (center, radius), or None. Ported from m2d.py's identically-
        named method (Session 74) -- mainwindow has no live reference
        to the a2d toolset instance, so this follows distPtPt's own
        precedent of reimplementing what's needed locally rather
        than reaching across modules."""
        import math as _m
        best = [None, None]

        def consider(circ, d):
            if d <= tol and (best[1] is None or d < best[1]):
                best[0] = circ
                best[1] = d

        for (pc, r) in wp.ccircs:
            consider((pc, r),
                     abs(_m.hypot(uv[0] - pc[0], uv[1] - pc[1]) - r))
        try:
            from snap_engine import _on_arc
            for (pc, r, a0, a1) in wp.carcs:
                dc = _m.hypot(uv[0] - pc[0], uv[1] - pc[1])
                if dc < 1.0e-9:
                    continue
                onp = (pc[0] + (uv[0] - pc[0]) * r / dc,
                       pc[1] + (uv[1] - pc[1]) * r / dc)
                if _on_arc(onp, pc, a0, a1):
                    consider((pc, r), abs(dc - r))
        except Exception:
            pass
        try:
            from snap_engine import _geom_circles_uv
            for (pc, r) in _geom_circles_uv(wp):
                consider((pc, r),
                         abs(_m.hypot(uv[0] - pc[0],
                                      uv[1] - pc[1]) - r))
        except Exception:
            pass
        return best[0]

    def _nearest_straight(self, wp, uv, tol):
        """Nearest STRAIGHT element (cline, cseg, or geometry line)
        as (a, b, c) coefficients, or None. Ported from m2d.py's
        identically-named method (Session 74), same reasoning as
        _nearest_circle_ent above."""
        import math as _m
        import workplane as wpm
        best = [None, None]

        def consider(coef, d):
            if d <= tol and (best[1] is None or d < best[1]):
                best[0] = coef
                best[1] = d

        for cl in wp.clines:
            a, b, c = cl
            den = _m.hypot(a, b)
            if den > 1.0e-12:
                consider(cl, abs(a * uv[0] + b * uv[1] + c) / den)
        segs = [(s[0], s[1]) for s in wp.csegs]
        try:
            from snap_engine import _geom_segments_uv
            segs += _geom_segments_uv(wp)
        except Exception:
            pass
        for (p1, p2) in segs:
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            l2 = dx * dx + dy * dy
            if l2 < 1.0e-18:
                continue
            t = ((uv[0] - p1[0]) * dx + (uv[1] - p1[1]) * dy) / l2
            t = max(0.0, min(1.0, t))
            d = _m.hypot(uv[0] - (p1[0] + t * dx),
                         uv[1] - (p1[1] + t * dy))
            try:
                consider(wpm.cnvrt_2pts_to_coef(p1, p2), d)
            except Exception:
                pass
        return best[0]

    def angMeas(self):
        """Session 74: measure the angle between 2 coplanar
        construction/geometry lines on a workplane, or between 2
        coplanar straight 3D edges. Positive = CCW from the first
        pick to the second (2D: viewed from the workplane's +W,
        i.e. its 'front face', standard UV-space convention -- fully
        signed. 3D: see angMeasC's docstring for a real, deliberate
        scope limit on signing)."""
        if len(self.angStack) == 2:
            kind2, d2 = self.angStack.pop()
            kind1, d1 = self.angStack.pop()
            import math as _m
            if kind1 == "2d":
                coef1, uv1 = d1
                coef2, uv2 = d2
                import workplane as wpm
                ipt = wpm.intersection(coef1, coef2)
                if ipt is None:
                    # Parallel lines -- no intersection, angle
                    # undefined; report 0 rather than crash.
                    ang_deg = 0.0
                else:
                    dx1, dy1 = uv1[0] - ipt[0], uv1[1] - ipt[1]
                    dx2, dy2 = uv2[0] - ipt[0], uv2[1] - ipt[1]
                    mag1 = _m.hypot(dx1, dy1)
                    mag2 = _m.hypot(dx2, dy2)
                    if mag1 > 1.0e-9 and mag2 > 1.0e-9:
                        dx1, dy1 = dx1 / mag1, dy1 / mag1
                        dx2, dy2 = dx2 / mag2, dy2 / mag2
                        cross = dx1 * dy2 - dy1 * dx2
                        dot = dx1 * dx2 + dy1 * dy2
                        ang_deg = _m.degrees(_m.atan2(cross, dot))
                    else:
                        # Clicked essentially AT the intersection --
                        # no meaningful direction to measure from.
                        ang_deg = 0.0
            else:
                # d1/d2 are gp_Dir. Computed via raw component
                # extraction (.X()/.Y()/.Z(), unambiguous on any
                # gp_Dir) rather than gp_Vec(gp_Dir)'s constructor
                # overload, which this sandbox has no live OCP
                # install to verify -- plain-float math sidesteps
                # the uncertainty entirely, same approach the 2D
                # branch above already uses. gp_Dir.Crossed() itself
                # is avoided too: it returns ANOTHER gp_Dir, always
                # re-normalized to unit length by OCCT, which would
                # make the magnitude always exactly 1.0 regardless
                # of the true angle (caught before shipping).
                x1, y1, z1 = d1.X(), d1.Y(), d1.Z()
                x2, y2, z2 = d2.X(), d2.Y(), d2.Z()
                cx = y1 * z2 - z1 * y2
                cy = z1 * x2 - x1 * z2
                cz = x1 * y2 - y1 * x2
                cross_mag = _m.sqrt(cx * cx + cy * cy + cz * cz)
                dot = x1 * x2 + y1 * y2 + z1 * z2
                ang_deg = _m.degrees(_m.atan2(cross_mag, dot))
            self.calculator.putx(ang_deg)
            self._clear_pick_highlight()
            self.angMeas()
        else:
            self.registerCallback(self.angMeasC)
            self.canvas._display.SetSelectionModeEdge()
            self._preview_start_meas(self.angMeasC,
                                     self._marker_straight_meas,
                                     style="geom")
            n = len(self.angStack)
            if n == 0:
                self.statusBar().showMessage(
                    "Pick the FIRST line/edge (angle measured from "
                    "this one, CCW positive).")
            else:
                self.statusBar().showMessage(
                    "Pick the SECOND line/edge, of the SAME kind "
                    "as the first (both on a workplane, or both 3D "
                    "part edges).")

    def angMeasC(self, shapeList, *args):
        """Callback (collector) for angMeas.

        Engine path first: a 2D straight cline/cseg/geometry line on
        the active workplane, via _nearest_straight -- direction
        taken as the canonical (-b, a) from its (a, b, c)
        coefficients (a pure infinite construction line has no
        inherent 2-point direction to draw from; a cseg/geometry
        line's direction would ideally follow its own start->end
        order, but _nearest_straight only returns coefficients, so
        the canonical convention applies uniformly for v1). 3D
        fallback: a genuine straight edge (GeomAbs_Line only --
        curved edges are declined with a clear message, since 'angle
        between 2 lines' isn't well-defined for a curve).

        SCOPE NOTE on 3D signing (deliberate, not an oversight): the
        spec's 'w.r.t. the outward face of the part' sign reference
        requires knowing which face the edges border and which way
        THAT face points -- real topology-walking (TopExp ancestor
        maps + surface normal evaluation) that Session 74 is NOT
        attempting blind, matching Doug's own stated preference for
        lean v1 scope (he deferred face-to-face angle measurement
        for the identical reason). angMeas() above reports the
        UNSIGNED magnitude (0-180 deg) for the 3D case as a result --
        correct and meaningful, just not signed. Flagged here plainly
        so it's a known, named scope line, not a silent gap."""
        entity = None
        kind = None
        # 1. Engine path: 2D straight line on the active workplane
        try:
            click_xy = args[1] if len(args) > 1 else None
            # Session 164: a HIDDEN workplane's circles/lines must not
            # capture picks (Doug: Rad kept reading wp3's hidden r=100
            # circle instead of the part's r=20 edge).
            wp = (None if self.activeWpUID in self.hide_list
                  else self.activeWp)
            if (click_xy is not None and click_xy[0] is not None
                    and wp is not None):
                from snap_engine import screen_to_uv, SNAP_PIXELS
                uv = screen_to_uv(self.canvas.view, click_xy[0],
                                  click_xy[1], wp.gpPlane)
                if uv is not None:
                    try:
                        tol = abs(self.canvas.view.Convert(SNAP_PIXELS))
                    except Exception:
                        tol = 1.0
                    coef = self._nearest_straight(wp, uv, tol)
                    if coef is not None:
                        # Store the coefficients AND the click PROJECTED
                        # onto the true line -- not the raw click uv.
                        # Doug's report ('measurement is based on
                        # cursor position instead of the actual
                        # lines'): a real click is essentially never
                        # pixel-perfect ON the line -- it lands a few
                        # pixels to one side. Using that raw, slightly
                        # off-axis point as the direction reference
                        # (relative to the intersection) rotates the
                        # computed direction by a real, sometimes
                        # significant amount -- worse the CLOSER the
                        # click is to the intersection, since the same
                        # perpendicular miss produces a larger angular
                        # error at a shorter radius. Projecting onto
                        # the line first (same proj_pt_on_line the
                        # hover marker itself already uses) guarantees
                        # the stored reference point is always exactly
                        # ON the true line, while still preserving
                        # which SIDE of the intersection was clicked
                        # (needed for the sign) -- eliminating the
                        # error at its source rather than living with
                        # it.
                        import workplane as wpm
                        try:
                            proj_uv = wpm.proj_pt_on_line(coef, uv)
                        except Exception:
                            proj_uv = uv
                        entity = (coef, proj_uv)
                        kind = "2d"
        except Exception as se:
            print(f"[angMeas] engine path failed: {se}")
        # 2. Fallback: a genuine straight 3D edge
        if entity is None:
            for shape in shapeList:
                if shape is None:
                    continue
                try:
                    edge = TopoDS.Edge_s(shape)
                    curve = BRepAdaptor_Curve(edge)
                    if curve.GetType() != GeomAbs_CurveType.GeomAbs_Line:
                        self._clear_pick_highlight()
                        self.statusBar().showMessage(
                            "That edge is curved -- angle measurement "
                            "needs a straight edge.", 3000)
                        return
                    entity = curve.Line().Direction()
                    kind = "3d"
                    break
                except Exception:
                    continue
        if entity is None:
            self._clear_pick_highlight()
            self.statusBar().showMessage(
                "No line there -- click a workplane construction/"
                "geometry line or a straight part edge.", 3000)
            return
        # Reject mixing 2D workplane picks with 3D edge picks --
        # Doug's spec is 'on a workplane OR 3D edges', not mixed.
        if self.angStack and self.angStack[0][0] != kind:
            self._clear_pick_highlight()
            self.statusBar().showMessage(
                "Both picks must be the same kind -- either two "
                "workplane lines, or two 3D part edges, not a mix.",
                4000)
            return
        self.angStack.append((kind, entity))
        # CONFIRMED BUG (Session 74, decisive from Doug's diagnostic:
        # angStack len=0 on every call, including back-to-back picks
        # in one sequence). Calling angMeas() unconditionally here --
        # even after just the FIRST pick, when the stack isn't yet
        # complete -- re-enters angMeas()'s else-branch, which calls
        # registerCallback() again; since a callback is already
        # registered, THAT calls clearCallback(), which calls
        # clearAllStacks(), wiping angStack right back to empty --
        # undoing the .append() one line above, every single time.
        # distPtPtC never hit this: it only calls distPtPt() again
        # when the stack actually REACHES 2 (completion), showing a
        # plain progress message in between instead. radMeasC never
        # hit it either, structurally -- a single-pick tool's append
        # and completion happen in the same instant, leaving no
        # incomplete intermediate state for the bug to live in.
        # Matching distPtPtC's proven structure exactly.
        if len(self.angStack) == 1:
            self.statusBar().showMessage(
                "First line/edge set. Select the second (same kind "
                "as the first).")
        if len(self.angStack) == 2:
            self.angMeas()
