"""prep_share.py -- share ONE prepared, meshed shape between the instances
of a part (plain Python; no Qt, no OCP imports at module level, so it can be
tested without the application: test_prep_share.py).

Why: draw_shape keeps its prepared (copied + meshed) shape per uid. A uid is
the OCAF label entry of a COMPONENT ("0:1:1:342:13.0"), and moving a part
to another assembly makes a new component label, so a new uid, although the
part it refers to (the prototype) is the same. Worse, the located shape of a
nested part is rebuilt by parse_doc with a fresh TopLoc datum every time, and
TopoDS_Shape.IsSame compares locations by datum identity, so after almost any
document change the uid-keyed cache misses even though nothing moved. Each
miss costs a copy and a mesh (seconds for a big part).

The mesh lives in the TShape, not in the location. So the prepared shape is
kept ONCE per prototype at the identity location, and each instance shows
it with its own location: base.Located(instance_location). That costs
nothing: no copy, no meshing.

The key is the prototype label's entry string (stable when a component is
moved). A hit is only accepted if the instance's TShape is still the one the
entry was built from (IsSame once the location is stripped) and the
orientation matches; otherwise it is a miss and the part is prepared from
scratch, exactly as before.
"""


class SharedPrepCache:
    """{prototype key: (source TShape at identity, orientation, prepared
    shape at identity, checked)}.

    checked -- True if the prepared shape went through the Accurate Picking
    check (and needed no conversion). Such an entry may serve any draw. An
    unchecked one (prepared with the toggle off) may not serve a draw made
    with the toggle on.
    """

    def __init__(self, identity_loc=None):
        # identity_loc: callable returning an identity TopLoc_Location.
        # None means import it from OCP on first use.
        self._identity_loc = identity_loc
        self._entries = {}
        self.hits = 0
        self.misses = 0
        self.rejected = 0           # put() refused: location not kept
        self._mark = (0, 0, 0)
        self._error = None

    def __len__(self):
        return len(self._entries)

    def _identity(self):
        if self._identity_loc is None:
            from OCP.TopLoc import TopLoc_Location
            self._identity_loc = TopLoc_Location
        return self._identity_loc()

    def _note_error(self, where, exc):
        if self._error is None:
            self._error = f"{where}: {type(exc).__name__}: {exc}"

    def pop_error(self):
        """The first unexpected error since the last call (or None)."""
        err, self._error = self._error, None
        return err

    def get(self, key, shape, accurate):
        """The prepared shape for `shape`, placed at shape's own location,
        or None (then prepare from scratch). Counts a hit or a miss."""
        ent = self._entries.get(key) if key else None
        if ent is None:
            self.misses += 1
            return None
        proto, orient, base, checked = ent
        if accurate and not checked:
            self.misses += 1
            return None
        try:
            if shape.Orientation() != orient:
                self.misses += 1
                return None
            if not shape.Located(self._identity()).IsSame(proto):
                self.misses += 1
                return None
            out = base.Located(shape.Location())
        except Exception as exc:
            self._note_error("get", exc)
            self.misses += 1
            return None
        self.hits += 1
        return out

    def put(self, key, src_shape, prepared, checked):
        """Remember `prepared` (the copy that was meshed, still at
        src_shape's location) for later instances. Returns True if kept.
        Refused (and counted) if the copy did not keep the location, since
        then 'same placement' could not be rebuilt from it."""
        if not key:
            return False
        try:
            if not prepared.Location().IsEqual(src_shape.Location()):
                self.rejected += 1
                return False
            ident = self._identity()
            self._entries[key] = (src_shape.Located(ident),
                                  src_shape.Orientation(),
                                  prepared.Located(ident),
                                  bool(checked))
        except Exception as exc:
            self._note_error("put", exc)
            return False
        return True

    def prune(self, live_keys):
        """Drop entries whose prototype is no longer in the document."""
        for k in [k for k in self._entries if k not in live_keys]:
            del self._entries[k]

    def clear(self):
        self._entries.clear()

    def reset_tally(self):
        self._mark = (self.hits, self.misses, self.rejected)

    def tally(self):
        """(hits, misses, rejected) since the last reset_tally()."""
        h0, m0, r0 = self._mark
        return (self.hits - h0, self.misses - m0, self.rejected - r0)
