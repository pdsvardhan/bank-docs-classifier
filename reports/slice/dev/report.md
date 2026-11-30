# Five-type slice report: development data

- Small model trained on true labels (temporary).
- Cut-offs are provisional.
- Five types only; the projection is not the final bill.
- Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed from the first run, while training and decision time are measured live.

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 195 | 97 | 5 | 91 | 2 |

## Scores

Ranges are in brackets. For macro-F1 the range is the middle 90% of the results when the pilot is drawn 51 different ways from this same bucket; when every draw agrees, it is a bound from the number of files counted. For precision and recall it is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.68 (0.54 to 0.70) |
| A file sent to a person is left out | 1.00 (0.96 to 1.00) |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 54 | 1.00 (0.78 to 1.00) | 0.26 (0.16 to 0.39) | 0.41 |
| Loan application form | 30 | 1.00 (0.86 to 1.00) | 0.80 (0.63 to 0.90) | 0.89 |
| Salary Slip | 35 | 1.00 (0.81 to 1.00) | 0.46 (0.30 to 0.62) | 0.63 |
| ITR | 41 | 1.00 (0.90 to 1.00) | 0.88 (0.74 to 0.95) | 0.94 |
| Credit Card statement | 33 | 1.00 (0.76 to 1.00) | 0.36 (0.22 to 0.53) | 0.53 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 14 | 1.00 (0.78 to 1.00) | 1.00 (0.78 to 1.00) | 1.00 |
| Loan application form | 24 | 1.00 (0.86 to 1.00) | 1.00 (0.86 to 1.00) | 1.00 |
| Salary Slip | 16 | 1.00 (0.81 to 1.00) | 1.00 (0.81 to 1.00) | 1.00 |
| ITR | 36 | 1.00 (0.90 to 1.00) | 1.00 (0.90 to 1.00) | 1.00 |
| Credit Card statement | 12 | 1.00 (0.76 to 1.00) | 1.00 (0.76 to 1.00) | 1.00 |

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 1 |
| empty | 2 |
| locked | 3 |
| unsure | 87 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| below_cutoff | 16 |
| no_sign | 71 |

## Cost

- Total: ₹0.5432 (pilot ₹0.1261, run ₹0.4171)
- Per run file: ₹0.002139

| Step | Rupees |
|---|---|
| decide | 0.0017 |
| ocr | 0.3617 |
| open | 0.0476 |
| pilot:ocr | 0.1109 |
| pilot:open | 0.0126 |
| pilot:read | 0.0020 |
| pilot:train | 0.0006 |
| read | 0.0061 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000077 |
| picture | 0.003363 |
| text | 0.000048 |

| Format | Rupees per file |
|---|---|
| jpg | 0.002715 |
| pdf | 0.001906 |
| png | 0.002769 |
| tiff | 0.002418 |

## OCR

- Pages read: 116
- Seconds per page on this laptop: mean 1.40, median 1.27

## Projected bill for 5,000,000 files

- Before buffer: ₹11,115
- 15% buffer: ₹1,667
- Total: ₹12,782, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: docx, eml, xlsx, txt, pptx, other

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| copy | 9 | 5 | 0 | 4 |
| damaged | 1 | 0 | 0 | 1 |
| empty | 2 | 0 | 0 | 2 |
| form:jpg | 33 | 15 | 0 | 18 |
| form:png | 13 | 3 | 0 | 10 |
| form:scanned_pdf | 46 | 14 | 0 | 32 |
| form:tiff | 22 | 10 | 0 | 12 |
| form:typed_pdf | 49 | 31 | 0 | 18 |
| locked | 3 | 0 | 0 | 3 |
| name:informative | 42 | 24 | 0 | 18 |
| name:misleading | 9 | 5 | 0 | 4 |
| name:uninformative | 144 | 73 | 0 | 71 |
| poor | 23 | 0 | 0 | 23 |
| source:readymade | 30 | 29 | 0 | 1 |
| turned | 8 | 4 | 0 | 4 |
| wrong_extension | 1 | 0 | 0 | 1 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 165 | 73 | 0 | 92 |
| readymade | 30 | 29 | 0 | 1 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bank_a | 19 | 0 | 0 | 19 |
| bank_b | 20 | 0 | 0 | 20 |
| card_a | 16 | 12 | 0 | 4 |
| card_b | 17 | 0 | 0 | 17 |
| itr1_a | 16 | 12 | 0 | 4 |
| itrv_a | 10 | 9 | 0 | 1 |
| loan_a | 16 | 13 | 0 | 3 |
| loan_b | 14 | 11 | 0 | 3 |
| none | 2 | 0 | 0 | 2 |
| ready:bank_statements | 15 | 14 | 0 | 1 |
| ready:itr | 15 | 15 | 0 | 0 |
| slip_a | 17 | 16 | 0 | 1 |
| slip_b | 18 | 0 | 0 | 18 |
