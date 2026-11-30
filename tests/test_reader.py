import json
import random

import pytest
from docsort.reader import (CachedReader, ReadResult, ReaderUnavailable, TesseractReader, tesseract_available)
from corpusgen.degrade import Damage, MILD, damage
from corpusgen.render import html_to_pdf, pdf_page_to_png


class CountingEngine:
    name = "fake"

    def __init__(self):
        self.calls = 0

    def read(self, png, langs="eng"):
        self.calls += 1
        return ReadResult("Statement of Account", 0.91, 0, 1.25, "fake", False)


def test_cache_miss_runs_the_engine_and_a_hit_replays_it(tmp_path):
    engine = CountingEngine()
    reader = CachedReader(tmp_path, engine)
    first = reader.read(b"png-bytes")
    second = reader.read(b"png-bytes")
    assert engine.calls == 1 and not first.from_cache and second.from_cache
    assert (reader.misses, reader.hits) == (1, 1)
    assert (second.text, second.quality, second.seconds, second.engine) == ("Statement of Account", 0.91, 1.25, "fake")
    stored = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    assert set(stored) == {"text", "quality", "turned", "seconds", "engine", "script", "langs"}


def test_cache_key_and_language_separate_entries(tmp_path):
    engine = CountingEngine()
    reader = CachedReader(tmp_path, engine)
    reader.read(b"a", cache_key="abc:p0"); reader.read(b"different bytes", cache_key="abc:p0")
    assert engine.calls == 1
    reader.read(b"a", langs="hin", cache_key="abc:p0")
    assert engine.calls == 2


def test_replay_works_with_no_engine_and_a_miss_says_so(tmp_path):
    CachedReader(tmp_path, CountingEngine()).read(b"a", cache_key="k")
    offline = CachedReader(tmp_path, None, replay_engine_id="fake")
    assert offline.read(b"a", cache_key="k").from_cache
    with pytest.raises(ReaderUnavailable):
        offline.read(b"b", cache_key="other")


def test_missing_program_is_reported_clearly():
    with pytest.raises(ReaderUnavailable) as err:
        TesseractReader(tesseract_cmd="definitely-not-a-real-program")
    assert "winget" in str(err.value) and "apt" in str(err.value)


PAGE = pdf_page_to_png(html_to_pdf("<h1>Statement of Account</h1>" + "<p>Opening Balance 10,000.00 Closing Balance 12,500.00</p>" * 12))


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_tesseract_reads_a_mildly_damaged_page():
    result = TesseractReader().read(damage(PAGE, MILD, random.Random(7)))
    assert "Statement" in result.text and "Balance" in result.text
    assert result.quality > 0.5 and result.seconds > 0 and result.engine == "tesseract"


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_tesseract_undoes_a_half_turn():
    result = TesseractReader().read(damage(PAGE, Damage(turn=180), random.Random(7)))
    assert result.turned == 180 and "Statement" in result.text


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
@pytest.mark.parametrize("turn", [90, 270])
def test_tesseract_undoes_quarter_turns(turn):
    result = TesseractReader().read(damage(PAGE, Damage(turn=turn), random.Random(7)))
    assert result.turned == turn and "Statement" in result.text and "Balance" in result.text


# ---- plan 2: engine identity, atomic writes, scripts, preparation ----
import io
import os

from PIL import Image

import docsort.reader as reader_module
from conftest import FakeReader, devanagari_page_png, small_grey_png
from docsort.reader import prepare


def test_cache_key_includes_engine_identity(tmp_path):
    CachedReader(tmp_path, FakeReader("x", engine_id="e1")).read(b"png", cache_key="k")
    assert CachedReader(tmp_path, FakeReader("y", engine_id="e2")).read(b"png", cache_key="k").text == "y"


def test_cache_entry_keeps_script_and_languages(tmp_path):
    CachedReader(tmp_path, FakeReader("x", script="Devanagari")).read(b"png", langs="hin+eng", cache_key="k")
    again = CachedReader(tmp_path, None, replay_engine_id="fake-1").read(b"png", langs="hin+eng", cache_key="k")
    assert (again.script, again.langs, again.from_cache) == ("Devanagari", "hin+eng", True)


def test_cache_write_is_atomic(tmp_path, monkeypatch):
    def broken_replace(src, dst):
        raise OSError("disk full")
    monkeypatch.setattr(reader_module.os, "replace", broken_replace)
    with pytest.raises(OSError):
        CachedReader(tmp_path, FakeReader("x")).read(b"png", cache_key="k")
    assert not list(tmp_path.glob("*.json"))


def test_replay_without_engine_uses_given_identity(tmp_path):
    CachedReader(tmp_path, FakeReader("x", engine_id="e1")).read(b"png", cache_key="k")
    assert CachedReader(tmp_path, None, replay_engine_id="e1").read(b"png", cache_key="k").text == "x"
    with pytest.raises(ReaderUnavailable):
        CachedReader(tmp_path, None, replay_engine_id="e2").read(b"png", cache_key="k")


def test_prepare_clean_upscales_small_and_binarises():
    out = Image.open(io.BytesIO(prepare(small_grey_png(800, 600), "clean")))
    assert max(out.size) == 1600 and set(out.get_flattened_data()) <= {0, 255}


def test_prepare_none_returns_the_same_bytes():
    png = small_grey_png(300, 200)
    assert prepare(png, "none") == png


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_auto_reads_devanagari_with_hindi():
    if "hin" not in reader_module.installed_langs(reader_module.tessdata_dir("best")):
        pytest.skip("Hindi language data not fetched")
    result = TesseractReader().read(devanagari_page_png(), langs="auto")
    assert result.script == "Devanagari" and "hin" in result.langs and "पत्र" in result.text


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_missing_language_falls_back_to_english(monkeypatch):
    monkeypatch.setattr(reader_module, "installed_langs", lambda *_: {"eng", "osd"})
    result = TesseractReader().read(devanagari_page_png(), langs="auto")
    assert result.langs == "eng"


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_engine_id_names_version_tessdata_and_prep():
    engine_id = TesseractReader(tessdata="fast", prep="clean").engine_id
    assert engine_id.startswith("tesseract-5") and "fast" in engine_id and "clean" in engine_id


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_make_reader_falls_back_to_tesseract_when_an_engine_is_missing(monkeypatch, capsys):
    from docsort import bakeoff
    from docsort.reader import ReaderChoice, RoutingReader, make_reader

    def broken():
        raise ImportError("no such engine")
    monkeypatch.setitem(bakeoff.CONFIGS, "broken", broken)
    reader = make_reader(ReaderChoice("broken", "broken"))
    assert isinstance(reader, RoutingReader) and reader.latin.name == "tesseract"
    assert "unavailable" in capsys.readouterr().err


def test_the_default_reader_is_the_bakeoff_choice():
    from docsort.reader import DEFAULT_READER
    assert DEFAULT_READER.latin == "tess-fast" and DEFAULT_READER.indic == "tess-fast"


# ---- two faults the development stream showed ----
def _passport_page(seed):
    from corpusgen.layouts import generate
    from docsort.taxonomy import DocType
    made = generate(DocType.PROOF_OF_IDENTITY, "passport_data", random.Random(seed))
    return damage(pdf_page_to_png(made.pdf, dpi=150), MILD, random.Random(seed))


def _pan_photo(seed):
    from corpusgen.layouts import generate
    from corpusgen.render import card_on_page
    from docsort.taxonomy import DocType
    made = generate(DocType.PROOF_OF_IDENTITY, "pan_b", random.Random(seed))
    return damage(card_on_page(pdf_page_to_png(made.pdf, dpi=300), random.Random(seed), "photo"), MILD,
                  random.Random(seed))


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_an_upright_page_is_not_turned_on_a_weak_guess():
    # The detector calls this upright page upside down, with a confidence under 3.
    result = TesseractReader(tessdata="fast").read(_passport_page(7))
    assert result.turned == 0 and "REPUBLIC OF INDIA" in result.text


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_a_card_photo_that_reads_as_nothing_is_read_again_as_sparse_text():
    # Page analysis finds no text block on this photo of a card on a desk; a sparse read does.
    import io

    from PIL import Image
    reader = TesseractReader(tessdata="fast")
    photo = _pan_photo(4)
    first, _ = reader._words(Image.open(io.BytesIO(photo)).convert("L"), "eng", "--psm 3")
    assert len(first.split()) < 8                    # the case this test is about; fails if the card changes
    result = reader.read(photo)
    assert len(result.text.split()) >= 8 and "INDIA" in result.text      # words from the card, not noise


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract is not installed")
def test_engine_id_names_the_sparse_retry_and_turn_settings():
    assert "sparse8" in TesseractReader().engine_id and "turn4" in TesseractReader().engine_id
