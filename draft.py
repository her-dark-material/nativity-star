"""Command line entry point.

Examples:
    python draft.py --height 99 --wrist-span 77 --out star.pdf
    python draft.py --height 99 --style whole --fabric-width 112
"""
import argparse

from star_pattern import Measurements, StarDesign, draft_star
from star_pattern.geometry import kite_piece, whole_star_piece
from star_pattern.layout import fabric_table, nest
from star_pattern.pdf import export_pdf


def main() -> None:
    ap = argparse.ArgumentParser(description="Draft a chunky star costume pattern.")
    ap.add_argument("--height", type=float, required=True, help="height in cm")
    ap.add_argument("--wrist-span", type=float, help="wrist to wrist, arms out (cm)")
    ap.add_argument("--shoulder-width", type=float)
    ap.add_argument("--shoulder-height", type=float, help="floor to shoulder (cm)")
    ap.add_argument("--crotch-height", type=float, help="floor to crotch (cm)")
    ap.add_argument("--style", choices=["kite", "whole"], default="kite",
                    help="kite = 5 diamonds per side; whole = one star per side")
    ap.add_argument("--seam", type=float, default=1.5, help="seam allowance (cm)")
    ap.add_argument("--chunkiness", type=float, default=10.0,
                    help="extra inner radius vs a regular star (cm)")
    ap.add_argument("--fabric-width", type=float, default=150,
                    help="fabric width for the cutting layout (cm)")
    ap.add_argument("--one-way", action="store_true",
                    help="napped/one-way fabric: pieces can't be turned 180 degrees")
    ap.add_argument("--title", default="Chunky star costume")
    ap.add_argument("--out", default="star_pattern.pdf")
    a = ap.parse_args()

    m = Measurements(a.height, a.wrist_span, a.shoulder_width,
                     a.shoulder_height, a.crotch_height)
    d = StarDesign(seam_allowance=a.seam, inner_extra=a.chunkiness)
    pattern = draft_star(m, d)
    piece = kite_piece(pattern, d) if a.style == "kite" else whole_star_piece(pattern, d)
    layout = nest(piece, a.fabric_width, allow_flip=not a.one_way)
    rows = fabric_table(piece, allow_flip=not a.one_way)

    filled = m.filled()
    notes = [f"Measurements used: height {filled.height:.0f}, wrist span "
             f"{filled.wrist_span:.0f}, shoulder height {filled.shoulder_height:.0f}, "
             f"crotch height {filled.crotch_height:.0f} cm (blank ones estimated)."]
    if a.style == "kite":
        notes.append("Sew kites together centre-out, stopping at the dots; match notches.")
    pages = export_pdf(pattern, [piece], a.out, a.title, notes, layout, rows,
                       seams=a.style == "kite")

    print(f"Star {pattern.width:.1f} x {pattern.height:.1f} cm | {piece.name}: cut "
          f"{piece.quantity}, {pages} pattern pages -> {a.out}")
    for label, value in pattern.checks:
        print(f"  {label}: {value:.1f} cm")
    for width, metres in rows:
        print(f"  {width} cm fabric: {metres} m" if metres else f"  {width} cm: too narrow")


if __name__ == "__main__":
    main()
