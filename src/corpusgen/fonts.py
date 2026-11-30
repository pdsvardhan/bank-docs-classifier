"""Fonts for generated documents in Indian scripts and handwriting.

The font files are fetched by scripts/fetch_assets.py into tools/fonts (or the
folder named by DOCSORT_FONTS). All are under the SIL Open Font Licence."""
import os
from pathlib import Path

import pymupdf

# Family name -> (regular file, bold file or None)
FONT_FILES: dict[str, tuple[str, str | None]] = {
    "Noto Sans Devanagari": ("NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf"),
    "Noto Sans Tamil": ("NotoSansTamil-Regular.ttf", "NotoSansTamil-Bold.ttf"),
    "Caveat": ("Caveat.ttf", None),
}

_ROOT = Path(__file__).resolve().parents[2]


def fonts_dir() -> Path:
    given = os.environ.get("DOCSORT_FONTS")
    return Path(given) if given else _ROOT / "tools" / "fonts"


def fonts_available() -> bool:
    folder = fonts_dir()
    return all((folder / regular).is_file() for regular, _ in FONT_FILES.values())


def font_css() -> str:
    """@font-face rules for every font file present."""
    folder = fonts_dir()
    rules = []
    for family, (regular, bold) in FONT_FILES.items():
        if (folder / regular).is_file():
            rules.append(f'@font-face {{ font-family: "{family}"; src: url({regular}); }}')
        if bold and (folder / bold).is_file():
            rules.append(f'@font-face {{ font-family: "{family}"; font-weight: bold; src: url({bold}); }}')
    return "\n".join(rules)


def font_archive() -> pymupdf.Archive | None:
    folder = fonts_dir()
    return pymupdf.Archive(str(folder)) if folder.is_dir() else None
