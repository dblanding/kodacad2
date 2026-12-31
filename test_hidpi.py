"""Offline test of hidpi.py."""
import hidpi as h


def test_all():
    n = 0
    # ratio 1.0: nothing changes
    assert h.to_device(10, 20, 1.0) == (10, 20); n += 1
    assert h.to_device(10.7, 20.2, 1.0) == (11, 20); n += 1
    # 200% and 150%
    assert h.to_device(100, 50, 2.0) == (200, 100); n += 1
    assert h.to_device(101, 51, 1.5) == (152, 76); n += 1   # 151.5, 76.5
    # the offset the bug caused: logical 400 at 2.0 is device 800
    assert h.to_device(400, 300, 2.0) == (800, 600); n += 1
    # catch radius
    assert h.scaled_pixels(12, 1.0) == 12; n += 1
    assert h.scaled_pixels(12, 2.0) == 24; n += 1
    assert h.scaled_pixels(12, 1.5) == 18; n += 1
    assert h.scaled_pixels(1, 0.25) == 1; n += 1             # never below 1
    # odd ratios fall back to 1.0
    for bad in (None, 0, -2, float("nan"), float("inf"), "x"):
        assert h.sane_ratio(bad) == 1.0, bad
        assert h.to_device(7, 9, bad) == (7, 9)
    n += 1
    print(f"hidpi tests passed ({n})")


if __name__ == "__main__":
    test_all()
