"""The faces, the names, and where fbb comes from."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "fonts"

# fbb 1.16 (2020-07-01), Michael Sharpe's extension of David Perry's Cardo, from CTAN
# (https://mirrors.ctan.org/fonts/fbb.zip): its Regular and Italic, with their OFL beside them.
FBB = ROOT / "fbb"

FAMILY = "Bolex"
VERSION = (1, 0)
RELEASED = "2026/11/28 00:00:00"  # stamped in place of the build time, so a build repeats exactly
REPOSITORY = "https://github.com/keatonelvins/bolex"
FACES = ("Roman", "Italic")
