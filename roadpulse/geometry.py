"""Small, dependency-free geometry helpers for normalized image coordinates."""

from __future__ import annotations

import math
from collections.abc import Sequence

Point = tuple[float, float]
Vector = tuple[float, float]

EPS = 1e-12


def cross(ax: float, ay: float, bx: float, by: float) -> float:
    """Return the 2-D cross product of vectors (ax, ay) and (bx, by)."""

    return ax * by - ay * bx


def signed_side(start: Point, end: Point, point: Point) -> float:
    """Signed distance-like side of ``point`` relative to the directed line start -> end.

    In image coordinates (x right, y down), a point below a left-to-right line has a positive
    value, and a point above it has a negative value. The actual magnitude is scaled by the
    line length, so callers should normally only inspect its sign.
    """

    return cross(end[0] - start[0], end[1] - start[1], point[0] - start[0], point[1] - start[1])


def _on_segment(a: Point, b: Point, p: Point) -> bool:
    abx, aby = b[0] - a[0], b[1] - a[1]
    apx, apy = p[0] - a[0], p[1] - a[1]
    length = math.hypot(abx, aby)
    if length <= EPS:
        return math.hypot(apx, apy) <= 1e-9
    if abs(cross(abx, aby, apx, apy)) / length > 1e-9:
        return False
    return -1e-9 <= apx * abx + apy * aby <= abx * abx + aby * aby + 1e-9


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Return True when a point is inside or on the boundary of a simple polygon."""

    if len(polygon) < 3:
        return False
    x, y = point
    inside = False
    for i, a in enumerate(polygon):
        b = polygon[(i + 1) % len(polygon)]
        if _on_segment(a, b, point):
            return True
        x1, y1 = a
        x2, y2 = b
        if (y1 > y) != (y2 > y):
            x_intersection = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_intersection:
                inside = not inside
    return inside


def _sign(value: float) -> int:
    if value > EPS:
        return 1
    if value < -EPS:
        return -1
    return 0


def segment_line_crossing(
    prev: Point,
    current: Point,
    start: Point,
    end: Point,
) -> tuple[str, float, Point] | None:
    """Test whether a movement segment crosses a finite tripwire.

    Returns ``(direction, t, intersection)`` where direction is ``"positive"`` when the
    signed side changes toward positive values (negative -> zero/positive or zero -> positive),
    ``t`` is the interpolation fraction along ``prev -> current``, and ``intersection`` is the
    normalized crossing point. Collinear movement along the tripwire never counts.
    """

    side_prev = _sign(signed_side(start, end, prev))
    side_cur = _sign(signed_side(start, end, current))
    if side_prev == 0 and side_cur == 0:
        return None
    if side_prev == side_cur:
        return None

    rx, ry = current[0] - prev[0], current[1] - prev[1]
    sx, sy = end[0] - start[0], end[1] - start[1]
    denominator = cross(rx, ry, sx, sy)
    if abs(denominator) <= EPS:
        return None
    qx, qy = start[0] - prev[0], start[1] - prev[1]
    t = cross(qx, qy, sx, sy) / denominator
    u = cross(qx, qy, rx, ry) / denominator
    if not (-1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9):
        return None
    t = min(1.0, max(0.0, t))
    direction = "positive" if side_cur > side_prev else "negative"
    intersection = (prev[0] + t * rx, prev[1] + t * ry)
    return direction, t, intersection
