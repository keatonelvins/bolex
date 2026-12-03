"""fbb's Regular and Italic, read as Bolex's Roman and Italic.

For each face:

* keeps the Western European character set (``CHARSET``) and every glyph
  Bolex's features reach from it: small capitals, the four kinds of
  figure, superiors and inferiors, the f and historical ligatures, long s,
  and fbb's alternates for P and Q;
* draws the CFF outlines into a UFO (fbb's PostScript hints go: the
  TrueType is hinted again at build time);
* renames glyphs to Bolex's conventions (``rename``);
* flattens fbb's own kerning into glyph pairs, which kerning.py starts
  from;
* names the face Bolex and sets the metadata ufo2ft needs to build the
  name, OS/2, hhea and post tables directly.

fbb's Bold and Bold Italic, its Central European, IPA and Greek, its
alternate ß and Þ and its private-use glyphs are left behind.
"""

import functools
import logging
import unicodedata
from collections import defaultdict

import ufoLib2
from fontTools import subset
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from . import config

log = logging.getLogger("bolex")

FACES = {
    "Roman": dict(file="fbb-Regular.otf", style_map="regular", italic_angle=0),
    "Italic": dict(file="fbb-Italic.otf", style_map="italic", italic_angle=-12),
}

# Western European: ASCII, Latin-1, the Windows-1252 additions (Œ œ Š š Ž ž
# Ÿ € ‰ ‹ › ...), dotless i, long s, the spacing accents, the fraction
# slash, minus and the f presentation forms; and the typographic extras
# long-form web text needs (spaces, hyphens, primes, superior and inferior
# figures, ≈ ≠ ≤ ≥, arrows), which glyphs.py draws where fbb has none.
CHARSET = (
    set(range(0x20, 0x7F))
    | set(range(0xA0, 0x100))
    | {0x0131, 0x0152, 0x0153, 0x0160, 0x0161, 0x0178, 0x017D, 0x017E, 0x017F}
    | {0x02BB, 0x02BC, 0x02C6, 0x02C7, 0x02D8, 0x02D9, 0x02DA, 0x02DB, 0x02DC, 0x02DD}
    | {0x2002, 0x2003, 0x2007, 0x2008, 0x2009, 0x200A, 0x202F}  # spaces
    | {0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E}
    | {0x2020, 0x2021, 0x2022, 0x2026, 0x2030, 0x2032, 0x2033, 0x2039, 0x203A, 0x2044}
    | {0x2070, *range(0x2074, 0x207A), *range(0x2080, 0x208A)}  # superior and inferior figures
    | {0x20AC, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2194, 0x21A9}
    | {0x2212, 0x2248, 0x2260, 0x2264, 0x2265}
    | {0xFB00, 0xFB01, 0xFB02, 0xFB03, 0xFB04}
) - {0x00AD}  # soft hyphen: browsers handle it without a glyph

# fbb's features whose glyphs Bolex keeps (features.py writes Bolex's own).
REACHED_BY = ["smcp", "c2sc", "liga", "dlig", "hist", "hlig", "onum", "lnum", "pnum", "tnum", "sups", "subs", "sinf"]
# fbb's alternates as Bolex's defaults: the Bembo P (the Roman's ss01;
# the Italic's P is already open) replaces fbb's P, and the swash Q takes
# Q's place, with fbb's own Q kept as Q.short for calt to set where the
# tail would run into a descender or a comma.
ALTERNATES = {"P": "P.alt", "Q": "Q.swsh"}
KEPT = {"Q": "Q.short"}


def alternates(ttf) -> dict[str, str]:
    """{fbb's plain glyph: its alternate}, where the face has the alternate."""
    names = set(ttf.getGlyphOrder())
    return {plain: alternate for plain, alternate in ALTERNATES.items() if alternate in names}


FIGURES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
# Unencoded glyphs fbb's subs/sinf pull in that Bolex doesn't expose, plus duplicate hyphens mapped onto `hyphen`.
DROPPED = {"uni2010", "uni2011", "uni208A", "uni208B", "uni208C", "parenleftinferior", "parenrightinferior"}
STAND_INS = {"hyphen": (0x2010, 0x2011)}
LIGATURES = {"ff": "f_f", "ffi": "f_f_i", "ffl": "f_f_l", "st": "s_t"}  # the Roman's names, as the Italic's

# Family-wide vertical metrics, shared so that the line box and baseline do
# not move when roman and italic are mixed.  fbb's 721/-279 plus a
# 200-unit line gap, with the gap folded into the ascender and descender:
# line-height: normal stays 1.2 and the baseline sits in the same place at
# any explicit line-height, but inline backgrounds and clipped headings
# cover accents and descenders.  (Win metrics are set at build time from
# the glyphs' real extents.)
VERTICAL = dict(
    unitsPerEm=1000,
    ascender=821,
    descender=-379,
    openTypeHheaAscender=821,
    openTypeHheaDescender=-379,
    openTypeHheaLineGap=0,
    openTypeOS2TypoAscender=821,
    openTypeOS2TypoDescender=-379,
    openTypeOS2TypoLineGap=0,
)


@functools.cache
def _cut(face: str) -> TTFont:
    """fbb's face, cut to the character set and what Bolex's features reach from it."""
    ttf = TTFont(config.FBB / FACES[face]["file"])
    for tag in ("FFTM", "TeX "):  # FontForge's timestamps and fbb's TeX metrics
        del ttf[tag]
    options = subset.Options()
    options.layout_features = REACHED_BY + ["kern", "ss01", "swsh"]
    options.glyph_names = True
    options.notdef_outline = True
    options.name_IDs = []
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=CHARSET & set(ttf.getBestCmap()))
    subsetter.subset(ttf)
    return ttf


def _lookups(ttf, table, tag):
    """The lookups (extension subtables unwrapped) behind one of the face's features."""
    gsub = ttf[table].table
    indices = sorted(
        {i for r in gsub.FeatureList.FeatureRecord if r.FeatureTag == tag for i in r.Feature.LookupListIndex}
    )
    for i in indices:
        lookup = gsub.LookupList.Lookup[i]
        yield [getattr(st, "ExtSubTable", st) for st in lookup.SubTable]


def single_substitutions(ttf, tag):
    mapping = {}
    for subtables in _lookups(ttf, "GSUB", tag):
        for st in subtables:
            for source, target in getattr(st, "mapping", {}).items():
                mapping.setdefault(source, target)
    return mapping


def kerning_pairs(ttf) -> dict[tuple[str, str], int]:
    """fbb's kern feature as glyph pairs, read the way a shaper reads it:
    within a lookup the first subtable that covers the left glyph decides
    (a pair list only for the pairs it lists, a class table for every right
    glyph), and lookups add up."""
    order = ttf.getGlyphOrder()
    pairs = defaultdict(int)
    for subtables in _lookups(ttf, "GPOS", "kern"):
        decided, closed = defaultdict(set), set()
        for st in subtables:
            if st.Format == 1:
                for left, pair_set in zip(st.Coverage.glyphs, st.PairSet):
                    if left in closed:
                        continue
                    for record in pair_set.PairValueRecord:
                        right = record.SecondGlyph
                        if right not in decided[left]:
                            decided[left].add(right)
                            pairs[left, right] += getattr(record.Value1, "XAdvance", 0) or 0
            else:
                class1, class2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                for left in st.Coverage.glyphs:
                    if left in closed:
                        continue
                    row = st.Class1Record[class1.get(left, 0)].Class2Record
                    for right in order:
                        if right not in decided[left]:
                            pairs[left, right] += getattr(row[class2.get(right, 0)].Value1, "XAdvance", 0) or 0
                    closed.add(left)
    return {pair: value for pair, value in pairs.items() if value}


def renames(ttf) -> dict[str, str]:
    """fbb's names to Bolex's.

    * small capitals are named for the letter they stand for (``A.sc``,
      fbb's small cap of a, is ``a.sc``; ``Aacute.sc`` is ``aacute.sc``),
      read from fbb's own smcp;
    * figures: proportional lining (fbb's ``zero.pnum``) take the code
      points, as ``zero``; fbb's tabular lining ``zero`` is ``zero.tf``,
      its ``zero.oldstyle`` ``zero.osf`` and ``zero.taboldstyle``
      ``zero.tosf``;
    * the Roman's ``ff ffi ffl st`` are named like the Italic's;
    * ``P.alt`` and ``Q.swsh`` become ``P`` and ``Q``; fbb's own Q is
      ``Q.short`` and its own P is dropped.
    """
    names = set(ttf.getGlyphOrder())
    mapping = {}
    # Dotless i maps to the small cap of i too: let i name it.
    for lower, sc in sorted(single_substitutions(ttf, "smcp").items(), key=lambda kv: kv[0].startswith("dotless")):
        if sc not in mapping:
            mapping[sc] = f"{lower}.sc"
    for n in FIGURES:
        mapping |= {n: f"{n}.tf", f"{n}.pnum": n, f"{n}.oldstyle": f"{n}.osf", f"{n}.taboldstyle": f"{n}.tosf"}
    mapping |= LIGATURES
    for plain, alternate in alternates(ttf).items():
        mapping[alternate] = plain
        if plain in KEPT:
            mapping[plain] = KEPT[plain]
    return {old: new for old, new in mapping.items() if old in names and old != new}


def _draw(ttf, font, mapping):
    glyphs, widths = ttf.getGlyphSet(), ttf["hmtx"]
    unicodes = defaultdict(list)
    for codepoint, name in sorted(ttf.getBestCmap().items()):
        unicodes[name].append(codepoint)
    replaced = alternates(ttf)
    dropped = (set(replaced) - set(KEPT)) | DROPPED
    order = []
    for name in ttf.getGlyphOrder():
        if name in dropped:
            continue
        new = mapping.get(name, name)
        glyph = font.newGlyph(new)
        glyphs[name].draw(glyph.getPen())
        glyph.width = widths[name][0]
        order.append(new)
    # Code points follow the glyph, except that the proportional lining
    # figures take the figures' and the alternates take P's and Q's.
    for name, codepoints in unicodes.items():
        if name in DROPPED:
            continue
        font[name if name in replaced else mapping.get(name, name)].unicodes = codepoints
    for name, codes in STAND_INS.items():
        font[name].unicodes = [*font[name].unicodes, *codes]
    for n in FIGURES:
        font[n].unicodes, font[f"{n}.tf"].unicodes = font[f"{n}.tf"].unicodes, []
    font.lib["public.glyphOrder"] = order


def load(face: str) -> ufoLib2.Font:
    """fbb's face as Bolex's: cut to the character set, renamed, its kerning flattened into font.kerning."""
    spec = FACES[face]
    ttf = _cut(face)
    mapping = renames(ttf)
    font = ufoLib2.Font()
    _draw(ttf, font, mapping)

    # fbb's pairs, renamed.  P's go to the Bembo P, which shares its
    # sides.  The swash Q's tail runs under the next letter, so it is never
    # kerned on its right; fbb's pairs for its own Q go to Q.short, and
    # those with Q on the right to both.
    kerning = {}
    for (left, right), value in kerning_pairs(ttf).items():
        if "Q.swsh" in (left, right):
            continue
        if right == "Q":
            kerning[mapping.get(left, left), "Q"] = value
        left, right = mapping.get(left, left), mapping.get(right, right)
        kerning[left, right] = value
    kerning = {
        (left, right): value
        for (left, right), value in kerning.items()
        if left in font and right in font and "space" not in (left, right)  # kerning the space breaks justification
    }
    font.kerning.update(kerning)

    info = font.info
    info.familyName = config.FAMILY
    info.styleName = face
    info.styleMapFamilyName = config.FAMILY
    info.styleMapStyleName = spec["style_map"]
    info.postscriptFontName = f"{config.FAMILY}-{face}"
    info.postscriptFullName = f"{config.FAMILY} {face}"
    major, minor = config.VERSION
    info.versionMajor, info.versionMinor = major, minor * 100
    info.openTypeNameUniqueID = f"{major}.{minor * 100:03d};{config.FAMILY}-{face}"
    info.openTypeNameVersion = f"Version {major}.{minor * 100:03d}"
    info.openTypeOS2VendorID = "NONE"
    info.openTypeHeadCreated = config.RELEASED
    info.copyright = (
        "Copyright (c) 2002-2011 David J. Perry (Cardo). Copyright (c) 2013-2017 Michael Sharpe (fbb). "
        "Copyright (c) 2026 Keaton Elvins (Bolex)."
    )
    info.openTypeNameLicense = (
        "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
        f"This license is available with a FAQ at: https://openfontlicense.org. Source: {config.REPOSITORY}"
    )
    info.openTypeNameLicenseURL = "https://openfontlicense.org"
    info.openTypeNameDesigner = "David J. Perry, Michael Sharpe, Keaton Elvins"
    info.openTypeNameManufacturer = "Keaton Elvins"
    info.openTypeNameDescription = (
        "Bolex is a book face for the web, cut from Michael Sharpe's fbb, his extension of David Perry's Cardo."
    )
    info.openTypeOS2WeightClass = 400
    info.openTypeOS2WidthClass = 5
    info.openTypeOS2Type = []  # fsType 0: installable embedding
    info.openTypeOS2Selection = [7]  # USE_TYPO_METRICS
    info.italicAngle = spec["italic_angle"]
    # fbb's underline sat at -27, through the bowls of g and p: put it
    # below the baseline at the hyphen's weight.
    info.postscriptUnderlinePosition = -100
    info.postscriptUnderlineThickness = 50
    for key, value in VERTICAL.items():
        setattr(info, key, value)

    def top(name):
        pen = BoundsPen(font)
        font[name].draw(pen)
        return round(pen.bounds[3])

    info.xHeight = top("x")
    info.capHeight = top("H")
    log.info(f"{face}: {len(font)} glyphs, {len(kerning)} of fbb's kerning pairs")
    return font


def lowercase(font, name: str) -> bool:
    glyph = font[name]
    return bool(glyph.unicodes) and unicodedata.category(chr(glyph.unicodes[0])) == "Ll"
