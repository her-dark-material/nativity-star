# Star costume generator

Drafts a printable, actual-size sewing pattern for a chunky five-point star
dress from a child's (or anyone's) measurements.

Two styles:

- **kite** (default): five identical diamond/kite pieces per side, seamed from
  the centre out to the inner corners so the seams emphasise the star. One
  pattern piece, cut 10.
- **whole**: the whole star as one piece, cut 2.

The PDF includes a cover page (fit diagram, page map, 10 cm test square,
fabric quantities for common widths), a cutting layout for your fabric width,
and the tiled A4 pattern pages. Pieces are turned on the paper to use as few
pages as possible.

## Quick start (GitHub Codespaces or any Python 3.10+)

```bash
pip install -r requirements.txt
python draft.py --height 99 --wrist-span 77 --out star.pdf
python draft.py --height 99 --style whole --fabric-width 112
python draft.py --height 99 --one-way      # napped fabric: no flipping pieces
python -m pytest
```

Any measurement you leave out is estimated from height. Print the PDF at 100%
and check the 10 cm test square before cutting.

## How the star is drafted

- Side tips sit 7.7 cm beyond each wrist, which sets the outer radius.
- The star is 10 cm "chunkier" than a regular star (inner radius + 10 cm).
- The child's shoulders sit level with the top edge of the central pentagon.
- Fit checks report head, crotch and feet clearances.

## Project layout

- `star_pattern/geometry.py` - measurements, star drafting, pattern pieces
- `star_pattern/layout.py` - cutting layout and fabric estimates
- `star_pattern/pdf.py` - tiled A4 PDF output
- `draft.py` - command line interface
- `tests/` - pytest suite

## Roadmap

- [x] Parametric geometry + tests
- [x] Tiled A4 PDF with seam allowance and body guides
- [x] Kite (diamond) pieces with notches and matching dots
- [x] Cutting layout + fabric quantity estimates
- [x] Automatic print orientation to minimise pages
- [ ] Streamlit app
- [ ] Docker + GitHub Actions CI
- [ ] Measurement estimation model from child growth reference data
