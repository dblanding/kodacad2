import ais_retain as ar


class Shape:
    """Stands in for a TopoDS_Shape: IsSame compares an identity token."""
    def __init__(self, token):
        self.token = token

    def IsSame(self, other):
        return self.token == other.token


def stamp(token="s1", color=(1, 0, 0), transp=0.0, faces=None):
    return ar.make_stamp(Shape(token), color, transp, faces)


# ---- AisShapeDict -------------------------------------------------------

def test_assignment_drops_the_retained_record():
    d = ar.AisShapeDict()
    d["a"] = "ais1"
    d.retained["a"] = ("ais1", stamp())
    d["a"] = "ais2"
    assert "a" not in d.retained and d["a"] == "ais2"


def test_pop_del_and_clear_drop_retained_records():
    d = ar.AisShapeDict({"a": 1, "b": 2, "c": 3})
    for k in "abc":
        d.retained[k] = (d[k], stamp())
    assert d.pop("a") == 1 and "a" not in d.retained
    del d["b"]
    assert "b" not in d.retained
    d.clear()
    assert d.retained == {} and len(d) == 0


def test_pop_with_default_and_missing_key():
    d = ar.AisShapeDict()
    assert d.pop("zz", None) is None
    try:
        d.pop("zz")
        assert False, "KeyError expected"
    except KeyError:
        pass


def test_reading_and_other_keys_leave_retained_alone():
    d = ar.AisShapeDict({"a": 1, "b": 2})
    d.retained["a"] = (1, stamp())
    d.get("a")
    d["b"] = 3
    list(d.items())
    assert "a" in d.retained


def test_it_is_still_a_plain_dict():
    d = ar.AisShapeDict()
    d["x"] = 5
    assert isinstance(d, dict) and dict(d) == {"x": 5}


# ---- stamps -------------------------------------------------------------

def test_same_stamp_matches():
    assert ar.stamp_matches(stamp(), stamp())


def test_changed_shape_colour_transparency_or_faces_do_not_match():
    assert not ar.stamp_matches(stamp(), stamp(token="s2"))
    assert not ar.stamp_matches(stamp(), stamp(color=(0, 1, 0)))
    assert not ar.stamp_matches(stamp(), stamp(transp=0.6))
    f1, f2 = object(), object()
    assert ar.stamp_matches(stamp(faces=f1), stamp(faces=f1))
    assert not ar.stamp_matches(stamp(faces=f1), stamp(faces=f2))


def test_missing_stamp_or_shape_never_matches():
    assert not ar.stamp_matches(None, stamp())
    assert not ar.stamp_matches(stamp(), None)
    assert not ar.stamp_matches(ar.make_stamp(None, 1, 0, None), stamp())


def test_a_shape_that_cannot_be_compared_does_not_match():
    class Broken:
        def IsSame(self, other):
            raise RuntimeError("boom")
    a = ar.make_stamp(Broken(), 1, 0.0, None)
    assert not ar.stamp_matches(a, a)


# ---- status -------------------------------------------------------------

def test_erased_status_spellings():
    assert ar.is_erased("PrsMgr_DisplayStatus.PrsMgr_DisplayStatus_Erased")
    assert ar.is_erased("AIS_DS_Erased")
    assert not ar.is_erased("PrsMgr_DisplayStatus.PrsMgr_DisplayStatus_Displayed")
    assert not ar.is_erased("PrsMgr_DisplayStatus_None")
    assert not ar.is_erased(None)


# ---- the decision -------------------------------------------------------

def test_reuse_when_nothing_changed():
    ais = object()
    rec = (ais, stamp())
    assert ar.can_reuse(rec, ais, stamp(), "AIS_DS_Erased",
                        False, False) == (True, "ok")


def test_no_reuse_cases():
    ais = object()
    rec = (ais, stamp())
    ok = dict(current_ais=ais, current_stamp=stamp(),
              status="AIS_DS_Erased", want_accurate=False, has_gate=False)

    def run(**over):
        a = dict(ok)
        a.update(over)
        return ar.can_reuse(rec, **a)

    assert run() == (True, "ok")
    assert run(current_ais=object()) == (False, "object replaced")
    assert run(current_stamp=stamp(color=(9, 9, 9))) == (
        False, "part changed while hidden")
    assert run(status="AIS_DS_None") == (False, "not erased in the viewer")
    assert run(status=None) == (False, "not erased in the viewer")
    assert run(want_accurate=True) == (False, "needs accurate picking")
    assert run(want_accurate=True, has_gate=True) == (True, "ok")
    assert ar.can_reuse(None, ais, stamp(), "AIS_DS_Erased",
                        False, False) == (False, "nothing retained")


def test_hide_then_replace_then_show_flow():
    """The sequence mainwindow follows, with fakes."""
    d = ar.AisShapeDict()
    ais = object()
    d["p"] = ais                              # part drawn
    d.retained["p"] = (ais, stamp())          # part hidden (erase_shape)
    rec = d.retained.pop("p")                 # part shown: _reshow_retained
    assert ar.can_reuse(rec, d.get("p"), stamp(), "AIS_DS_Erased",
                        False, False)[0]
    # redrawn from scratch while hidden: setitem drops the record
    d.retained["p"] = (ais, stamp())
    d["p"] = object()
    assert d.retained.pop("p", None) is None


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            n += 1
    print(f"ais_retain tests passed ({n})")
