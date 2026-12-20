import pytest

from roadpulse.geometry import (
    point_in_polygon,
    segment_line_crossing,
    signed_side,
)


def test_signed_side_uses_image_coordinate_orientation():
    start, end = (0.1, 0.5), (0.9, 0.5)
    assert signed_side(start, end, (0.5, 0.6)) > 0
    assert signed_side(start, end, (0.5, 0.4)) < 0
    assert signed_side(start, end, (0.5, 0.5)) == pytest.approx(0)


def test_point_in_polygon_inside_boundary_and_outside():
    square = ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9))
    assert point_in_polygon((0.5, 0.5), square)
    assert point_in_polygon((0.1, 0.5), square)
    assert point_in_polygon((0.9, 0.9), square)
    assert not point_in_polygon((0.05, 0.5), square)
    assert not point_in_polygon((0.5, 1.0), square)


def test_point_in_polygon_supports_concave_shapes():
    polygon = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.6, 1.0), (0.6, 0.4), (0.4, 0.4), (0.4, 1.0), (0.0, 1.0))
    assert point_in_polygon((0.5, 0.2), polygon)
    assert point_in_polygon((0.2, 0.8), polygon)
    assert not point_in_polygon((0.5, 0.8), polygon)


@pytest.mark.parametrize(
    ("prev", "current", "direction"),
    [
        ((0.5, 0.4), (0.5, 0.6), "positive"),
        ((0.5, 0.6), (0.5, 0.4), "negative"),
        ((0.5, 0.5), (0.5, 0.6), "positive"),
        ((0.5, 0.4), (0.5, 0.5), "positive"),
        ((0.5, 0.6), (0.5, 0.5), "negative"),
    ],
)
def test_segment_line_crossing_directions(prev, current, direction):
    hit = segment_line_crossing(prev, current, (0.1, 0.5), (0.9, 0.5))
    assert hit is not None
    assert hit[0] == direction
    assert hit[2] == pytest.approx((0.5, 0.5))


def test_segment_line_crossing_respects_finite_line_and_parallel_motion():
    # The path crosses y=0.5, but at x=0.05, outside the finite tripwire from x=0.1 to x=0.9.
    assert segment_line_crossing((0.05, 0.4), (0.05, 0.6), (0.1, 0.5), (0.9, 0.5)) is None
    # Moving along the tripwire, or staying on the same side, is never a crossing.
    assert segment_line_crossing((0.2, 0.5), (0.8, 0.5), (0.1, 0.5), (0.9, 0.5)) is None
    assert segment_line_crossing((0.5, 0.4), (0.6, 0.45), (0.1, 0.5), (0.9, 0.5)) is None
    # A diagonal path crossing the infinite line outside the segment's endpoint is rejected.
    assert segment_line_crossing((0.05, 0.4), (0.15, 0.6), (0.2, 0.5), (0.8, 0.5)) is None


def test_segment_line_crossing_meets_diagonal_tripwire_at_endpoint():
    hit = segment_line_crossing((0.1, 0.1), (0.1, 0.3), (0.1, 0.2), (0.5, 0.6))
    assert hit is not None
    assert hit[0] == "positive"
    assert hit[2] == pytest.approx((0.1, 0.2))
