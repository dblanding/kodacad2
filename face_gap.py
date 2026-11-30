"""
face_gap.py -- how far must a face move to reach a target face?
(Move Face "To Face" mode, Milestone 1.)

Two layers, so the arithmetic can be tested without OCP:

* describe_face(face)  -- OCP layer. Reads a TopoDS_Face (in WORLD
  coordinates: a displayed part's faces carry the part's location, and
  BRep_Tool.Surface_s applies it) and returns a plain dict:
      {'kind': 'plane',    'p': (x,y,z), 'n': (x,y,z)}      n = outward normal
      {'kind': 'cylinder', 'p': (x,y,z), 'a': (x,y,z), 'r': radius,
                           'convex': True/False}
      {'kind': '<other>'}
  Lengths are internal units (mm).
* gap_to_face(src_list, tgt) -- pure arithmetic on those dicts. Returns
  (gap, "") on success or (None, message).

Sign convention = Move Face's: the gap is the distance to move the face
ALONG ITS OUTWARD NORMAL, so + adds material and - removes it.
  plane    : (P_target - P_face) . n_face
  cylinder : +(R_t - R_f) for a convex face (a boss: outward = away from
             the axis), -(R_t - R_f) for a concave one (a hole: outward
             = toward the axis).
"""
import math

TILT_MAX_DEG = 80.0        # steeper than this is refused
COS_TOL = 1.0 - 1.0e-7     # normals/axes parallel to within ~0.03 degrees
LEN_TOL = 1.0e-4           # mm: coaxial distance; agreement between faces
KIND_NAMES = {"plane": "plane", "cylinder": "cylinder"}


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(a):
    return math.sqrt(_dot(a, a))


def _kind_text(d):
    k = d.get("kind", "?")
    return KIND_NAMES.get(k, f"{k} surface")


def gap_one(src, tgt):
    """(gap, "") or (None, reason) for one picked face vs the target."""
    ks, kt = src.get("kind"), tgt.get("kind")
    if ks == "plane" and kt == "plane":
        c = _dot(src["n"], tgt["n"])
        if abs(c) < COS_TOL:
            ang = math.degrees(math.acos(min(1.0, abs(c))))
            return None, (f"The target plane is tilted {ang:.2f} degrees "
                          f"to the picked face. Tilting works on one picked "
                          f"plane at a time.")
        return _dot(_sub(tgt["p"], src["p"]), src["n"]), ""
    if ks == "cylinder" and kt == "cylinder":
        if abs(_dot(src["a"], tgt["a"])) < COS_TOL:
            return None, ("The two cylinders' axes are not parallel. "
                          "To Face handles only coaxial cylinders so far.")
        d = _sub(tgt["p"], src["p"])
        along = _dot(d, src["a"])
        off = _norm((d[0] - along * src["a"][0],
                     d[1] - along * src["a"][1],
                     d[2] - along * src["a"][2]))
        if off > LEN_TOL:
            return None, (f"The two cylinders are not coaxial (axes "
                          f"{off:.4g} mm apart). To Face handles only "
                          f"coaxial cylinders so far.")
        dr = tgt["r"] - src["r"]
        return (dr if src["convex"] else -dr), ""
    return None, (f"To Face cannot join a {_kind_text(src)} to a "
                  f"{_kind_text(tgt)} yet (plane to plane and cylinder "
                  f"to cylinder only).")


def gap_to_face(src_list, tgt):
    """One gap for ALL picked faces (they all move by the same distance),
    or (None, reason)."""
    if not src_list:
        return None, "Pick the face(s) to move first."
    gaps = []
    for s in src_list:
        g, err = gap_one(s, tgt)
        if g is None:
            return None, err
        gaps.append(g)
    lo, hi = min(gaps), max(gaps)
    if hi - lo > LEN_TOL:
        return None, (f"The picked faces would each have to move a "
                      f"different distance ({lo:.4g} to {hi:.4g} mm); "
                      f"pick faces that are the same distance from the "
                      f"target.")
    return gaps[0], ""


# ---------------------------------------------------------------- OCP layer
def describe_face(face):
    """See module docstring. Never raises: returns {'kind': 'unknown'}
    (with 'why') when the face cannot be described."""
    try:
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder
        from OCP.GeomLProp import GeomLProp_SLProps
        from OCP.TopAbs import TopAbs_REVERSED
        ad = BRepAdaptor_Surface(face)
        t = ad.GetType()
        u = 0.5 * (ad.FirstUParameter() + ad.LastUParameter())
        v = 0.5 * (ad.FirstVParameter() + ad.LastVParameter())
        surf = BRep_Tool.Surface_s(face)      # located (world) surface
        props = GeomLProp_SLProps(surf, u, v, 1, 1.0e-6)
        if not props.IsNormalDefined():
            return {"kind": "unknown", "why": "no normal"}
        n = props.Normal()
        if face.Orientation() == TopAbs_REVERSED:
            n.Reverse()
        pt = surf.Value(u, v)
        p = (pt.X(), pt.Y(), pt.Z())
        nv = (n.X(), n.Y(), n.Z())
        if t == GeomAbs_Plane:
            return {"kind": "plane", "p": p, "n": nv}
        if t == GeomAbs_Cylinder:
            cyl = ad.Cylinder()
            ax = cyl.Axis()
            o, d = ax.Location(), ax.Direction()
            a = (d.X(), d.Y(), d.Z())
            o = (o.X(), o.Y(), o.Z())
            rel = _sub(p, o)
            al = _dot(rel, a)
            radial = (rel[0] - al * a[0], rel[1] - al * a[1],
                      rel[2] - al * a[2])
            return {"kind": "cylinder", "p": o, "a": a,
                    "r": cyl.Radius(), "convex": _dot(nv, radial) > 0.0}
        return {"kind": str(t).split(".")[-1].lower()}
    except Exception as e:
        return {"kind": "unknown", "why": f"{type(e).__name__}: {e}"}


# ------------------------------------------------------------------ tilting
def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = _norm(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def tilt_plan(src, tgt):
    """How to tilt plane `src` onto the NON-parallel plane `tgt`.
    Returns (plan, "")                for a usable tilt,
            (None, "")                when the planes are parallel (use gap),
            (None, message)           when it is refused.
    plan = {'theta': radians, 'D': pull direction, 'hinge': a point on the
    line where the two planes meet, 'nt': target normal (on src's side),
    'dt': target plane offset (nt . x = dt)}.
    D lies in the face, perpendicular to the hinge. With the neutral plane
    through the hinge and perpendicular to D, BRepOffsetAPI_DraftAngle with
    angle -theta lands the face on the target (probe_tilt.py, Nov 30)."""
    if src.get("kind") != "plane" or tgt.get("kind") != "plane":
        return None, ""
    nf = src["n"]
    nt = tgt["n"]
    c = _dot(nf, nt)
    if abs(c) >= COS_TOL:
        return None, ""
    if c < 0.0:
        nt = (-nt[0], -nt[1], -nt[2])
        c = -c
    theta = math.acos(min(1.0, c))
    if math.degrees(theta) > TILT_MAX_DEG:
        return None, (f"The target is tilted {math.degrees(theta):.1f} "
                      f"degrees to the picked face; tilts over "
                      f"{TILT_MAX_DEG:.0f} degrees are not supported.")
    hh = _cross(nf, nt)
    hn2 = _dot(hh, hh)
    d1 = _dot(nf, src["p"])
    d2 = _dot(nt, tgt["p"])
    a = _cross(nt, hh)
    b = _cross(hh, nf)
    hinge = ((d1 * a[0] + d2 * b[0]) / hn2,
             (d1 * a[1] + d2 * b[1]) / hn2,
             (d1 * a[2] + d2 * b[2]) / hn2)
    D = _unit(_cross(nf, _unit(hh)))
    return {"theta": theta, "D": D, "hinge": hinge, "nt": nt,
            "dt": d2}, ""


def _faces_of(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    out = []
    while ex.More():
        out.append(TopoDS.Face_s(ex.Current()))
        ex.Next()
    return out


def _area_in_plane(shape, n, d, tol=1.0e-5):
    """Total area of the faces of `shape` whose vertices all lie in the
    plane n . x = d."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    tot = 0.0
    for f in _faces_of(shape):
        ex = TopExp_Explorer(f, TopAbs_VERTEX)
        vs = []
        while ex.More():
            vs.append(BRep_Tool.Pnt_s(TopoDS.Vertex_s(ex.Current())))
            ex.Next()
        if vs and all(abs(_dot(n, (v.X(), v.Y(), v.Z())) - d) < tol
                      for v in vs):
            g = GProp_GProps()
            BRepGProp.SurfaceProperties_s(f, g)
            tot += g.Mass()
    return tot


def draft_to_plane(shape, face, plan):
    """Tilt `face` (a planar face of `shape`) onto the target plane with
    OCCT's draft operation. Returns (result_shape, "") or (None, reason).
    Refuses a result that is invalid, has a different number of faces
    (topology must not change) or whose face did not land on the target."""
    try:
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
        from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
        D, hp = plan["D"], plan["hinge"]
        dr = BRepOffsetAPI_DraftAngle(shape)
        dr.Add(face, gp_Dir(*D), -plan["theta"],
               gp_Pln(gp_Pnt(*hp), gp_Dir(*D)))
        dr.Build()
        if not dr.IsDone():
            return None, ("OpenCascade could not tilt this face (its "
                          "neighbours may be fillets or curved faces it "
                          "cannot extend).")
        res = dr.Shape()
        if res is None or res.IsNull():
            return None, "The tilt gave no result."
        if not BRepCheck_Analyzer(res).IsValid():
            return None, "The tilted result was not a valid solid."
        n0, n1 = len(_faces_of(shape)), len(_faces_of(res))
        if n1 != n0:
            return None, (f"This tilt would change the number of faces "
                          f"({n0} to {n1}), which is not supported.")
        if _area_in_plane(res, plan["nt"], plan["dt"]) <= 0.0:
            return None, "The face did not end up on the target plane."
        return res, ""
    except Exception as e:
        return None, f"Tilt failed: {type(e).__name__}: {e}"
