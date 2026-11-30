import io
import random

import cv2
import numpy as np
from PIL import Image
from corpusgen.degrade import Damage, MILD, POOR, damage, to_jpg
from corpusgen.render import html_to_pdf, pdf_page_to_png

PAGE = pdf_page_to_png(html_to_pdf("<h1>Statement of Account</h1>" + "<p>Opening Balance 10,000.00</p>" * 30), dpi=100)


def size(png):
    return Image.open(io.BytesIO(png)).size


def sharpness(png):
    grey = np.array(Image.open(io.BytesIO(png)).convert("L"))
    return cv2.Laplacian(grey, cv2.CV_64F).var()


def test_quarter_turn_swaps_width_and_height():
    w, h = size(PAGE)
    assert size(damage(PAGE, Damage(turn=90), random.Random(7))) == (h, w)
    assert size(damage(PAGE, Damage(turn=180), random.Random(7))) == (w, h)


def test_scale_resizes():
    w, h = size(PAGE)
    sw, sh = size(damage(PAGE, Damage(scale=0.5), random.Random(7)))
    assert abs(sw - w / 2) <= 1 and abs(sh - h / 2) <= 1


def test_blur_reduces_sharpness_and_poor_is_worse_than_mild():
    assert sharpness(damage(PAGE, Damage(blur=2.0), random.Random(7))) < sharpness(PAGE)
    mild = damage(PAGE, MILD, random.Random(7))
    assert mild != PAGE and mild.startswith(b"\x89PNG")
    assert size(damage(PAGE, POOR, random.Random(7)))[0] < size(mild)[0]


def test_same_seed_same_output():
    assert damage(PAGE, MILD, random.Random(7)) == damage(PAGE, MILD, random.Random(7))


def test_to_jpg():
    assert to_jpg(PAGE, 60).startswith(b"\xff\xd8\xff")
    assert len(to_jpg(PAGE, 30)) < len(to_jpg(PAGE, 90))


# ---- plan 2: more damage ----
import hashlib
from dataclasses import replace

import pytest
import io as _io

import numpy as _np
import pymupdf as _pymupdf
from PIL import Image as _Image, ImageOps as _ImageOps

from corpusgen.degrade import (BLURRED, GLARE, LOW_RES, PHOTOCOPY, SKEWED, STAMPED, exif_turned_jpg, resave,
                               thumbnail)
from corpusgen.render import html_to_pdf as _html_to_pdf, pdf_page_to_png as _to_png

_PAGE = _to_png(_html_to_pdf("<h1>Statement of Account</h1>" + "<p>Opening Balance 10,000.00</p>" * 20), dpi=100)


def _grey(png: bytes):
    return _np.asarray(_Image.open(_io.BytesIO(png)).convert("L"), dtype=float)


@pytest.mark.parametrize("preset", [LOW_RES, GLARE, STAMPED, PHOTOCOPY, SKEWED, BLURRED])
def test_new_presets_are_deterministic(preset):
    assert damage(_PAGE, preset, random.Random(5)) == damage(_PAGE, preset, random.Random(5))


def test_glare_brightens_a_region():
    grey = _io.BytesIO()
    _Image.new("L", (600, 800), 110).save(grey, format="PNG")      # a mid-grey photo leaves room to brighten
    plain = _grey(damage(grey.getvalue(), replace(GLARE, glare=0.0), random.Random(1)))
    glared = _grey(damage(grey.getvalue(), GLARE, random.Random(1)))
    assert (glared - plain).max() > 60


def test_stamp_adds_ink_in_the_upper_third():
    plain = _grey(damage(_PAGE, replace(STAMPED, stamp=False), random.Random(2)))
    stamped = _grey(damage(_PAGE, STAMPED, random.Random(2)))
    third = plain.shape[0] // 3
    assert (plain[:third] - stamped[:third]).sum() > (plain[third:] - stamped[third:]).sum()


def test_thumbnail_is_small_but_not_tiny():
    out = thumbnail(_PAGE)
    image = _Image.open(_io.BytesIO(out))
    assert max(image.size) == 240 and len(out) > 1024 and out.startswith(b"\xff\xd8")


def test_exif_turned_jpg_comes_upright_through_exif_transpose():
    original = _Image.open(_io.BytesIO(_PAGE)).size
    turned = _Image.open(_io.BytesIO(exif_turned_jpg(_PAGE, 6)))
    assert turned.size == (original[1], original[0])
    assert _ImageOps.exif_transpose(turned).size == original


def test_resave_changes_checksum_but_not_content():
    jpg = damage(_PAGE, LOW_RES, random.Random(3))
    again = resave(jpg, random.Random(4))
    assert hashlib.sha256(again).digest() != hashlib.sha256(jpg).digest()
    assert _Image.open(_io.BytesIO(again)).size == _Image.open(_io.BytesIO(jpg)).size
    pdf = _html_to_pdf("<p>Statement of Account</p>")
    new_pdf = resave(pdf, random.Random(4))
    assert new_pdf != pdf
    with _pymupdf.open(stream=new_pdf, filetype="pdf") as doc:
        assert doc.page_count == 1 and "Statement of Account" in doc[0].get_text()
