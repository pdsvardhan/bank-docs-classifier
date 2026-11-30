# Details

The [README](../README.md) is the short version. This page keeps the rest, word for word.

## The sealed result in full

Two runs of the same 3,020 sealed files, never looked at while building.

| | The brief asks | First sealed run | Second sealed run |
|---|---|---|---|
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | 0.917 | **0.934** |
| The same over the files the system labelled itself | | 0.973 | 0.974 |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | 0.890 | **0.930** |
| The same with identity and address as two types | | 0.774 | 0.809 |
| Critical files labelled correctly, handed to a person, mislabelled | | 954, 117, 1 | 997, 74, 1 |
| Projected bill for 5,000,000 files, with a 15% buffer | at most ₹1,00,000 | ₹91,327 | **₹73,006** |
| Cost per file in the run | ₹0.02 | ₹0.0155 | ₹0.0124 |
| Files sent to a person | to be reported | 465 of 3,020 (15%) | 354 of 3,020 (12%) |

**The sealed test was run twice.** In the first run one OCR step, the slower and stronger reader, had been timed while about fifteen other reads shared the laptop: 42 seconds a read. That made the forecast bill too high, so the budget dial cut back and sent more files to a person. For the second run only those 628 readings were timed again, six at a time with nothing else running: 9 seconds a read. The text they produced is identical in all 628, and no code or setting changed. The stronger reader's 628 readings averaged 41.9 seconds in the first run and 9.2 in the second. The first run's readings are kept on the machine that made them, and both reports are in this repository. In the second run each of the four critical groups is at 0.90 or above on its own: property papers 0.941, company constitution documents 0.938, identity and address proofs 0.932, legal contracts 0.902.

| | This design | Cheap checks only | LLM on every file (estimate) |
|---|---|---|---|
| Macro-F1 | 0.93 | 0.60 | about 0.76 of files right |
| Recall on critical types | 0.93 | 0.26 | not measured |
| Files a person must look at | 12% | 62% | none by design |
| Projected bill | ₹73,006 | ₹17,942 | about ₹108,600 |

The first two columns are sealed-test runs of the same 3,020 files. The third is an estimate: one first look and one LLM call a file at the measured ₹0.0158 a call, and the LLM's measured accuracy against a person's labels on 373 pilot files (285 right).

How the labels were reached in the second run: 1,645 by the two cheap checks agreeing (0 wrong), 432 by the LLM with a cheap check agreeing (8 wrong), the rest by the identity-or-address rule and from email attachments. The LLM was asked about 21% of files. Layouts never seen in training: 411 of 510 right; real public documents: 17 of 35.

The LLM is a free local model (`ollama:qwen3:4b:seed7`) standing in for the brief's "LLM API"; every call is billed at the brief's token prices and the laptop's time for it is not billed. Full reports: [second sealed run](../reports/retimed/stream/sealed/report.md), [first sealed run](../reports/stream/sealed/report.md), and for the hard cases [reports/stress/dev/report.md](../reports/stress/dev/report.md) (development data).

## The budget dial in four runs

The brief asks that the run change its own behaviour when it is trending over or under budget. The dial starts at level 1 and moves at most one level at each checkpoint; the levels are in [docs/flowchart.md](flowchart.md).

| Run | Money per file | Files settled at each level | Projected bill | Macro-F1 | Recall on critical types | Sent to a person |
|---|---|---|---|---|---|---|
| Sealed stream, first run | ₹0.02 | level 1: 1,442; level 2: 1,320 | ₹91,327 | 0.917 | 0.890 | 15% |
| Sealed stream, second run | ₹0.02 | level 0: 452; level 1: 2,255; level 2: 55 | ₹73,006 | 0.934 | 0.930 | 12% |
| Development stream | ₹0.02 | level 0: 1,375; level 1: 1,390 | ₹75,139 | 0.923 | 0.938 | 11% |
| Development stream, two-fifths of the money | ₹0.008 | level 1: 55; level 2: 565; level 3: 1,705; level 4: 440 | ₹37,455, against ₹40,000 | 0.891 | 0.839 | 18% (234 of the 556 for lack of money) |

In the first sealed run the dial changed level 41 times, back and forth between levels 1 and 2: with one OCR step charged at 42 seconds a read, level 1 forecast over the money and level 2 under it. With that step timed properly, the second run changed level 5 times. It tightened once after the first 55 files, returned to level 1, and opened to level 0 near the end, when the money held in reserve is released. The development run moved between levels 0 and 1. With two-fifths of the money the last run tightened as far as level 4 and, from file 2,452, sent files it could not afford to settle to a person with the reason "budget", and so stayed under its smaller cap. The system was built on development data, so the sealed rows are the ones to quote for accuracy. Reports: [reports/stream/dev/report.md](../reports/stream/dev/report.md) and [reports/squeezed/stream/dev/report.md](../reports/squeezed/stream/dev/report.md).

## Reproducing the reports

Set up as the README says, and pull the stand-in LLM: `ollama pull qwen3:4b` (2.5 GB, https://ollama.com). Without Ollama, add `--llm none` to a run: every file that needs the LLM then goes to a person.

```bash
python -m docsort.cli fetch-public --split dev --split sealed      # real public documents listed in sources/
python -m docsort.cli build-stream --split dev --workers 8         # the bucket-like stream, 4,000 files
python -m docsort.cli build-stress --split dev --workers 8         # the stress set, about 800 files
python -m docsort.cli warm-ocr --set stream --split dev --second-looks   # read every picture in parallel, once
python -m docsort.cli run --set stream --split dev                 # the full pipeline; writes the report
python -m docsort.cli run --set stress --split dev                 # after the stream: it uses the stream's pilot
python -m docsort.cli run --set stream --split dev --pipeline cheap --out reports/cheap    # cheap checks only
python -m docsort.cli run --set stream --split dev --budget-per-file 0.008 --out reports/squeezed   # a tighter bill
python -m docsort.cli factsheet --report reports/retimed/stream/sealed/report.json --stress reports/stress/dev/report.json
python -m docsort.cli llm-bakeoff --models gemma3:4b qwen3:4b llama3.2:3b   # choosing the stand-in LLM
python -m pytest -q -m "not slow"                                  # the quick tests; drop -m for all
```

- Run the stream before the stress set. The stress set is judged with the pilot the stream made.
- Each run writes `report.md`, `report.json` and `results.csv` (one row per file: outcome, label, reason, how it was decided, second looks, cost) under `reports/<set>/<split>/`.
- OCR readings and LLM answers are saved, so a second run replays them and bills the same.
- The second sealed run: the stronger reader's 628 saved sealed readings were moved aside, `warm-ocr --set stream --split sealed --second-looks --workers 6` read them again with nothing else running, and `run --set stream --split sealed --out reports/retimed` made the report.
- `--split sealed` builds and runs the sealed test data. It was run at the end, and once more into `reports/retimed` after the stronger reader was timed again.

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

## How cost is measured

Every file read, every second of processing and every token is recorded and priced at the brief's rates. Seconds measured on a laptop are doubled before billing, as a cautious allowance for slower cloud machines. OCR seconds are saved with the OCR text, so a rerun bills the same OCR time. When the cache is filled by parallel workers, each page's seconds are measured under load, which can only raise the bill.

Generated pages carry less print than real ones, so they read faster. The report shows reading time by where the page came from, and the projected bill is given a second time as if every picture read as slowly as the real public pages in the run.

## Limits

- The sealed test was run twice. The second run changed nothing but the recorded seconds of the stronger reader's 628 readings, whose text is identical, but it was made after the first result was known. Both reports are in the repository, and both sets of figures are in the table at the top of this page.
- Human review, which the brief asks to be reported: 354 of the 3,020 sealed files (12%) went to a person, each with a reason; at that rate about 590,000 of 5,000,000 would. A person also labels half the pilot, 2,500 files at full scale; in the prototype the test data's true labels stand in for that person. A person's time is not on the brief's rate card, so it is not in the bill.
- The dial can swing between two neighbouring levels. Each forecast prices the files left at what a file has cost since the present level began, so a costly level is followed by a cheap one. It did so 41 times in the first sealed run, where one step was mis-timed, and 5 times in the second.
- Seconds are measured on a laptop with several reads running at once, six for the stronger reader in the second run, and are then doubled. A cloud machine could be faster or slower.
- The stand-in LLM is weak: its label matched a person's on 285 of 373 pilot files. So its answers count only with a cheap check agreeing, its labels do not train the small model, and its spot-checks do not unseat a label. A stronger model would lift each of those limits; the run takes it with `--llm`.
- Whether an Aadhaar, passport or driving licence was handed in as identity or address proof cannot be read off the document. The rule's score by step is in the report. Identity and address are therefore also scored as one family.
- A scan that holds several documents is judged from its first pages. An email is judged from every attachment.
- Most test documents are generated. Real public documents and layouts kept out of training are scored separately.
- The bill is projected from this stream's measured cost per format, weighted by the brief's format mix. If pictures took as long to read as the real public pages did, it would be ₹135,709.
- The format and type mix is the brief's plus researched estimates; a real pilot would measure it.
