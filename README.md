# Labelling a 5-million-file bucket on a fixed budget

A prototype that sorts a bank's documents into the brief's 15 types, spending as little as possible on each file, and measures both the accuracy it reaches and the cost it incurs at the brief's rates.

It decides, file by file, how much effort to spend. Cheap checks settle most files. A file they cannot settle gets the second look that matches why it is unsure, and an LLM only when nothing cheaper works. A budget dial changes the run's behaviour when the bill drifts.

- The design and its rules: [docs/flowchart.md](docs/flowchart.md)
- Every number, traceable to a report field: [docs/fact-sheet.md](docs/fact-sheet.md)

## What it measured

On the sealed test stream: 3020 files never looked at while building, run once.

| | The brief asks | Sealed stream |
|---|---|---|
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | **0.917** (met) |
| The same over the files the system labelled itself | | 0.973 |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | **0.890** (not met) |
| The same with identity and address as two types | | 0.774 |
| Projected bill for 5,000,000 files, with a 15% buffer | at most ₹1,00,000 | **₹91,327** (met) |
| Cost per file in the run | ₹0.02 | ₹0.0155 |
| Files sent to a person | to be reported | 465 of 3020 (15%) |

| | This design | Cheap checks only | LLM on every file (estimate) |
|---|---|---|---|
| Macro-F1 over the 15 types, files sent to a person counted as wrong | 0.92 | 0.60 | about 0.76 of files right |
| Recall on critical types, files sent to a person counted as missed | 0.89 | 0.26 | not measured |
| Files a person must look at | 15% | 62% | none by design |
| Projected bill for 5,000,000 files | ₹91,327 | ₹17,942 | about ₹106,165 |

The first two columns are sealed-test runs of the same 3020 files. The third is an estimate: one first look and one LLM call a file at the measured ₹0.0154 a call, and the LLM's measured accuracy against a person's labels on 373 pilot files (285 right).

How the labels were reached: 1604 by the two cheap checks agreeing (0 wrong), 381 by the LLM with a cheap check agreeing (9 wrong), the rest by the identity-or-address rule and from email attachments. The LLM was asked about 20% of files. Layouts never seen in training: 389 of 510 right; real public documents: 15 of 35.

The LLM is a free local model (`ollama:qwen3:4b:seed7`) standing in for the brief's "LLM API"; every call is billed at the brief's token prices and the laptop's time for it is not billed. Full reports: [reports/stream/sealed/report.md](reports/stream/sealed/report.md), and for the hard cases [reports/stress/dev/report.md](reports/stress/dev/report.md) (development data).

### The budget dial in three runs

The brief asks that the run change its own behaviour when it is trending over or under budget. The dial starts at level 1 and moves at most one level at each checkpoint; the levels are in [docs/flowchart.md](docs/flowchart.md).

| Run | Money per file | Files settled at each level | Projected bill | Macro-F1 | Recall on critical types | Sent to a person |
|---|---|---|---|---|---|---|
| Sealed stream | ₹0.02 | level 1: 1,442; level 2: 1,320 | ₹91,327 | 0.917 | 0.890 | 15% |
| Development stream | ₹0.02 | level 0: 1,375; level 1: 1,390 | ₹75,139 | 0.923 | 0.938 | 11% |
| Development stream, two-fifths of the money | ₹0.008 | level 1: 55; level 2: 565; level 3: 1,705; level 4: 440 | ₹37,455, against ₹40,000 | 0.891 | 0.839 | 18% (234 of the 556 for lack of money) |

The sealed run moved back and forth between levels 1 and 2, and the development run between levels 0 and 1: a level whose forecast is over the money is followed by a cheaper one, and the reverse. With two-fifths of the money the third run tightened as far as level 4 and, from file 2,452, sent files it could not afford to settle to a person with the reason "budget", and so stayed under its smaller cap. The system was built on development data, so the sealed row is the one to quote for accuracy. Reports: [reports/stream/dev/report.md](reports/stream/dev/report.md) and [reports/squeezed/stream/dev/report.md](reports/squeezed/stream/dev/report.md).

## Set up

Python 3.11 or newer, Tesseract 5 for OCR, and Ollama for the local LLM.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1     bash: source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/fetch_assets.py          # fonts and OCR language data into tools/, checked against assets.lock.json
ollama pull qwen3:4b                    # the stand-in LLM, 2.5 GB; https://ollama.com
```

Tesseract: `winget install -e --id UB-Mannheim.TesseractOCR` on Windows, `sudo apt install tesseract-ocr` on Linux. If it is not on the PATH, set `TESSERACT_CMD` to its full path. Without Ollama, add `--llm none` to a run: every file that needs the LLM then goes to a person.

## Run

```bash
python -m docsort.cli fetch-public --split dev --split sealed      # real public documents listed in sources/
python -m docsort.cli build-stream --split dev --workers 8         # the bucket-like stream, 4,000 files
python -m docsort.cli build-stress --split dev --workers 8         # the stress set, about 800 files
python -m docsort.cli warm-ocr --set stream --split dev --second-looks   # read every picture in parallel, once
python -m docsort.cli run --set stream --split dev                 # the full pipeline; writes the report
python -m docsort.cli run --set stress --split dev                 # after the stream: it uses the stream's pilot
python -m docsort.cli run --set stream --split dev --pipeline cheap --out reports/cheap    # cheap checks only
python -m docsort.cli run --set stream --split dev --budget-per-file 0.008 --out reports/squeezed   # a tighter bill
python -m docsort.cli factsheet --report reports/stream/sealed/report.json --stress reports/stress/dev/report.json
python -m docsort.cli llm-bakeoff --models gemma3:4b qwen3:4b llama3.2:3b   # choosing the stand-in LLM
python -m pytest -q -m "not slow"                                  # the quick tests; drop -m for all
```

- Run the stream before the stress set. The stress set is judged with the pilot the stream made.
- Each run writes `report.md`, `report.json` and `results.csv` (one row per file: outcome, label, reason, how it was decided, second looks, cost) under `reports/<set>/<split>/`.
- OCR readings and LLM answers are saved, so a second run replays them and bills the same.
- `--split sealed` builds and runs the sealed test data. It was run once, at the end.

## Where the test documents come from

| Source | What | In the repo? |
|---|---|---|
| Generated here | All 15 types and 14 kinds of off-list document in 95 layouts, Indian-language layouts, ID cards marked SPECIMEN with no emblem and a grey box for the photo | Code only |
| Ready-made synthetic sets | Indian bank statements and ITRs from Hugging Face (Apache-2.0) | No |
| Real public documents | Blank bank forms, templates, government forms and company filings: 117 listed with URL and hash in `sources/public_documents.csv`, 110 fetched (seven links on one government site did not answer) | Manifest only |

- No real person's documents are used. A ready-made "synthetic" Aadhaar set was downloaded and split, then left unused: its cards carry photographs of faces that may be real people.
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected. The sealed ones are never opened, so their labels cannot be checked that way.
- The ready-made sets are not fetched by a command yet; without them the builders simply use fewer outside documents.

## Development data and sealed test data

Every source of test documents is split in two before anything else touches it:

- `dev` is used while building and debugging.
- `sealed` is kept aside. Nothing reads it except a final `--split sealed` build and run, and the scores reported for a stage come from it. For public documents the split is written into the manifest before any download.

## Where things are

| What | Where |
|---|---|
| Flowchart, the rule at each stage, every cut-off | `docs/flowchart.md` |
| Fact sheet, generated from the sealed reports | `docs/fact-sheet.md` |
| Reports | `reports/stream/sealed/` (the headline), `reports/cheap/` (cheap checks only, same files), `reports/stress/dev/`, `reports/stream/dev/`; `reports/llm-bakeoff.md`, `reports/ocr-bakeoff.md` |
| The pipeline | `src/docsort/`: `pipeline.py` (the full run), `doubt.py` (second looks and the LLM rule), `pilot.py` and `cutoffs.py`, `dial.py`, `spot.py`, `idrole.py`, `fixes.py`, `llm.py` |
| The test-data builder | `src/corpusgen/` |

## How cost is measured

Every file read, every second of processing and every token is recorded and priced at the brief's rates. Seconds measured on a laptop are doubled before billing, as a cautious allowance for slower cloud machines. OCR seconds are saved with the OCR text, so a rerun bills the same OCR time. When the cache is filled by parallel workers, each page's seconds are measured under load, which can only raise the bill.

Generated pages carry less print than real ones, so they read faster. The report shows reading time by where the page came from, and the projected bill is given a second time as if every picture read as slowly as the real public pages in the run.

## Limits

- Recall on critical types is 0.89 on the sealed stream, just under the brief's 0.90. The stronger reader's time was measured while about fifteen other reads shared the laptop: about 40 seconds a read, against 6 when it was measured with little else running. The bill charges the 40, so it is higher than it need be, and 134 files reached the ₹0.10-a-file limit and went to a person; on the development stream, where that reader was timed with less running, 52 did. On that stream recall on critical types was 0.94 and the projected bill ₹75,139; the system was built on development data, so the sealed figures are the ones to quote. In a real run the dial would switch the stronger reader off before the bill was at risk.
- Human review, which the brief asks to be reported: 465 of the 3,020 sealed files (15%) went to a person, each with a reason; at that rate about 770,000 of 5,000,000 would. A person also labels half the pilot, 2,500 files at full scale; in the prototype the test data's true labels stand in for that person. A person's time is not on the brief's rate card, so it is not in the bill.
- The dial does not settle on one level. Each forecast prices the files left at what a file has cost since the present level began, so a costly level is followed by a cheap one and the run moves back and forth between two neighbours: levels 1 and 2 on the sealed stream, changing at most checkpoints. The bill stays under the cap; a forecast that averaged over both levels would be steadier.
- The stand-in LLM is weak: its label matched a person's on 285 of 373 pilot files. So its answers count only with a cheap check agreeing, its labels do not train the small model, and its spot-checks do not unseat a label. A stronger model would lift each of those limits; the run takes it with `--llm`.
- Whether an Aadhaar, passport or driving licence was handed in as identity or address proof cannot be read off the document. The rule's score by step is in the report. Identity and address are therefore also scored as one family.
- A scan that holds several documents is judged from its first pages. An email is judged from every attachment.
- Most test documents are generated. Real public documents and layouts kept out of training are scored separately.
- The bill is projected from this stream's measured cost per format, weighted by the brief's format mix. If pictures took as long to read as the real public pages did, it would be ₹177,923.
- The format and type mix is the brief's plus researched estimates; a real pilot would measure it.
