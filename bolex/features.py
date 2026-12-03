"""Write each face's OpenType features from its glyph set.

The features are derived from glyph-name conventions, so they can never
drift out of sync with the glyphs:

* ``f_f``, ``f_i``, ``T_h`` ... ligatures       -> ``liga``
* ``c_t``, ``s_t``                             -> ``dlig``
* ``longs`` and its ligatures                  -> ``hist``, ``hlig``
* ``x.sc`` small capitals and punctuation      -> ``smcp`` / ``c2sc``
* ``zero`` (proportional lining, the default),
  ``zero.tf``, ``zero.osf``, ``zero.tosf``     -> ``lnum`` ``onum`` ``pnum`` ``tnum``
* ``zerosuperior``, ``zeroinferior``           -> ``sups``, ``subs``, ``sinf``
* ``zero.num`` / ``zero.den``                  -> ``frac``, ``numr``, ``dnom``
* ``x.case``                                   -> ``case``
* ``Q.short``, raised dashes                   -> ``calt``

ufo2ft writes the ``kern`` feature from the font's kerning (kerning.py)
at build time.
"""

import unicodedata

from . import kernmodel as km

FIGURES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

# Longest first so that "ffi" wins over "ff".
LIGATURES = [
    ("f f i", "f_f_i"),
    ("f f l", "f_f_l"),
    ("f f b", "f_f_b"),
    ("f f h", "f_f_h"),
    ("f f k", "f_f_k"),
    ("f f", "f_f"),
    ("f i", "fi"),
    ("f j", "f_j"),
    ("f l", "fl"),
    ("f b", "f_b"),
    ("f h", "f_h"),
    ("f k", "f_k"),
    ("T h", "T_h"),  # the Italic's
]
DISCRETIONARY = [("c t", "c_t"), ("s t", "s_t")]
HISTORICAL = [
    ("longs longs i", "longs_longs_i"),
    ("longs longs l", "longs_longs_l"),
    ("longs longs", "longs_longs"),
    ("longs t", "longs_t"),
    ("longs h", "longs_h"),
    ("longs i", "longs_i"),
    ("longs l", "longs_l"),
]
# A ligature typed as one character comes apart in small capitals.
SMALL_CAP_LIGATURES = {
    "fi": "f.sc i.sc",
    "fl": "f.sc l.sc",
    "f_f": "f.sc f.sc",
    "f_f_i": "f.sc f.sc i.sc",
    "f_f_l": "f.sc f.sc l.sc",
}


def _class(name, glyphs):
    return f"@{name} = [{' '.join(glyphs)}];"


def _have(font, names):
    return all(n in font for n in names)


def _feature(tag, rules):
    return [f"feature {tag} {{"] + [f"    {rule}" for rule in rules] + [f"}} {tag};", ""]


def _ligatures(font, pairs):
    return [f"sub {seq} by {lig};" for seq, lig in pairs if lig in font and _have(font, seq.split())]


def build(font):
    lines = ["languagesystem DFLT dflt;", "languagesystem latn dflt;", ""]

    lf = FIGURES
    tf = [f"{n}.tf" for n in FIGURES]
    osf = [f"{n}.osf" for n in FIGURES]
    tosf = [f"{n}.tosf" for n in FIGURES]
    sups = [f"{n}superior" for n in FIGURES]
    infs = [f"{n}inferior" for n in FIGURES]
    num = [f"{n}.num" for n in FIGURES]
    den = [f"{n}.den" for n in FIGURES]
    for name, glyphs in [("lf", lf), ("tf", tf), ("osf", osf), ("tosf", tosf), ("sups", sups), ("inf", infs)]:
        lines.append(_class(name, glyphs))
    has_frac = _have(font, num + den) and "fraction" in font
    if has_frac:
        lines += [_class("num", num), _class("den", den)]
    lines.append("")
    figures = ["@lf", "@tf", "@osf", "@tosf"]

    # Small caps come first in the lookup list, so that liga and calt see
    # f.sc rather than f (no lowercase ffi inside a small-cap word).
    sc = sorted(g.name for g in font if g.name.endswith(".sc") and g.name[:-3] in font)
    letters = [n for n in sc if _letter(font, n[:-3])]
    marks = [n for n in sc if not _letter(font, n[:-3])]  # ! ? & ¡ ¿ at small-cap height
    smcp = [f"sub {n[:-3]} by {n};" for n in sc]
    smcp += [f"sub {lig} by {parts};" for lig, parts in SMALL_CAP_LIGATURES.items() if lig in font]
    if "dotlessi" in font:
        smcp.append("sub dotlessi by i.sc;")
    if "longs" in font:
        smcp.append("sub longs by s.sc;")
    lines += _feature("smcp", smcp)
    # c2sc also brings in the small-cap punctuation and, in an
    # all-small-caps run, oldstyle figures (which match small-cap height;
    # lining figures stand a third taller).
    c2sc = []
    for n in letters:
        for u in font[n[:-3]].unicodes:
            upper = chr(u).upper()
            if len(upper) == 1 and upper != chr(u) and (cap := _glyph_for(font, ord(upper))):
                c2sc.append(f"sub {cap} by {n};")
    c2sc += [f"sub {n[:-3]} by {n};" for n in marks]
    c2sc += ["sub @lf by @osf;", "sub @tf by @tosf;"]
    lines += _feature("c2sc", sorted(set(c2sc), key=c2sc.index))

    # Historical forms come before the ligatures, so that with both on
    # s t is set ſt, not the st ligature.  Long s only inside a word: a
    # word ends in a round s (mistreſs).
    if "longs" in font:
        lower = sorted(g.name for g in font if "." not in g.name and _lowercase(font, g.name))
        lines.append(_class("lower", lower))
        lines += _feature("hist", ["sub s' @lower by longs;"])
        lines += _feature("hlig", _ligatures(font, HISTORICAL))
    lines += _feature("liga", _ligatures(font, LIGATURES))
    if dlig := _ligatures(font, DISCRETIONARY):
        lines += _feature("dlig", dlig)

    lines += _feature("onum", ["sub @lf by @osf;", "sub @tf by @tosf;"])
    lines += _feature("lnum", ["sub @osf by @lf;", "sub @tosf by @tf;"])
    lines += _feature("tnum", ["sub @lf by @tf;", "sub @osf by @tosf;"])
    lines += _feature("pnum", ["sub @tf by @lf;", "sub @tosf by @osf;"])

    # calt, after liga and the figure features:
    # * fbb's own Q where the swash would collide;
    # * a hyphen or en dash between lining figures is raised to the
    #   figures' centre (1914-1918, 9-5).
    calt = []
    if "Q.short" in font:
        # fbb's own Q where the swash's tail would run into a descender or
        # a comma, next to it or past a space.
        lines.append(_class("q_short_before", short_q_contexts(font)))
        spaces = "[space nonbreakingspace]" if "nonbreakingspace" in font else "space"
        calt += ["sub Q' @q_short_before by Q.short;", f"sub Q' {spaces} @q_short_before by Q.short;"]
    if "endash.case" in font:
        calt.append("sub [@lf @tf] [hyphen endash]' [@lf @tf] by [hyphen.case endash.case];")
    if calt:
        lines += _feature("calt", calt)

    # case: punctuation raised for capitals and lining figures.
    case = sorted(g.name for g in font if g.name.endswith(".case") and g.name[:-5] in font)
    if case:
        lines += _feature("case", [f"sub {n[:-5]} by {n};" for n in case])

    # Footnote figures and inferiors are fbb's own.
    lines += _feature("sups", [f"sub {c} by @sups;" for c in figures])
    for tag in ["subs", "sinf"]:
        lines += _feature(tag, [f"sub {c} by @inf;" for c in figures])

    if has_frac:
        anyfig = " ".join(figures)
        lines += _feature("numr", [f"sub {c} by @num;" for c in figures])
        lines += _feature("dnom", [f"sub {c} by @den;" for c in figures])
        # Only figures on either side of a slash become a fraction: "3 1/2"
        # keeps its 3, and "1984" stays a year. FRAC_SLASH must be defined
        # before FRAC_NUMR/FRAC_DNOM so GSUB executes it first; calt reuses
        # FRAC_NUMR/FRAC_DNOM for an explicit fraction slash (U+2044).
        lines += [
            "feature frac {",
            "    lookup FRAC_SLASH {",
            f"        sub [{anyfig} @num] [slash fraction]' [{anyfig} @den] by fraction;",
            "    } FRAC_SLASH;",
            "    lookup FRAC_NUMR {",
        ]
        lines += [f"        rsub {c}' [fraction @num] by @num;" for c in figures]
        lines += ["    } FRAC_NUMR;", "    lookup FRAC_DNOM {"]
        lines += [f"        sub [fraction @den] {c}' by @den;" for c in figures]
        lines += [
            "    } FRAC_DNOM;",
            "} frac;",
            "",
            "feature calt {",
            "    lookup FRAC_NUMR;",
            "    lookup FRAC_DNOM;",
            "} calt;",
            "",
        ]

    return "\n".join(lines).rstrip() + "\n"


def short_q_contexts(font):
    """Glyphs the swash Q's tail comes within 25 units of, set solid or
    after a space."""
    skip = {".notdef", "Q", "Q.short", "space", "nonbreakingspace"}
    names = [g.name for g in font if g.name not in skip and (g.contours or g.components)]
    sides = km.Sides(font, names + ["Q"])
    space = font["space"].width
    after = []
    for name in sorted(names):
        near = [km.clearance(sides, "Q", name), km.clearance(sides, "Q", name, kern=space)]
        if any(c is not None and c < 25 for c in near):
            after.append(name)
    return after


def _lowercase(font, name):
    glyph = font[name]
    return bool(glyph.unicodes) and unicodedata.category(chr(glyph.unicodes[0])) == "Ll"


def _letter(font, name):
    glyph = font[name]
    return bool(glyph.unicodes) and unicodedata.category(chr(glyph.unicodes[0])).startswith("L")


def _glyph_for(font, codepoint):
    for g in font:
        if codepoint in g.unicodes:
            return g.name
    return None
