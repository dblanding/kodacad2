"""When safe_boolean rejects a result (volume check), keep the two inputs
as ~/kodacad_bool_fail_a.brep and ~/kodacad_bool_fail_b.brep for
probe_bool_fail.py. Diagnostic only; remove with `git restore
safe_boolean.py`. Idempotent. Run from the repo folder:
    python3 keep-failed-bool-inputs.py"""
import sys
p = "safe_boolean.py"
s = open(p).read()
if "KEEP-FAILED-S183" in s:
    sys.exit("already done")
old = '''            if bad:
                print(f"[safe_boolean] {op} rejected: {bad}; "'''
new = '''            if bad:
                try:        # KEEP-FAILED-S183 (diagnostic)
                    import shutil
                    home = os.path.expanduser("~")
                    shutil.copyfile(pa, os.path.join(
                        home, "kodacad_bool_fail_a.brep"))
                    shutil.copyfile(pb, os.path.join(
                        home, "kodacad_bool_fail_b.brep"))
                    print("[safe_boolean] inputs saved to "
                          "~/kodacad_bool_fail_a.brep / _b.brep")
                except Exception as e:
                    print(f"[safe_boolean] could not save inputs: {e}")
                print(f"[safe_boolean] {op} rejected: {bad}; "'''
assert s.count(old) == 1, "run boolean-sanity-check.py first"
open(p, "w").write(s.replace(old, new))
print("updated", p)
