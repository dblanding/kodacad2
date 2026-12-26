"""tree_state.py -- two small decisions about the model tree (plain Python;
no Qt, no OCP, so test_tree_state.py can check them offline).

1. Which tree rows start expanded (expanded_for).
   Assemblies that are NEW to the tree (just moved there, or just loaded)
   start collapsed, and so does everything inside them, so moving an
   assembly with dozens of parts does not push the tree off the screen.
   Rows the tree already knew keep the state the user gave them. The
   one exception is the first build of the tree (an empty tree: a file
   was just loaded), where the top-level rows stay open so the model's
   first level is visible.

2. Keeping hidden / transparent state with items that are re-parented
   (snapshot / restore).
   State is kept by uid, and a uid belongs to an INSTANCE PATH (the chain
   of component entries from the top). Re-parenting changes that path for
   the moved item and everything below it, so DocModel's uid remap drops
   their state and they come back shown and opaque. snapshot() records,
   before the move, the state of each moved item and of everything below
   it, as paths RELATIVE to the moved item. restore() finds the same rows
   after the move (the moved item's new component entry, then the same
   entries downward) and gives back their uids.

label_dict is DocModel.label_dict: {uid: {'entry', 'parent_uid', ...}}.
"""


def expanded_for(uid, parent_uid, parent_is_top, expand_state, forced,
                 first_build, collapse_new=True):
    """Should this row start expanded?

    expand_state -- {uid: bool} of the rows the old tree had.
    forced       -- set of uids collapsed by this function so far; it is
                    updated here (a row whose parent is in it is collapsed
                    too). Rows must be offered parent before child.
    parent_is_top -- the row sits directly under the tree's root.
    first_build  -- the old tree was empty.
    collapse_new=False gives the old behavior: unknown rows are expanded.
    """
    if not collapse_new:
        return expand_state.get(uid, True)
    if parent_uid in forced:
        forced.add(uid)
        return False
    if uid in expand_state:
        return expand_state[uid]
    if first_build and parent_is_top:
        return True
    forced.add(uid)
    return False


def _children(label_dict):
    kids = {}
    for u, info in label_dict.items():
        kids.setdefault(info.get('parent_uid'), []).append(u)
    return kids


def snapshot(label_dict, movers, hidden, transparency):
    """Record hidden / transparent state under each mover (call BEFORE the
    move). Returns a list of (mover_uid, relative_path, is_hidden,
    transparency or None); relative_path is the tuple of entries from just
    below the mover down to the row, () for the mover itself."""
    hidden = set(hidden)
    interesting = hidden | set(transparency)
    if not interesting:
        return []
    kids = _children(label_dict)
    records = []
    for mover in movers:
        stack = [(mover, ())]
        while stack:
            u, rel = stack.pop()
            if u in interesting:
                records.append((mover, rel, u in hidden,
                                transparency.get(u)))
            for c in kids.get(u, ()):
                stack.append((c, rel + (label_dict[c].get('entry'),)))
    return records


def restore(label_dict, new_entries, records):
    """The uids that carry the recorded state after the move (call AFTER
    it). new_entries = {old mover uid: entry of its new component label}.
    Returns (hidden_uids, {uid: transparency}). A target assembly with
    several instances gives the moved item several new uids; all get the
    state. Rows that cannot be found again are skipped."""
    by_entry = {}
    for u, info in label_dict.items():
        by_entry.setdefault(info.get('entry'), []).append(u)
    kids = _children(label_dict)
    hidden, transp = [], {}
    for mover, rel, is_hidden, tr in records:
        entry = new_entries.get(mover)
        if not entry:
            continue
        for start in by_entry.get(entry, ()):
            u = start
            for e in rel:
                u = next((c for c in kids.get(u, ())
                          if label_dict[c].get('entry') == e), None)
                if u is None:
                    break
            if u is None:
                continue
            if is_hidden and u not in hidden:
                hidden.append(u)
            if tr is not None:
                transp[u] = tr
    return hidden, transp
