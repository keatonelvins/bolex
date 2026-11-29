"""Fix glyph spacing that fbb gets wrong.

These are errors in individual glyphs' outlines or sidebearings that no
kerning table should have to compensate for.  Each fix states its target
in terms of another glyph.  Italic sides are measured upright (deslanted
by the italic angle).
"""

import logging
import unicodedata

import numpy as np
from fontTools.pens.boundsPen import BoundsPen

from . import outline

log = logging.getLogger("bolex")

ACCENT_CLEARANCE = 30  # an accent's contours start at least this far above the letter's top
EMDASH_INK, EMDASH_SIDE = 840, 40


def sidebearings(font, name, tan=None):
    xmin, xmax = outline.bounds(font, name, tan)
    return xmin, font[name].width - xmax


def _bounds(font, drawable):
    pen = BoundsPen(font)
    drawable.draw(pen)
    return pen.bounds


def accented_bases(font):
    """(accented glyph, its base letter) for every accented letter and small cap."""
    by_codepoint = {u: g.name for g in font for u in g.unicodes}
    for glyph in list(font):
        stem, _, suffix = glyph.name.partition(".")
        if suffix not in ("", "sc") or stem not in font or not font[stem].unicodes:
            continue
        char = chr(font[stem].unicodes[0])
        parts = unicodedata.normalize("NFD", char)
        if not unicodedata.category(char).startswith("L") or len(parts) < 2 or ord(parts[0]) not in by_codepoint:
            continue
        base = by_codepoint[ord(parts[0])] + (f".{suffix}" if suffix else "")
        if base in font and base != glyph.name:
            yield glyph.name, base


def accented_bodies(font):
    """fbb's Italic draws Ò Ó Ô Õ Ö, Ù Ú Û Ü and Š on an older O, U and S:
    15 units high, without the bottom overshoot.  Where an accented
    letter's body (everything but contours above the letter's top) is the
    base letter's outline shifted or squashed by a few units, it is
    replaced by the base letter itself; the accent stays where it is."""
    for name, base in accented_bases(font):
        glyph, letter = font[name], font[base]
        top = _bounds(font, letter)[3]
        body = [c for c in glyph.contours if _bounds(font, c)[1] <= top - ACCENT_CLEARANCE]
        if len(body) != len(letter.contours):
            continue  # a cedilla or ogonek drawn into the letter, or a dotless i
        x0 = min(_bounds(font, c)[0] for c in body)
        y0 = min(_bounds(font, c)[1] for c in body)
        y1 = max(_bounds(font, c)[3] for c in body)
        bx0, by0, _, by1 = _bounds(font, letter)
        dy, dh = y0 - by0, (y1 - y0) - (by1 - by0)
        if max(abs(dy), abs(dh)) <= 1 or max(abs(dy), abs(dh)) > 20:
            continue
        accent = [c for c in glyph.contours if all(c is not b for b in body)]
        glyph.clearContours()
        pen = glyph.getPointPen()
        for contour in accent:
            contour.drawPoints(pen)
        dx = round(x0 - bx0)
        for contour in letter.contours:
            pen.beginPath()
            for p in contour:
                pen.addPoint((p.x + dx, p.y), segmentType=p.type, smooth=p.smooth)
            pen.endPath()
        log.info(f"{name}: body redrawn as {base} (it sat {dy:+.0f}, {dh:+.0f} taller)")


def accented_follow_base(font):
    """Accented letters are separate outlines in fbb, so their spacing
    drifts from the base letter's (the Italic's Á is 37 units wider than A,
    ý sits 29 units right of y, and every accented italic small cap is
    11-26 units wider than its base).  Measure both over the base letter's
    own rows and give the accented letter the base's sidebearings."""
    for name, base in accented_bases(font):
        glyph = font[name]
        b = font[base].getBounds(font)
        # A lowercase letter is measured up to the x-height, below the i's dot.
        top = (
            font.info.xHeight
            if unicodedata.category(chr(font[base].unicodes[0] if font[base].unicodes else 65)) == "Ll"
            else b.yMax
        )
        ys = np.arange(max(b.yMin, 0) + 10, top - 10, 5, dtype=float)
        bl, br = outline.profile(font, base, ys=ys)
        al, ar = outline.profile(font, name, ys=ys)
        if np.all(np.isnan(al)):
            continue
        dx = round(np.nanmin(bl) - np.nanmin(al))
        width = round(np.nanmax(ar) + dx + font[base].width - np.nanmax(br))
        if abs(dx) >= 3 or abs(width - glyph.width) >= 3:
            outline.shift_glyph(glyph, dx)
            log.info(f"{name}: spaced like {base} (shift {dx:+d}, width {glyph.width} -> {width})")
            glyph.width = width


def mirror(font, left, right):
    """Give a pair of opening and closing marks mirrored sidebearings: the
    outer sides share their mean, and so do the inner ones."""
    a, b = sidebearings(font, left)
    c, d = sidebearings(font, right)
    outer, inner = round((a + d) / 2), round((b + c) / 2)
    outline.set_sidebearings(font, left, outer, inner)
    outline.set_sidebearings(font, right, inner, outer)
    log.info(f"{left} {right}: {a:.0f}/{b:.0f} and {c:.0f}/{d:.0f} -> {outer}/{inner} and {inner}/{outer}")


def centre(font, name):
    """Centre the (upright) ink in the advance."""
    a, b = sidebearings(font, name)
    side = round((a + b) / 2)
    outline.set_sidebearings(font, name, side, side)
    log.info(f"{name}: {a:.0f}/{b:.0f} -> {side}/{side}")


def italic(font):
    """The Italic's marks were spaced by eye on the slant and came out
    lopsided upright: [ at 93/45 against ] at -25/155, « 296 units wide
    against » 453, the hyphen at 17/91, the colon at 79/126."""
    for left, right in [
        ("parenleft", "parenright"),
        ("bracketleft", "bracketright"),
        ("braceleft", "braceright"),
        ("guillemotleft", "guillemotright"),
        ("guilsinglleft", "guilsinglright"),
    ]:
        mirror(font, left, right)
    for name in ["hyphen", "colon", "semicolon"]:
        centre(font, name)
    # m ends in the same exit stroke as n, but its right side is looser.
    ys = np.arange(50, 401, 10, dtype=float)

    def right(name):
        return np.nanmean(font[name].width - outline.profile(font, name, ys=ys)[1])

    d = round(right("n") - right("m"))
    font["m"].width += d
    log.info(f"m: right side matched to n ({d:+d})")


def emdash(font):
    """fbb's em dash is a full em of ink with no sidebearings: set solid, as
    in TeX, it runs into the letters on both sides (delicate—each).  Draw it
    in to EMDASH_INK units, keeping its ends, with EMDASH_SIDE units of air
    each side."""
    tan = outline.slant(font)
    xmin, xmax = outline.bounds(font, "emdash")
    d = round(EMDASH_INK - (xmax - xmin))
    middle = (xmin + xmax) / 2
    for contour in font["emdash"].contours:
        for p in contour:
            if p.x - p.y * tan > middle:
                p.x += d
    outline.set_sidebearings(font, "emdash", EMDASH_SIDE, EMDASH_SIDE)
    log.info(f"emdash: {xmax - xmin:.0f} -> {EMDASH_INK} units long, {EMDASH_SIDE} a side")


def spaces(font):
    """The no-break space is a space."""
    font["nonbreakingspace" if "nonbreakingspace" in font else "uni00A0"].width = font["space"].width


def fix(font, face):
    accented_bodies(font)
    accented_follow_base(font)
    if face == "Italic":
        italic(font)
    emdash(font)
    spaces(font)
