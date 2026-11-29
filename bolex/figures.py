"""Set fbb's figures straight.

fbb draws all four kinds of figure in both faces; source.py names them
Bolex's way, with proportional lining as the default:

    zero      proportional lining   (default, U+0030 ...)
    zero.tf   tabular lining        (``tnum``)
    zero.osf  proportional oldstyle (``onum``)
    zero.tosf tabular oldstyle      (``onum tnum``, and in an all-small-caps run)

* The lining 7 stopped 20 units short of the other figures (653 against
  673), so after hinting it rendered a pixel short at text sizes: its head
  is lifted to the common top.
* Every tabular figure is centred on one common width (the Italic's
  tabular oldstyle five was a unit wider than the rest).
* fbb's proportional lining figures respaced only 1 3 5 7 8, and left the
  1 with 58/61-unit sides against the zero's 37, so 1914 opened up around
  its 1s.  They are the tabular drawings respaced instead: each side's
  sidebearing is the average of its tabular value and an optical value
  that gives the side the same depth-limited white area as the zero (the
  reference round figure, whose tabular spacing is kept).
"""

import numpy as np

from . import outline

FIGURES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
DEPTH = 80  # how far into a figure's side the white area counts
MIN_SIDEBEARING = 12
FLOOR = 560  # a figure's head: everything above this


def level_tops(font):
    top = round(font["zero.tf"].getBounds(font).yMax)
    for n in FIGURES:
        glyph = font[f"{n}.tf"]
        if (dy := round(top - glyph.getBounds(font).yMax)) > 0 and n == "seven":
            tan = outline.slant(font)
            for contour in glyph.contours:
                for p in contour:
                    if p.y > FLOOR:
                        p.y += dy
                        p.x += round(dy * tan)


def tabular_widths(font):
    width = font["zero.tf"].width
    for suffix in ("tf", "tosf"):
        for n in FIGURES:
            glyph = font[f"{n}.{suffix}"]
            if glyph.width != width:
                outline.shift_glyph(glyph, round((width - glyph.width) / 2))
                glyph.width = width


def side_area(edge_offsets):
    """Mean depth-limited white on one side (NaN rows count as DEPTH)."""
    d = np.where(np.isnan(edge_offsets), DEPTH, np.minimum(edge_offsets, DEPTH))
    return float(d.mean())


def proportional(font):
    """Draw the proportional lining figures again from the tabular ones."""
    tan = outline.slant(font)
    ys = np.arange(0, font["zero.tf"].getBounds(font).yMax + 1, 8, dtype=float)
    measured = {}
    for n in FIGURES:
        left, right = outline.profile(font, f"{n}.tf", tan=tan, ys=ys)
        xmin, xmax = np.nanmin(left), np.nanmax(right)
        glyph = font[f"{n}.tf"]
        measured[n] = dict(
            lsb=xmin, rsb=glyph.width - xmax, area_l=side_area(left - xmin), area_r=side_area(xmax - right)
        )
    ref = measured["zero"]
    target_l = ref["lsb"] + ref["area_l"]
    target_r = ref["rsb"] + ref["area_r"]
    for n in FIGURES:
        m = measured[n]
        lsb = max(MIN_SIDEBEARING, (m["lsb"] + target_l - m["area_l"]) / 2)
        rsb = max(MIN_SIDEBEARING, (m["rsb"] + target_r - m["area_r"]) / 2)
        unicodes = list(font[n].unicodes)
        glyph = font[f"{n}.tf"].copy()
        glyph._name = n
        del font[n]
        font.layers.defaultLayer.insertGlyph(glyph, n, copy=False)
        glyph.unicodes = unicodes
        outline.set_sidebearings(font, n, lsb, rsb, tan=tan)


def set_up(font):
    level_tops(font)
    tabular_widths(font)
    proportional(font)
