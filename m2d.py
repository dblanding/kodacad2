#!/usr/bin/env python
#
# Copyright 2020 Doug Blanding (dblanding@gmail.com)
#
# This file is part of kodacad2.
# Licensed under the GNU General Public License v3 -- see LICENSE.
#


from OCP.BRep import BRep_Tool
from OCP.TopoDS import TopoDS, TopoDS_Vertex


import math as _math


def collinear_direction(uvs, rel_tol=1.0e-4, abs_tol=1.0e-6):
    """Do these 2D sample points lie along one straight line?

    Returns (unit_dir, (mean_u, mean_v)) if so, else None (also None
    when all points coincide). Pure Python. Principal-axis fit: the
    max perpendicular deviation from the fitted line must be within
    max(abs_tol, extent * rel_tol), extent being the spread ALONG the
    line. Unlike an end-to-end chord test this works for a CLOSED edge
    (a circle seen edge-on, whose first and last samples coincide).
    Session 135."""
    n = len(uvs)
    if n < 2:
        return None
    mu = sum(p[0] for p in uvs) / n
    mv = sum(p[1] for p in uvs) / n
    suu = svv = suv = 0.0
    for (u, v) in uvs:
        du, dv = u - mu, v - mv
        suu += du * du
        svv += dv * dv
        suv += du * dv
    theta = 0.5 * _math.atan2(2.0 * suv, suu - svv)
    d = (_math.cos(theta), _math.sin(theta))
    ts = []
    dev = 0.0
    for (u, v) in uvs:
        du, dv = u - mu, v - mv
        ts.append(du * d[0] + dv * d[1])
        dev = max(dev, abs(-du * d[1] + dv * d[0]))
    extent = max(ts) - min(ts)
    if extent < 1.0e-9:
        return None
    if dev <= max(abs_tol, extent * rel_tol):
        return d, (mu, mv)
    return None


def golden_extreme(fn, lo, hi, maximize=True, iters=50):
    """Parameter in [lo, hi] where fn is (locally) max/min --
    golden-section search; assumes fn is unimodal on the bracket.
    Pure Python. Session 135."""
    gr = (5.0 ** 0.5 - 1.0) / 2.0
    sign = 1.0 if maximize else -1.0
    a, b = lo, hi
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = sign * fn(c), sign * fn(d)
    for _ in range(iters):
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = sign * fn(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = sign * fn(d)
    return 0.5 * (a + b)


class M2D:
    """Methods for creating and drawing elements on 2D workplanes"""

    def __init__(self, win, display):
        self.win = win
        self.display = display

    #############################################
    #
    # Create 2d Construction Line functions
    #
    #############################################

    def add_snap_pt_to_xyPtStack(self, args):
        """ENGINE INPUT (Session 62, sketch engine step 3): convert
        the click's pixel coords (rides callbacks as the 3rd arg) to
        workplane UV via screen_to_uv, snap through find_snap with
        the same tolerance the hover marker uses -- so the click
        lands EXACTLY where the marker showed -- and push the point.
        NO CATCH -> NO POINT: a click lands only where the engine
        catches (the hover marker is the permission indicator); a
        free-space click is rejected with a status hint. Returns True
        when the engine had jurisdiction (point pushed OR click
        deliberately rejected); False only when the engine could not
        operate (no coords / no wp / bridge failure), letting the
        caller fall back to the legacy vertex path.
        """
        click_xy = args[1] if len(args) > 1 else None
        if click_xy is None or click_xy[0] is None:
            return False
        wp = self.win.activeWp
        if wp is None:
            return False
        try:
            from snap_engine import (screen_to_uv, find_snap,
                                     SNAP_PIXELS)
            view = self.win.canvas.view
            uv = screen_to_uv(view, click_xy[0], click_xy[1], wp.gpPlane)
            if uv is None:
                return False
            try:
                tol = abs(view.Convert(SNAP_PIXELS))
            except Exception:
                tol = 1.0
            from snap_engine import current_snap_mode
            hidden = self.win.activeWpUID in self.win.hide_list
            snap = find_snap(wp, uv, tol, current_snap_mode(), hidden=hidden)
            if snap is None:
                # NO CATCH -> NO POINT (Session 62, Doug's design
                # principle -- the drafter's #6-pencil layout method:
                # construction lines ARE the input space; a free-space
                # click near-missing an intersection would silently
                # place a slightly-wrong point, the exact imprecision
                # the layout method exists to prevent). The hover
                # marker is the permission indicator: no marker, no
                # input.
                self.win.statusBar().showMessage(
                    "No catch -- intersections/endpoints catch "
                    "(hold Ctrl+Shift for centers & midpoints).", 3000)
                return True  # handled: engine had jurisdiction,
                # deliberately added no point (no legacy fallback)
            pt = snap[1]
            self.win.xyPtStack.append((pt[0], pt[1]))
            return True
        except Exception as e:
            if not getattr(self, "_snap_input_warned", False):
                print(f"[snap input] fell back to vertex picks: {e}")
                self._snap_input_warned = True
            return False

    def delAllConstr(self):
        """Delete ALL construction geometry on the active workplane
        (clines, ccircs, carcs, csegs). Session 63 -- also lets the
        auto-fit border's SHRINK behavior be exercised."""
        wp = self.win.activeWp
        if wp is None:
            self.win.statusBar().showMessage(
                "No active workplane.", 3000)
            return
        n = (len(wp.clines) + len(wp.ccircs) + len(wp.carcs)
             + len(wp.csegs))
        wp.clines.clear()
        wp.ccircs.clear()
        wp.carcs.clear()
        wp.csegs.clear()
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            f"{n} construction element(s) deleted.", 4000)

    def delAllGeom(self):
        """Delete ALL profile geometry on the active workplane."""
        wp = self.win.activeWp
        if wp is None:
            self.win.statusBar().showMessage(
                "No active workplane.", 3000)
            return
        n = wp.clear_profile()
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            f"{n} geometry element(s) deleted.", 4000)

    # --- PROJECT EDGES (Session 63, Doug's post-2.0 priority #1:
    # 'I need that to show where the mounting holes in my plate will
    # go'). Two tools: project ALL edges of a picked FACE, or project
    # a single picked EDGE. Linear edges -> finite csegs; circular
    # edges whose axis is parallel to the wp normal (holes seen
    # square-on) -> construction CIRCLES at the projected center.
    # Oblique circles (ellipses) and other curve types are skipped
    # with a count in the status bar -- honest v1 scope. Both tools
    # chain (pick face after face); middle-click ends. ---

    def _project_edge_as_segment(self, wp, crv, n=256, geom=False):
        """If edge curve crv projects onto wp as a STRAIGHT line --
        a straight edge, or a circle/B-spline seen edge-on -- add one
        construction segment (geom=True: a profile SEGMENT, Session 181)
        spanning its full projected extent.
        Returns (is_collinear, kind): (False, None) if the projection
        is not straight (or collapses to a single point); (True,
        'cseg') if a segment was added. Session 135 (Doug's lofted
        vase: the top end-face circle seen edge-on should project as a
        line one diameter long, not an oblique, huge-radius arc).
        Extremes are located by dense sampling, then refined by
        golden-section search, so a full circle gives its exact
        diameter rather than the nearest sample."""
        from snap_engine import _elslib
        param = _elslib("Parameters")

        def uv(f):
            return param(wp.gpPlane, crv.Value(f))

        f0, f1 = crv.FirstParameter(), crv.LastParameter()
        fs = [f0 + (f1 - f0) * i / (n - 1) for i in range(n)]
        uvs = [uv(f) for f in fs]
        res = collinear_direction(uvs)
        if res is None:
            return (False, None)
        d, (mu, mv) = res

        def tval(f):
            u, v = uv(f)
            return (u - mu) * d[0] + (v - mv) * d[1]

        ts = [(u - mu) * d[0] + (v - mv) * d[1] for (u, v) in uvs]
        step = (f1 - f0) / (n - 1)

        def best(i, maximize):
            brackets = [(max(f0, fs[i] - step), min(f1, fs[i] + step))]
            # closed edge: the true extreme may straddle the seam
            if i == 0:
                brackets.append((max(f0, f1 - step), f1))
            if i == n - 1:
                brackets.append((f0, min(f1, f0 + step)))
            cands = [fs[i]] + [golden_extreme(tval, lo, hi, maximize)
                               for (lo, hi) in brackets]
            return (max if maximize else min)(cands, key=tval)

        f_hi = best(max(range(n), key=lambda i: ts[i]), True)
        f_lo = best(min(range(n), key=lambda i: ts[i]), False)
        p1, p2 = uv(f_lo), uv(f_hi)
        if abs(p2[0] - p1[0]) < 1.0e-9 and abs(p2[1] - p1[1]) < 1.0e-9:
            return (True, None)
        if geom:
            self._add_geom_seg(wp, p1, p2)
            return (True, 'seg')
        wp.cseg(p1, p2)
        return (True, 'cseg')

    def _project_edge_onto_wp(self, wp, edge, verbose=False, geom=False):
        """Project one TopoDS edge onto the active wp. Returns
        'cseg', 'ccirc', 'carc', or None (skipped). verbose=True
        prints the edge's curve type (single-edge pick).

        geom=True (Session 181, Doug's Linn Cove viaduct loft: the
        construction elements are not profile geometry, so a loft never
        saw them): the same projection, but the result is PROFILE
        geometry -- a line, circle or arc -- returned as 'seg', 'circ'
        or 'arc'. An element already on the workplane (same ends /
        centre and radius) is not added twice, so projecting two
        neighbouring faces, or one face twice, leaves no doubled
        edges."""
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.GeomAbs import GeomAbs_CurveType
        from snap_engine import _elslib
        from workplane import cr_from_3p as wpm_cr3p
        import math as _m
        try:
            crv = BRepAdaptor_Curve(edge)
            ctype = crv.GetType()
            if verbose:
                print(f"[proj] edge curve type: {ctype}")
            if ctype == GeomAbs_CurveType.GeomAbs_Line:
                p1 = crv.Value(crv.FirstParameter())
                p2 = crv.Value(crv.LastParameter())
                u1, v1 = _elslib("Parameters")(wp.gpPlane, p1)
                u2, v2 = _elslib("Parameters")(wp.gpPlane, p2)
                if abs(u2 - u1) < 1.0e-9 and abs(v2 - v1) < 1.0e-9:
                    return None  # edge perpendicular to wp: projects
                    # to a point
                if geom:
                    self._add_geom_seg(wp, (u1, v1), (u2, v2))
                    return 'seg'
                wp.cseg((u1, v1), (u2, v2))
                return 'cseg'
            if ctype == GeomAbs_CurveType.GeomAbs_Circle:
                c = crv.Circle()
                cdir = c.Axis().Direction()
                ndir = wp.gpPlane.Axis().Direction()
                dot = (cdir.X() * ndir.X() + cdir.Y() * ndir.Y()
                       + cdir.Z() * ndir.Z())
                if abs(dot) < 0.9999:
                    if abs(dot) < 1.0e-4:
                        # edge-on: projects to a straight line, one
                        # diameter long (Session 135)
                        straight, kind = self._project_edge_as_segment(
                            wp, crv, geom=geom)
                        if straight:
                            return kind
                    print(f"[proj]   skipped circle: oblique "
                          f"(|dot|={abs(dot):.4f})")
                    return None
                u, v = _elslib("Parameters")(wp.gpPlane, c.Location())
                span = abs(crv.LastParameter() - crv.FirstParameter())
                if span >= 2.0 * _m.pi - 1.0e-3:
                    if geom:
                        self._add_geom_circle(wp, (u, v), c.Radius())
                        return 'circ'
                    wp.circle((u, v), c.Radius(), constr=True)
                    return 'ccirc'
                # PARTIAL arc (Session 63, Doug: a full c-circle from
                # a projected fillet could be obscenely large) ->
                # construction ARC, angles measured in UV about the
                # projected center from sampled points.
                a0, a1 = self._arc_angles_from_samples(wp, crv, (u, v))
                if geom:
                    self._add_geom_arc(wp, (u, v), c.Radius(), a0, a1)
                    return 'arc'
                wp.carc((u, v), c.Radius(), a0, a1)
                return 'carc'
            # Fall-through (Session 63, Doug's plate): hole arcs can
            # arrive as BSPLINES -- some authoring systems encode arcs
            # that way -- so type-checking for Circle was too literal.
            # SAMPLE-AND-RECOGNIZE: project sample points and let the
            # geometry declare itself -- circle fit (Doug's own
            # cr_from_3p) -> c-circle; straight fit -> cseg; neither
            # -> honest skip with reason.
            # Straight in projection? (a straight B-spline, or a closed
            # B-spline circle seen edge-on -- Session 135: the old
            # end-to-end chord test could not see the closed case, and
            # the circle fit below then turned its near-collinear
            # samples into a huge-radius arc.)
            straight, kind = self._project_edge_as_segment(wp, crv,
                                                           geom=geom)
            if straight:
                return kind
            f0, f1 = crv.FirstParameter(), crv.LastParameter()
            n_s = 9
            uvs = []
            for i in range(n_s):
                p = crv.Value(f0 + (f1 - f0) * i / (n_s - 1))
                uvs.append(_elslib("Parameters")(wp.gpPlane, p))
            import math as _m
            # circular? fit through 3 spread samples, verify all
            try:
                ctr, rad = wpm_cr3p(uvs[0], uvs[n_s // 3],
                                    uvs[(2 * n_s) // 3])
                ok = all(abs(_m.hypot(u - ctr[0], v - ctr[1]) - rad)
                         < max(1.0e-6, rad * 1.0e-4)
                         for (u, v) in uvs)
                ext = max(max(p[0] for p in uvs) - min(p[0] for p in uvs),
                          max(p[1] for p in uvs) - min(p[1] for p in uvs))
                # reject absurd radii (near-collinear samples fit a
                # gigantic circle that "verifies" trivially)
                if ok and 1.0e-6 < rad < 1.0e3 * max(ext, 1.0e-6):
                    a0, a1, span = self._uv_arc_span(uvs, ctr)
                    if span >= 2.0 * _m.pi - 5.0e-2 and geom:
                        self._add_geom_circle(
                            wp, (round(ctr[0], 9), round(ctr[1], 9)),
                            round(rad, 9))
                        return 'circ'
                    if geom:
                        self._add_geom_arc(
                            wp, (round(ctr[0], 9), round(ctr[1], 9)),
                            round(rad, 9), a0, a1)
                        return 'arc'
                    if span >= 2.0 * _m.pi - 5.0e-2:
                        # full circle -- dedupe (0.1um apart is the
                        # same hole)
                        for (pc, r) in list(wp.ccircs):
                            if (abs(pc[0] - ctr[0]) < 1.0e-4
                                    and abs(pc[1] - ctr[1]) < 1.0e-4
                                    and abs(r - rad) < 1.0e-4):
                                return 'ccirc'
                        wp.circle((round(ctr[0], 9), round(ctr[1], 9)),
                                  round(rad, 9), constr=True)
                        return 'ccirc'
                    wp.carc((round(ctr[0], 9), round(ctr[1], 9)),
                            round(rad, 9), a0, a1)
                    return 'carc'
            except Exception:
                pass
            print(f"[proj]   skipped edge: unrecognized curve "
                  f"(type {ctype})")
        except Exception as pe:
            print(f"[proj]   edge projection raised: {pe}")
        return None

    # --- profile-geometry adders for the geometry projection tools
    # (Session 181). Each skips an element that is already there.
    @staticmethod
    def _uv_near(a, b, tol=1.0e-6):
        return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol

    def _add_geom_seg(self, wp, p1, p2):
        for prim, _edge in wp._elements:
            if prim["type"] != "line":
                continue
            a, b = prim["p1"], prim["p2"]
            if ((self._uv_near(a, p1) and self._uv_near(b, p2))
                    or (self._uv_near(a, p2) and self._uv_near(b, p1))):
                return
        wp.line(p1, p2)

    def _add_geom_circle(self, wp, ctr, rad):
        for prim, _edge in wp._elements:
            if (prim["type"] == "circle"
                    and self._uv_near(prim["c"], ctr)
                    and abs(prim["r"] - rad) < 1.0e-6):
                return
        wp.circle(ctr, rad)

    def _add_geom_arc(self, wp, ctr, rad, a0, a1):
        """Arc about ctr from angle a0 to a1 (CCW, radians from +U), as
        the centre + start + end form arcc2p wants."""
        import math as _m
        ps = (ctr[0] + rad * _m.cos(a0), ctr[1] + rad * _m.sin(a0))
        pe = (ctr[0] + rad * _m.cos(a1), ctr[1] + rad * _m.sin(a1))
        for prim, _edge in wp._elements:
            if (prim["type"] == "arcc2p"
                    and self._uv_near(prim["pc"], ctr)
                    and self._uv_near(prim["ps"], ps)
                    and self._uv_near(prim["pe"], pe)):
                return
        wp.arcc2p(ctr, ps, pe)

    def _uv_arc_span(self, uvs, ctr):
        """Angles (a0, a1 stored CCW) and span of an arc from its
        sampled UV points about center ctr. Samples run monotonically
        along the edge, so unwrapped angles are monotone."""
        import math as _m
        thetas = []
        prev = None
        for (u, v) in uvs:
            t = _m.atan2(v - ctr[1], u - ctr[0])
            if prev is not None:
                while t - prev > _m.pi:
                    t -= 2.0 * _m.pi
                while prev - t > _m.pi:
                    t += 2.0 * _m.pi
            thetas.append(t)
            prev = t
        t0, t1 = thetas[0], thetas[-1]
        span = abs(t1 - t0)
        if t1 < t0:
            t0, t1 = t1, t0  # store CCW
        two_pi = 2.0 * _m.pi
        t0n = t0 % two_pi
        return t0n, t0n + (t1 - t0), span

    def _arc_angles_from_samples(self, wp, crv, ctr):
        """Angles for a native circular edge: sample it, project to
        UV, measure about the projected center."""
        from snap_engine import _elslib
        f0, f1 = crv.FirstParameter(), crv.LastParameter()
        uvs = []
        for i in range(9):
            p = crv.Value(f0 + (f1 - f0) * i / 8.0)
            uvs.append(_elslib("Parameters")(wp.gpPlane, p))
        a0, a1, _span = self._uv_arc_span(uvs, ctr)
        return a0, a1

    def _coalesce_carcs(self, wp):
        """After projecting a face: carcs sharing center+radius whose
        spans sum to a full circle (a hole arriving as two seam arcs)
        merge into ONE clean c-circle."""
        import math as _m
        groups = {}
        for arc in wp.carcs:
            key = (round(arc[0][0], 4), round(arc[0][1], 4),
                   round(arc[1], 4))
            groups.setdefault(key, []).append(arc)
        for key, arcs in groups.items():
            total = sum(a[3] - a[2] for a in arcs)
            if total >= 2.0 * _m.pi - 5.0e-2:
                for a in arcs:
                    wp.carcs.remove(a)
                wp.circle((key[0], key[1]), key[2], constr=True)

    def _project_shape_edges(self, wp, shape, geom=False):
        """Project every edge of shape (a face). Returns
        (n_projected, n_skipped). geom=True: as profile geometry."""
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopAbs import TopAbs_ShapeEnum
        n_proj = 0
        n_skip = 0
        seen = []
        from OCP.TopoDS import TopoDS
        exp = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_EDGE)
        while exp.More():
            # Current() returns generic TopoDS_Shape; BRepAdaptor_Curve
            # demands a downcast TopoDS_Edge (Doug's diagnostic run
            # caught the exact pybind error). Same idiom as Face_s
            # elsewhere in the codebase.
            edge = TopoDS.Edge_s(exp.Current())
            if not any(edge.IsSame(e) for e in seen):
                seen.append(edge)
                if self._project_edge_onto_wp(wp, edge,
                                              geom=geom) is not None:
                    n_proj += 1
                else:
                    n_skip += 1
            exp.Next()
        return n_proj, n_skip

    def projectFaceEdges(self):
        """Project all edges of a picked face onto the active wp."""
        if self.win.activeWp is None:
            self.win.statusBar().showMessage(
                "No active workplane -- activate one first.", 4000)
            return
        self.win.registerCallback(self.projectFaceEdgesC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeFace()
        self.win.statusBar().showMessage(
            "Pick a face to project its edges onto the active "
            "workplane (middle-click to end).")

    def projectFaceEdgesC(self, shapeList, *args, geom=False):
        wp = self.win.activeWp
        if wp is None:
            return
        for shape in shapeList:
            if shape is None:
                continue
            n_proj, n_skip = self._project_shape_edges(wp, shape,
                                                       geom=geom)
            if geom:
                print(f"[proj] {n_proj} projected as geometry, "
                      f"{n_skip} skipped; wp: "
                      f"{len(wp._elements)} profile element(s)")
            else:
                self._coalesce_carcs(wp)
                print(f"[proj] {n_proj} projected, {n_skip} skipped; "
                      f"wp: {len(wp.csegs)} cseg(s), "
                      f"{len(wp.ccircs)} ccirc(s), "
                      f"{len(wp.carcs)} carc(s)")
            msg = (f"{n_proj} edge(s) projected"
                   + (" as profile geometry" if geom else "")
                   + (f", {n_skip} skipped (oblique/unsupported)"
                      if n_skip else "")
                   + ". Pick another face (middle-click to end).")
            self.win.statusBar().showMessage(msg)
        self.win.draw_wp(self.win.activeWpUID)

    def projectFaceEdgesGeom(self):
        """Like Project Face Edges, but the edges become PROFILE
        geometry (lines / circles / arcs), not construction elements
        (Session 181)."""
        if self.win.activeWp is None:
            self.win.statusBar().showMessage(
                "No active workplane -- activate one first.", 4000)
            return
        self.win.registerCallback(self.projectFaceEdgesGeomC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeFace()
        self.win.statusBar().showMessage(
            "Pick a face to project its edges onto the active "
            "workplane as profile geometry (middle-click to end).")

    def projectFaceEdgesGeomC(self, shapeList, *args):
        return self.projectFaceEdgesC(shapeList, *args, geom=True)

    def projectEdge(self):
        """Project a single picked edge onto the active wp."""
        if self.win.activeWp is None:
            self.win.statusBar().showMessage(
                "No active workplane -- activate one first.", 4000)
            return
        self.win.registerCallback(self.projectEdgeC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeEdge()
        self.win.statusBar().showMessage(
            "Pick an edge to project onto the active workplane "
            "(middle-click to end).")

    def projectEdgeC(self, shapeList, *args, geom=False):
        wp = self.win.activeWp
        if wp is None:
            return
        for shape in shapeList:
            if shape is None:
                continue
            try:
                from OCP.TopoDS import TopoDS
                edge = TopoDS.Edge_s(shape)
            except Exception:
                self.win.statusBar().showMessage(
                    "That pick wasn't an edge -- try again.", 3000)
                continue
            kind = self._project_edge_onto_wp(wp, edge, verbose=True,
                                              geom=geom)
            print(f"[proj] edge -> {kind}")
            if kind is not None:
                self.win.statusBar().showMessage(
                    f"Edge projected ({kind}"
                    + (", profile geometry" if geom else "")
                    + "). Pick another edge (middle-click to end).")
            else:
                self.win.statusBar().showMessage(
                    "Edge skipped (oblique circle or unsupported "
                    "type). Pick another edge.", 4000)
        self.win.draw_wp(self.win.activeWpUID)

    def projectEdgeGeom(self):
        """Like Project Edge, but the edge becomes PROFILE geometry
        (Session 181)."""
        if self.win.activeWp is None:
            self.win.statusBar().showMessage(
                "No active workplane -- activate one first.", 4000)
            return
        self.win.registerCallback(self.projectEdgeGeomC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeEdge()
        self.win.statusBar().showMessage(
            "Pick an edge to project onto the active workplane as "
            "profile geometry (middle-click to end).")

    def projectEdgeGeomC(self, shapeList, *args):
        return self.projectEdgeC(shapeList, *args, geom=True)

    def gesture_uv_from_args(self, args):
        """GESTURE INPUT (Session 62, the second input class): return
        the click's RAW workplane UV, deliberately WITHOUT snapping
        and without rejection -- for clicks that CHOOSE among
        discrete alternatives rather than define coordinates: which
        SIDE for a parallel cline (Doug's canonical example), which
        direction, which of two intersections. The click means 'this
        half-plane', not 'this exact spot' -- precision is irrelevant
        by construction, so catch-only does not apply. Returns
        (u, v) or None when unavailable (no coords / no wp / bridge
        failure). Tools consuming gestures use this; tools consuming
        POINTS use add_snap_pt_to_xyPtStack.
        """
        click_xy = args[1] if len(args) > 1 else None
        if click_xy is None or click_xy[0] is None:
            return None
        wp = self.win.activeWp
        if wp is None:
            return None
        try:
            from snap_engine import screen_to_uv
            return screen_to_uv(self.win.canvas.view,
                                click_xy[0], click_xy[1], wp.gpPlane)
        except Exception:
            return None

    def add_vertex_to_xyPtStack(self, shapeList):
        """Helper function to convert vertex to gp_Pnt and put on ptStack.

        Accepts TopoDS_Vertex or any TopoDS_Shape that can be cast to a vertex
        (e.g. the snap point markers returned by context.SelectedShape()).
        """
        wp = self.win.activeWp
        for shape in shapeList:
            try:
                # Try to get a vertex -- works for both TopoDS_Vertex and
                # TopoDS_Shape wrapping a vertex (from context.SelectedShape)
                if not isinstance(shape, TopoDS_Vertex):
                    shape = TopoDS.Vertex_s(shape)
                vrtx = TopoDS.Vertex_s(shape)
                pnt = BRep_Tool.Pnt_s(vrtx)  # convert vertex to type <gp_Pnt>
                trsf = wp.Trsf.Inverted()  # New transform. Don't invert wp.Trsf
                pnt.Transform(trsf)
                pt2d = (pnt.X(), pnt.Y())  # 2d point
                self.win.xyPtStack.append(pt2d)
            except Exception as e:
                print(f"(Unwanted) shape type: {type(shape)}: {e}")

    def processLineEdit(self):
        """pop value from lineEditStack and place on floatStack or ptStack."""

        text = self.win.lineEditStack.pop()
        if "," in text:
            try:
                xstr, ystr = text.split(",")
                p = (float(xstr) * self.win.unitscale,
                     float(ystr) * self.win.unitscale)
                self.win.xyPtStack.append(p)
            except:
                print("Problem with processing line edit stack")
        else:
            try:
                self.win.floatStack.append(float(text))
            except ValueError as e:
                print(f"{e}")

    # Kodacad's rendering of Pyurcad's shift_key_advice -- appended
    # exactly where Pyurcad appended its version
    _ADVICE = " (Use Ctrl+Shift to select center of element)"

    # ---- H / V / H+V construction lines (pyurcad hcl/vcl/hvcl) ----

    def clineH(self):
        self.win.registerCallback(self.clineHC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineHC, self._hcl_preview_builder,
                            style="constr")
        self.win.statusBar().showMessage(
            "Pick a pt or enter a value" + self._ADVICE)

    def _hcl_preview_builder(self, wp, uv):
        import workplane as wpm
        return self._cline_edge(wp, wpm.angled_cline(uv, 0))

    def clineHC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        p = self._take_pt(args)
        if p is None and self.win.floatStack:
            y = self.win.floatStack.pop() * self.win.unitscale
            p = (0.0, y)
        if p is None:
            return
        wp.cline_gen(wpm.angled_cline(p, 0))
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Pick a pt or enter a value" + self._ADVICE)

    def clineV(self):
        self.win.registerCallback(self.clineVC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineVC, self._vcl_preview_builder,
                            style="constr")
        self.win.statusBar().showMessage(
            "Pick a pt or enter a value" + self._ADVICE)

    def _vcl_preview_builder(self, wp, uv):
        import workplane as wpm
        return self._cline_edge(wp, wpm.angled_cline(uv, 90))

    def clineVC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        p = self._take_pt(args)
        if p is None and self.win.floatStack:
            x = self.win.floatStack.pop() * self.win.unitscale
            p = (x, 0.0)
        if p is None:
            return
        wp.cline_gen(wpm.angled_cline(p, 90))
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Pick a pt or enter a value" + self._ADVICE)

    def clineHV(self):
        self.win.registerCallback(self.clineHVC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self.win.statusBar().showMessage(
            "Pick a pt or enter coords x,y" + self._ADVICE)

    def clineHVC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        # typed 'x,y' arrives as a point via _take_pt (Doug's
        # report: the coords went to xyPtStack and were ignored)
        p = self._take_pt(args)
        if p is None:
            return
        wp.cline_gen(wpm.angled_cline(p, 0))
        wp.cline_gen(wpm.angled_cline(p, 90))
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Pick a pt or enter coords x,y" + self._ADVICE)

    # ---- Construction line by 2 points (pyurcad cl2p) ----

    def cline2Pts(self):
        self.win.registerCallback(self.cline2PtsC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.cline2PtsC,
                            self._cl2p_preview_builder, style="constr")
        self.win.statusBar().showMessage(
            "Pick 1st point or enter coords" + self._ADVICE)

    def _cl2p_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 1:
            return None
        import workplane as wpm
        p0 = self.win.xyPtStack[0]
        try:
            return self._cline_edge(
                wp, wpm.angled_cline(p0, wpm.p2p_angle(p0, uv)))
        except Exception:
            return None

    def cline2PtsC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        p = self._take_pt(args)
        if p is None:
            return
        self.win.xyPtStack.append(p)
        if len(self.win.xyPtStack) == 1:
            self.win.statusBar().showMessage(
                "Pick 2nd point or enter coords" + self._ADVICE)
            return
        p1 = self.win.xyPtStack.pop()
        p0 = self.win.xyPtStack.pop()
        wp.cline_gen(wpm.cnvrt_2pts_to_coef(p0, p1))
        self._preview_stop()
        self._preview_start(self.cline2PtsC,
                            self._cl2p_preview_builder, style="constr")
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Pick 1st point or enter coords" + self._ADVICE)

    # ---- Angled construction line (pyurcad acl) ----

    def clineAng(self):
        self.win.registerCallback(self.clineAngC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineAngC,
                            self._cl2p_preview_builder, style="constr")
        self.win.statusBar().showMessage(
            "Pick a pt for angled construction line or enter coords"
            + self._ADVICE)

    def clineAngC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        p = self._take_pt(args)
        if p is not None:
            self.win.xyPtStack.append(p)
            if len(self.win.xyPtStack) == 1:
                self.win.statusBar().showMessage(
                    "Specify 2nd point or enter angle in degrees"
                    + self._ADVICE)
                return
            p1 = self.win.xyPtStack.pop()
            p0 = self.win.xyPtStack.pop()
            wp.cline_gen(wpm.cnvrt_2pts_to_coef(p0, p1))
            self._preview_stop()
            self._preview_start(self.clineAngC,
                                self._cl2p_preview_builder,
                                style="constr")
            self.win.draw_wp(self.win.activeWpUID)
            self.win.statusBar().showMessage(
                "Pick a pt for angled construction line or enter "
                "coords" + self._ADVICE)
            return
        if self.win.xyPtStack and self.win.floatStack:
            p0 = self.win.xyPtStack.pop()
            self.win.xyPtStack = []
            ang = self.win.floatStack.pop()
            wp.cline_gen(wpm.angled_cline(p0, ang))
            self._preview_stop()
            self._preview_start(self.clineAngC,
                                self._cl2p_preview_builder,
                                style="constr")
            self.win.draw_wp(self.win.activeWpUID)
            self.win.statusBar().showMessage(
                "Pick a pt for angled construction line or enter "
                "coords" + self._ADVICE)
            return

    # ---- Construction line by REF ANGLE (pyurcad clrefang --
    #      previously believed absent; Doug pointed the way) ----

    def clineRefAng(self):
        self.win.registerCallback(self.clineRefAngC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineRefAngC,
                            self._refang_preview_builder)
        self.win.statusBar().showMessage(
            "Specify a pt for new construction line" + self._ADVICE)

    def _refang_preview_builder(self, wp, uv):
        if (len(self.win.xyPtStack) >= 1
                and self.win.floatStack):
            return self._marker_straight(wp, uv)
        return None

    def clineRefAngC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        if self.win.lineEditStack:
            self.processLineEdit()
            if (self.win.floatStack
                    and len(self.win.xyPtStack) == 1):
                self.win.statusBar().showMessage(
                    "Pick first point on reference line"
                    + self._ADVICE)
                return
        n = len(self.win.xyPtStack)
        if n == 0:
            p = self._catch_pt(args)
            if p is None:
                return
            self.win.xyPtStack.append(p)
            self.win.statusBar().showMessage(
                "Enter offset angle in degrees")
            return
        if not self.win.floatStack:
            self.win.statusBar().showMessage(
                "Enter offset angle in degrees")
            return
        # reference-line points are DIRECTION picks
        p = self._direction_pt(args, wp)
        if p is None:
            return
        self.win.xyPtStack.append(p)
        n = len(self.win.xyPtStack)
        if n == 2:
            self.win.statusBar().showMessage(
                "Pick second point on reference line" + self._ADVICE)
            return
        p3 = self.win.xyPtStack.pop()
        p2 = self.win.xyPtStack.pop()
        p1 = self.win.xyPtStack.pop()
        baseangle = wpm.p2p_angle(p2, p3)
        angoffset = self.win.floatStack.pop()
        wp.cline_gen(wpm.angled_cline(p1, baseangle + angoffset))
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Specify a pt for new construction line" + self._ADVICE)

    # ---- Linear bisector (pyurcad lbcl) -- factor + rubber ----

    def clineLinBisec(self):
        self.win.registerCallback(self.clineLinBisecC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineLinBisecC,
                            self._lbcl_preview_builder, style="constr")
        self.win.statusBar().showMessage(
            "Enter bisector factor (Default=.5) or specify first "
            "point" + self._ADVICE)

    def _lbcl_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 1:
            return None
        import workplane as wpm
        try:
            f = (self.win.floatStack[-1]
                 if self.win.floatStack else 0.5)
            p1 = self.win.xyPtStack[0]
            p0 = wpm.midpoint(p1, uv, f)
            baseline = wpm.cnvrt_2pts_to_coef(p1, uv)
            return self._cline_edge(wp, wpm.perp_line(baseline, p0))
        except Exception:
            return None

    def clineLinBisecC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        p = self._take_pt(args)
        if p is None and self.win.floatStack \
                and not self.win.xyPtStack:
            self.win.statusBar().showMessage(
                "Specify first point" + self._ADVICE)
            return
        if p is None:
            return
        self.win.xyPtStack.append(p)
        if len(self.win.xyPtStack) == 1:
            self.win.statusBar().showMessage(
                "Specify second point" + self._ADVICE)
            return
        f = self.win.floatStack[-1] if self.win.floatStack else 0.5
        p2 = self.win.xyPtStack.pop()
        p1 = self.win.xyPtStack.pop()
        p0 = wpm.midpoint(p1, p2, f)
        baseline = wpm.cnvrt_2pts_to_coef(p1, p2)
        wp.cline_gen(wpm.perp_line(baseline, p0))
        self._preview_stop()
        self._preview_start(self.clineLinBisecC,
                            self._lbcl_preview_builder, style="constr")
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Enter bisector factor (Default=.5) or specify first "
            "point" + self._ADVICE)

    # ================= PHASE-2 TOOLS (Session 63) =================
    # Ported from pyurcad.py with VERBATIM status messages (Doug's
    # requirement). Input classes per the design doc: entity picks
    # and side picks are GESTURES (raw uv resolves the entity/side);
    # points that define geometry are CATCHES (no catch, no point).
    # clineRefAng is RETIRED: no such tool exists in Pyurcad either
    # (icon only) -- pending Doug's verdict.

    def _nearest_straight(self, wp, uv, tol):
        """Nearest STRAIGHT element (cline, cseg, or geometry line)
        as (a, b, c) coefficients, or None."""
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

    def _nearest_circle_ent(self, wp, uv, tol):
        """Nearest CIRCLE element (ccirc, carc, geometry circle) as
        ((pc, r)), or None. Rim distance; carcs range-checked."""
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

    def _pick_marker(self, wp, pt):
        """The catch-square glyph at an arbitrary wp point -- shown
        while awaiting an ENTITY/DIRECTION pick, ON the candidate,
        at the exact point the click would resolve to (Session 63,
        Doug's 'reassurance in advance' question). Square = a point
        will be taken; magenta rubber = the result will look like
        this."""
        try:
            from snap_engine import SNAP_PIXELS
            half = abs(self.win.canvas.view.Convert(
                SNAP_PIXELS)) * 0.5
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

    def _marker_straight(self, wp, uv, validator=None):
        """Marker on the nearest valid STRAIGHT element, at the
        projected pick point; None if no valid candidate."""
        import workplane as wpm
        hit = self._nearest_straight(wp, uv, self._snap_tol())
        if hit is None:
            return None
        if validator is not None and not validator(hit):
            return None
        try:
            p = wpm.proj_pt_on_line(hit, uv)
        except Exception:
            return None
        mk = self._pick_marker(wp, p)
        return (mk, "geom") if mk is not None else None

    def _marker_circle(self, wp, uv):
        """Marker on the nearest circle element, at the rim point
        nearest the cursor."""
        import math as _m
        circ = self._nearest_circle_ent(wp, uv, self._snap_tol())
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

    def _take_pt(self, args):
        """Uniform point intake (Session 63, Doug's H+V report):
        typed 'x,y' coords land in xyPtStack via processLineEdit and
        are the SAME as a clicked catch. Also fills floatStack for
        single typed values -- callers check it when this returns
        None."""
        n0 = len(self.win.xyPtStack)
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) > n0:
            return self.win.xyPtStack.pop()
        return self._catch_pt(args)

    def _catch_pt(self, args):
        """A CATCH-class point from a click, or None (the no-catch
        hint is shown by the shared engine path)."""
        n0 = len(self.win.xyPtStack)
        self.add_snap_pt_to_xyPtStack(args)
        if len(self.win.xyPtStack) > n0:
            # a pick succeeded -- hand focus to the lineEdit so a
            # typed value can follow immediately (Session 63, Doug:
            # subsequent-step values required waking the widget)
            self.win.lineEdit.setFocus()
            return self.win.xyPtStack.pop()
        return None

    def _direction_pt(self, args, wp, validator=None):
        """A DIRECTION pick (Session 63, Doug's abcl walkthrough:
        'click on the base line'): raw gesture uv PROJECTED onto the
        nearest straight element -- clicking anywhere along a line
        yields an exact on-line point. No element nearby -> the raw
        uv (Pyurcad's free-direction behavior). The validator (when
        given) must match the glyph's: commit and reassurance are
        computed from the SAME rules."""
        import workplane as wpm
        uv = self.gesture_uv_from_args(args)
        if uv is None:
            return None
        hit = self._nearest_straight(wp, uv, self._snap_tol())
        if hit is not None and validator is not None \
                and not validator(hit):
            hit = None
        if hit is not None:
            try:
                return wpm.proj_pt_on_line(hit, uv)
            except Exception:
                pass
        return uv

    def _cline_edge(self, wp, cline):
        """A displayable edge for a PROPOSED cline: clipped to the
        border like every real cline."""
        try:
            from mainwindow import _clip_line_to_rect
            bounds = getattr(wp, 'border_bounds', None)
            if bounds is None:
                return None
            seg = _clip_line_to_rect(cline, bounds)
            if seg is None:
                return None
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
            g1 = self._uvpnt(wp, seg[0][0], seg[0][1])
            g2 = self._uvpnt(wp, seg[1][0], seg[1][1])
            if g1.Distance(g2) < 1.0e-9:
                return None
            return BRepBuilderAPI_MakeEdge(g1, g2).Edge()
        except Exception:
            return None

    def _snap_tol(self):
        try:
            from snap_engine import SNAP_PIXELS
            return abs(self.win.canvas.view.Convert(SNAP_PIXELS))
        except Exception:
            return 1.0

    # ---- Parallel construction line (pyurcad parcl) ----

    def clinePara(self):
        self.win.registerCallback(self.clineParaC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._parcl_baseline = None
        self._preview_start(self.clineParaC,
                            self._parcl_preview_builder,
                            style="constr")
        self.win.statusBar().showMessage(
            "Pick a straight element or enter an offset distance")

    def _parcl_preview_builder(self, wp, uv):
        import workplane as wpm
        if self._parcl_baseline is None:
            return self._marker_straight(wp, uv)
        try:
            if self.win.floatStack:
                # offset mode: show the SIDE-RESOLVED proposal --
                # the '(+) side' question answered before the click
                d = self.win.floatStack[-1] * self.win.unitscale
                c1, c2 = wpm.para_lines(self._parcl_baseline, d)
                p1 = wpm.proj_pt_on_line(c1, uv)
                p2 = wpm.proj_pt_on_line(c2, uv)
                chosen = c1 if (wpm.p2p_dist(p1, uv)
                                < wpm.p2p_dist(p2, uv)) else c2
                return self._cline_edge(wp, chosen)
            return self._cline_edge(
                wp, wpm.para_line(self._parcl_baseline, uv))
        except Exception:
            return None

    def clineParaC(self, shapeList, *args):
        import workplane as wpm
        if self.win.lineEditStack:
            self.processLineEdit()
        wp = self.win.activeWp
        if wp is None:
            return
        if self._parcl_baseline is None:
            uv = self.gesture_uv_from_args(args)
            if uv is not None:
                hit = self._nearest_straight(wp, uv, self._snap_tol())
                if hit is not None:
                    self._parcl_baseline = hit
                    if self.win.floatStack:
                        self.win.statusBar().showMessage(
                            "Pick on (+) side of line")
                    else:
                        self.win.statusBar().showMessage(
                            "Select point for new parallel line")
                    return
            if self.win.floatStack:
                self.win.statusBar().showMessage(
                    "Pick a straight element to be parallel to")
            return
        baseline = self._parcl_baseline
        if self.win.floatStack:  # mode 1: offset + SIDE GESTURE
            uv = self.gesture_uv_from_args(args)
            if uv is None:
                return
            d = self.win.floatStack[-1] * self.win.unitscale
            c1, c2 = wpm.para_lines(baseline, d)
            p1 = wpm.proj_pt_on_line(c1, uv)
            p2 = wpm.proj_pt_on_line(c2, uv)
            chosen = c1 if wpm.p2p_dist(p1, uv) < wpm.p2p_dist(p2, uv) \
                else c2
            wp.cline_gen(chosen)
            self._parcl_baseline = None
            self._preview_stop()
            self._preview_start(self.clineParaC,
                                self._parcl_preview_builder,
                                style="constr")
            self.win.draw_wp(self.win.activeWpUID)
            self.win.statusBar().showMessage(
                "Parallel cline created. Pick a straight element "
                "(same offset) or enter a new offset distance")
            # the click that just created the line gave the focus to
            # the viewport; hand it back so a typed offset goes to the
            # line edit (same fix as _catch_pt, Session 63)
            self.win.lineEdit.setFocus()
        else:  # mode 2: through a CATCH point
            p = self._catch_pt(args)
            if p is None:
                return
            wp.cline_gen(wpm.para_line(baseline, p))
            self._parcl_baseline = None
            self._preview_stop()
            self._preview_start(self.clineParaC,
                                self._parcl_preview_builder,
                                style="constr")
            self.win.draw_wp(self.win.activeWpUID)
            self.win.statusBar().showMessage(
                "Pick a straight element or enter an offset distance")
            self.win.lineEdit.setFocus()

    # ---- Perpendicular construction line (pyurcad perpcl) ----

    def clinePerp(self):
        self.win.registerCallback(self.clinePerpC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._perp_baseline = None
        self._preview_start(self.clinePerpC,
                            self._perp_preview_builder,
                            style="constr")
        self.win.statusBar().showMessage(
            "Pick line to be perpendicular to")

    def _perp_preview_builder(self, wp, uv):
        if self._perp_baseline is None:
            return self._marker_straight(wp, uv)
        import workplane as wpm
        try:
            return self._cline_edge(
                wp, wpm.perp_line(self._perp_baseline, uv))
        except Exception:
            return None

    def clinePerpC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        if self._perp_baseline is None:
            uv = self.gesture_uv_from_args(args)
            if uv is None:
                return
            hit = self._nearest_straight(wp, uv, self._snap_tol())
            if hit is not None:
                self._perp_baseline = hit
                self.win.statusBar().showMessage(
                    "Select point for perpendicular construction")
            return
        p = self._catch_pt(args)
        if p is None:
            return
        wp.cline_gen(wpm.perp_line(self._perp_baseline, p))
        self._perp_baseline = None
        self._preview_stop()
        self._preview_start(self.clinePerpC,
                            self._perp_preview_builder,
                            style="constr")
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Pick line to be perpendicular to")

    # ---- Angular bisector (pyurcad abcl) ----

    def clineAngBisec(self):
        self.win.registerCallback(self.clineAngBisecC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._preview_start(self.clineAngBisecC,
                            self._abcl_preview_builder, style="constr")
        self.win.statusBar().showMessage(
            "Enter bisector factor (Default=.5) or specify vertex")

    def _abcl_through_vertex(self):
        """Validator: line passes through the chosen vertex."""
        import math as _m
        if not self.win.xyPtStack:
            return None
        vx, vy = self.win.xyPtStack[0]
        tol = self._snap_tol()

        def _ok(coef):
            a, b, c = coef
            den = _m.hypot(a, b)
            return (den > 1.0e-12
                    and abs(a * vx + b * vy + c) / den < tol)
        return _ok

    def _abcl_preview_builder(self, wp, uv):
        import workplane as wpm
        n = len(self.win.xyPtStack)
        if n == 1:
            # awaiting the base line: marker ONLY on lines passing
            # through the chosen vertex (clutter lines earn no
            # square)
            return self._marker_straight(
                wp, uv, self._abcl_through_vertex())
        if n != 2:
            return None
        try:
            f = (self.win.floatStack[-1]
                 if self.win.floatStack else 0.5)
            p0, p1 = self.win.xyPtStack[0], self.win.xyPtStack[1]
            # 2nd line: when a VALID candidate is under the cursor,
            # the proposal is computed from the PROJECTED point --
            # marker + EXACT rubber together (Doug: without the
            # glyph, the rubber was 'only approximately' right)
            validator = self._abcl_through_vertex()
            hit = self._nearest_straight(wp, uv, self._snap_tol())
            if (hit is not None and validator is not None
                    and validator(hit)):
                p2 = wpm.proj_pt_on_line(hit, uv)
                mk = self._pick_marker(wp, p2)
                rubber = self._cline_edge(
                    wp, wpm.ang_bisector(p0, p1, p2, f))
                pairs = []
                if mk is not None:
                    pairs.append((mk, "geom"))
                if rubber is not None:
                    pairs.append((rubber, "constr"))
                return pairs
            return self._cline_edge(
                wp, wpm.ang_bisector(p0, p1, uv, f))
        except Exception:
            return None

    def clineAngBisecC(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        n = len(self.win.xyPtStack)
        if n == 0:
            # the VERTEX is a precision point -> CATCH (typed
            # coords accepted too)
            p = self._take_pt(args)
            if p is None:
                if (self.win.floatStack
                        and not self.win.xyPtStack):
                    self.win.statusBar().showMessage(
                        "Specify vertex point" + self._ADVICE)
                return
            self.win.xyPtStack.append(p)
            self.win.statusBar().showMessage(
                "Specify point on base line")
            return
        # base line and second line are DIRECTION picks (Doug's
        # walkthrough: 'click on the base line') -- projected onto
        # the nearest straight element, with the SAME through-vertex
        # validation the glyph shows
        p = self._direction_pt(args, wp,
                               validator=self._abcl_through_vertex())
        if p is None:
            return
        self.win.xyPtStack.append(p)
        if len(self.win.xyPtStack) == 2:
            self.win.statusBar().showMessage("Specify second point")
            return
        f = self.win.floatStack[-1] if self.win.floatStack else 0.5
        p2 = self.win.xyPtStack.pop()
        p1 = self.win.xyPtStack.pop()
        p0 = self.win.xyPtStack.pop()
        wp.cline_gen(wpm.ang_bisector(p0, p1, p2, f))
        self._preview_stop()
        self._preview_start(self.clineAngBisecC,
                            self._abcl_preview_builder, style="constr")
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Enter bisector factor (Default=.5) or specify vertex")

    # ---- Tangent to circle (pyurcad cltan1) ----

    def clineTan1(self):
        self.win.registerCallback(self.clineTan1C)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._tan1_circ = None
        self._preview_start(self.clineTan1C,
                            self._tan1_preview_builder)
        self.win.statusBar().showMessage("Pick circle")

    def _tan1_preview_builder(self, wp, uv):
        if self._tan1_circ is None:
            return self._marker_circle(wp, uv)
        return None

    def clineTan1C(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        if self._tan1_circ is None:
            uv = self.gesture_uv_from_args(args)
            if uv is None:
                return
            circ = self._nearest_circle_ent(wp, uv, self._snap_tol())
            if circ is not None:
                self._tan1_circ = circ
                self.win.statusBar().showMessage("specify point")
            return
        p = self._catch_pt(args)
        if p is None:
            return
        try:
            p1, p2 = wpm.line_tan_to_circ(self._tan1_circ, p)
            wp.cline_gen(wpm.cnvrt_2pts_to_coef(p1, p))
            wp.cline_gen(wpm.cnvrt_2pts_to_coef(p2, p))
        except Exception:
            self.win.statusBar().showMessage(
                "Point is inside the circle -- pick outside.", 4000)
            return
        self._tan1_circ = None
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage("Pick circle")

    # ---- Tangent to 2 circles (pyurcad cltan2) ----

    def clineTan2(self):
        self.win.registerCallback(self.clineTan2C)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._tan2_circs = []
        self._preview_start(self.clineTan2C,
                            self._tan2_preview_builder)
        self.win.statusBar().showMessage("Pick first circle")

    def _tan2_preview_builder(self, wp, uv):
        if len(self._tan2_circs) < 2:
            return self._marker_circle(wp, uv)
        return None

    def clineTan2C(self, shapeList, *args):
        import workplane as wpm
        wp = self.win.activeWp
        if wp is None:
            return
        uv = self.gesture_uv_from_args(args)
        if uv is None:
            return
        circ = self._nearest_circle_ent(wp, uv, self._snap_tol())
        if circ is None:
            return
        self._tan2_circs.append(circ)
        if len(self._tan2_circs) == 1:
            self.win.statusBar().showMessage("Pick 2nd circle")
            return
        c2 = self._tan2_circs.pop()
        c1 = self._tan2_circs.pop()
        try:
            p1, p2 = wpm.line_tan_to_2circs(c1, c2)
            wp.cline_gen(wpm.cnvrt_2pts_to_coef(p1, p2))
        except Exception:
            self.win.statusBar().showMessage(
                "Tangent construction failed for those circles.",
                4000)
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage("Pick first circle")

    # ---- Concentric construction circle (pyurcad cccirc) ----

    def cccirc(self):
        self.win.registerCallback(self.cccircC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self._ccc_circ = None
        self._preview_start(self.cccircC,
                            self._ccc_preview_builder,
                            style="constr")
        self.win.statusBar().showMessage("Select existing circle")

    def _ccc_preview_builder(self, wp, uv):
        if self._ccc_circ is None:
            return self._marker_circle(wp, uv)
        import workplane as wpm
        pc, _r0 = self._ccc_circ
        r = wpm.p2p_dist(pc, uv)
        if r < 1.0e-6:
            return None
        from OCP.gp import gp_Circ, gp_Ax2
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        center = self._uvpnt(wp, pc[0], pc[1])
        return BRepBuilderAPI_MakeEdge(
            gp_Circ(gp_Ax2(center, wp.wDir), r)).Edge()

    def cccircC(self, shapeList, *args):
        import workplane as wpm
        if self.win.lineEditStack:
            self.processLineEdit()
        wp = self.win.activeWp
        if wp is None:
            return
        if self._ccc_circ is None:
            uv = self.gesture_uv_from_args(args)
            if uv is not None:
                circ = self._nearest_circle_ent(wp, uv,
                                                self._snap_tol())
                if circ is not None:
                    self._ccc_circ = circ
                    self.win.statusBar().showMessage(
                        "Enter relative radius or specify point on "
                        "new circle")
            return
        pc, r0 = self._ccc_circ
        r = None
        if self.win.floatStack:
            r = r0 + self.win.floatStack.pop() * self.win.unitscale
        else:
            p = self._catch_pt(args)
            if p is not None:
                r = wpm.p2p_dist(pc, p)
        if r is None:
            return
        if r <= 1.0e-6:
            self.win.statusBar().showMessage(
                "Resulting radius is not positive.", 4000)
            return
        wp.circle((pc[0], pc[1]), r, constr=True)
        self._ccc_circ = None
        self._preview_stop()
        self._preview_start(self.cccircC,
                            self._ccc_preview_builder,
                            style="constr")
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage("Select existing circle")

    # ---- Slot (pyurcad slot) ----

    def slot(self):
        self.win.registerCallback(self.slotC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self.win.statusBar().showMessage(
            "Specify first point for slot")

    def slotC(self, shapeList, *args):
        import workplane as wpm
        if self.win.lineEditStack:
            self.processLineEdit()
        wp = self.win.activeWp
        if wp is None:
            return
        if len(self.win.xyPtStack) < 2:
            p = self._catch_pt(args)
            if p is None:
                return
            self.win.xyPtStack.append(p)
            if len(self.win.xyPtStack) == 1:
                self.win.statusBar().showMessage(
                    "Specify second point for slot")
            else:
                self.win.statusBar().showMessage("Enter slot width")
            return
        if not self.win.floatStack:
            self.win.statusBar().showMessage("Enter slot width")
            return
        p2 = self.win.xyPtStack.pop()
        p1 = self.win.xyPtStack.pop()
        w = self.win.floatStack.pop() * self.win.unitscale
        baseline = wpm.cnvrt_2pts_to_coef(p1, p2)
        crossline1 = wpm.perp_line(baseline, p1)
        crossline2 = wpm.perp_line(baseline, p2)
        paraline1, paraline2 = wpm.para_lines(baseline, w / 2.0)
        p1a = wpm.intersection(paraline1, crossline1)
        p1b = wpm.intersection(paraline2, crossline1)
        p1e = wpm.extendline(p2, p1, w / 2.0)
        p2a = wpm.intersection(paraline1, crossline2)
        p2b = wpm.intersection(paraline2, crossline2)
        p2e = wpm.extendline(p1, p2, w / 2.0)
        wp.arc3p(p1a, p1e, p1b)
        wp.arc3p(p2a, p2e, p2b)
        wp.line(p1a, p2a)
        wp.line(p1b, p2b)
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Specify first point for slot")

    # ---- 2D Fillet (pyurcad fillet) ----

    def fillet2d(self):
        self.win.registerCallback(self.fillet2dC)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        self.win.statusBar().showMessage("Enter radius for fillet")

    def fillet2dC(self, shapeList, *args):
        import math as _m
        import workplane as wpm
        if self.win.lineEditStack:
            self.processLineEdit()
            if self.win.floatStack:
                self.win.statusBar().showMessage(
                    "Pick corner to apply fillet")
            return
        if not self.win.floatStack:
            self.win.statusBar().showMessage(
                "Enter radius for fillet")
            return
        wp = self.win.activeWp
        if wp is None:
            return
        # The corner is a CATCH on the shared endpoint of 2 lines
        p = self._catch_pt(args)
        if p is None:
            return
        # find the two geometry LINE edges meeting at that point
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.GeomAbs import GeomAbs_CurveType
        from snap_engine import _elslib
        hits = []
        for edge in list(wp.edgeList):
            try:
                crv = BRepAdaptor_Curve(edge)
                if crv.GetType() != GeomAbs_CurveType.GeomAbs_Line:
                    continue
                q1 = _elslib("Parameters")(
                    wp.gpPlane, crv.Value(crv.FirstParameter()))
                q2 = _elslib("Parameters")(
                    wp.gpPlane, crv.Value(crv.LastParameter()))
                for qa, qb in ((q1, q2), (q2, q1)):
                    if (abs(qa[0] - p[0]) < 1.0e-4
                            and abs(qa[1] - p[1]) < 1.0e-4):
                        hits.append((edge, qb))
                        break
            except Exception:
                continue
        if len(hits) != 2:
            self.win.statusBar().showMessage(
                "Pick the corner point where exactly 2 lines meet.",
                4000)
            return
        rw = self.win.floatStack[-1] * self.win.unitscale
        cp = p
        ep1 = hits[0][1]
        ep2 = hits[1][1]
        try:
            ctr, tp1, tp2 = wpm.find_fillet_pts(rw, cp, ep1, ep2)
        except Exception:
            self.win.statusBar().showMessage(
                "Fillet radius too large for that corner.", 4000)
            return
        for edge, _q in hits:
            wp.remove_edge(edge)
        wp.line(ep1, tp1)
        wp.line(ep2, tp2)
        a1 = _m.atan2(tp1[1] - ctr[1], tp1[0] - ctr[0])
        a2 = _m.atan2(tp2[1] - ctr[1], tp2[0] - ctr[0])
        if (a2 - a1) > _m.pi or -_m.pi < (a2 - a1) < 0:
            tp1, tp2 = tp2, tp1
            a1, a2 = a2, a1
        amid = a1 + ((a2 - a1) % (2.0 * _m.pi)) / 2.0
        rad = wpm.p2p_dist(ctr, tp1)
        pm = (ctr[0] + rad * _m.cos(amid), ctr[1] + rad * _m.sin(amid))
        wp.arc3p(tp1, pm, tp2)
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Fillet applied. Pick another corner (same radius) or "
            "End Operation.")

    def _zero_radius_msg(self, p1, p2):
        """Session 154: a circle was refused for zero radius."""
        print(f"[circle] zero radius refused: center={p1!r} "
              f"second pick={p2!r}")
        self.win.statusBar().showMessage(
            "Circle not created: radius is zero (center and second "
            "point coincide).", 5000)

    def ccirc(self):
        """Create a c-circle from center & radius or center & Pnt on circle"""
        wp = self.win.activeWp
        if len(self.win.xyPtStack) == 2:
            p2 = self.win.xyPtStack.pop()
            p1 = self.win.xyPtStack.pop()
            rad = wp.p2p_dist(p1, p2)
            if not wp.circle(p1, rad, constr=True):
                self._zero_radius_msg(p1, p2)
            self.win.xyPtStack = []
            self.win.floatStack = []
            self.win.draw_wp(self.win.activeWpUID)
        elif self.win.xyPtStack and self.win.floatStack:
            pnt = self.win.xyPtStack.pop()
            rad = self.win.floatStack.pop() * self.win.unitscale
            if not wp.circle(pnt, rad, constr=True):
                self._zero_radius_msg(pnt, None)
            self.win.xyPtStack = []
            self.win.floatStack = []
            self.win.draw_wp(self.win.activeWpUID)
        else:
            self.win.registerCallback(self.ccircC)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            self.win.floatStack = []
            self.win.lineEditStack = []
            self.win.lineEdit.setFocus()
            statusText = "Pick center of construction circle and enter radius."
            self.win.statusBar().showMessage(statusText)

    def ccircC(self, shapeList, *args):
        """callback (collector) for ccirc"""
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) == 2:
            self.ccirc()
        if self.win.xyPtStack and self.win.floatStack:
            self.ccirc()

    #############################################
    #
    # Create 2d Edge Profile functions
    #
    #############################################

    def cc3p(self):
        """Construction circle through 3 picked points (Session 63,
        toolbar layout). Doug's own cr_from_3p does the math; the
        preview shows the circle through the first two picks and the
        live cursor."""
        self.win.registerCallback(self.cc3pC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeVertex()
        self.win.xyPtStack = []
        self._preview_start(self.cc3pC, self._cc3p_preview_builder)
        self.win.statusBar().showMessage(
            "Pick first point on circle")

    def cc3pC(self, shapeList, *args):
        n_before = len(self.win.xyPtStack)
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        n = len(self.win.xyPtStack)
        if n == n_before:
            return
        if n == 1:
            self.win.statusBar().showMessage(
                "Pick second point on circle")
            return
        if n == 2:
            self.win.statusBar().showMessage(
                "Pick third point on circle")
            return
        p3 = self.win.xyPtStack.pop()
        p2 = self.win.xyPtStack.pop()
        p1 = self.win.xyPtStack.pop()
        try:
            from workplane import cr_from_3p
            ctr, rad = cr_from_3p(p1, p2, p3)
        except Exception:
            self.win.statusBar().showMessage(
                "Those 3 points are collinear -- no circle. "
                "Start again.", 4000)
            self.win.xyPtStack = []
            return
        wp = self.win.activeWp
        wp.circle((ctr[0], ctr[1]), rad, constr=True)
        self.win.xyPtStack = []
        self._preview_stop()
        self._preview_start(self.cc3pC, self._cc3p_preview_builder)
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Circle created. Pick 3 points for the next "
            "(middle-click to end).")

    def _cc3p_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 2:
            return None
        try:
            from workplane import cr_from_3p
            p1, p2 = self.win.xyPtStack[0], self.win.xyPtStack[1]
            ctr, rad = cr_from_3p(p1, p2, uv)
            if rad < 1.0e-6:
                return None
            from OCP.gp import gp_Circ, gp_Ax2
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
            center = self._uvpnt(wp, ctr[0], ctr[1])
            return BRepBuilderAPI_MakeEdge(
                gp_Circ(gp_Ax2(center, wp.wDir), rad)).Edge()
        except Exception:
            return None

    def poly(self):
        """POLYLINE (Session 63, toolbar layout): chained line
        segments -- each pick continues from the previous point;
        middle-click ends the chain."""
        self.win.registerCallback(self.polyC)
        self.win.lineEdit.setFocus()
        self.display.SetSelectionModeVertex()
        self.win.xyPtStack = []
        self._poly_prev = None
        self._preview_start(self.polyC, self._poly_preview_builder)
        self.win.statusBar().showMessage(
            "Pick the start point of the polyline.")

    def polyC(self, shapeList, *args):
        n_before = len(self.win.xyPtStack)
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if len(self.win.xyPtStack) == n_before:
            return
        pt = self.win.xyPtStack.pop()
        self.win.xyPtStack = []
        wp = self.win.activeWp
        if self._poly_prev is None:
            self._poly_prev = pt
            self.win.statusBar().showMessage(
                "Start set. Pick the next point "
                "(middle-click to end).")
            return
        wp.line(self._poly_prev, pt)
        self._poly_prev = pt
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            "Segment added. Pick the next point "
            "(middle-click to end).")

    def _poly_preview_builder(self, wp, uv):
        prev = getattr(self, "_poly_prev", None)
        if prev is None:
            return None
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        g1 = self._uvpnt(wp, prev[0], prev[1])
        g2 = self._uvpnt(wp, uv[0], uv[1])
        if g1.Distance(g2) < 1.0e-6:
            return None
        return BRepBuilderAPI_MakeEdge(g1, g2).Edge()

    def line(self):
        """Create a profile geometry line between two end points."""
        if len(self.win.xyPtStack) == 2:
            wp = self.win.activeWp
            pnt2 = self.win.xyPtStack.pop()
            pnt1 = self.win.xyPtStack.pop()
            wp.line(pnt1, pnt2)
            self.win.xyPtStack = []
            self._preview_stop()
            self._preview_start(self.lineC, self._line_preview_builder)
            self.win.draw_wp(self.win.activeWpUID)
        else:
            self.win.registerCallback(self.lineC)
            self._preview_start(self.lineC, self._line_preview_builder)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            self.win.lineEdit.setFocus()
            statusText = "Select 2 end points for line."
            self.win.statusBar().showMessage(statusText)

    def lineC(self, shapeList, *args):
        """callback (collector) for line"""
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) == 2:
            self.line()

    def rect(self):
        """Create a profile geometry rectangle from two diagonally opposite corners."""
        if len(self.win.xyPtStack) == 2:
            wp = self.win.activeWp
            pnt2 = self.win.xyPtStack.pop()
            pnt1 = self.win.xyPtStack.pop()
            wp.rect(pnt1, pnt2)
            self.win.xyPtStack = []
            self._preview_stop()
            self._preview_start(self.rectC, self._rect_preview_builder)
            self.win.draw_wp(self.win.activeWpUID)
        else:
            self.win.registerCallback(self.rectC)
            self._preview_start(self.rectC, self._rect_preview_builder)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            self.win.lineEdit.setFocus()
            statusText = "Select 2 points for Rectangle."
            self.win.statusBar().showMessage(statusText)

    def rectC(self, shapeList, *args):
        """callback (collector) for rect"""
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) == 2:
            self.rect()

    def circle(self):
        """Create a geometry circle from cntr & rad or cntr & pnt on circle."""
        wp = self.win.activeWp
        if len(self.win.xyPtStack) == 2:
            p2 = self.win.xyPtStack.pop()
            p1 = self.win.xyPtStack.pop()
            rad = wp.p2p_dist(p1, p2)
            if not wp.circle(p1, rad, constr=False):
                self._zero_radius_msg(p1, p2)
            self.win.xyPtStack = []
            self.win.floatStack = []
            self._preview_stop()
            self._preview_start(self.circleC, self._circle_preview_builder)
            self.win.draw_wp(self.win.activeWpUID)
        elif self.win.xyPtStack and self.win.floatStack:
            pnt = self.win.xyPtStack.pop()
            rad = self.win.floatStack.pop() * self.win.unitscale
            if not wp.circle(pnt, rad, constr=False):
                self._zero_radius_msg(pnt, None)
            self.win.xyPtStack = []
            self.win.floatStack = []
            self._preview_stop()
            self._preview_start(self.circleC, self._circle_preview_builder)
            self.win.draw_wp(self.win.activeWpUID)
        else:
            self.win.registerCallback(self.circleC)
            self._preview_start(self.circleC, self._circle_preview_builder)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            self.win.floatStack = []
            self.win.lineEditStack = []
            self.win.lineEdit.setFocus()
            statusText = "Pick center and enter radius or pick center & 2nd point."
            self.win.statusBar().showMessage(statusText)

    def circleC(self, shapeList, *args):
        """callback (collector) for circle"""
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) == 2:
            self.circle()
        if self.win.xyPtStack and self.win.floatStack:
            self.circle()

    def arcc2p(self):
        """Create an arc from center pt, start pt and end pt."""
        wp = self.win.activeWp
        if len(self.win.xyPtStack) == 3:
            pe = self.win.xyPtStack.pop()
            ps = self.win.xyPtStack.pop()
            pc = self.win.xyPtStack.pop()
            wp.arcc2p(pc, ps, pe)
            self.win.xyPtStack = []
            self.win.floatStack = []
            self.win.draw_wp(self.win.activeWpUID)
        else:
            self.win.registerCallback(self.arcc2pC)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            statusText = "Pick center of arc, then start then end point."
            self.win.statusBar().showMessage(statusText)

    def arcc2pC(self, shapeList, *args):
        """callback (collector) for arcc2p"""
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        if len(self.win.xyPtStack) == 3:
            self.arcc2p()

    def arc3p(self):
        """Create an arc: pick BOTH END POINTS first, then a point on
        the arc between them (Session 62, Doug's preferred Pyurcad
        order -- previously end / on-arc / end). This ordering is
        what makes the rubber band natural: after the first pick a
        rubber line follows the cursor; after the second, the ARC
        ITSELF follows, with the cursor as the live third point --
        driven by the step-1 screen_to_uv bridge."""
        wp = self.win.activeWp
        if len(self.win.xyPtStack) == 3:
            p_on = self.win.xyPtStack.pop()
            pe2 = self.win.xyPtStack.pop()
            pe1 = self.win.xyPtStack.pop()
            # GC_MakeArcOfCircle(P1, P2, P3) = arc P1 -> P3 THROUGH P2
            wp.arc3p(pe1, p_on, pe2)
            self.win.xyPtStack = []
            self.win.floatStack = []
            # Seamless restart (Session 62, Doug's suggestion): the
            # operation stays live -- reset the preview and re-prompt
            # so the next arc starts immediately. End Operation exits.
            self._preview_stop()
            self._preview_start(self.arc3pC,
                                self._arc_preview_builder)
            self.win.draw_wp(self.win.activeWpUID)
            self.win.statusBar().showMessage(
                "Arc created. Pick 2 end points for the next arc "
                "(or End Operation).")
        else:
            self.win.registerCallback(self.arc3pC)
            self.display.SetSelectionModeVertex()
            self.win.xyPtStack = []
            self._preview_start(self.arc3pC,
                                self._arc_preview_builder)
            statusText = "Pick 2 end points, then a point on the arc."
            self.win.statusBar().showMessage(statusText)

    def arc3pC(self, shapeList, *args):
        """Callback (collector) for arc3p -- first tool on ENGINE
        INPUT (step 3): the click lands where the hover marker
        showed, snapped or free, pre-built vertices not required."""
        n_before = len(self.win.xyPtStack)
        if not self.add_snap_pt_to_xyPtStack(args):
            self.add_vertex_to_xyPtStack(shapeList)
        self.win.lineEdit.setFocus()
        if self.win.lineEditStack:
            self.processLineEdit()
        # Per-pick acknowledgement -- only when a point was actually
        # ADDED this click (a rejected no-catch click keeps its own
        # hint on the status bar instead of being overwritten)
        n = len(self.win.xyPtStack)
        if n == n_before:
            return
        if n == 1:
            self.win.statusBar().showMessage(
                "End point 1 set. Pick the second end point.")
        elif n == 2:
            self.win.statusBar().showMessage(
                "End point 2 set. Pick a point on the arc.")
        if n == 3:
            self.arc3p()

    # --- GENERIC live preview (Session 62): one mechanism, any tool ---
    # A tool starts a preview with _preview_start(owner_cb, builder);
    # builder(wp, uv) returns the preview TopoDS shape for the current
    # cursor (or None to keep the last one). Self-cleaning: if the
    # owner is no longer the registered callback, the first stray move
    # erases and unregisters. Grown from the arc's dedicated preview,
    # generalized when Doug asked for rectangle rubber lines -- now
    # arc, line, rect, and circle all ride the same few lines.

    def _preview_start(self, owner_cb, builder, style="geom"):
        self._preview_stop()  # single registration, always (Session
        # 63: starting tool B while tool A's preview awaited its lazy
        # cleanup left DUPLICATE move callbacks -- the root of the
        # 'NoneType is not callable' crash)
        # style 'geom': BRIGHT YELLOW solid (geometry rubber).
        # style 'constr': DASHED MAGENTA, indistinguishable from a
        # final cline (Session 63, Doug: construction rubber
        # previews exactly what will exist -- yellow is for
        # geometry rubber ONLY).
        self._prev_owner = owner_cb
        self._prev_builder = builder
        self._prev_style = style
        self._prev_ais = None
        try:
            self.win.canvas.register_move_callback(self._preview_move)
        except Exception:
            pass

    def _preview_stop(self):
        try:
            self.win.canvas.unregister_move_callback(self._preview_move)
        except Exception:
            pass
        try:
            self._preview_erase_shapes()
            self.display.Context.UpdateCurrentViewer()
        except Exception:
            pass
        self._prev_ais = None  # legacy field, kept harmless
        self._prev_owner = None
        self._prev_builder = None

    def _preview_move(self, x, y):
        try:
            if (getattr(self, "_prev_builder", None) is None
                    or self.win.registeredCallback is None):
                self._preview_stop()
                return
            if self.win.registeredCallback != getattr(self, "_prev_owner",
                                                      None):
                self._preview_stop()
                return
            wp = self.win.activeWp
            if wp is None:
                return
            from snap_engine import screen_to_uv
            uv = screen_to_uv(self.win.canvas.view, x, y, wp.gpPlane)
            if uv is None:
                return
            result = self._prev_builder(wp, uv)
            # Normalize: None -> [], shape -> [(shape, default)],
            # (shape, style) -> [pair], list -> as-is. A builder may
            # now show SEVERAL shapes in SEVERAL styles at once
            # (Session 63, Doug: the 2nd-line pick wants BOTH the
            # yellow marker AND the magenta proposal).
            default_style = getattr(self, "_prev_style", "geom")
            if result is None:
                pairs = []
            elif isinstance(result, list):
                pairs = [p for p in result if p and p[0] is not None]
            elif isinstance(result, tuple):
                pairs = [] if result[0] is None else [result]
            else:
                pairs = [(result, default_style)]
            context = self.display.Context
            cur = getattr(self, "_prev_ais_list", [])
            cur_styles = [s for (_a, s) in cur]
            new_styles = [s for (_s, s) in pairs]
            if not pairs:
                # cursor left every candidate: the glyph must go
                # (Doug: 'the glyph should go away when the cursor
                # is no longer within catch distance')
                if cur:
                    self._preview_erase_shapes()
                    context.UpdateCurrentViewer()
                return
            if cur_styles == new_styles:
                # same shape count & styles: reuse via SetShape
                for (ais, _s), (shape, _s2) in zip(cur, pairs):
                    ais.SetShape(shape)
                    context.Redisplay(ais, False)
            else:
                self._preview_erase_shapes()
                from OCP.AIS import AIS_Shape
                from OCP.Quantity import (Quantity_Color,
                                          Quantity_TypeOfColor,
                                          Quantity_NOC_MAGENTA1)
                new_list = []
                for shape, style in pairs:
                    ais = AIS_Shape(shape)
                    if style == "constr":
                        try:
                            from OCP.Prs3d import Prs3d_LineAspect
                            from OCP.Aspect import Aspect_TypeOfLine
                            drw = ais.Attributes()
                            asp = Prs3d_LineAspect(
                                Quantity_Color(Quantity_NOC_MAGENTA1),
                                Aspect_TypeOfLine.Aspect_TOL_DASH,
                                1.0)
                            drw.SetLineAspect(asp)
                            drw.SetWireAspect(asp)
                            ais.SetAttributes(drw)
                        except Exception:
                            pass
                    context.Display(ais, False)
                    try:
                        self.win.canvas._display.add_never_pick(ais)
                    except Exception:
                        pass
                    try:
                        if style == "constr":
                            context.SetColor(
                                ais,
                                Quantity_Color(Quantity_NOC_MAGENTA1),
                                False)
                        else:
                            context.SetColor(
                                ais,
                                Quantity_Color(
                                    1.0, 1.0, 0.0,
                                    Quantity_TypeOfColor
                                    .Quantity_TOC_RGB),
                                False)
                        context.Deactivate(ais)
                    except Exception:
                        pass
                    new_list.append((ais, style))
                self._prev_ais_list = new_list
            context.UpdateCurrentViewer()
        except Exception as e:
            if not getattr(self, "_prev_warned", False):
                print(f"[preview] disabled after error: {e}")
                self._prev_warned = True
            self._preview_stop()

    def _preview_erase_shapes(self):
        context = self.display.Context
        for ais, _style in getattr(self, "_prev_ais_list", []):
            try:
                context.Erase(ais, False)
            except Exception:
                pass
            try:
                self.win.canvas._display.remove_never_pick(ais)
            except Exception:
                pass
        self._prev_ais_list = []

    # --- per-tool preview builders ---

    def _uvpnt(self, wp, u, v):
        from OCP.gp import gp_Pnt
        return gp_Pnt(u, v, 0).Transformed(wp.Trsf)

    def _arc_preview_builder(self, wp, uv):
        n = len(self.win.xyPtStack)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        if n == 1:
            p1 = self.win.xyPtStack[0]
            g1 = self._uvpnt(wp, p1[0], p1[1])
            g2 = self._uvpnt(wp, uv[0], uv[1])
            if g1.Distance(g2) < 1.0e-6:
                return None
            return BRepBuilderAPI_MakeEdge(g1, g2).Edge()
        if n == 2:
            from OCP.GC import GC_MakeArcOfCircle
            e1, e2 = self.win.xyPtStack[0], self.win.xyPtStack[1]
            g1 = self._uvpnt(wp, e1[0], e1[1])
            g3 = self._uvpnt(wp, e2[0], e2[1])
            g2 = self._uvpnt(wp, uv[0], uv[1])
            maker = GC_MakeArcOfCircle(g1, g2, g3)
            if not maker.IsDone():
                return None
            return BRepBuilderAPI_MakeEdge(maker.Value()).Edge()
        return None

    def _line_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 1:
            return None
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        p1 = self.win.xyPtStack[0]
        g1 = self._uvpnt(wp, p1[0], p1[1])
        g2 = self._uvpnt(wp, uv[0], uv[1])
        if g1.Distance(g2) < 1.0e-6:
            return None
        return BRepBuilderAPI_MakeEdge(g1, g2).Edge()

    def _rect_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 1:
            return None
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
        p1 = self.win.xyPtStack[0]
        u1, v1 = p1[0], p1[1]
        u2, v2 = uv[0], uv[1]
        if abs(u2 - u1) < 1.0e-6 or abs(v2 - v1) < 1.0e-6:
            return None  # degenerate rectangle -- keep last preview
        poly = BRepBuilderAPI_MakePolygon()
        for cu, cv in ((u1, v1), (u2, v1), (u2, v2), (u1, v2)):
            poly.Add(self._uvpnt(wp, cu, cv))
        poly.Close()
        return poly.Wire()

    def _circle_preview_builder(self, wp, uv):
        if len(self.win.xyPtStack) != 1:
            return None
        from OCP.gp import gp_Circ, gp_Ax2
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        pc = self.win.xyPtStack[0]
        r = ((uv[0] - pc[0]) ** 2 + (uv[1] - pc[1]) ** 2) ** 0.5
        if r < 1.0e-6:
            return None
        center = self._uvpnt(wp, pc[0], pc[1])
        circ = gp_Circ(gp_Ax2(center, wp.wDir), r)
        return BRepBuilderAPI_MakeEdge(circ).Edge()

    def geom(self):
        pass

    #############################################
    #
    # 2D Delete functions
    #
    #############################################

    def delCl(self):
        """Delete a 2D CONSTRUCTION element -- engine ENTITY PICK
        (Session 63). The click resolves to the nearest construction
        entity by CURVE distance (the same ranking Ctrl+Shift center
        mode uses); no OCCT selection is involved, so this tool
        structurally CANNOT delete geometry -- and delEl structurally
        cannot delete construction -- which closes both c/g filter
        items from the to-do list. (Historical note: this tool was a
        known TODO since the original port -- AIS_Line identification
        never worked; the engine dissolved the problem rather than
        solving it.)"""
        self.win.registerCallback(self.delClC)
        self.win.lineEdit.setFocus()
        self._preview_start(self.delClC,
                            self._delcl_preview_builder)
        self.win.statusBar().showMessage(
            "Pick a construction element to delete "
            "(middle-click to end).")

    def _delcl_preview_builder(self, wp, uv):
        import math as _m
        hit = self._nearest_constr_entity(wp, uv, self._snap_tol())
        if hit is None:
            return None
        kind, key = hit
        if kind == "cline":
            import workplane as wpm
            p = wpm.proj_pt_on_line(key, uv)
        elif kind == "cseg":
            (x1, y1), (x2, y2) = key
            dx, dy = x2 - x1, y2 - y1
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1.0e-18 else max(
                0.0, min(1.0, ((uv[0] - x1) * dx
                               + (uv[1] - y1) * dy) / l2))
            p = (x1 + t * dx, y1 + t * dy)
        else:  # ccirc / carc: rim point
            pc = key[0]
            r = key[1]
            dc = _m.hypot(uv[0] - pc[0], uv[1] - pc[1])
            if dc < 1.0e-9:
                return None
            p = (pc[0] + (uv[0] - pc[0]) * r / dc,
                 pc[1] + (uv[1] - pc[1]) * r / dc)
        mk = self._pick_marker(wp, p)
        return (mk, "geom") if mk is not None else None

    def delClC(self, shapeList, *args):
        """Callback (collector) for delCl -- entity pick by click."""
        uv = self.gesture_uv_from_args(args)
        wp = self.win.activeWp
        if uv is None or wp is None:
            return
        try:
            from snap_engine import SNAP_PIXELS
            tol = abs(self.win.canvas.view.Convert(SNAP_PIXELS))
        except Exception:
            tol = 1.0
        hit = self._nearest_constr_entity(wp, uv, tol)
        if hit is None:
            self.win.statusBar().showMessage(
                "No construction element there -- pick closer "
                "(middle-click to end).", 3000)
            return
        kind, key = hit
        try:
            if kind == "cline":
                wp.clines.discard(key)
            elif kind == "ccirc":
                wp.ccircs.discard(key)
            elif kind == "carc":
                wp.carcs.remove(key)
            elif kind == "cseg":
                wp.csegs.remove(key)
        except (KeyError, ValueError):
            pass
        self.win.draw_wp(self.win.activeWpUID)
        self.win.statusBar().showMessage(
            f"Construction {kind} deleted. Pick another "
            "(middle-click to end).")

    def _nearest_constr_entity(self, wp, uv, tol):
        """Nearest construction entity to uv by curve distance.
        Returns (kind, key) or None."""
        import math as _m
        best = [None, None]

        def consider(kind, key, d):
            if d <= tol and (best[1] is None or d < best[1]):
                best[0] = (kind, key)
                best[1] = d

        for cl in wp.clines:
            a, b, c = cl
            den = _m.hypot(a, b)
            if den < 1.0e-12:
                continue
            consider("cline", cl,
                     abs(a * uv[0] + b * uv[1] + c) / den)
        for cs in wp.csegs:
            (x1, y1), (x2, y2) = cs
            dx, dy = x2 - x1, y2 - y1
            l2 = dx * dx + dy * dy
            if l2 < 1.0e-18:
                continue
            t = ((uv[0] - x1) * dx + (uv[1] - y1) * dy) / l2
            t = max(0.0, min(1.0, t))
            consider("cseg", cs,
                     _m.hypot(uv[0] - (x1 + t * dx),
                              uv[1] - (y1 + t * dy)))
        for cc in wp.ccircs:
            pc, r = cc
            consider("ccirc", cc,
                     abs(_m.hypot(uv[0] - pc[0], uv[1] - pc[1]) - r))
        try:
            from snap_engine import _on_arc
        except Exception:
            _on_arc = None
        for ca in wp.carcs:
            pc, r, a0, a1 = ca
            dc = _m.hypot(uv[0] - pc[0], uv[1] - pc[1])
            if dc < 1.0e-9:
                continue
            onp = (pc[0] + (uv[0] - pc[0]) * r / dc,
                   pc[1] + (uv[1] - pc[1]) * r / dc)
            if _on_arc is None or _on_arc(onp, pc, a0, a1):
                consider("carc", ca, abs(dc - r))
        return best[0]

    # ---- Translate / Rotate (pyurcad translate, rotate) ----
    # Select profile elements, then either move them or make an array.
    # The arithmetic lives in xform2d.py (plain Python, tested offline).
    # Number = TOTAL items incl. the original (as in the 3D arrays):
    # 1 = just move; 6 at 60 deg = original + 5 copies.

    _XF_YELLOW = (1.0, 1.0, 0.0)
    _XF_ORANGE = (1.0, 0.45, 0.0)   # = MoveFaceDialog.PICK_RGB
    _XF_TOPMOST = True

    def translate(self):
        self._xf_start("translate")

    def translateC(self, shapeList, *args):
        self._xf_callback(shapeList, args)

    def rotate(self):
        self._xf_start("rotate")

    def rotateC(self, shapeList, *args):
        self._xf_callback(shapeList, args)

    def _xf_start(self, kind):
        self._xf_stop_move()
        self._xf_erase()
        cb = self.translateC if kind == "translate" else self.rotateC
        self.win.registerCallback(cb)
        self.win.lineEdit.setFocus()
        self.win.xyPtStack = []
        try:
            self.win.canvas.register_move_callback(self._xf_move)
        except Exception:
            pass
        self._xf_reset(kind)

    def _xf_stop_move(self):
        try:
            self.win.canvas.unregister_move_callback(self._xf_move)
        except Exception:
            pass

    def _xf_reset(self, kind, prefix=""):
        """Back to the first step (select), like the other 2D tools."""
        self._xf_erase()
        self._xf = {"kind": kind, "stage": "select", "items": [],
                    "n": 1, "p1": None, "center": None, "angle": None}
        try:
            self.display.SetSelectionModeEdge()
        except Exception:
            pass
        self._xf_prompt(prefix)

    def _xf_prompt(self, prefix=""):
        st = self._xf
        n = st["n"]
        stage = st["stage"]
        if stage == "select":
            txt = f"Select elements ({len(st['items'])}); Enter when done"
            if n > 1:
                txt += f"; total {n}"
            txt += ". ? = help"
        elif stage == "from":
            txt = "Pick FROM point (or type x,y)"
        elif stage == "to":
            txt = "Pick TO point (or type x,y)"
            if n > 1:
                txt += f" [{n} items]"
        elif stage == "center":
            txt = "Pick center of rotation (or type x,y)"
        elif st["angle"] is not None:
            txt = (f"Angle {st['angle']:g}: Enter to apply, "
                   "or type another")
        else:
            txt = "Type angle in degrees, then Enter"
            if n > 1:
                txt += f" [step, {n} items]"
        self.win.statusBar().showMessage((prefix + " -- " if prefix
                                          else "") + txt)

    def _xf_show_help(self):
        """Type ? + Enter: the full explanation, in a window that can stay
        open while you work."""
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox
        box = QMessageBox(self.win)
        box.setWindowTitle("Translate / Rotate")
        box.setText(
            "<h3>Translate and Rotate</h3>"
            "<p>Move geometry elements (lines, circles, arcs), or make an "
            "<b>array</b> of them. Construction lines and circles are not "
            "touched.</p>"
            "<ol>"
            "<li><b>Select</b> the elements: click, or box select. They "
            "turn orange. Click a selected element again to un-select "
            "it.</li>"
            "<li>For an array, <b>type the total number of items</b> "
            "(the original counts as one) and press Enter. Typing nothing "
            "and pressing Enter means 1: just move. You can type the "
            "number before or after selecting.</li>"
            "<li><b>Translate:</b> pick the FROM point, then the TO point "
            "(a yellow preview follows the cursor). In an array, FROM to "
            "TO is the spacing between items.<br>"
            "<b>Rotate:</b> pick the center, then type the angle in "
            "degrees (counter-clockwise is positive, looking down the "
            "workplane). Enter shows a preview; Enter again applies. In "
            "an array the angle is the step between items.</li>"
            "</ol>"
            "<p>Points can also be typed as <b>x,y</b>. Example: 6 slots, "
            "60 degrees apart = total 6, angle 60.</p>"
            "<p>This cannot be undone with Ctrl+Z. Middle-click ends the "
            "tool.</p>")
        box.setModal(False)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._xf_help_box = box
        box.show()

    def _xf_msg(self, text):
        self.win.statusBar().showMessage(text)

    # -- display helpers: one orange "selected" AIS, one yellow ghost --

    def _xf_show(self, name, shape, rgb):
        """Show (or update) the single AIS called name."""
        if not hasattr(self, "_xf_ais"):
            self._xf_ais = {}
        context = self.display.Context
        ais = self._xf_ais.get(name)
        if ais is not None:
            try:
                ais.SetShape(shape)
                context.Redisplay(ais, False)
                context.UpdateCurrentViewer()
                return
            except Exception:
                self._xf_ais.pop(name, None)
        from OCP.AIS import AIS_Shape
        from OCP.Quantity import Quantity_Color, Quantity_TypeOfColor
        ais = AIS_Shape(shape)
        context.Display(ais, False)
        try:
            self.win.canvas._display.add_never_pick(ais)
        except Exception:
            pass
        try:
            context.SetColor(ais, Quantity_Color(
                rgb[0], rgb[1], rgb[2],
                Quantity_TypeOfColor.Quantity_TOC_RGB), False)
            context.Deactivate(ais)
        except Exception:
            pass
        if name == "hi":
            # the highlight lies exactly on the black profile edges:
            # thicken it and draw it in the topmost layer so it wins
            try:
                ais.SetWidth(3.0)
            except Exception:
                pass
            try:
                from OCP.Graphic3d import Graphic3d_ZLayerId_Topmost
                context.SetZLayer(ais, Graphic3d_ZLayerId_Topmost)
            except Exception as e:
                print(f"[translate/rotate] topmost layer: {e}")
        self._xf_ais[name] = ais
        context.UpdateCurrentViewer()

    def _xf_erase(self, names=("ghost", "hi")):
        ais_map = getattr(self, "_xf_ais", None)
        if not ais_map:
            return
        context = self.display.Context
        for name in names:
            ais = ais_map.pop(name, None)
            if ais is None:
                continue
            try:
                context.Remove(ais, False)
            except Exception:
                pass
            try:
                self.win.canvas._display.remove_never_pick(ais)
            except Exception:
                pass
        try:
            context.UpdateCurrentViewer()
        except Exception:
            pass

    @staticmethod
    def _xf_compound(edges):
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        builder = BRep_Builder()
        comp = TopoDS_Compound()
        builder.MakeCompound(comp)
        for e in edges:
            builder.Add(comp, e)
        return comp

    def _xf_show_selected(self):
        st = self._xf
        if not st["items"]:
            self._xf_erase(("hi",))
            return
        self._xf_erase(("hi",))    # rebuild, never update in place
        self._xf_show("hi", self._xf_compound(
            [e for (_p, e) in st["items"]]), self._XF_ORANGE)

    def _xf_show_ghost(self, sets):
        wp = self.win.activeWp
        edges = [wp._edge_from_prim(p) for s in sets for p in s]
        if not edges:
            self._xf_erase(("ghost",))
            return
        self._xf_show("ghost", self._xf_compound(edges), self._XF_YELLOW)

    def _xf_move(self, x, y):
        """Cursor moved: while picking the TO point, ghost the result."""
        try:
            st = getattr(self, "_xf", None)
            cb = self.win.registeredCallback
            if st is None or cb is None or getattr(
                    cb, "__name__", "") not in ("translateC", "rotateC"):
                # the tool ended (End Operation / another tool): tidy up
                self._xf_stop_move()
                self._xf_erase()
                return
            if st["kind"] != "translate" or st["stage"] != "to":
                return
            wp = self.win.activeWp
            if wp is None:
                return
            from snap_engine import screen_to_uv
            uv = screen_to_uv(self.win.canvas.view, x, y, wp.gpPlane)
            if uv is None:
                return
            import xform2d as X
            p1 = st["p1"]
            try:
                sets, _mv = X.translate_sets(
                    [p for (p, _e) in st["items"]], st["n"],
                    uv[0] - p1[0], uv[1] - p1[1])
            except ValueError:
                self._xf_erase(("ghost",))
                return
            self._xf_show_ghost(sets)
        except Exception as e:
            if not getattr(self, "_xf_warned", False):
                print(f"[translate/rotate preview] disabled: {e}")
                self._xf_warned = True
            self._xf_stop_move()
            self._xf_erase(("ghost",))

    # -- the callback: one function for both tools, driven by stage --

    def _xf_point(self, entry, args):
        """A point from a typed 'x,y' or from a snap click; else None."""
        if entry is not None:
            if entry[0] == "pt":
                return entry[1]
            self._xf_msg("Pick a point, or type it as x,y.")
            return None
        return self._catch_pt(args)

    def _xf_callback(self, shapeList, args):
        import xform2d as X
        st = getattr(self, "_xf", None)
        wp = self.win.activeWp
        if st is None or wp is None:
            return
        entry = None
        if self.win.lineEditStack:
            text = self.win.lineEditStack.pop()
            if text.strip() == "?":
                self._xf_show_help()
                return
            entry = X.parse_entry(text, self.win.unitscale)
        stage = st["stage"]

        if stage == "select":
            self._xf_select(wp, shapeList, entry)
            return

        if stage == "from":
            p = self._xf_point(entry, args)
            if p is None:
                return
            st["p1"] = p
            st["stage"] = "to"
            self._xf_prompt()
            return

        if stage == "to":
            p = self._xf_point(entry, args)
            if p is None:
                return
            self._xf_apply(wp, p[0] - st["p1"][0], p[1] - st["p1"][1])
            return

        if stage == "center":
            p = self._xf_point(entry, args)
            if p is None:
                return
            st["center"] = p
            st["stage"] = "angle"
            self._xf_prompt()
            return

        # stage == "angle": a typed number previews, Enter applies
        if entry is None:
            return          # clicks mean nothing here
        if entry[0] == "num":
            st["angle"] = entry[1]
            try:
                sets, _mv = X.rotate_sets(
                    [p for (p, _e) in st["items"]], st["n"], entry[1],
                    st["center"])
                self._xf_show_ghost(sets)
            except ValueError as e:
                self._xf_erase(("ghost",))
                st["angle"] = None
                self._xf_msg(str(e))
                return
            self._xf_prompt()
        elif entry[0] == "empty":
            if st["angle"] is None:
                self._xf_msg("Type the angle in degrees first.")
            else:
                self._xf_apply(wp, st["angle"])
        else:
            self._xf_msg("Type the angle as a number of degrees.")

    def _xf_select(self, wp, shapeList, entry):
        st = self._xf
        if entry is not None:
            if entry[0] == "num":
                x = entry[1]
                if x != int(x) or not (1 <= x <= 999):
                    self._xf_msg("Total must be a whole number, 1 to 999.")
                    return
                st["n"] = int(x)
            elif entry[0] != "empty":
                self._xf_msg("Select elements, then press Enter.")
                return
            if not st["items"]:
                self._xf_prompt("Nothing selected yet")
                return
            # selection done -> on to the points
            st["stage"] = "from" if st["kind"] == "translate" else "center"
            try:
                self.display.SetSelectionModeNeutral()
                self.display.Context.ClearSelected(False)
            except Exception:
                pass
            self._xf_prompt()
            return
        boxing = getattr(self.display, "box_selecting", False)
        ignored = 0
        for shape in shapeList:
            idx = None
            for i, (_p, e) in enumerate(wp._elements):
                if e.IsSame(shape):
                    idx = i
                    break
            if idx is None:
                ignored += 1
                continue
            prim, edge = wp._elements[idx]
            held = [j for j, (_q, e2) in enumerate(st["items"])
                    if e2.IsSame(edge)]
            if held:
                if not boxing:      # clicking a selected element again
                    del st["items"][held[0]]    # un-selects it
                continue
            st["items"].append((dict(prim), edge))
        if boxing:
            # highlight once the box select is over (see delElC)
            if not getattr(self, "_xf_hi_pending", False):
                self._xf_hi_pending = True
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, self._xf_hi_deferred)
        else:
            self._xf_show_selected()
        self._xf_refocus()
        self._xf_prompt("Not a geometry element on this workplane" if ignored and not st["items"] else "")

    def _xf_refocus(self):
        """Give the keyboard back to the line edit (the viewport click
        took it), once the click has been fully handled."""
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self.win.lineEdit.setFocus)

    def _xf_hi_deferred(self):
        self._xf_hi_pending = False
        st = getattr(self, "_xf", None)
        if st is not None and st["stage"] == "select" \
                and self.win.registeredCallback is not None:
            self._xf_show_selected()
            self._xf_prompt()
            self.win.lineEdit.setFocus()

    def _xf_apply(self, wp, a, b=None):
        """translate: a, b = du, dv.  rotate: a = angle in degrees."""
        import xform2d as X
        st = self._xf
        prims = [p for (p, _e) in st["items"]]
        n = st["n"]
        try:
            if st["kind"] == "translate":
                sets, is_move = X.translate_sets(prims, n, a, b)
            else:
                sets, is_move = X.rotate_sets(prims, n, a, st["center"])
            for s in sets:      # build every edge BEFORE changing anything
                for p in s:
                    wp._edge_from_prim(p)
        except ValueError as e:
            self._xf_msg(str(e))
            return
        except Exception as e:
            self._xf_msg(f"Could not build the result: {e}")
            return
        if is_move:
            for (_p, e) in st["items"]:
                wp.remove_edge(e)
        for s in sets:
            for p in s:
                wp.add_prim(p)
        self.win.draw_wp(self.win.activeWpUID)
        k = len(st["items"])
        if is_move:
            done = f"{k} {'moved' if st['kind'] == 'translate' else 'rotated'}"
        else:
            done = f"Array of {n} made"
        self._xf_reset(st["kind"], done)

    def delEl(self):
        """Delete selected geometry profile element."""
        wp = self.win.activeWp
        if self.win.shapeStack:
            while self.win.shapeStack:
                shape = self.win.shapeStack.pop()
                # Use IsSame() instead of Python 'in'/remove() -- TopoDS
                # shapes may be different Python objects but the same
                # underlying geometry (same class of bug already fixed
                # in kodacad.py's fillet()). Confirmed directly: the
                # pick worked, but 'shape in wp.edgeList' silently never
                # matched, so nothing was ever actually removed.
                wp.remove_edge(shape)
            self.win.redraw()
        else:
            self.win.registerCallback(self.delElC)
            self.display.SetSelectionModeEdge()
            self.win.xyPtStack = []
            statusText = "Select a geometry profile element to delete."
            self.win.statusBar().showMessage(statusText)

    def delElC(self, shapeList, *args):
        """Callback (collector) for delEl"""
        for shape in shapeList:
            self.win.shapeStack.append(shape)
        if getattr(self.display, "box_selecting", False):
            # A box select delivers the shapes one by one while the
            # viewer is still walking its selection list; deleting and
            # redrawing right now crashed it (segfault, Dec 2). Wait
            # until the walk is over, then delete them all at once.
            if not getattr(self, "_del_pending", False):
                self._del_pending = True
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, self._delEl_deferred)
            return
        if self.win.shapeStack:
            self.delEl()

    def _delEl_deferred(self):
        self._del_pending = False
        if self.win.registeredCallback is not None \
                and self.win.shapeStack:
            self.delEl()
