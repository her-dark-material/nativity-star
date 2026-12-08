"""Export pattern pieces as an actual-size PDF tiled on A4."""
from __future__ import annotations

import numpy as np
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.pdfgen import canvas

from .geometry import PatternPiece, StarPattern
from .layout import Layout

PAGE_W, PAGE_H = A4
MARGIN = 10 * mm
OVERLAP = 10 * mm
PRINT_W = PAGE_W - 2 * MARGIN          # area each page prints
PRINT_H = PAGE_H - 2 * MARGIN
STEP_W = PRINT_W - OVERLAP              # distance between tiles
STEP_H = PRINT_H - OVERLAP
GREEN = (0.1, 0.5, 0.25)
ORANGE = (0.85, 0.45, 0)
BLUE = (0.1, 0.2, 0.55)


# ---------------------------------------------------------------- helpers
def _path(c, points, close=True, stroke=1, fill=0):
    p = c.beginPath()
    p.moveTo(*points[0])
    for pt in points[1:]:
        p.lineTo(*pt)
    if close:
        p.close()
    c.drawPath(p, stroke=stroke, fill=fill)


def _style(c, width=1.0, dash=None, rgb=(0, 0, 0)):
    c.setLineWidth(width)
    c.setDash(*(dash or ([], 0)))
    c.setStrokeColorRGB(*rgb)


def _point_in_poly(pt, poly) -> bool:
    x, y = pt
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, axis=0)):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _tile_used(poly, x0, y0) -> bool:
    """Does the shape touch this tile's own area (ignoring the shared overlap strips)?"""
    x1, y1 = x0 + STEP_W, y0 + PRINT_H
    y0 = y0 + OVERLAP
    if any(x0 <= px <= x1 and y0 <= py <= y1 for px, py in poly):
        return True
    return any(_point_in_poly((x, y), poly)
               for x in np.linspace(x0, x1, 12) for y in np.linspace(y0, y1, 12))


def _tiles(piece: PatternPiece):
    """Placement of a piece in points, and the A4 tiles it needs."""
    pad = 1 * cm
    shift = -piece.cut.min(axis=0) * cm + pad
    to_pt = lambda arr: np.asarray(arr) * cm + shift  # noqa: E731
    cut_pt = to_pt(piece.cut)
    total_w, total_h = cut_pt.max(axis=0) + pad
    cols = int(np.ceil((total_w - OVERLAP) / STEP_W))
    rows = int(np.ceil((total_h - OVERLAP) / STEP_H))
    tiles = []
    for r in range(rows):                      # row A = top of the piece
        for col in range(cols):
            x0, y0 = col * STEP_W, total_h - PRINT_H - r * STEP_H
            if _tile_used(cut_pt, x0, y0):
                tiles.append((f"{chr(65 + r)}{col + 1}", x0, y0))
    return to_pt, (total_w, total_h), tiles


def _fit(points, box):
    """Scale and centre cm points into box (x, y, w, h) in points."""
    x, y, w, h = box
    lo, hi = points.min(axis=0), points.max(axis=0)
    s = min(w / (hi[0] - lo[0]), h / (hi[1] - lo[1]))
    off = np.array([x + (w - (hi[0] - lo[0]) * s) / 2, y + (h - (hi[1] - lo[1]) * s) / 2])
    return lambda arr: (np.asarray(arr) - lo) * s + off, s


# ---------------------------------------------------------------- cover
def _star_diagram(c, pattern: StarPattern, box, seams: bool):
    g = pattern.guides
    pts = np.vstack([pattern.outline, [[0, g["feet_y"]]]])
    f, s = _fit(pts, box)
    _style(c, 1.2, rgb=BLUE)
    _path(c, f(pattern.outline))
    if seams:
        _style(c, 0.6, ([3, 2], 0), BLUE)
        for v in pattern.outline[1::2]:
            _path(c, f([[0, 0], v]), close=False)
    _style(c, 0.6, ([2, 2], 0), GREEN)
    for key in ("shoulder_line", "arm_left", "arm_right"):
        _path(c, f(g[key]), close=False)
    h = g["head"]
    cx, cy = f([h["cx"], h["cy"]])
    c.ellipse(cx - h["rx"] * s, cy - h["ry"] * s, cx + h["rx"] * s, cy + h["ry"] * s)
    sx = g["shoulder_line"][1][0] * 0.4
    crotch = g["crotch_line"][0][1]
    for side in (-1, 1):
        _path(c, f([[0, crotch], [side * sx, g["feet_y"]]]), close=False)
    _style(c, 0.6, ([2, 2], 0), ORANGE)
    _path(c, f(g["crotch_line"]), close=False)
    _style(c)


def _cover(c, title, pattern, pieces, notes, fabric_rows, seams):
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGIN, PAGE_H - MARGIN - 14, title)
    c.setFont("Helvetica", 9.5)
    lines = [
        "Print at 100% / 'Actual size' (NOT 'Fit to page'). Check the 10 cm test square first.",
        f"Finished star: {pattern.width:.1f} cm wide x {pattern.height:.1f} cm tall.",
        "Solid line = cut. Dashed line = stitch (seam allowance included).",
    ]
    lines += [f"{p.name}: CUT {p.quantity}  ({p.size[0]:.0f} x {p.size[1]:.0f} cm "
              f"incl. {p.seam_allowance:g} cm seam allowance)" for p in pieces]
    lines += [
        "Assembly: trim each page along the LEFT and TOP edge of its frame, then lay it",
        "over its neighbour so the trimmed edge sits on the neighbour's dashed grey line.",
    ] + (notes or [])
    y = PAGE_H - MARGIN - 34
    for line in lines:
        c.drawString(MARGIN, y, line)
        y -= 13
    y -= 4
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN, y, "Fit checks")
    c.setFont("Helvetica", 9.5)
    for label, value in pattern.checks:
        y -= 13
        flag = "  <-- check!" if value < 2 else ""
        c.drawString(MARGIN + 8, y, f"{label}: {value:.1f} cm{flag}")

    top = y - 16
    bottom = MARGIN + 10 * cm + 16
    half = PRINT_W / 2
    c.setFont("Helvetica-Bold", 9)
    c.drawString(MARGIN, top, "How it fits")
    _star_diagram(c, pattern, (MARGIN, bottom, half - 10, top - bottom - 10), seams)

    # Tile maps for each piece, stacked on the right
    c.setFont("Helvetica-Bold", 9)
    c.drawString(MARGIN + half, top, "Page map")
    slot_h = (top - bottom - 10) / len(pieces)
    for i, piece in enumerate(pieces):
        piece = best_print_orientation(piece)
        to_pt, _, tiles = _tiles(piece)
        tw = max(x0 for _, x0, _ in tiles) + PRINT_W
        y_lo = min(y0 for _, _, y0 in tiles)
        th = max(y0 for _, _, y0 in tiles) + PRINT_H - y_lo
        box_top = top - 10 - i * slot_h
        s = min((half - 10) / tw, (slot_h - 14) / th)
        ox, oy = MARGIN + half, box_top - 12 - th * s - y_lo * s
        c.setFont("Helvetica", 8)
        c.drawString(ox, box_top - 9, f"{piece.name} ({len(tiles)} pages)")
        _style(c, 0.4, rgb=(0.6, 0.6, 0.6))
        c.setFont("Helvetica", 6)
        for label, x0, y0 in tiles:
            c.rect(ox + x0 * s, oy + y0 * s, PRINT_W * s, PRINT_H * s)
            c.drawString(ox + x0 * s + 2, oy + (y0 + PRINT_H) * s - 7, label)
        _style(c, 1, rgb=BLUE)
        _path(c, to_pt(piece.cut) * s + [ox, oy])
        _style(c)

    # Test square and fabric table
    c.rect(MARGIN, MARGIN, 10 * cm, 10 * cm)
    c.setFont("Helvetica", 9)
    c.drawCentredString(MARGIN + 5 * cm, MARGIN + 5 * cm, "10 cm test square")
    x, y = MARGIN + 10 * cm + 16, MARGIN + 10 * cm - 12
    if fabric_rows:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(x, y, "Fabric to buy (approx., +10% spare)")
        c.setFont("Helvetica", 9.5)
        for width, metres in fabric_rows:
            y -= 14
            txt = f"{metres:.1f} m" if metres else "piece too wide"
            c.drawString(x + 8, y, f"{width} cm wide fabric: {txt}")
        y -= 18
        c.setFont("Helvetica", 8)
        for line in ("Assumes the pieces can be turned 180 degrees.",
                     "Napped or one-way fabric (velvet, some sequins)",
                     "can't be flipped: allow roughly 50% more."):
            c.drawString(x, y, line)
            y -= 11
    c.showPage()


# ---------------------------------------------------------------- layout page
def _layout_page(c, piece: PatternPiece, layout: Layout):
    c.setFont("Helvetica-Bold", 14)
    c.drawString(MARGIN, PAGE_H - MARGIN - 14,
                 f"Cutting layout: {layout.fabric_width:g} cm wide fabric")
    c.setFont("Helvetica", 9.5)
    c.drawString(MARGIN, PAGE_H - MARGIN - 30,
                 f"{piece.quantity} x {piece.name}, about {layout.length:.0f} cm of fabric "
                 f"({layout.per_row} per row). Single layer, right side up. Not to scale.")
    box = (MARGIN + 20, MARGIN + 20, PRINT_W - 40, PRINT_H - 80)
    fabric = np.array([[0, 0], [layout.fabric_width, 0],
                       [layout.fabric_width, layout.length + 2], [0, layout.length + 2]])
    f, s = _fit(fabric, box)
    _style(c, 0.8, rgb=(0.4, 0.4, 0.4))
    c.setFillColorRGB(0.96, 0.95, 0.9)
    _path(c, f(fabric), fill=1)
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 7)
    for i, poly in enumerate(layout.placements, 1):
        _style(c, 0.8, rgb=BLUE)
        _path(c, f(poly))
        cx, cy = f(poly.mean(axis=0))
        c.drawCentredString(cx, cy, str(i))
    lo = f(fabric[0])
    c.setFont("Helvetica", 8)
    c.drawString(lo[0], lo[1] - 12, "selvedge")
    _style(c)
    c.showPage()


# ---------------------------------------------------------------- piece pages
def _piece_pages(c, piece: PatternPiece, title: str):
    to_pt, _, tiles = _tiles(piece)
    sa = piece.seam_allowance

    # Put the label on the grainline, as far as possible from page joins.
    xs = sorted({x0 for _, x0, _ in tiles} | {x0 + STEP_W for _, x0, _ in tiles})
    ys = sorted({y0 + OVERLAP for _, _, y0 in tiles} | {y0 + PRINT_H for _, _, y0 in tiles})
    g0, g1 = to_pt(piece.grainline[0]), to_pt(piece.grainline[1])
    candidates = [g0 + t * (g1 - g0) for t in np.linspace(0.1, 0.9, 33)]
    label_at = max(candidates, key=lambda p: min(min(abs(p[0] - x) for x in xs),
                                                 min(abs(p[1] - y) for y in ys)))
    for label, x0, y0 in tiles:
        c.saveState()
        c.translate(MARGIN - x0, MARGIN - y0)
        clip = c.beginPath()
        clip.rect(x0, y0, PRINT_W, PRINT_H)
        c.clipPath(clip, stroke=0, fill=0)

        _style(c, 1.4)
        _path(c, to_pt(piece.cut))
        _style(c, 0.8, ([6, 3], 0))
        _path(c, to_pt(piece.stitch))
        _style(c, 1.0)
        for point, normal in piece.notches:          # notch across the cut line
            a = to_pt(point + normal * (sa - 0.6))
            b = to_pt(point + normal * (sa + 0.4))
            c.line(*a, *b)
        c.setFillColorRGB(0, 0, 0)
        for dot in piece.dots:
            x, y = to_pt(dot)
            c.circle(x, y, 3.5, stroke=0, fill=1)

        top, bot = to_pt(piece.grainline[1]), to_pt(piece.grainline[0])
        c.line(*top, *bot)
        for tip, sgn in ((top, -1), (bot, 1)):
            c.line(tip[0], tip[1], tip[0] - 4, tip[1] + sgn * 8)
            c.line(tip[0], tip[1], tip[0] + 4, tip[1] + sgn * 8)
        angle = float(np.degrees(np.arctan2(*(top - bot)[::-1])))
        angle = (angle + 90) % 180 - 90            # keep text the right way up
        c.saveState()
        c.translate(*label_at)
        c.rotate(angle)
        c.setFont("Helvetica-Bold", 13)
        c.drawCentredString(0, 8, f"{piece.name.upper()}: CUT {piece.quantity}")
        c.setFont("Helvetica", 8)
        c.drawCentredString(0, -14, "grainline")
        c.restoreState()
        c.restoreState()

        # Page furniture (not clipped)
        _style(c, 0.5, rgb=(0.5, 0.5, 0.5))
        c.rect(MARGIN, MARGIN, PRINT_W, PRINT_H)
        _style(c, 0.5, ([4, 3], 0), (0.5, 0.5, 0.5))
        c.line(MARGIN + STEP_W, MARGIN, MARGIN + STEP_W, MARGIN + PRINT_H)
        c.line(MARGIN, MARGIN + OVERLAP, MARGIN + PRINT_W, MARGIN + OVERLAP)
        _style(c)
        c.setFillGray(0.35)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(MARGIN + 4, PAGE_H - MARGIN - 14, f"{piece.name} {label}")
        c.setFont("Helvetica", 7)
        c.drawString(MARGIN, MARGIN - 9, f"{title} | {piece.name} page {label} | "
                     "dashed grey lines = overlap: lay the next page's trimmed edge here")
        c.setFillGray(0)
        c.showPage()
    return len(tiles)


def _rotated(piece: PatternPiece, degrees: float) -> PatternPiece:
    """Copy of a piece turned on the paper (grainline turns with it)."""
    from dataclasses import replace
    t = np.radians(degrees)
    m = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    turn = lambda arr: np.asarray(arr) @ m.T  # noqa: E731
    return replace(piece, stitch=turn(piece.stitch), cut=turn(piece.cut),
                   grainline=turn(piece.grainline),
                   dots=[turn(d) for d in piece.dots],
                   notches=[(turn(p), turn(n)) for p, n in piece.notches])


def best_print_orientation(piece: PatternPiece, step: int = 5) -> PatternPiece:
    """Turn the piece on the paper so it needs as few A4 pages as possible.

    Ties go to the smallest turn, so pieces stay upright when it costs nothing.
    """
    angles = sorted(range(0, 180, step), key=lambda a: min(a, 180 - a))
    return min((_rotated(piece, a) for a in angles), key=lambda p: len(_tiles(p)[2]))


def export_pdf(pattern: StarPattern, pieces: list[PatternPiece], path: str,
               title: str = "Star costume", notes: list[str] | None = None,
               layout: Layout | None = None, fabric_rows=None,
               seams: bool = False) -> int:
    """Write the PDF. Returns the number of pattern (tiled) pages."""
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle(title)
    _cover(c, title, pattern, pieces, notes, fabric_rows, seams)
    if layout is not None:
        _layout_page(c, pieces[0], layout)
    pages = sum(_piece_pages(c, best_print_orientation(p), title) for p in pieces)
    c.save()
    return pages
