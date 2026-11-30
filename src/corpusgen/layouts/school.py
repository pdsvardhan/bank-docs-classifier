"""Class 10 and Class 12 marksheets from fictional boards.

The two levels share their structure on purpose: same boards, same table, same
labels. Only the exam name and the subjects differ, which is what makes them a
look-alike pair."""
import random
from html import escape

from corpusgen.fake import make_person
from corpusgen.indic import HI, TA
from corpusgen.layouts.common import _ref, _rows
from corpusgen.layouts.registry import GenOptions, LayoutSpec, register
from docsort.taxonomy import DocType

BOARDS = ("Deccan Board of Secondary and Higher Secondary Education",
          "Council for School Examinations, Kaveri Pradesh",
          "Vindhyachal State Board of School Education",
          "National Board of School Examinations (Fictional)")
_X_SUBJECTS = ("English", "Hindi", "Mathematics", "Science", "Social Science", "Sanskrit", "Information Technology")
_XII_SUBJECTS = ("English Core", "Physics", "Chemistry", "Mathematics", "Biology", "Accountancy",
                 "Business Studies", "Economics", "Computer Science")
_GRADES = ("A1", "A2", "B1", "B2", "C1")


def _marks(rng: random.Random, subjects: tuple[str, ...], n: int, practical: bool = False):
    chosen = list(subjects[:2]) + rng.sample(subjects[2:], n - 2)
    rows, total = [], 0
    for subject in chosen:
        theory = rng.randrange(35, 81 if practical else 101)
        lab = rng.randrange(15, 31) if practical else 0
        total += theory + lab
        row = [subject, str(theory)] + ([str(lab)] if practical else []) + [str(theory + lab), rng.choice(_GRADES)]
        rows.append(row)
    return rows, total


def _sheet(rng: random.Random, level: str, exam: str, practical: bool = False, supplementary: bool = False) -> str:
    p = make_person(rng)
    board = rng.choice(BOARDS)
    year = rng.randrange(2005, 2026)
    subjects = _X_SUBJECTS if level == "x" else _XII_SUBJECTS
    rows, total = _marks(rng, subjects, 5, practical)
    header = ["Subject", "Theory" if practical else "Marks"] + (["Practical"] if practical else []) + ["Total", "Grade"]
    title = "Statement of Marks" + (" - Supplementary Examination" if supplementary else "")
    return (f"<h1>{escape(board)}</h1><h2>{escape(exam)}, {year}</h2><h2>{title}</h2>"
            f"<p>Roll No.: {_ref(rng, 7)} &nbsp; Name of Candidate: {escape(p.name)}</p>"
            f"<p>Mother's Name: {escape(make_person(rng).name)} &nbsp; Father's Name: {escape(make_person(rng).name)}</p>"
            f"<p>Date of Birth: {p.dob:%d/%m/%Y} &nbsp; School: {escape(p.city)} Public School</p>"
            + _rows(rows, header)
            + f"<p>Grand Total: {total} &nbsp; Result: PASS</p>"
            "<p>Controller of Examinations</p>")


def _hindi_sheet(rng: random.Random, exam_key: str, subjects: tuple[str, ...]) -> str:
    p = make_person(rng)
    rows, total = _marks(rng, subjects, 5)
    return (f"<h1>{escape(rng.choice(BOARDS))}</h1><h2>{HI[exam_key]} {rng.randrange(2005, 2026)}</h2>"
            f"<h2>{HI['marks_statement']}</h2>"
            f"<p>{HI['roll_number']}: {_ref(rng, 7)} &nbsp; {HI['name']}: {escape(p.name)}</p>"
            f"<p>{HI['father_name']}: {escape(make_person(rng).name)}</p>"
            + _rows([[r[0], r[1], r[3]] for r in rows], [HI["subject"], HI["marks_obtained"], "Grade"])
            + f"<p>{HI['total']}: {total} &nbsp; {HI['result_pass']}</p><p>{HI['marksheet_note']}</p>")


def _tamil_sheet(rng: random.Random, exam_key: str, english: str, subjects: tuple[str, ...]) -> str:
    p = make_person(rng)
    rows, total = _marks(rng, subjects, 5)
    return (f"<h1>{escape(rng.choice(BOARDS))}</h1><h2>{TA[exam_key]} / {english}</h2>"
            f"<h2>{TA['marks_statement']} / Mark Certificate</h2>"
            f"<p>{TA['roll_number']} / Registration No.: {_ref(rng, 7)}</p>"
            f"<p>{TA['name']} / Name: {escape(p.name)} &nbsp; {TA['date_of_birth']}: {p.dob:%d/%m/%Y}</p>"
            + _rows([[r[0], r[1]] for r in rows], [f"{TA['subject']} / Subject", f"{TA['marks_obtained']} / Marks"])
            + f"<p>{TA['total']} / Total: {total} &nbsp; {TA['result_pass']} / PASS</p>")


def _x_board_a(rng, options):
    return _sheet(rng, "x", "Secondary School Examination")


def _x_board_b(rng, options):
    return _hindi_sheet(rng, "secondary_exam", _X_SUBJECTS)


def _x_board_c(rng, options):
    return _tamil_sheet(rng, "secondary_exam", "Secondary School Leaving Certificate Examination", _X_SUBJECTS)


def _x_grades(rng, options):
    p = make_person(rng)
    chosen = rng.sample(_X_SUBJECTS, 5)
    return (f"<h1>{escape(rng.choice(BOARDS))}</h1><h2>Secondary School Examination (Class X)</h2>"
            "<h2>Grade Sheet</h2>"
            f"<p>Name: {escape(p.name)} &nbsp; Roll No.: {_ref(rng, 7)}</p>"
            + _rows([[s, rng.choice(_GRADES), rng.choice(("10", "9", "8", "7"))] for s in chosen],
                    ["Subject", "Grade", "Grade Point"])
            + f"<p>Cumulative Grade Point Average (CGPA): {rng.randrange(60, 100) / 10:.1f}</p>")


def _x_migration(rng, options):
    return _sheet(rng, "x", "Secondary School Examination").replace(
        "Statement of Marks", "Marks Statement cum Certificate") + \
        "<p>This is to certify that the candidate has passed the Secondary School Examination.</p>"


def _xii_board_a(rng, options):
    return _sheet(rng, "xii", "Senior School Certificate Examination")


def _xii_board_b(rng, options):
    return _hindi_sheet(rng, "higher_secondary_exam", _XII_SUBJECTS)


def _xii_board_c(rng, options):
    return _tamil_sheet(rng, "higher_secondary_exam", "Higher Secondary Examination", _XII_SUBJECTS)


def _xii_stream(rng, options):
    return _sheet(rng, "xii", "Senior School Certificate Examination (Science Stream)", practical=True)


def _xii_supp(rng, options):
    return _sheet(rng, "xii", "Senior School Certificate Examination", supplementary=True)


for _name, _type, _builder, _lang, _held in (
        ("x_board_a", DocType.CLASS_10_MARKSHEET, _x_board_a, "en", False),
        ("x_board_b", DocType.CLASS_10_MARKSHEET, _x_board_b, "hi", False),
        ("x_board_c", DocType.CLASS_10_MARKSHEET, _x_board_c, "ta+en", False),
        ("x_grades", DocType.CLASS_10_MARKSHEET, _x_grades, "en", False),
        ("x_migration", DocType.CLASS_10_MARKSHEET, _x_migration, "en", True),
        ("xii_board_a", DocType.CLASS_12_MARKSHEET, _xii_board_a, "en", False),
        ("xii_board_b", DocType.CLASS_12_MARKSHEET, _xii_board_b, "hi", False),
        ("xii_board_c", DocType.CLASS_12_MARKSHEET, _xii_board_c, "ta+en", False),
        ("xii_stream", DocType.CLASS_12_MARKSHEET, _xii_stream, "en", False),
        ("xii_supp", DocType.CLASS_12_MARKSHEET, _xii_supp, "en", True)):
    register(LayoutSpec(_name, frozenset({_type}), "marksheet_" + _name.split("_")[0], _lang, _held, "a4"), _builder)
