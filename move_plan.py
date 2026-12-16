"""move_plan.py -- decide what "Move Selected Here" will do (plain Python).

No Qt, no OCP: it reads only the document model's label_dict, so it can be
tested without the application (test_move_plan.py) and is also what the
tree's right-click menu uses to decide whether the command is enabled.

The user selects rows (in the tree, or with a box in the viewport), then
right-clicks an ASSEMBLY row. The rows that were selected just before the
right-click are moved into that assembly, keeping their place in space.

A box in the viewport can only pick PARTS. Moving the parts one by one
would leave their assemblies behind as empty shells, so when every part of
an assembly (two or more) is selected, the assembly itself moves instead
("promoted"). A single part you pick always moves by itself.

plan_move() sorts the selection into:
  movers         uids to reparent (selection order, duplicates removed)
  already_there  selected rows that are already children of the target
  nested         selected rows dropped because an ancestor of theirs also
                 moves (moving the ancestor carries them along)
  promoted       [(part_or_row_uid, assembly_uid)]: selected rows replaced
                 by the assembly whose every part was selected
  shared         ["name (shared by N)", ...]: movers whose parent assembly
                 is one of several instances of the same definition. A
                 definition is edited once, so EVERY instance of that
                 parent loses the mover, not just the one you were looking at
  error          None, or why the command cannot run
"""

from collections import namedtuple

Plan = namedtuple("Plan",
                  "target_uid movers already_there nested promoted shared error")


def _name(label_dict, uid):
    return label_dict.get(uid, {}).get("name") or str(uid)


def _ancestors(label_dict, uid):
    """uids above `uid`, nearest first (stops on a loop or a missing uid)."""
    seen, out = set(), []
    parent = label_dict.get(uid, {}).get("parent_uid")
    while parent and parent not in seen and parent in label_dict:
        out.append(parent)
        seen.add(parent)
        parent = label_dict[parent].get("parent_uid")
    return out


def _children_map(label_dict):
    kids = {}
    for uid, info in label_dict.items():
        parent = info.get("parent_uid")
        if parent:
            kids.setdefault(parent, []).append(uid)
    return kids


def _descendants(kids, uid):
    out, stack = [], list(kids.get(uid, ()))
    while stack:
        u = stack.pop()
        out.append(u)
        stack.extend(kids.get(u, ()))
    return out


def real_root_uid(label_dict):
    """The document's top assembly: the tree's '/' row (uid "0") stands in
    for it. First parentless assembly, else None."""
    for uid, info in label_dict.items():
        if not info.get("parent_uid") and info.get("is_assy"):
            return uid
    return None


def _error(target_uid, msg):
    return Plan(target_uid, [], [], [], [], [], msg)


def plan_move(label_dict, target_uid, selected_uids):
    """See the module docstring. target_uid may be "0" (the '/' row)."""
    if target_uid == "0":
        target_uid = real_root_uid(label_dict)
        if target_uid is None:
            return _error(None, "There is no top assembly yet.")
    info = label_dict.get(target_uid)
    if info is None or not info.get("is_assy"):
        label = _name(label_dict, target_uid) if info else "That row"
        return _error(target_uid,
                      f"'{label}' is not an assembly; right-click the "
                      "assembly the selected rows should go into.")

    chosen, seen = [], set()
    for uid in selected_uids:
        if uid in label_dict and uid != target_uid and uid not in seen:
            chosen.append(uid)
            seen.add(uid)

    above = _ancestors(label_dict, target_uid)
    for uid in chosen:
        if uid in above:
            return _error(target_uid,
                          f"Can't move '{_name(label_dict, uid)}' into one of "
                          "its own children.")

    # --- promote parts to the assembly whose every part is selected -------
    kids = _children_map(label_dict)
    covered = set(chosen)
    for uid in chosen:
        covered.update(_descendants(kids, uid))
    barred = set(above) | {target_uid}
    parts_of = {}

    def all_parts_selected(asm):
        if asm not in parts_of:
            parts_of[asm] = [d for d in _descendants(kids, asm)
                             if not label_dict[d].get("is_assy")]
        parts = parts_of[asm]
        # two or more: a single part you pick moves by itself
        return len(parts) >= 2 and all(p in covered for p in parts)

    promoted, picked = [], []
    for uid in chosen:
        best = uid
        for anc in reversed(_ancestors(label_dict, uid)):   # highest first
            if (anc not in barred and anc not in seen
                    and all_parts_selected(anc)):
                best = anc
                break
        if best != uid:
            promoted.append((uid, best))
        if best not in picked:
            picked.append(best)

    chosen_set = set(picked)
    nested = [u for u in picked
              if any(a in chosen_set for a in _ancestors(label_dict, u))]
    top = [u for u in picked if u not in nested]
    already = [u for u in top
               if label_dict[u].get("parent_uid") == target_uid]
    movers = [u for u in top if u not in already]

    # --- warn about movers that sit inside a SHARED assembly ----------------
    shared, noted = [], set()
    for u in movers:
        p = label_dict[u].get("parent_uid")
        ref = label_dict.get(p, {}).get("ref_entry") if p else None
        if not ref or ref in noted:
            continue
        n = sum(1 for d in label_dict.values()
                if d.get("is_assy") and d.get("ref_entry") == ref)
        if n > 1:
            noted.add(ref)
            shared.append(f"{_name(label_dict, p)} (shared by {n})")

    error = None
    if not movers:
        error = ("Nothing to move: select parts or assemblies first (in the "
                 "tree, or with a box in the viewport), then right-click "
                 "the assembly they should go into.")
    return Plan(target_uid, movers, already, nested, promoted, shared, error)
