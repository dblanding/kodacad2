"""Offline test of prep_share.py, with fake shapes that follow OCCT's rules:
IsSame = same TShape and an IsEqual location, where locations are equal only
if they are the SAME datum (numerically equal is not enough)."""
import prep_share as ps


class Loc:
    def __init__(self, token=None):
        self.token = token          # None = identity

    def IsEqual(self, other):
        return self.token is other.token


class Shape:
    def __init__(self, tshape, loc=None, orient="F"):
        self.tshape = tshape
        self.loc = loc if loc is not None else Loc()
        self.orient = orient

    def Location(self):
        return self.loc

    def Orientation(self):
        return self.orient

    def Located(self, loc):
        return Shape(self.tshape, loc, self.orient)

    def IsSame(self, other):
        return self.tshape is other.tshape and self.loc.IsEqual(other.loc)


class Bad:
    def Orientation(self):
        raise RuntimeError("boom")


def cache():
    return ps.SharedPrepCache(identity_loc=Loc)


def test_all():
    n = 0
    proto = object()
    tok1, tok2 = object(), object()

    # empty: miss
    c = cache()
    assert c.get("0:1:1:5", Shape(proto, Loc(tok1)), False) is None
    assert c.tally() == (0, 1, 0); n += 1

    # put then get for the same instance
    src1 = Shape(proto, Loc(tok1))
    prepared = Shape(object(), Loc(tok1))     # the meshed copy, same loc
    assert c.put("0:1:1:5", src1, prepared, False)
    out = c.get("0:1:1:5", src1, False)
    assert out is not None and out.tshape is prepared.tshape
    assert out.loc is src1.loc; n += 1

    # a second instance (different location, new datum) shares the mesh
    src2 = Shape(proto, Loc(tok2))
    out2 = c.get("0:1:1:5", src2, False)
    assert out2 is not None and out2.tshape is prepared.tshape
    assert out2.loc is src2.loc; n += 1

    # same TShape rebuilt with a NEW datum (parse_doc) still hits, though
    # IsSame on the located shapes would say no
    src3 = Shape(proto, Loc(object()))
    assert not src3.IsSame(src1)
    assert c.get("0:1:1:5", src3, False) is not None; n += 1

    # a different TShape (part was changed) misses
    assert c.get("0:1:1:5", Shape(object(), Loc(tok1)), False) is None; n += 1

    # a different prototype key misses
    assert c.get("0:1:1:6", src1, False) is None; n += 1

    # orientation differs: miss
    assert c.get("0:1:1:5", Shape(proto, Loc(tok1), "R"), False) is None; n += 1

    # unchecked entry may not serve an Accurate Picking draw
    assert c.get("0:1:1:5", src1, True) is None; n += 1
    c.put("0:1:1:5", src1, prepared, True)           # now checked
    assert c.get("0:1:1:5", src1, True) is not None
    assert c.get("0:1:1:5", src1, False) is not None; n += 1

    # put refused when the copy did not keep the location
    c2 = cache()
    lost = Shape(object(), Loc())                    # identity location
    assert not c2.put("k", src1, lost, False)
    assert c2.rejected == 1 and len(c2) == 0; n += 1

    # no key: never stored, always a miss
    assert not c2.put(None, src1, prepared, False)
    assert c2.get(None, src1, False) is None; n += 1

    # prune
    c.put("0:1:1:9", src1, prepared, False)
    c.prune({"0:1:1:9"})
    assert len(c) == 1 and c.get("0:1:1:5", src1, False) is None; n += 1

    # tally / reset
    c3 = cache()
    c3.put("k", src1, prepared, False)
    c3.get("k", src1, False)
    c3.get("zz", src1, False)
    assert c3.tally() == (1, 1, 0)
    c3.reset_tally()
    assert c3.tally() == (0, 0, 0); n += 1

    # an unexpected error is a miss, reported once
    c4 = cache()
    c4.put("k", src1, prepared, False)
    assert c4.get("k", Bad(), False) is None
    err = c4.pop_error()
    assert err and "boom" in err and c4.pop_error() is None; n += 1

    print(f"prep_share tests passed ({n})")


if __name__ == "__main__":
    test_all()
