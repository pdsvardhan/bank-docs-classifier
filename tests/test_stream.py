import random
from collections import Counter

import pytest

from corpusgen import stream
from corpusgen.layouts import SPECS
from corpusgen.stream import StreamSettings, build_stream, several_label
from corpusgen.tags import check_tags
from docsort.bucket import Bucket
from docsort.meter import CostMeter
from docsort.taxonomy import DocType as T
from docsort.truth import read_truth


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    out = tmp_path_factory.mktemp("stream") / "s"
    rows = build_stream(out, n_files=300, seed=7, workers=6)
    return out, rows


def test_several_label_rule():
    assert several_label((T.LOAN_APPLICATION, T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS)) == T.LOAN_APPLICATION
    assert several_label((T.SALARY_SLIP, T.PROPERTY_COLLATERAL, T.ITR)) == T.PROPERTY_COLLATERAL
    assert several_label((T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS)) == T.PROOF_OF_IDENTITY
    assert several_label((T.BANK_STATEMENT, T.ITR)) == T.BANK_STATEMENT


def test_bucket_truth_and_inventory_agree(small):
    out, rows = small
    inventory = {r.key for r in Bucket(out / "bucket", CostMeter()).inventory()}
    assert inventory == {r.key for r in rows} and len(rows) == 300
    assert read_truth(out / "truth.csv") == {r.key: r for r in rows}


def test_every_tag_is_known_and_held_out_matches_the_layout(small):
    _, rows = small
    for row in rows:
        check_tags(row.tags)
        if row.layout in SPECS:
            assert row.held_out == SPECS[row.layout].held_out


def test_same_seed_same_bucket(small, tmp_path):
    _, rows = small
    again = build_stream(tmp_path / "again", n_files=300, seed=7, workers=6)
    assert again == rows


def test_id_files_follow_their_application_role(small):
    _, rows = small
    for row in rows:
        if row.role == "identity" and not row.parts:
            assert row.doc_type == T.PROOF_OF_IDENTITY
        if row.role == "address":
            assert row.doc_type == T.PROOF_OF_ADDRESS


def test_a_crashed_build_leaves_nothing(tmp_path, monkeypatch):
    calls = {"n": 0}
    real = stream.materialise

    def flaky(doc, rng, settings):
        calls["n"] += 1
        if calls["n"] == 40:
            raise RuntimeError("disk full")
        return real(doc, rng, settings)

    monkeypatch.setattr(stream, "materialise", flaky)
    with pytest.raises(RuntimeError):
        build_stream(tmp_path / "crash", n_files=120, seed=3)
    assert not (tmp_path / "crash").exists()


@pytest.mark.slow
def test_full_stream_meets_the_design_rates(tmp_path):
    rows = build_stream(tmp_path / "full", n_files=4000, seed=7, workers=8)
    n = len(rows)
    types = Counter(r.doc_type for r in rows)
    assert all(types[t] >= 60 for t in T), types
    tags = Counter(tag for r in rows for tag in r.tags)

    def near(count, target):
        share = count / n
        return abs(share - target) <= (0.015 if target >= 0.05 else target * 0.2 + 0.002)

    assert near(tags["copy"], 0.06)
    assert near(tags["locked"] + tags["damaged"] + tags["empty"], 0.03)
    assert near(sum(1 for r in rows if any(t.startswith("several:") for t in r.tags)), 0.04)
    assert near(tags["long"] + tags["very_long"], 0.12)
    ids = [r for r in rows if r.role]
    in_folders = sum("id:context" in r.tags for r in ids) / len(ids)
    assert 0.4 <= in_folders <= 0.6


# ---- defects found reviewing the first build: each pinned here ----
import io

from PIL import Image

from corpusgen import apps
from corpusgen.fit import FORM_TO_BRIEF
from corpusgen.stream import (LOCKABLE_KINDS, LONG_FORMS, LONG_LAYOUTS, PICTURE_FORMS, Sources, pick_layout,
                              plan_stream)
from docsort.rates import BRIEF_FORMAT_SHARES
from docsort.truth import TruthRow
from conftest import ENGLISH, scanned_pdf, typed_pdf


def test_id_layouts_are_drawn_evenly_within_a_kind():
    rng = random.Random(1)
    drawn = Counter(pick_layout(T.PROOF_OF_IDENTITY, rng, kind="pan") for _ in range(300))
    assert set(drawn) == {"pan_a", "pan_b", "pan_company"} and min(drawn.values()) > 60
    any_identity = {pick_layout(T.PROOF_OF_IDENTITY, rng) for _ in range(300)}
    assert {"pan_a", "aadhaar_front", "passport_data", "dl_a"} <= any_identity


@pytest.fixture(scope="module")
def plan():
    outside = [(typed_pdf(ENGLISH + str(i)), TruthRow(f"r{i}.pdf", T.BANK_STATEMENT, "ready:bank_statements",
                                                       "readymade", ("source:readymade",))) for i in range(20)]
    outside += [(scanned_pdf(ENGLISH + str(i), pages=12), TruthRow(f"p{i}.pdf", T.LEGAL_CONTRACT, "public:x", "public",
                                                                   ("source:public",), kind="nda"))
                for i in range(10)]
    return plan_stream(4000, random.Random(7), StreamSettings(), Sources(readymade=outside[:20], public=outside[20:]))


def _core(plan):
    return [d for d in plan if not d.special.startswith("several:")]


def test_every_type_keeps_sixty_files_after_empty_files_are_taken(plan):
    types = Counter(d.doc_type for d in _core(plan))
    assert all(types[t] >= 60 for t in T), types


def test_planned_long_files_reach_twelve_percent_and_keep_their_pages(plan):
    long_docs = [d for d in _core(plan) if d.options.min_pages >= 10]
    outside_long = [d for d in _core(plan) if d.outside is not None and ("long" in d.tags or "very_long" in d.tags)]
    assert len(outside_long) == 10                                  # the 12-page public scans
    assert abs((len(long_docs) + len(outside_long)) / 4000 - 0.12) <= 0.01
    assert all(d.layout in LONG_LAYOUTS and d.form in LONG_FORMS and d.special != "damaged" for d in long_docs)
    very_long = [d for d in long_docs if d.options.min_pages >= 100]
    assert very_long and all(d.kind in ("audited_statements", "annual_report") for d in very_long)


def test_handwriting_is_only_planned_for_pictures(plan):
    hand = [d for d in _core(plan) if d.options.handwritten]
    assert hand and all(d.form in PICTURE_FORMS for d in hand)


def test_locked_files_are_kinds_that_come_password_protected(plan):
    locked = [d for d in _core(plan) if d.special == "locked"]
    assert len(locked) == 60 and all(d.kind in LOCKABLE_KINDS and d.form == "typed_pdf" for d in locked)
    assert all(d.layout == "eaadhaar_letter" for d in locked if d.kind == "aadhaar")
    assert sum(d.special == "empty" for d in _core(plan)) == 30


def test_wrappers_cover_thirty_percent_of_contracts_and_property(plan):
    legal = [d for d in _core(plan) if d.doc_type in (T.LEGAL_CONTRACT, T.PROPERTY_COLLATERAL)
             and d.outside is None and not d.special]
    wrapped = [d for d in legal if any(t.startswith("wrapper:") for t in d.tags)]
    assert abs(len(wrapped) / len(legal) - 0.30) <= 0.03
    every = [d for d in _core(plan) if any(t.startswith("wrapper:") and t != "wrapper:email_body" for t in d.tags)]
    assert abs(len(every) / 4000 - 0.05) <= 0.005 and not any(d.role for d in every)


def test_formats_match_the_brief_counting_outside_and_unopenable_files(plan):
    forms = Counter(FORM_TO_BRIEF[d.form] for d in plan)            # bundles included
    total = sum(forms.values())
    for fmt, share in BRIEF_FORMAT_SHARES.items():
        assert abs(forms[fmt] / total - share) <= 0.015, (fmt, forms[fmt] / total)


def test_outside_documents_are_named_by_type_and_tagged_by_what_they_are(plan):
    scans = [d for d in _core(plan) if d.source == "public"]
    assert len(scans) == 10 and all(d.form == "scanned_pdf" and "form:scanned_pdf" in d.tags for d in scans)
    ready = [d for d in _core(plan) if d.source == "readymade"]
    assert len(ready) == 20 and all("form:typed_pdf" in d.tags for d in ready)


def test_the_same_aadhaar_for_both_proofs_is_one_file_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(apps, "SAME_DOC_BOTH_ROLES", apps.IDENTITY_SHARES["aadhaar"])   # every Aadhaar identity
    rows = build_stream(tmp_path / "pairs", n_files=150, seed=5, workers=6)
    by_key = {r.key: r for r in rows}
    twins = [r for r in rows if "id:same_doc_both_roles" in r.tags and r.copy_of and "copy" not in r.tags]
    assert twins
    bucket = tmp_path / "pairs" / "bucket"
    for twin in twins:
        first = by_key[twin.copy_of]
        assert (first.role, twin.role) == ("identity", "address")
        assert (bucket / twin.key).read_bytes() == (bucket / first.key).read_bytes()
        endings = {key.rsplit(".", 1)[1].replace("jpeg", "jpg") for key in (twin.key, first.key)}
        assert len(endings) == 1 or "wrong_extension" in twin.tags + first.tags
        assert twin.layout == first.layout


def test_turned_phone_photos_are_turned_in_pixels_or_by_exif(tmp_path):
    rows = build_stream(tmp_path / "turned", n_files=120, seed=6, workers=6,
                        settings=StreamSettings(turned=1.0, poor=0.0))
    jpgs = [r for r in rows if "form:jpg" in r.tags and not r.copy_of and not r.parts]
    by_exif = [r for r in jpgs if "exif_turned" in r.tags]
    assert by_exif and any("turned" in r.tags for r in jpgs)
    for row in by_exif:
        image = Image.open(io.BytesIO((tmp_path / "turned" / "bucket" / row.key).read_bytes()))
        assert image.getexif().get(0x0112) in (3, 6, 8)


def test_name_tags_say_what_the_name_really_is(small):
    _, rows = small
    for row in rows:
        name = row.key.rsplit("/", 1)[1]
        if row.key.startswith("scans/"):
            assert "name:uninformative" in row.tags and name.startswith("SCN_")
        if "name:informative" in row.tags:
            assert not name.startswith(("IMG_", "doc_", "scan", "WhatsApp", "Screenshot", "image", "document ("))


@pytest.mark.slow
def test_parallel_and_serial_builds_are_the_same_bucket(tmp_path):
    one = build_stream(tmp_path / "one", n_files=70, seed=9, workers=1)
    many = build_stream(tmp_path / "many", n_files=70, seed=9, workers=3)
    assert one == many
    for row in one:
        if "locked" in row.tags:                    # PDF encryption salts its output; no two are alike
            continue
        assert (tmp_path / "one" / "bucket" / row.key).read_bytes() == \
               (tmp_path / "many" / "bucket" / row.key).read_bytes(), row.key


def test_an_outside_file_that_breaks_the_opener_is_marked_damaged(monkeypatch):
    def explode(data):
        raise RuntimeError("a file no one expected")
    monkeypatch.setattr(stream, "open_file", explode)
    assert stream.outside_form(b"%PDF-1.7 whatever") == ("typed_pdf", 1, "damaged")
