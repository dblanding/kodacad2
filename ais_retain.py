"""ais_retain.py -- keep the display objects of HIDDEN parts (plain Python).

No Qt, no OCP, so it can be tested without the application
(test_ais_retain.py).

Why: hiding a part used to REMOVE its AIS object from the viewer, so showing
it again rebuilt everything (the picture and the selection data): about
1-5 s per part on a big model, and the times add up. FreeCAD does not
rebuild; hiding is a switch (a Coin SoSwitch) and the geometry is built
once. CAD Assistant behaves the same way. In OCCT the equivalent is
AIS_InteractiveContext.Erase (keep the object, stop drawing it) and Display
(draw it again).

A retained object may only be shown again if nothing it was built from has
changed while it was hidden. So each one carries a STAMP: the part's shape,
colour, transparency and face colours at the moment it was hidden. If the
stamp no longer matches, the object is thrown away and rebuilt, as before.
"""


class AisShapeDict(dict):
    """{uid: AIS_Shape}, plus .retained {uid: (ais, stamp)}.

    .retained holds the objects of parts that were hidden by erasing, not
    removing. Anything that replaces or discards a uid's AIS object
    (assignment, pop, del, clear) drops that uid's retained record too, so
    a stale object can never be shown again.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retained = {}

    def __setitem__(self, uid, ais):
        self.retained.pop(uid, None)
        super().__setitem__(uid, ais)

    def __delitem__(self, uid):
        self.retained.pop(uid, None)
        super().__delitem__(uid)

    def pop(self, uid, *default):
        self.retained.pop(uid, None)
        return super().pop(uid, *default)

    def clear(self):
        self.retained.clear()
        super().clear()


def make_stamp(shape, color, transparency, face_colors):
    """What a part's picture was built from."""
    return (shape, color, transparency, face_colors)


def stamp_matches(a, b):
    """True if two stamps describe the same picture. When in doubt: False
    (the part is then rebuilt, which is always correct, only slower)."""
    if a is None or b is None:
        return False
    shape_a, color_a, transp_a, faces_a = a
    shape_b, color_b, transp_b, faces_b = b
    if shape_a is None or shape_b is None:
        return False
    try:
        if not shape_a.IsSame(shape_b):
            return False
        if not (color_a is color_b or color_a == color_b):
            return False
    except Exception:
        return False
    if transp_a != transp_b:
        return False
    return faces_a is faces_b


def is_erased(status):
    """True for an OCCT display status of 'erased' however OCP spells it
    (PrsMgr_DisplayStatus_Erased or the old alias AIS_DS_Erased)."""
    return status is not None and "Erased" in str(status)


def can_reuse(record, current_ais, current_stamp, status,
              want_accurate, has_gate):
    """Decide whether a retained object may be shown again.

    record         the (ais, stamp) saved when the part was hidden
    current_ais    ais_shape_dict[uid] now (must be the same object)
    current_stamp  the stamp of the part as it is now
    status         the object's OCCT display status (must be 'erased')
    want_accurate  Utility > Accurate Picking is ticked now
    has_gate       the part's picture went through the pick workaround gate

    Returns (ok, why); why is a short word for logs and tests.
    """
    if record is None:
        return False, "nothing retained"
    ais, stamp = record
    if current_ais is not ais:
        return False, "object replaced"
    if not stamp_matches(stamp, current_stamp):
        return False, "part changed while hidden"
    if not is_erased(status):
        return False, "not erased in the viewer"
    if want_accurate and not has_gate:
        return False, "needs accurate picking"
    return True, "ok"
