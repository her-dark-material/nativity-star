import math

import numpy as np

import pytest

from star_pattern import Measurements, StarDesign, draft_star


def test_matches_hand_drafted_design():
    """The 3.5-year-old reference design: 92 cm wide, 88 cm tall."""
    p = draft_star(Measurements(height=99, wrist_span=77))
    assert p.outer_radius == pytest.approx(48.6, abs=0.1)
    assert p.inner_radius == pytest.approx(28.6, abs=0.1)
    assert p.width == pytest.approx(92.4, abs=0.2)
    assert p.height == pytest.approx(87.9, abs=0.2)


def test_seam_allowance_makes_piece_bigger():
    p = draft_star(Measurements(height=99), StarDesign(seam_allowance=1.5))
    assert p.cutting_line[:, 0].max() > p.outline[:, 0].max()
    assert p.cutting_line[:, 1].min() < p.outline[:, 1].min()


@pytest.mark.parametrize("height", [80, 99, 120, 150])
def test_head_and_wrists_fit_inside_star(height):
    p = draft_star(Measurements(height=height))
    checks = dict(p.checks)
    assert checks["Top point above head"] > 0
    assert checks["Lower notch below crotch"] > 0


def test_star_is_symmetric():
    p = draft_star(Measurements(height=99))
    xs = sorted(round(x, 6) for x in p.outline[:, 0])
    assert xs == sorted(round(-x, 6) for x in p.outline[:, 0])


# ---------------------------------------------------------------- kite pieces
from star_pattern.geometry import kite_piece, whole_star_piece  # noqa: E402
from star_pattern.layout import _overlap, fabric_table, nest  # noqa: E402


def test_kite_matches_star():
    p = draft_star(Measurements(height=99, wrist_span=77))
    kite = kite_piece(p)
    assert kite.quantity == 10
    # centre to tip is the outer radius; across the inner corners is a pentagon side
    assert kite.stitch[:, 1].max() == pytest.approx(p.outer_radius)
    assert np.ptp(kite.stitch[:, 0]) == pytest.approx(2 * p.inner_radius * math.sin(math.radians(36)))
    assert len(kite.notches) == 2 and len(kite.dots) == 3


def test_five_kites_tile_the_star():
    p = draft_star(Measurements(height=99))
    kite_area = _area(kite_piece(p).stitch)
    assert 5 * kite_area == pytest.approx(_area(p.outline))


@pytest.mark.parametrize("width", [112, 140, 150])
def test_layout_has_no_overlaps_and_fits(width):
    p = draft_star(Measurements(height=99, wrist_span=77))
    lay = nest(kite_piece(p), width)
    assert len(lay.placements) == 10
    for i, a in enumerate(lay.placements):
        assert a[:, 0].min() >= 0 and a[:, 0].max() <= width
        for b in lay.placements[i + 1:]:
            assert not _overlap(a, b)


def test_wider_fabric_needs_less_length():
    p = draft_star(Measurements(height=99, wrist_span=77))
    table = dict(fabric_table(kite_piece(p)))
    assert table[150] <= table[112] <= table[90]


def test_whole_star_too_wide_for_narrow_fabric():
    p = draft_star(Measurements(height=99, wrist_span=77))
    assert nest(whole_star_piece(p), 90) is None


def _area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return abs(0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def test_print_orientation_never_uses_more_pages():
    from star_pattern.pdf import _tiles, best_print_orientation
    kite = kite_piece(draft_star(Measurements(height=99, wrist_span=77)))
    assert len(_tiles(best_print_orientation(kite))[2]) <= len(_tiles(kite)[2])
