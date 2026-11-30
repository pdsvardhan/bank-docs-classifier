import csv

from docsort.taxonomy import DocType as T
from docsort.truth import TruthRow, read_truth, write_truth


def test_a_row_with_every_new_field_round_trips(tmp_path):
    row = TruthRow("applications/A1/aadhaar.jpg", T.PROOF_OF_ADDRESS, "aadhaar_back", "readymade",
                   ("id:back_only", "form:jpg"), None, kind="aadhaar", role="address", language="hi+en",
                   parts=(T.PROOF_OF_ADDRESS, T.PROOF_OF_IDENTITY), app_id="A1", held_out=True)
    write_truth(tmp_path / "truth.csv", [row])
    assert read_truth(tmp_path / "truth.csv") == {row.key: row}


def test_a_plan_1_truth_file_loads_with_defaults(tmp_path):
    path = tmp_path / "truth.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(("key", "doc_type", "layout", "source", "tags", "copy_of"))
        writer.writerow(("uploads/a.pdf", 1, "bank_a", "generated", "form:typed_pdf|name:informative", ""))
    row = read_truth(path)["uploads/a.pdf"]
    assert row.doc_type == T.BANK_STATEMENT and row.tags == ("form:typed_pdf", "name:informative")
    assert (row.kind, row.role, row.language, row.parts, row.app_id, row.held_out) == ("", "", "en", (), "", False)


def test_build_still_exports_truth_row():
    from corpusgen.build import TruthRow as FromBuild
    assert FromBuild is TruthRow
