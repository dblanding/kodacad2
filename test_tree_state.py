import tree_state as ts


def ld(*rows):
    """rows: (uid, entry, parent_uid)"""
    return {u: {'entry': e, 'parent_uid': p} for u, e, p in rows}


def test_all():
    n = 0
    # --- expanded_for ---------------------------------------------------
    # a new assembly arriving in an existing tree: collapsed, children too
    forced, state = set(), {"old.0": True}
    assert ts.expanded_for("new.0", "old.0", False, state, forced, False) is False
    assert ts.expanded_for("kid.0", "new.0", False, state, forced, False) is False
    assert ts.expanded_for("kid2.0", "kid.0", False, state, forced, False) is False
    n += 1
    # a known row keeps its state, expanded or collapsed
    forced = set()
    assert ts.expanded_for("old.0", "x", False, {"old.0": True}, forced, False) is True
    assert ts.expanded_for("o2.0", "x", False, {"o2.0": False}, forced, False) is False
    n += 1
    # even a KNOWN row inside a new (forced) assembly is collapsed
    forced = {"new.0"}
    assert ts.expanded_for("known.0", "new.0", False, {"known.0": True}, forced, False) is False
    assert "known.0" in forced; n += 1
    # first build: top-level rows open, everything inside them collapsed
    forced = set()
    assert ts.expanded_for("top.0", "root", True, {}, forced, True) is True
    assert ts.expanded_for("sub.0", "top.0", False, {}, forced, True) is False
    assert ts.expanded_for("part.0", "top.0", False, {}, forced, True) is False
    n += 1
    # not the first build: a new top-level row is collapsed too
    forced = set()
    assert ts.expanded_for("t.0", "root", True, {"a": True}, forced, False) is False
    n += 1
    # old behavior on request
    assert ts.expanded_for("new.0", "p", False, {}, set(), False, collapse_new=False) is True
    assert ts.expanded_for("o.0", "p", False, {"o.0": False}, set(), False, collapse_new=False) is False
    n += 1

    # --- snapshot / restore ----------------------------------------------
    # before: top.0 > A.0 (assembly) > [p1.0, p2.0, sub.0 > [p3.0]]
    old = ld(("top.0", "T", None), ("A.0", "A", "top.0"),
             ("p1.0", "P1", "A.0"), ("p2.0", "P2", "A.0"),
             ("sub.0", "S", "A.0"), ("p3.0", "P3", "sub.0"),
             ("B.0", "B", "top.0"), ("q.0", "Q", "top.0"))
    rec = ts.snapshot(old, ["A.0"], hidden=["p2.0", "p3.0", "q.0"],
                      transparency={"p1.0": 0.5, "q.0": 0.2})
    got = sorted((r[1], r[2], r[3]) for r in rec)
    assert got == [(("P1",), False, 0.5), (("P2",), True, None),
                   (("S", "P3"), True, None)], got      # q.0 not under A
    n += 1
    # after: A moved under B as a NEW component entry "A2"; its children
    # keep their entries
    new = ld(("top.0", "T", None), ("B.0", "B", "top.0"),
             ("A2.0", "A2", "B.0"), ("p1.0", "P1", "A2.0"),
             ("p2.0", "P2", "A2.0"), ("sub.0", "S", "A2.0"),
             ("p3.0", "P3", "sub.0"), ("q.0", "Q", "top.0"))
    hidden, transp = ts.restore(new, {"A.0": "A2"}, rec)
    assert sorted(hidden) == ["p2.0", "p3.0"] and transp == {"p1.0": 0.5}
    n += 1
    # a moved leaf part: its own state travels
    rec = ts.snapshot(old, ["q.0"], ["q.0"], {"q.0": 0.2})
    assert rec == [("q.0", (), True, 0.2)]
    new2 = ld(("top.0", "T", None), ("B.0", "B", "top.0"),
              ("q9.0", "Q9", "B.0"))
    assert ts.restore(new2, {"q.0": "Q9"}, rec) == (["q9.0"], {"q9.0": 0.2})
    n += 1
    # a target with two instances: both new rows get the state
    new3 = ld(("t.0", "T", None), ("b1.0", "B1", "t.0"), ("b2.0", "B2", "t.0"),
              ("q9.0", "Q9", "b1.0"), ("q9.1", "Q9", "b2.0"))
    h, t = ts.restore(new3, {"q.0": "Q9"}, rec)
    assert sorted(h) == ["q9.0", "q9.1"]
    n += 1
    # nothing hidden: nothing recorded; unknown mover or missing row: skipped
    assert ts.snapshot(old, ["A.0"], [], {}) == []
    assert ts.restore(new, {}, rec) == ([], {})
    rec2 = [("A.0", ("Zzz",), True, None)]
    assert ts.restore(new, {"A.0": "A2"}, rec2) == ([], {})
    n += 1
    print(f"tree_state tests passed ({n})")


if __name__ == "__main__":
    test_all()
