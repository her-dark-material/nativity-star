"""Estimate a cutting layout and how much fabric to buy.

Pieces are treated as convex polygons and nested in rows, alternating
point-up / point-down where the fabric allows it.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from .geometry import PatternPiece


@dataclass
class Layout:
    fabric_width: float
    length: float                 # cm of fabric needed
    per_row: int
    placements: list              # list of (n, 2) polygons in fabric coords
    rotated: bool                 # piece turned 90 degrees
    flipped: bool                 # alternate pieces turned 180 degrees


def _overlap(a: np.ndarray, b: np.ndarray, gap: float = 0.0) -> bool:
    """Separating axis test for two convex polygons, with a minimum gap."""
    for poly in (a, b):
        for i in range(len(poly)):
            e = poly[(i + 1) % len(poly)] - poly[i]
            n = np.array([-e[1], e[0]]) / np.hypot(*e)
            pa, pb = a @ n, b @ n
            if pa.max() + gap <= pb.min() or pb.max() + gap <= pa.min():
                return False
    return True


def _min_shift(a, b, dy, limit, gap):
    """Smallest x shift of b (already offset by dy) that clears a."""
    for dx in np.arange(0, limit + 0.2, 0.2):
        if not _overlap(a, b + [dx, dy], gap):
            return float(dx)
    return float(limit)


def nest(piece: PatternPiece, fabric_width: float, count: int | None = None,
         allow_flip: bool = True, selvedge: float = 1.0, gap: float = 0.5) -> Layout | None:
    """Best simple row layout for `count` copies of a piece, or None if it won't fit."""
    count = count or piece.quantity
    usable = fabric_width - 2 * selvedge
    best = None
    for rotated in (False, True):
        poly = piece.cut[:, ::-1] * [1, -1] if rotated else piece.cut
        a = poly - poly.min(axis=0)
        w, h = np.ptp(a, axis=0)
        if w > usable:
            continue
        flip = a.max(axis=0) - a          # 180 degree turn in the same box
        options = [(True, dy) for dy in np.arange(0, h, 1.0)] if allow_flip else []
        options.append((False, 0.0))
        for flipped, dy in options:
            if flipped:
                dx = _min_shift(a, flip, dy, w, gap)
                dx = max(dx, _min_shift(a, a, 0, w, gap) / 2)   # same-way neighbours
            else:
                dx = _min_shift(a, a, 0, w, gap)
            per_row = int((usable - w) // dx) + 1 if dx > 0 else 1
            per_row = max(1, min(per_row, count))
            row_h = h + (dy if flipped and per_row > 1 else 0) + gap
            placements = []
            for i in range(count):
                row, col = divmod(i, per_row)
                shape = flip if flipped and col % 2 else a
                y = row * row_h + (dy if flipped and col % 2 else 0)
                placements.append(shape + [selvedge + col * dx, y])
            length = max(p[:, 1].max() for p in placements)
            if best is None or length < best.length:
                best = Layout(fabric_width, float(length), per_row, placements,
                              rotated, flipped)
    return best


def fabric_table(piece: PatternPiece, widths=(90, 112, 140, 150),
                 allow_flip: bool = True) -> list[tuple[int, float | None]]:
    """Length to buy (metres, rounded up to 10 cm, +10% spare) for each width."""
    rows = []
    for w in widths:
        lay = nest(piece, w, allow_flip=allow_flip)
        metres = None if lay is None else math.ceil(lay.length * 1.1 / 10) / 10
        rows.append((w, metres))
    return rows
