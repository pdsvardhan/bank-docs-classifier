from conftest import FakeReader
from docsort.bakeoff import CONFIGS, ConfigScore, bakeoff_pages, render_bakeoff, score_config, source_words


class EchoReader:
    """Returns each page's source text, as a perfect engine would."""
    name = "echo"
    engine_id = "echo-1"

    def __init__(self, pages):
        self._by_png = {page.png: page for page in pages}

    def read(self, png, langs="auto"):
        from docsort.reader import ReadResult
        page = self._by_png[png]
        return ReadResult(page.source_text, 1.0, 0, 0.5, "echo", False, page.script, langs)


def test_pages_cover_every_cell_and_repeat_for_a_seed():
    pages = bakeoff_pages(2, seed=3)
    assert len(pages) == 2 * 7 * 3
    assert {(p.tier, p.script) for p in pages} >= {("poor", "Devanagari"), ("clean", "Tamil"), ("mild", "Latin")}
    again = bakeoff_pages(2, seed=3)
    assert [p.png for p in pages] == [p.png for p in again]


def test_source_words_keep_indian_scripts_and_drop_short_tokens():
    words = source_words("Statement of Account 12,500 विक्रय पत्र கிரைய ab")
    assert {"statement", "account", "विक्रय", "पत्र", "கிரைய"} <= words and "of" not in words and "ab" not in words


def test_a_perfect_reader_scores_one():
    pages = bakeoff_pages(1, seed=4)
    score = score_config(EchoReader(pages), pages)
    assert score.word_recall == 1.0 and score.type_kept == 1.0
    assert score.by["tier:poor"]["word_recall"] == 1.0


def test_an_empty_reader_scores_zero():
    pages = bakeoff_pages(1, seed=4)
    score = score_config(FakeReader(""), pages)
    assert score.word_recall == 0.0 and score.type_kept == 0.0


def test_rupees_follow_seconds_at_the_cpu_rate():
    pages = bakeoff_pages(1, seed=4)
    score = score_config(EchoReader(pages), pages)          # 0.5 s a page
    assert abs(score.rupees_per_page - 0.5 * 2.0 * 32 / 8 / 3600) < 1e-12


def test_markdown_names_every_configuration():
    pages = bakeoff_pages(1, seed=4)
    scores = {name: score_config(EchoReader(pages), pages) for name in ("a-config", "b-config")}
    text = render_bakeoff(scores)
    assert "a-config" in text and "b-config" in text and "Projected OCR bill" in text


def test_configs_include_both_engines():
    assert {"tess-best", "tess-fast", "tess-best-clean", "tess-fast-clean", "rapid", "rapid-clean"} <= set(CONFIGS)
    assert isinstance(ConfigScore.__dataclass_fields__, dict)
