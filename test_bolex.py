"""One fact about each thing Bolex changes in fbb, and what the built fonts promise."""

import io
import unicodedata

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from bolex import build, config, outline, source
from bolex.figures import FIGURES

ROMAN, ITALIC = config.FACES


@pytest.fixture(scope="module", params=config.FACES, ids=str.lower)
def drawn(request):
    """One face as drawn, before it is compiled."""
    return request.param, build.draw(request.param)


@pytest.fixture(scope="module")
def roman():
    return build.draw(ROMAN)


def ink(font, name: str) -> tuple[float, float]:
    """The glyph's sidebearings as drawn, upright: left, right."""
    xmin, xmax = outline.bounds(font, name)
    return xmin, font[name].width - xmax


def length(font, name: str) -> float:
    bounds = font[name].getBounds(font)
    return bounds.xMax - bounds.xMin


def top(font, name: str) -> float:
    return font[name].getBounds(font).yMax


def test_figures_are_proportional_lining_and_line_up(drawn):
    _, font = drawn
    assert all(font[name].unicodes == [ord("0") + digit] for digit, name in enumerate(FIGURES))
    assert all(abs(top(font, n) - top(font, "zero.tf")) <= 1 for n in FIGURES)  # fbb's 7 stopped 20 short
    assert font["one"].width < font["zero"].width  # 1914 doesn't open up around its 1s
    assert ink(font, "one")[0] < 50  # fbb's proportional 1 kept its 58-unit tabular side


def test_tabular_figures_share_one_width(drawn):
    _, font = drawn
    for suffix in ("tf", "tosf"):
        assert len({font[f"{name}.{suffix}"].width for name in FIGURES}) == 1  # the Italic's tabular 5 was a unit wide


def test_opening_and_closing_marks_mirror_each_other(drawn):
    _, font = drawn
    for opening, closing in [
        ("parenleft", "parenright"),
        ("bracketleft", "bracketright"),
        ("guillemotleft", "guillemotright"),
    ]:
        left, right = ink(font, opening)
        assert ink(font, closing) == pytest.approx((right, left), abs=2)  # the Italic's [ was 93/45 against ] -25/155


def test_em_dash_is_half_again_the_en_dash_and_clears_its_neighbours(drawn):
    _, font = drawn
    assert length(font, "emdash") / length(font, "endash") > 1.4
    assert min(ink(font, "emdash")) >= 35  # fbb's was a full em of ink: delicate—each touched


def test_accented_letters_are_spaced_like_their_letter(drawn):
    _, font = drawn
    pairs = [("eacute", "e"), ("Zcaron", "Z"), ("Ntilde", "N"), ("odieresis", "o"), ("Aacute", "A"), ("yacute", "y")]
    pairs += [("aacute.sc", "a.sc"), ("scaron.sc", "s.sc"), ("adieresis", "a")]
    for accented, letter in pairs:
        assert font[accented].width == pytest.approx(font[letter].width, abs=2), accented  # the Italic's Á was 37 wide
        assert ink(font, accented)[0] == pytest.approx(ink(font, letter)[0], abs=3), accented  # its ý sat 29 right


def test_accented_capitals_stand_on_their_letter(drawn):
    _, font = drawn
    for accented, letter in [("Oacute", "O"), ("Udieresis", "U"), ("Scaron", "S")]:
        a, b = font[accented].getBounds(font), font[letter].getBounds(font)
        assert a.yMin == pytest.approx(b.yMin, abs=1)  # the Italic's Ò-Ü and Š sat 15 units high


def test_every_lowercase_letter_has_its_small_cap_in_both_faces(drawn):
    _, font = drawn
    lowercase = {
        glyph.name
        for glyph in font
        if "." not in glyph.name and glyph.unicodes and unicodedata.category(chr(glyph.unicodes[0])) == "Ll"
    }
    without = {name for name in lowercase if f"{name}.sc" not in font}
    assert without == {"dotlessi", "longs", "uni00B5", "fi", "fl", "f_f", "f_f_i", "f_f_l"}  # each set another way


def test_math_stands_upright_on_one_width(drawn):
    _, font = drawn
    math = ("plus", "minus", "multiply", "divide", "equal", "less", "notequal", "approxequal", "lessequal")
    assert len({font[name].width for name in math}) == 1  # the Italic's + and = were 567 wide, its < 479
    assert outline.bounds(font, "plus", tan=0) == outline.bounds(build.draw(ROMAN), "plus", tan=0)


def test_the_plain_p_and_q_are_fbbs_alternates(roman):
    fbb = TTFont(config.FBB / "fbb-Regular.otf").getGlyphSet()
    for plain, alternate in [("P", "P.alt"), ("Q", "Q.swsh")]:
        bounds = roman[plain].getBounds(roman)
        assert (bounds.xMin, bounds.xMax) == pytest.approx(outline_bounds(fbb, alternate), abs=1)
    assert -ink(roman, "Q")[1] > 400  # the tail runs under the next letter
    assert "Q.short" in roman


def outline_bounds(glyphset, name):
    from fontTools.pens.boundsPen import BoundsPen

    pen = BoundsPen(glyphset)
    glyphset[name].draw(pen)
    return pen.bounds[0], pen.bounds[2]


@pytest.fixture(scope="module", params=config.FACES, ids=str.lower)
def built(request) -> tuple[str, TTFont]:
    return request.param, build.compile_ttf(request.param)


@pytest.fixture(scope="module")
def typed(built):
    """Type a line in the built face: the glyphs it sets and the line's length."""
    _, ttf = built
    data = io.BytesIO()
    ttf.save(data)
    font = hb.Font(hb.Face(data.getvalue()))
    order = ttf.getGlyphOrder()

    def type_(text: str, **features: bool) -> tuple[list[str], int]:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(font, buffer, features)
        return [order[info.codepoint] for info in buffer.glyph_infos], sum(
            pos.x_advance for pos in buffer.glyph_positions
        )

    return type_


def test_f_joins_what_its_hook_would_hit(typed):
    for letters in ("fi", "fl", "fj", "fb", "fh", "fk", "ffi", "ffl", "ffb", "ffh", "ffk"):
        glyphs, _ = typed(letters + "a")
        assert len(glyphs) == 2, letters
    assert typed("ﬃ")[0] == typed("ffi")[0]


def test_f_keeps_fbbs_hook_and_its_kerning(typed):
    assert typed("f)")[1] > typed("f)", kern=False)[1]  # fbb opens the f before ) ] ? ’ rather than cutting its hook
    assert typed("(of)")[0][2] == typed("of")[0][1]


def test_swash_q_steps_aside_for_descenders_and_commas(typed):
    (swash, *_), _ = typed("Queen")
    for text in ("Q,", "Qy", "Q p", "Q\u00a0p", "(Q)", "Qfj"):
        assert typed(text)[0][text.index("Q")] != swash, text
    assert typed("Q9", onum=True)[0][0] != swash
    assert typed("Q)", case=True)[0][0] != swash
    assert typed("Quay")[0][0] == typed("Q.")[0][0] == swash


def test_italic_sets_th_as_one(built, typed):
    face, _ = built
    assert len(typed("The")[0]) == (2 if face == ITALIC else 3)


def test_historical_forms_on_request(typed):
    plain, _ = typed("mistress strict")
    old = {"hist": True, "hlig": True}
    assert typed("mistress strict", **old)[0] != plain
    assert typed("mistress", **old)[0][-1] == typed("mistress")[0][-1]  # a word still ends in a round s
    assert len(typed("act", dlig=True)[0]) == 2 and len(typed("act")[0]) == 3


def test_kerns_capitals_and_punctuation(built, typed):
    face, _ = built
    for pair in (
        "AV",
        "LT",
        "PA",
        "To",
        "T.",
        "V,",
        "“A",
        "L’",
        "FA",
        "Fa",
        "VÆ",
        "ATh",
        "LTh",
    ):  # fbb's Roman kerned none of the middle five; ligatures follow their base sides
        assert typed(pair)[1] < typed(pair, kern=False)[1], f"{face} {pair}"
    assert typed("nn")[1] == typed("nn", kern=False)[1]


def test_accented_letters_kern_with_their_letter_and_no_tighter(typed):
    def kern(pair: str) -> int:
        return typed(pair)[1] - typed(pair, kern=False)[1]

    assert kern("Te") <= kern("Té") < 0 and kern("Va") <= kern("Vä") < 0  # fbb's Roman kerned T é at 0
    assert kern("To") <= kern("Tó")  # and T ó at -93 against T o's -65
    assert kern("Éa") == kern("Ea") and kern("ñ.") == kern("n.")


def test_raises_punctuation_for_capitals(typed):
    plain, _ = typed("(A-B)")
    raised, _ = typed("(A-B)", case=True)
    assert [a != b for a, b in zip(plain, raised)] == [True, False, True, False, True]


def test_sets_footnote_figures_as_superiors(typed):
    assert typed("x12", sups=True)[1] == typed("x¹²")[1] < typed("x12")[1]


def test_raises_a_dash_between_figures(typed):
    (dash,), _ = typed("–")
    (raised,), _ = typed("–", case=True)
    (raised_hyphen,), _ = typed("-", case=True)
    assert typed("a–b")[0][1] == dash
    assert typed("1914–1918")[0][4] == raised
    assert typed("1914\u20111918")[0][4] == raised_hyphen  # non-breaking hyphen shares hyphen's calt rule


def test_figures_have_three_more_forms(typed):
    lining, _ = typed("1914")
    forms = {tuple(typed("1914", **{feature: True})[0]) for feature in ("onum", "tnum")} | {tuple(lining)}
    assert len(forms) == 3
    assert typed("1111", tnum=True)[1] == typed("4096", tnum=True)[1] > typed("1111")[1]


def test_small_caps_take_no_ligatures_and_bring_oldstyle_figures(typed):
    small, _ = typed("office", smcp=True)
    assert len(small) == 6 and not set(small) & set(typed("o f i c e")[0])
    assert len(typed("straße", smcp=True)[0]) == 6  # fbb draws ß in small capitals
    assert typed("WWII 1945", smcp=True, c2sc=True)[0][5:] == typed("1945", onum=True)[0]
    assert typed("ÉCOLE", c2sc=True)[0] == typed("école", smcp=True)[0]  # fbb left accented capitals full size


def test_fraction_takes_only_the_figures_beside_its_slash(typed):
    glyphs, _ = typed("3 1/2", frac=True)
    assert glyphs[:2] == typed("3 ")[0] and not set(glyphs[2:]) & set(typed("1/2")[0])
    assert typed("1984", frac=True) == typed("1984")
    assert typed("1⁄2")[0] == typed("1/2", frac=True)[0]  # the fraction slash makes one by itself


def test_faces_share_one_line(built):
    _, ttf = built
    os2, hhea = ttf["OS/2"], ttf["hhea"]
    assert (hhea.ascent, hhea.descent, hhea.lineGap) == (821, -379, 0)  # line-height: normal is 1.2
    assert (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) == (821, -379, 0)
    assert os2.fsSelection & 1 << 7  # and every browser reads it from the typo metrics
    assert (os2.usWinAscent, os2.usWinDescent) == build.win_metrics()
    assert os2.sxHeight == 439  # fbb said 457 in the Roman, 434 in the Italic


def test_windows_clips_no_glyph(built):
    _, ttf = built
    drawn = [glyph for glyph in map(ttf["glyf"].get, ttf.getGlyphOrder()) if glyph.numberOfContours]
    assert max(glyph.yMax for glyph in drawn) < ttf["OS/2"].usWinAscent
    assert min(glyph.yMin for glyph in drawn) > -ttf["OS/2"].usWinDescent


TYPED_PAGE = (
    "In the summer of 1914 the Western Front ran 440 miles. “Typography,” Tufte wrote, “exists to honor content.” "
    "Œuvre, Ångström, façade, Šumava, Žižek, straße, ¿qué? — 9 a.m.–5 p.m. · 3½ × 2″ ≈ 7′ · €5 ± 10‰ ¹²³⁴ H₂O ← ↑ → ↓ ↔ ↩ "
    "† ‡ § ¶ © ® ™ … ‹ › « » ‘ ’ ‚ „ ʻ ʼ ﬀ ﬁ ﬂ ﬃ ﬄ ſ"
)
SPACES = "\u00a0\u2002\u2003\u2007\u2008\u2009\u200a\u202f"  # no-break, en, em, figure, punctuation, thin, hair, narrow


def test_types_a_page(built):
    _, ttf = built
    cmap = ttf.getBestCmap()
    assert not {character for character in TYPED_PAGE + SPACES if character != " " and ord(character) not in cmap}
    assert 0x2011 in cmap and 0x2012 in cmap  # the non-breaking hyphen and the figure dash
    assert cmap[0x2010] == cmap[0x2011] == cmap[ord("-")]  # hyphens share one centered glyph
    assert not set(ttf.getGlyphOrder()) & {"parenleftinferior", "parenrightinferior", "uni208A", "uni208B", "uni208C"}


def test_has_every_character_it_promises_and_no_more(built):
    _, ttf = built
    cmap = ttf.getBestCmap()
    assert set(cmap) == source.CHARSET
    assert 0x00AD not in cmap  # the browser draws the soft hyphen
    assert 0x0141 not in cmap and 0x0192 not in cmap  # Central European letters and the florin are left behind


def test_names_its_face(built):
    face, ttf = built
    name = ttf["name"]
    assert name.getBestFamilyName() == config.FAMILY
    assert name.getDebugName(1) == config.FAMILY  # one family of two, so <i> finds the Italic
    assert name.getDebugName(2) == {ROMAN: "Regular", ITALIC: "Italic"}[face]
    assert name.getDebugName(3) == f"1.000;{config.FAMILY}-{face}"
    assert ttf["OS/2"].usWeightClass == 400
    assert bool(ttf["head"].macStyle & 2) == (face == ITALIC) == (ttf["post"].italicAngle < 0)
    assert ttf["OS/2"].fsType == 0
    assert "SIL Open Font License" in name.getDebugName(13)
    assert all(holder in name.getDebugName(0) for holder in ("David J. Perry", "Michael Sharpe", "Keaton Elvins"))
    assert "fbb" not in name.getDebugName(1) and "Cardo" not in name.getDebugName(1)  # reserved font names


def test_builds_the_same_twice():  # last: it draws both faces from fbb again
    def files() -> list[bytes]:
        saved = []
        for face in config.FACES:
            build.compile_ttf(face).save(file := io.BytesIO())
            saved.append(file.getvalue())
        return saved

    first = files()
    build.draw.cache_clear()
    build.win_metrics.cache_clear()
    source._cut.cache_clear()
    assert files() == first
