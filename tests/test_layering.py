"""The pipeline (`docsort`) must run without the test-data builder (`corpusgen`).
Only the command line and the OCR bake-off, which make test data, may import it."""
import subprocess
import sys

CORE = ("docsort.opener, docsort.office, docsort.reader, docsort.engines, docsort.signs, docsort.decide, "
        "docsort.model, docsort.runner, docsort.warm, docsort.report, docsort.factsheet, docsort.metrics, "
        "docsort.project, docsort.truth, docsort.pages, docsort.evidence, docsort.llm, docsort.llm_bakeoff, docsort.fixes, "
        "docsort.idrole, docsort.cutoffs, docsort.pilot, docsort.dial, docsort.doubt, "
        "docsort.spot")


def test_the_pipeline_core_does_not_import_the_test_data_builder():
    code = (f"import sys, {CORE}\n"
            "from docsort.reader import make_reader, tesseract_available\n"
            "from docsort.truth import tag_group\n"
            "tag_group('poor')\n"
            "if tesseract_available():\n"
            "    make_reader()\n"
            "bad = sorted(m for m in sys.modules if m.split('.')[0] == 'corpusgen')\n"
            "print(bad)\n"
            "sys.exit(1 if bad else 0)\n")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
