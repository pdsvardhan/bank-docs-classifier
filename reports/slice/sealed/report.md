# Five-type slice report: sealed test data

- Small model trained on true labels (temporary).
- Cut-offs are provisional.
- Five types only; the projection is not the final bill.
- Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed from the first run, while training and decision time are measured live.

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 196 | 91 | 3 | 100 | 2 |

## Scores

Ranges are in brackets. For macro-F1 the range is the middle 90% of the results when the pilot is drawn 51 different ways from this same bucket; when every draw agrees, it is a bound from the number of files counted. For precision and recall it is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.56 (0.49 to 0.69) |
| A file sent to a person is left out | 1.00 (0.96 to 1.00) |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 46 | 1.00 (0.74 to 1.00) | 0.24 (0.14 to 0.38) | 0.39 |
| Loan application form | 32 | 1.00 (0.87 to 1.00) | 0.81 (0.65 to 0.91) | 0.90 |
| Salary Slip | 36 | 0.00 (0.00 to 1.00) | 0.00 (0.00 to 0.10) | 0.00 |
| ITR | 46 | 1.00 (0.92 to 1.00) | 0.96 (0.85 to 0.99) | 0.98 |
| Credit Card statement | 34 | 1.00 (0.77 to 1.00) | 0.38 (0.24 to 0.55) | 0.55 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 11 | 1.00 (0.74 to 1.00) | 1.00 (0.74 to 1.00) | 1.00 |
| Loan application form | 26 | 1.00 (0.87 to 1.00) | 1.00 (0.87 to 1.00) | 1.00 |
| ITR | 44 | 1.00 (0.92 to 1.00) | 1.00 (0.92 to 1.00) | 1.00 |
| Credit Card statement | 13 | 1.00 (0.77 to 1.00) | 1.00 (0.77 to 1.00) | 1.00 |

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 2 |
| empty | 2 |
| locked | 3 |
| unsure | 95 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| below_cutoff | 31 |
| no_sign | 64 |

## Cost

- Total: ₹0.7499 (pilot ₹0.1910, run ₹0.5589)
- Per run file: ₹0.002852

| Step | Rupees |
|---|---|
| decide | 0.0022 |
| ocr | 0.4737 |
| open | 0.0769 |
| pilot:ocr | 0.1618 |
| pilot:open | 0.0259 |
| pilot:read | 0.0020 |
| pilot:train | 0.0012 |
| read | 0.0061 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000108 |
| picture | 0.004272 |
| text | 0.000052 |

| Format | Rupees per file |
|---|---|
| jpg | 0.002880 |
| pdf | 0.002783 |
| png | 0.003334 |
| tiff | 0.003297 |

## OCR

- Pages read: 123
- Seconds per page on this laptop: mean 1.73, median 1.57

## Projected bill for 5,000,000 files

- Before buffer: ₹14,575
- 15% buffer: ₹2,186
- Total: ₹16,761, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: docx, eml, xlsx, txt, pptx, other

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| copy | 10 | 3 | 0 | 7 |
| damaged | 2 | 0 | 0 | 2 |
| empty | 2 | 0 | 0 | 2 |
| form:jpg | 38 | 13 | 0 | 25 |
| form:png | 12 | 5 | 0 | 7 |
| form:scanned_pdf | 45 | 20 | 0 | 25 |
| form:tiff | 17 | 5 | 0 | 12 |
| form:typed_pdf | 50 | 28 | 0 | 22 |
| locked | 3 | 0 | 0 | 3 |
| name:informative | 45 | 22 | 0 | 23 |
| name:misleading | 9 | 5 | 0 | 4 |
| name:uninformative | 142 | 67 | 0 | 75 |
| poor | 21 | 0 | 0 | 21 |
| source:readymade | 32 | 23 | 0 | 9 |
| turned | 12 | 6 | 0 | 6 |
| wrong_extension | 1 | 0 | 0 | 1 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 164 | 71 | 0 | 93 |
| readymade | 32 | 23 | 0 | 9 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bank_a | 17 | 5 | 0 | 12 |
| bank_b | 14 | 0 | 0 | 14 |
| card_a | 14 | 13 | 0 | 1 |
| card_b | 20 | 0 | 0 | 20 |
| itr1_a | 14 | 14 | 0 | 0 |
| itrv_a | 15 | 13 | 0 | 2 |
| loan_a | 16 | 12 | 0 | 4 |
| loan_b | 16 | 14 | 0 | 2 |
| none | 2 | 0 | 0 | 2 |
| ready:bank_statements | 15 | 6 | 0 | 9 |
| ready:itr | 17 | 17 | 0 | 0 |
| slip_a | 20 | 0 | 0 | 20 |
| slip_b | 16 | 0 | 0 | 16 |
