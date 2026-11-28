"""probe_bool_fail.py -- replay a rejected fuse several ways.

Needs the two files kept by keep-failed-bool-inputs.py. Run from the repo
folder (each variant runs in its own supervised process, so a runaway
Boolean is stopped, as in the application):

    uv run python probe_bool_fail.py ~/kodacad_bool_fail_a.brep \\
                                     ~/kodacad_bool_fail_b.brep
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())
VARIANTS = ["as-is", "flatten B", "flatten A", "flatten both",
            "fuzzy 1e-5", "fuzzy 1e-4", "fuzzy 1e-3"]


def child(variant, pa, pb):
    from OCP.BRep import BRep_Builder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepTools import BRepTools
    from OCP.GProp import GProp_GProps
    from OCP.TopoDS import TopoDS_Shape

    def read(p):
        s = TopoDS_Shape()
        if not BRepTools.Read_s(s, p, BRep_Builder()) or s.IsNull():
            raise RuntimeError(f"could not read a shape from {p}")
        return s

    def vol(s):
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(s, g)
        return abs(g.Mass())

    def flat(s):
        import shutil
        from OCP.STEPControl import (STEPControl_AsIs, STEPControl_Reader,
                                     STEPControl_Writer)
        td = tempfile.mkdtemp(prefix="probe_flat_")
        try:
            fp = os.path.join(td, "f.stp")
            w = STEPControl_Writer()
            w.Transfer(s, STEPControl_AsIs)
            w.Write(fp)
            r = STEPControl_Reader()
            r.ReadFile(fp)
            r.TransferRoots()
            return r.OneShape()
        finally:
            shutil.rmtree(td, ignore_errors=True)

    out = {"variant": variant}
    try:
        a, b = read(pa), read(pb)
        if variant in ("flatten A", "flatten both"):
            a = flat(a)
        if variant in ("flatten B", "flatten both"):
            b = flat(b)
        if variant.startswith("fuzzy"):
            from OCP.TopTools import TopTools_ListOfShape
            op = BRepAlgoAPI_Fuse()
            la, lb = TopTools_ListOfShape(), TopTools_ListOfShape()
            la.Append(a)
            lb.Append(b)
            op.SetArguments(la)
            op.SetTools(lb)
            op.SetFuzzyValue(float(variant.split()[1]))
            op.Build()
        else:
            op = BRepAlgoAPI_Fuse(a, b)
        res = op.Shape() if op.IsDone() else None
        if res is None or res.IsNull():
            out["error"] = "no result"
        else:
            import safe_boolean
            out.update(va=vol(a), vb=vol(b), vr=vol(res),
                       valid=bool(BRepCheck_Analyzer(res).IsValid()))
            out["check"] = safe_boolean.check_result("fuse", out) or "OK"
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    print(json.dumps(out))


def main():
    if len(sys.argv) >= 5 and sys.argv[1] == "--one":
        return child(sys.argv[2], sys.argv[3], sys.argv[4])
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    import safe_boolean
    pa, pb = (os.path.expanduser(x) for x in sys.argv[1:3])
    for x in (pa, pb):
        if not os.path.isfile(x) or os.path.getsize(x) == 0:
            sys.exit(f"{x}: missing or empty. keep-failed-bool-inputs.py "
                     f"saves these only when a fuse is REJECTED by the "
                     f"volume check.")
    print(f"{'variant':14s} result")
    for v in VARIANTS:
        with tempfile.TemporaryDirectory() as td:
            so, se = os.path.join(td, "o"), os.path.join(td, "e")
            try:
                status, rc = safe_boolean.supervise(
                    [sys.executable, os.path.abspath(__file__), "--one",
                     v, pa, pb], 60.0, safe_boolean.mem_limit_bytes(),
                    stdout_path=so, stderr_path=se)
            except OSError as e:
                print(f"{v:14s} could not start: {e}")
                continue
            if status != "ok":
                print(f"{v:14s} STOPPED: {status}")
                continue
            try:
                info = json.loads(open(so).read().strip().splitlines()[-1])
            except Exception:
                print(f"{v:14s} no answer")
                continue
            if "error" in info:
                print(f"{v:14s} {info['error']}")
            else:
                print(f"{v:14s} {info['check']:4s} vol A {info['va']:.6g}  "
                      f"B {info['vb']:.6g}  result {info['vr']:.6g}  "
                      f"valid={info['valid']}")


if __name__ == "__main__":
    main()
