import pytest

from conftest import devanagari_page_png
from corpusgen.render import html_to_pdf, pdf_page_to_png
from docsort import engines

PAGE = pdf_page_to_png(html_to_pdf("<h1>Statement of Account</h1>" + "<p>Opening Balance 10,000.00</p>" * 6))
needs_rapid = pytest.mark.skipif(not engines.available().get("rapid"), reason="RapidOCR is not installed")


def test_available_names_rapid():
    assert "rapid" in engines.available()


@needs_rapid
def test_rapid_reads_an_english_page():
    result = engines.RapidReader().read(PAGE, langs="auto")
    assert "Statement" in result.text and 0 < result.quality <= 1 and result.engine == "rapid"


@needs_rapid
def test_rapid_reads_devanagari_with_its_own_model():
    result = engines.RapidReader().read(devanagari_page_png(), langs="hin+mar+eng")
    assert "पत्र" in result.text and result.langs == "hin+mar+eng"


@needs_rapid
def test_rapid_refuses_a_script_it_has_no_model_for():
    with pytest.raises(ValueError):
        engines.RapidReader().read(PAGE, langs="ben")


@needs_rapid
def test_rapid_engine_id_names_version_and_prep():
    assert engines.RapidReader(prep="clean").engine_id.startswith("rapidocr-3")
