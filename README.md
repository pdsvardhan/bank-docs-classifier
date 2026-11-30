# Labelling a 5-million-file bucket on a fixed budget

A prototype that sorts a bank's documents into the brief's 15 types, spends as little as it can on each file, and measures both the accuracy it reaches and what it costs at the brief's rates.

## How it works

1. **First look, about ₹0.003 a file.** Every file is opened once. A picture has page one read by OCR. Exact copies and empty files are found from the file list and cost nothing.
2. **Cheap decision.** Two cheap checks, signs in the text and a small text model, must name the same type. If they do, the label is accepted.
3. **A second look that fits the doubt.** A file they cannot settle gets one extra step, chosen by why it is unsure: a sharper re-read, the next two pages, each attachment of an email, an identity-or-address rule, or an LLM.
4. **A person, with the reason,** once a file has had three second looks or ₹0.10.
5. **A budget dial.** At every 2% of the run the forecast bill is checked, and the run spends more or less per file.

The flowchart, the accept-or-spend-more rule at each stage and every cut-off are in [docs/flowchart.md](docs/flowchart.md).

## Results

On the sealed test stream: 3,020 files never looked at while building.

| | The brief asks | Measured |
|---|---|---|
| Macro-F1 over the 15 types | at least 0.85 | **0.934** |
| Recall on critical types | at least 0.90 | **0.930** |
| Projected bill for 5,000,000 files | at most ₹1,00,000 | **₹73,006** |
| Cost per file in the run | ₹0.02 | ₹0.0124 |
| Files sent to a person | to be reported | 12%, about 590,000 of 5,000,000 |

Both scores count a file sent to a person as not found, the hardest way to count. Of 1,072 critical files, the system labelled 997 correctly, handed 74 to a person and mislabelled 1; each of the four critical groups is at 0.90 or above on its own. Identity and address proofs are scored as one family, because the brief lists Aadhaar, passport and driving licence under both and the document cannot say which it was handed in as; scored as two types, recall is 0.809.

**The sealed test was run twice.** In the first run one OCR step, the slower and stronger reader, had been timed while about fifteen other reads shared the laptop: 42 seconds a read. That made the forecast bill too high, so the budget dial cut back and sent more files to a person. For the second run only those 628 readings were timed again, six at a time with nothing else running: 9 seconds a read. The text they produced is identical in all 628, and no code or setting changed. The table above is the second run; the first is kept:

| | First sealed run | Second sealed run |
|---|---|---|
| Macro-F1 | 0.917 | 0.934 |
| Recall on critical types | 0.890 | 0.930 |
| Projected bill | ₹91,327 | ₹73,006 |
| Files sent to a person | 15% | 12% |

How the design compares, on the same sealed files:

| | This design | Cheap checks only | LLM on every file (estimate) |
|---|---|---|---|
| Macro-F1 | 0.93 | 0.60 | about 0.76 of files right |
| Recall on critical types | 0.93 | 0.26 | not measured |
| Files a person must look at | 12% | 62% | none by design |
| Projected bill | ₹73,006 | ₹17,942 | about ₹108,600 |

The LLM is a free local model (qwen3:4b) standing in for the brief's LLM API, billed at the brief's token prices.

- Full reports: [second sealed run](reports/retimed/stream/sealed/report.md), [first sealed run](reports/stream/sealed/report.md)
- The budget dial in four runs, how cost is measured, where the test documents come from, and every limit: [docs/details.md](docs/details.md)

## Run it

You need Python 3.11 or newer and Tesseract 5: `winget install -e --id UB-Mannheim.TesseractOCR` on Windows, `sudo apt install tesseract-ocr` on Linux. If Tesseract is not on the PATH, set `TESSERACT_CMD` to its full path.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1     bash: source .venv/bin/activate
python -m pip install -e ".[dev,strong]"   # "strong" adds the slower, stronger OCR reader (RapidOCR)
python scripts/fetch_assets.py             # fonts and OCR language data into tools/

python -m docsort.cli build-stream --split dev --workers 8               # build the 4,000-file development stream
python -m docsort.cli warm-ocr --set stream --split dev --second-looks   # read every picture once, in parallel
python -m docsort.cli run --set stream --split dev                       # the pipeline; writes reports/stream/dev/report.md
```

- **The LLM.** The run uses a free local model: install [Ollama](https://ollama.com) and `ollama pull qwen3:4b` (2.5 GB). Without it, add `--llm none` to the last command; every file that needs the LLM then goes to a person.
- **Time.** Allow an hour or two on a laptop. Most of it is OCR, which is saved, so a second run replays it.
- **Keep the stream this size.** Every cut-off is computed from a pilot of about 900 files. A 400-file sample, tried from a clean copy of this repository, ran end to end, but its pilot was too small to certify any cut-off, so the system accepted almost nothing and sent nearly every file to a person.
- **Tests.** `python -m pytest -q -m "not slow"`.

The other runs behind the reports (sealed data, the stress set, cheap checks only, a squeezed budget) are in [docs/details.md](docs/details.md#reproducing-the-reports).

## Limits, in short

- The sealed test was run twice, as described above. The second run changed only the timing of one OCR step, but it was made after the first result was known.
- 12% of files go to a person. A person's time is not on the brief's rate card, so it is not in the bill.
- The free local LLM is weak, so its answer counts only when a cheap check agrees. A stronger model is one setting, `--llm`.
- Most test documents are generated, because real bank documents cannot be shared. Real public documents and layouts never seen in training are scored separately.

## Where things are

| What | Where |
|---|---|
| Flowchart, rules and cut-offs | `docs/flowchart.md` |
| Everything this page leaves out | `docs/details.md` |
| Every number, traced to a report field | `docs/fact-sheet.md` |
| Reports | `reports/retimed/stream/sealed/` is the headline, the second sealed run; `reports/stream/sealed/` is the first; `reports/cheap/`, `reports/stress/dev/`, `reports/stream/dev/` and `reports/squeezed/` are the comparisons |
| The pipeline | `src/docsort/` |
| The test-data builder | `src/corpusgen/` |
