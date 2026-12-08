"""Geometry for a five-point star dress, which covers the crotch.

All units are centimetres. The origin is the centre of the star, x to the right,
y upwards. The top point of the star points due north.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np

# For a regular pentagram the inner radius is R * cos(72) / cos(36) ~= 0.382 R
REGULAR_INNER_RATIO = math.cos(math.radians(72)) / math.cos(math.radians(36))


@dataclass
class Measurements:
    """Body measurements. Anything left as None is estimated from height.

    The default ratios are rough figures for a pre-school child and are the
    first thing to replace with a proper data-driven model later on.
    """

    height: float                      # stature, cm
    wrist_span: float | None = None    # wrist to wrist, arms out sideways
    shoulder_width: float | None = None
    shoulder_height: float | None = None  # floor to top of shoulder
    crotch_height: float | None = None    # floor to crotch

    def filled(self) -> "Measurements":
        h = self.height
        return Measurements(
            height=h,
            wrist_span=self.wrist_span or 0.78 * h,
            shoulder_width=self.shoulder_width or 0.26 * h,
            shoulder_height=self.shoulder_height or 0.79 * h,
            crotch_height=self.crotch_height or 0.42 * h,
        )


@dataclass
class StarDesign:
    """Design choices, independent of the body."""

    tip_allowance: float = 7.7     # wrist to side star tip, cm
    inner_extra: float = 10.0      # how much fatter than a regular star, cm
    seam_allowance: float = 1.5    # cm
    arm_angle_deg: float = 13.0    # arms slope down from shoulders (guide only)


@dataclass
class StarPattern:
    outer_radius: float
    inner_radius: float
    outline: np.ndarray              # (10, 2) finished (stitching) line
    cutting_line: np.ndarray         # outline + seam allowance
    guides: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)

    @property
    def width(self) -> float:
        return float(np.ptp(self.outline[:, 0]))

    @property
    def height(self) -> float:
        return float(np.ptp(self.outline[:, 1]))


def star_vertices(outer_r: float, inner_r: float, points: int = 5) -> np.ndarray:
    """Alternating outer/inner vertices, starting at the top point."""
    verts = []
    for i in range(points * 2):
        angle = math.pi / 2 + i * math.pi / points
        r = outer_r if i % 2 == 0 else inner_r
        verts.append((r * math.cos(angle), r * math.sin(angle)))
    return np.array(verts)


def _signed_area(poly: np.ndarray) -> float:
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def offset_polygon(poly: np.ndarray, distance: float) -> np.ndarray:
    """Offset a simple polygon outwards with mitred corners.

    Each edge is pushed outwards by `distance` and neighbouring edges are
    intersected. Fine for stars whose tips are not too sharp.
    """
    if _signed_area(poly) < 0:          # make counter-clockwise
        poly = poly[::-1]
    n = len(poly)
    lines = []
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        d = (q - p) / np.linalg.norm(q - p)
        normal = np.array([d[1], -d[0]])   # outward for a CCW polygon
        lines.append((p + normal * distance, d))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        a = np.array([d1, -d2]).T
        t = np.linalg.solve(a, p2 - p1)[0]
        out.append(p1 + t * d1)
    return np.array(out)


def draft_star(measurements: Measurements, design: StarDesign | None = None) -> StarPattern:
    """Draft the star from body measurements."""
    design = design or StarDesign()
    m = measurements.filled()

    # Side tips sit `tip_allowance` beyond each wrist. The side tips are at
    # +/-18 degrees above horizontal, so half-width = R * cos(18).
    outer_r = (m.wrist_span / 2 + design.tip_allowance) / math.cos(math.radians(18))
    inner_r = outer_r * REGULAR_INNER_RATIO + design.inner_extra

    outline = star_vertices(outer_r, inner_r)
    cutting = offset_polygon(outline, design.seam_allowance)

    # Body placement: shoulders level with the top edge of the central pentagon.
    shoulder_y = inner_r * math.sin(math.radians(54))
    head_top_y = shoulder_y + (m.height - m.shoulder_height)
    crotch_y = shoulder_y - (m.shoulder_height - m.crotch_height)
    feet_y = head_top_y - m.height
    sx = m.shoulder_width / 2
    wx = m.wrist_span / 2
    wrist_y = shoulder_y - (wx - sx) * math.tan(math.radians(design.arm_angle_deg))

    head_len = 0.19 * m.height
    guides = {
        "shoulder_line": np.array([[-sx, shoulder_y], [sx, shoulder_y]]),
        "arm_left": np.array([[-sx, shoulder_y], [-wx, wrist_y]]),
        "arm_right": np.array([[sx, shoulder_y], [wx, wrist_y]]),
        "crotch_line": np.array([[-12, crotch_y], [12, crotch_y]]),
        "head": {"cx": 0.0, "cy": head_top_y - head_len / 2,
                 "rx": 0.39 * head_len, "ry": head_len / 2},
        "feet_y": feet_y,
    }

    # Fit checks: the useful bit for a real child.
    top_point_y = outer_r
    lower_notch_y = -inner_r
    lower_tip_y = outline[4, 1]
    checks = [
        ("Top point above head", top_point_y - head_top_y),
        ("Wrist to side tip", design.tip_allowance),
        ("Lower notch below crotch", crotch_y - lower_notch_y),
        ("Feet below lower points", lower_tip_y - feet_y),
    ]
    return StarPattern(outer_r, inner_r, outline, cutting, guides, checks)


@dataclass
class PatternPiece:
    """A single piece to print and cut."""

    name: str
    quantity: int
    stitch: np.ndarray                 # stitching line (closed polygon)
    cut: np.ndarray                    # cutting line (closed polygon)
    grainline: np.ndarray              # (2, 2) start and end points
    dots: list = field(default_factory=list)      # match points on stitch line
    notches: list = field(default_factory=list)   # (point, outward unit normal)
    seam_allowance: float = 1.5

    @property
    def size(self) -> tuple[float, float]:
        w, h = np.ptp(self.cut, axis=0)
        return float(w), float(h)


def _outward_normal(p, q, centroid):
    d = (q - p) / np.linalg.norm(q - p)
    n = np.array([d[1], -d[0]])
    mid = (p + q) / 2
    return n if np.dot(mid - centroid, n) > 0 else -n


def whole_star_piece(pattern: StarPattern, design: StarDesign | None = None) -> PatternPiece:
    """The whole star as one piece (cut 2: front and back)."""
    design = design or StarDesign()
    return PatternPiece(
        name="Whole star",
        quantity=2,
        stitch=pattern.outline,
        cut=pattern.cutting_line,
        grainline=np.array([[0.0, -12.0], [0.0, 12.0]]),
        seam_allowance=design.seam_allowance,
    )


def kite_piece(pattern: StarPattern, design: StarDesign | None = None) -> PatternPiece:
    """One of five identical kites radiating from the centre (cut 10).

    The kite runs from the star centre, out to an inner corner, up to the
    tip and back to the other inner corner. Seams between kites run from the
    centre to the inner corners, which emphasises the star shape.
    """
    design = design or StarDesign()
    v = pattern.outline
    centre = np.array([0.0, 0.0])
    stitch = np.array([centre, v[9], v[0], v[1]])   # tip points north
    cut = offset_polygon(stitch, design.seam_allowance)
    centroid = stitch.mean(axis=0)

    notches = []
    for a, b in ((centre, v[9]), (v[1], centre)):   # the kite-to-kite seams
        mid = (a + b) / 2
        notches.append((mid, _outward_normal(a, b, centroid)))

    R = pattern.outer_radius
    return PatternPiece(
        name="Kite",
        quantity=10,
        stitch=stitch,
        cut=cut,
        grainline=np.array([[0.0, 0.2 * R], [0.0, 0.8 * R]]),
        dots=[centre, v[9], v[1]],
        notches=notches,
        seam_allowance=design.seam_allowance,
    )
