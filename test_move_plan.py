"""Offline tests for move_plan.py (no Qt, no OCP).  python3 test_move_plan.py"""
import move_plan as mp


def doc():
    # /  (top, assembly "1")
    #   a (assembly "2")           b (assembly "3")   p1 "4"  p2 "5"
    #     c (assembly "6")                            p3 "7" (under a)
    #       p4 "8"
    return {
        "1": {"name": "top", "parent_uid": None, "is_assy": True},
        "2": {"name": "a", "parent_uid": "1", "is_assy": True},
        "3": {"name": "b", "parent_uid": "1", "is_assy": True},
        "4": {"name": "p1", "parent_uid": "1", "is_assy": False},
        "5": {"name": "p2", "parent_uid": "1", "is_assy": False},
        "6": {"name": "c", "parent_uid": "2", "is_assy": True},
        "7": {"name": "p3", "parent_uid": "2", "is_assy": False},
        "8": {"name": "p4", "parent_uid": "6", "is_assy": False},
    }


def test_basic():
    p = mp.plan_move(doc(), "3", ["4", "5"])
    assert p.error is None and p.movers == ["4", "5"] and p.target_uid == "3"


def test_target_is_part():
    p = mp.plan_move(doc(), "4", ["5"])
    assert p.error and "not an assembly" in p.error and p.movers == []


def test_unknown_target():
    assert mp.plan_move(doc(), "99", ["5"]).error


def test_slash_row_means_top_assembly():
    p = mp.plan_move(doc(), "0", ["8"])
    assert p.error is None and p.target_uid == "1" and p.movers == ["8"]


def test_target_in_selection_is_ignored():
    p = mp.plan_move(doc(), "3", ["3", "4"])
    assert p.movers == ["4"]


def test_into_own_child_refused():
    p = mp.plan_move(doc(), "6", ["2"])         # a into its child c
    assert p.error and "own children" in p.error and p.movers == []
    p = mp.plan_move(doc(), "8", ["1"])
    assert p.error                              # also: 8 is a part


def test_nested_selection_moves_only_the_ancestor():
    p = mp.plan_move(doc(), "3", ["2", "6", "8", "7"])
    assert p.movers == ["2"] and sorted(p.nested) == ["6", "7", "8"]


def test_already_there_and_empty():
    p = mp.plan_move(doc(), "1", ["4", "5"])    # both already under top
    assert p.movers == [] and p.already_there == ["4", "5"] and p.error
    assert mp.plan_move(doc(), "3", []).error


def test_duplicates_and_unknown_uids_ignored():
    p = mp.plan_move(doc(), "3", ["4", "4", "zzz", "0"])
    assert p.movers == ["4"]


def test_no_top_assembly():
    p = mp.plan_move({"4": {"name": "x", "parent_uid": None,
                            "is_assy": False}}, "0", ["4"])
    assert p.error


def shared_doc():
    # top "1": two instances (a1 "2", a2 "3") of one definition "E:a";
    # each holds a bracket part and a nut-bolt assembly (nb, "E:nb") with
    # two parts; plus rod
    # assembly "9" with parts "10","11"; target "20" is an empty assembly.
    d = {"1": {"name": "top", "parent_uid": None, "is_assy": True,
               "ref_entry": None},
         "2": {"name": "a_1", "parent_uid": "1", "is_assy": True,
               "ref_entry": "E:a"},
         "3": {"name": "a_2", "parent_uid": "1", "is_assy": True,
               "ref_entry": "E:a"},
         "20": {"name": "new", "parent_uid": "1", "is_assy": True,
                "ref_entry": "E:new"},
         "9": {"name": "rod_asm", "parent_uid": "1", "is_assy": True,
               "ref_entry": "E:rod"},
         "10": {"name": "rod", "parent_uid": "9", "is_assy": False},
         "11": {"name": "nut", "parent_uid": "9", "is_assy": False}}
    d["6"] = {"name": "bracket", "parent_uid": "2", "is_assy": False}
    d["7"] = {"name": "bracket", "parent_uid": "3", "is_assy": False}
    for i, a in ((4, "2"), (5, "3")):           # nut-bolt assemblies
        d[str(i)] = {"name": f"nb_{i}", "parent_uid": a, "is_assy": True,
                     "ref_entry": "E:nb"}
        d[str(i * 10)] = {"name": "bolt", "parent_uid": str(i),
                          "is_assy": False}
        d[str(i * 10 + 1)] = {"name": "nut", "parent_uid": str(i),
                              "is_assy": False}
    return d


def test_box_select_promotes_to_whole_assemblies():
    # a box picks only parts: all of rod_asm's parts, all of nb_4's parts
    p = mp.plan_move(shared_doc(), "20", ["10", "11", "40", "41"])
    assert p.error is None
    assert p.movers == ["9", "4"], p.movers
    assert sorted(p.promoted) == [("10", "9"), ("11", "9"),
                                  ("40", "4"), ("41", "4")]


def test_single_part_in_a_one_part_assembly_moves_alone():
    d = {"1": {"name": "top", "parent_uid": None, "is_assy": True},
         "2": {"name": "solo", "parent_uid": "1", "is_assy": True},
         "3": {"name": "x", "parent_uid": "2", "is_assy": False},
         "4": {"name": "new", "parent_uid": "1", "is_assy": True}}
    p = mp.plan_move(d, "4", ["3"])
    assert p.movers == ["3"] and p.promoted == []


def test_partial_selection_is_not_promoted():
    p = mp.plan_move(shared_doc(), "20", ["10"])        # rod only, not nut
    assert p.movers == ["10"] and p.promoted == []


def test_promotion_stops_below_the_target_and_its_ancestors():
    # moving into nb_4 ("4"): its own parts are already there
    p = mp.plan_move(shared_doc(), "4", ["40", "41"])
    assert p.movers == [] and p.error
    # target 9 (rod_asm); selecting its parts again: nothing to do
    p = mp.plan_move(shared_doc(), "9", ["10", "11"])
    assert p.movers == [] and p.error


def test_whole_top_level_assembly_is_never_promoted_to_top():
    # every part under the top is selected: promote no higher than a child
    d = shared_doc()
    parts = [u for u, i in d.items() if not i["is_assy"]]
    p = mp.plan_move(d, "20", parts)
    assert "1" not in p.movers and "1" not in [a for _, a in p.promoted]


def test_shared_parent_is_reported():
    # nb_4 lives in a_1 ("2"), which is shared with a_2 ("3")
    p = mp.plan_move(shared_doc(), "20", ["4"])
    assert p.movers == ["4"] and p.shared == ["a_1 (shared by 2)"]
    # rod_asm's parent is the unshared top: no warning
    assert mp.plan_move(shared_doc(), "20", ["9"]).shared == []


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            n += 1
    print(f"move_plan tests passed ({n})")
