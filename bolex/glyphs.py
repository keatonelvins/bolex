"""Add the few characters long-form web text needs that fbb lacks, and set its symbols straight.

Anything missing from a webfont is drawn from a fallback font in the
middle of a line.  fbb's Roman has no thin, hair, figure, punctuation,
en or em spaces, no ≈ ≠ ≤ ≥ and no ↔, and neither face has ↩ (Markdown
footnotes link back with it).  Everything here is assembled from the
font's own parts:

* spaces: empty glyphs at the conventional widths, the same in both faces;
* ≈ ≠ ≤ ≥ from the font's own asciitilde, equal, slash, less and greater;
* ↔ from the halves of ← and →, and ↩ from ←'s head and shaft with a
  hook of the same stroke;
* numerators and denominators for diagonal fractions, from the superior
  and inferior figures;
* raised dashes, brackets and guillemets for capitals and lining
  figures (``case``);
* a visible .notdef box.

The Italic's math was half upright and half sloped, on two widths: it
takes the Roman's, upright like the figures it stands between.
"""

import logging

import pathops
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

from . import outline

log = logging.getLogger("bolex")

FIGURES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
SPACES = {  # name: (codepoint, width or reference glyph)
    "uni2002": (0x2002, 500),  # en space
    "uni2003": (0x2003, 1000),  # em space
    "uni2007": (0x2007, "zero.tf"),  # figure space
    "uni2008": (0x2008, "period"),  # punctuation space
    "uni2009": (0x2009, 200),  # thin space
    "uni200A": (0x200A, 85),  # hair space
    "uni202F": (0x202F, 200),  # narrow no-break space
}
# The math the Italic takes from the Roman: one width, upright.
MATH = {
    "plus": 0x2B,
    "minus": 0x2212,
    "plusminus": 0xB1,
    "multiply": 0xD7,
    "divide": 0xF7,
    "equal": 0x3D,
    "less": 0x3C,
    "greater": 0x3E,
    "notequal": 0x2260,
    "approxequal": 0x2248,
    "lessequal": 0x2264,
    "greaterequal": 0x2265,
    "logicalnot": 0xAC,
}

# ---------------------------------------------------------------- helpers


def bounds(font, obj):
    pen = BoundsPen(font)
    obj.draw(pen)
    return pen.bounds


def to_path(font, name, transform=(1, 0, 0, 1, 0, 0)):
    path = pathops.Path()
    font[name].draw(TransformPen(path.getPen(glyphSet=font), transform))
    return path


def glyph_for(font, codepoint):
    return next((g.name for g in font if codepoint in g.unicodes), None)


def add(font, name, codepoint=None, path=None, width=0, components=()):
    """Draw a glyph (replacing any of the same name or code point)."""
    if codepoint and (old := glyph_for(font, codepoint)) and old != name:
        font[old].unicodes = [u for u in font[old].unicodes if u != codepoint]
    if name in font:
        del font[name]
    glyph = font.newGlyph(name)
    if path is not None:
        path.draw(outline.CubicPen(glyph.getPen()))
    pen = glyph.getPointPen()
    for base, transform in components:
        pen.addComponent(base, transform)
    glyph.width = round(width)
    if codepoint:
        glyph.unicodes = [codepoint]
    order = font.lib.setdefault("public.glyphOrder", [])
    if name not in order:
        order.append(name)
    return glyph


def rect(x0, y0, x1, y1):
    path = pathops.Path()
    pen = path.getPen()
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()
    return path


def union(*paths):
    out = pathops.Path()
    for p in paths:
        out = pathops.op(out, p, pathops.PathOp.UNION)
    return out


def intersect(a, b):
    return pathops.op(a, b, pathops.PathOp.INTERSECTION)


def moved(path, dx=0, dy=0):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), (1, 0, 0, 1, dx, dy)))
    return out


def _circle(cx, cy, r, k=0.5523):
    path = pathops.Path()
    pen = path.getPen()
    pen.moveTo((cx + r, cy))
    pen.curveTo((cx + r, cy + k * r), (cx + k * r, cy + r), (cx, cy + r))
    pen.curveTo((cx - k * r, cy + r), (cx - r, cy + k * r), (cx - r, cy))
    pen.curveTo((cx - r, cy - k * r), (cx - k * r, cy - r), (cx, cy - r))
    pen.curveTo((cx + k * r, cy - r), (cx + r, cy - k * r), (cx + r, cy))
    pen.closePath()
    return path


# ------------------------------------------------------------ the glyphs


def spaces(font):
    for name, (cp, width) in SPACES.items():
        if isinstance(width, str):
            width = font[width].width
        add(font, name, cp, width=width)


def math_signs(font):
    """≈ ≠ ≤ ≥ from the font's own math signs, on the math width."""
    w = font["minus"].width
    _, my0, _, my1 = bounds(font, font["minus"])
    axis = (my0 + my1) / 2
    stroke = my1 - my0
    # Two tildes at 85%, as far apart as the bars of "=".
    t = pathops.Path()
    font["asciitilde"].draw(TransformPen(t.getPen(), (0.85, 0, 0, 0.85, 0, 0)))
    tx0, ty0, tx1, ty1 = t.bounds
    dx = (w - (tx1 - tx0)) / 2 - tx0
    _, ey0, _, ey1 = bounds(font, font["equal"])
    gap = (ey1 - ey0) - stroke
    cy = (ty0 + ty1) / 2
    add(
        font,
        "approxequal",
        0x2248,
        path=union(moved(t, dx, axis - cy + gap / 2), moved(t, dx, axis - cy - gap / 2)),
        width=w,
    )
    eq = to_path(font, "equal")
    ex0, ey0, ex1, ey1 = eq.bounds
    sl = to_path(font, "slash")
    _, sy0, _, sy1 = sl.bounds
    s = (ey1 - ey0 + 2 * stroke * 2.2) / (sy1 - sy0)
    sl2 = pathops.Path()
    sl.draw(TransformPen(sl2.getPen(), (s, 0, 0, s, 0, 0)))
    bx0, by0, bx1, by1 = sl2.bounds
    sl2 = moved(sl2, (ex0 + ex1) / 2 - (bx0 + bx1) / 2, (ey0 + ey1) / 2 - (by0 + by1) / 2)
    add(font, "notequal", 0x2260, path=union(eq, sl2), width=w)
    for name, cp, src in [("lessequal", 0x2264, "less"), ("greaterequal", 0x2265, "greater")]:
        g = to_path(font, src)
        gx0, gy0, gx1, _ = g.bounds
        g2 = pathops.Path()
        g.draw(TransformPen(g2.getPen(), (1, 0, 0, 0.86, 0, 0)))
        _, hy0, _, _ = g2.bounds
        g2 = moved(g2, 0, gy0 + stroke * 2.2 - hy0)
        add(font, name, cp, path=union(g2, rect(gx0, gy0, gx1, gy0 + stroke)), width=w)
    log.info("approxequal notequal lessequal greaterequal")


def roman_math(font, roman):
    """The Roman's math, upright, in place of the Italic's."""
    for name, cp in MATH.items():
        add(font, name, cp, path=to_path(roman, name), width=roman[name].width)
    log.info("math from the Roman")


def _shaft(font, name):
    """A horizontal arrow's axis and shaft stroke, measured in its middle."""
    x0, _, x1, _ = bounds(font, font[name])
    runs = _runs_at_x(font, name, (x0 + x1) / 2)
    y0, y1 = runs[0]
    return (y0 + y1) / 2, y1 - y0


def _runs_at_x(font, name, x):
    pen = outline._SegmentPen(font)
    font[name].draw(pen)
    ys = sorted(
        y0 + (x - x0) / (x1 - x0) * (y1 - y0) for (x0, y0), (x1, y1) in pen.segments if (x0 <= x < x1) or (x1 <= x < x0)
    )
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2)]


def arrows(font):
    """↔ from the halves of ← and → (where the face has none), and ↩: ←'s
    head and shaft, hooked up and back over itself in the same stroke."""
    left_name, right_name = glyph_for(font, 0x2190), glyph_for(font, 0x2192)
    left, right = to_path(font, left_name), to_path(font, right_name)
    w = font[left_name].width
    axis, t = _shaft(font, left_name)
    if not glyph_for(font, 0x2194):
        middle = w / 2
        both = union(
            intersect(left, rect(-1000, -1000, middle + 1, 2000)), intersect(right, rect(middle - 1, -1000, 2000, 2000))
        )
        add(font, "arrowboth", 0x2194, path=both, width=w)

    # ↩: the hook sits on the x-height band, its lower run the arrow.
    x0, _, x1, _ = left.bounds
    r_out = 0.28 * (x1 - x0)
    r_in = r_out - t
    hook_cx = x1 - r_out
    low = axis - r_out + t / 2  # the lower run's centre line
    cy = low + r_out - t / 2  # the hook's centre
    ring = pathops.op(_circle(hook_cx, cy, r_out), _circle(hook_cx, cy, r_in), pathops.PathOp.DIFFERENCE)
    arc = intersect(ring, rect(hook_cx, cy - r_out - 1, x1 + 1, cy + r_out + 1))
    lower = intersect(moved(left, 0, low - axis), rect(-1000, -1000, hook_cx + 1, 2000))
    upper = rect(hook_cx - 0.6 * r_out, cy + r_out - t, hook_cx + 1, cy + r_out)
    add(font, "uni21A9", 0x21A9, path=union(arc, lower, upper), width=w)
    log.info("arrows: ↔ ↩")


def fractions(font):
    """Numerators are the superior figures; denominators the inferiors,
    raised to stand on the baseline."""
    floor = bounds(font, font["oneinferior"])[1]
    for n in FIGURES:
        add(font, f"{n}.num", width=font[f"{n}superior"].width, components=[(f"{n}superior", (1, 0, 0, 1, 0, 0))])
        tan = outline.slant(font)
        dy = round(-floor)
        add(
            font,
            f"{n}.den",
            width=font[f"{n}inferior"].width,
            components=[(f"{n}inferior", (1, 0, 0, 1, round(dy * tan), dy))],
        )


# Raised forms for capitals and lining figures ("case"), and for dashes
# between figures (calt): each centred on the capitals.
CASE_GLYPHS = {
    "dash": ["hyphen", "endash", "emdash"],
    "bracket": ["parenleft", "parenright", "bracketleft", "bracketright", "braceleft", "braceright"],
    "guillemet": ["guillemotleft", "guillemotright", "guilsinglleft", "guilsinglright"],
}


def case_forms(font):
    tan = outline.slant(font)
    centre = font.info.capHeight / 2
    for kind, names in CASE_GLYPHS.items():
        _, y0, _, y1 = bounds(font, font[names[0]])
        dy = round(centre - (y0 + y1) / 2)
        for name in names:
            add(font, f"{name}.case", width=font[name].width, components=[(name, (1, 0, 0, 1, round(dy * tan), dy))])
        log.info(f"case: {kind} +{dy}")


def ligature_codepoints(font):
    """The ff, ffi and ffl presentation forms map to the ligatures (fi and fl already do)."""
    for name, cp in [("f_f", 0xFB00), ("f_f_i", 0xFB03), ("f_f_l", 0xFB04)]:
        font[name].unicodes = [cp]


def notdef(font):
    """A visible box, so a missing character is obvious in testing."""
    cap = font.info.capHeight
    w = 500
    box = pathops.op(rect(50, 0, w - 50, cap), rect(100, 50, w - 100, cap - 50), pathops.PathOp.DIFFERENCE)
    glyph = font[".notdef"]
    glyph.clearContours()
    box.draw(glyph.getPen())
    glyph.width = w


def add_all(font, face, roman=None):
    """Add them to `font`; the Italic takes its math from the finished `roman`."""
    spaces(font)
    if roman is None:
        math_signs(font)
    else:
        roman_math(font, roman)
    arrows(font)
    fractions(font)
    case_forms(font)
    ligature_codepoints(font)
    notdef(font)
