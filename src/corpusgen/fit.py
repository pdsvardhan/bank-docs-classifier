"""Fitting how many files of each kind come in each form, so the bucket's formats
match the brief's inventory while every kind keeps only forms it really comes in.

Iterative proportional fitting on a kind-by-form table: rows keep their counts,
columns move toward the target share of each form, and cells a kind never
comes in stay at zero. A final largest-remainder rounding keeps row sums exact."""
from math import floor
from typing import Mapping

from docsort.rates import BRIEF_FORMAT_SHARES

# The brief's formats split into forms using the design's assumed rates: half the
# PDFs are scans; a fifth of Word files hold only pictures; every PowerPoint in this
# bucket holds pictures; "other" is RTF, CSV and ZIP in equal parts.
FORM_TARGET: dict[str, float] = {
    "typed_pdf": 0.225, "scanned_pdf": 0.225, "jpg": 0.18, "tiff": 0.10, "png": 0.06,
    "docx_text": 0.064, "docx_pictures": 0.016, "eml": 0.05, "xlsx": 0.04, "txt": 0.02,
    "pptx_pictures": 0.015, "rtf": 0.005 / 3, "csv": 0.005 / 3, "zip": 0.005 / 3,
}
FORM_TO_BRIEF: dict[str, str] = {
    "typed_pdf": "pdf", "scanned_pdf": "pdf", "jpg": "jpg", "tiff": "tiff", "png": "png",
    "docx_text": "docx", "docx_pictures": "docx", "eml": "eml", "xlsx": "xlsx", "txt": "txt",
    "pptx_pictures": "pptx", "rtf": "other", "csv": "other", "zip": "other",
}


def brief_shares(by_form: Mapping[str, float]) -> dict[str, float]:
    """Form shares summed into the brief's ten formats."""
    out = {fmt: 0.0 for fmt in BRIEF_FORMAT_SHARES}
    for form, share in by_form.items():
        out[FORM_TO_BRIEF[form]] += share
    return out


def fit_counts(type_counts: Mapping[str, int], allowed: Mapping[str, tuple[str, ...]],
               target: Mapping[str, float] = FORM_TARGET, iterations: int = 200) -> dict[tuple[str, str], int]:
    """(kind, form) -> number of files."""
    forms = list(target)
    kinds = [k for k, n in type_counts.items() if n > 0]
    total = sum(type_counts[k] for k in kinds)
    cell = {(k, f): 1.0 if f in allowed.get(k, ()) else 0.0 for k in kinds for f in forms}
    for _ in range(iterations):
        for f in forms:
            column = sum(cell[(k, f)] for k in kinds)
            if column > 0:
                factor = target[f] * total / column
                for k in kinds:
                    cell[(k, f)] *= factor
        for k in kinds:
            row = sum(cell[(k, f)] for f in forms)
            factor = type_counts[k] / row if row else 0.0
            for f in forms:
                cell[(k, f)] *= factor
    counts: dict[tuple[str, str], int] = {}
    for k in kinds:
        exact = {f: cell[(k, f)] for f in forms}
        whole = {f: floor(v) for f, v in exact.items()}
        leftover = type_counts[k] - sum(whole.values())
        for f in sorted(forms, key=lambda f: exact[f] - whole[f], reverse=True)[:leftover]:
            whole[f] += 1
        for f, n in whole.items():
            counts[(k, f)] = n
    return counts
