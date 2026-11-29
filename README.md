# Bolex

![Bolex](bolex.svg)

[fbb](https://ctan.org/pkg/fbb), Michael Sharpe's extension of David Perry's Cardo, reworked as a book face for the web: a Roman and an Italic in one weight, each with small capitals. The Bolex H16 is a spring-wound 16 mm film camera.

```css
@font-face { font-family: Bolex; src: url(Bolex-Roman.woff2); }
@font-face { font-family: Bolex; src: url(Bolex-Italic.woff2); font-style: italic; }
body { font: 20px/1.5 Bolex, serif; font-synthesis: none; }
abbr { font-variant-caps: all-small-caps; }
```

The figures are lining and proportional. CSS asks for the rest:

| | |
|---|---|
| Oldstyle or tabular figures | `font-variant-numeric: oldstyle-nums`, `tabular-nums` |
| Small capitals, in either face | `font-variant-caps: small-caps`, `all-small-caps` |
| Fractions, 3 1/2 to 3 ½ | `font-variant-numeric: diagonal-fractions`, or type the fraction slash: 1⁄2 |
| Footnote figures | `font-variant-position: super` |
| Punctuation raised for capitals | `font-feature-settings: "case"` |
| ct, st and the long s | `font-variant-ligatures: discretionary-ligatures historical-ligatures`, `font-variant-alternates: historical-forms` |

The Q is the long swash, and steps aside for a descender or a comma; the Italic joins Th. To turn the f ligatures off, ask for `no-common-ligatures`: `none` also turns off the Q's step and the Th.

Kerning can't reach from one font into the other, so a comma or parenthesis right after an italic title goes inside its `<i>`: `(<i>Vertigo,</i> 1958)`.

Built in code from the copy of fbb in [`fbb/`](fbb): `uv run bolex` rewrites [`fonts/`](fonts).

[SIL Open Font License 1.1](LICENSE).
