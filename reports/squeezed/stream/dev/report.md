# Stream report: development data

- The LLM is a free model on this laptop that stands in for the brief's LLM API. Every call is billed at the brief's token prices, from the model's own token counts. The laptop's time for it is not billed.
- The pilot's labels come from the LLM on a long passage; a person's label replaces it on half the pilot files, and the test data's true labels stand in for that person. Every cut-off is computed from those person-given labels.
- A critical file sent to a person counts as missed in the recall held against the brief's 0.90. Identity and address proofs are scored both as two types and as one family: the brief lists Aadhaar, driving licence and passport under both, so the document cannot say which it was handed in as.
- The prototype spot-checks one accepted file in ten so that the mechanism has something to show; the bill prices one in two hundred, as the design does.
- A scan that holds several documents is judged from its first pages; an email is judged from every attachment.
- Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training.
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected; the sealed ones are never opened.
- OCR seconds were measured while several pages were read in parallel, which can only raise the bill.
- Costs repeat between runs to within about 1%: file-opening, OCR and LLM answers are replayed from the first run, while training and decision time are measured live.

## Run settings

| Setting | Value |
|---|---|
| set | stream |
| split | dev |
| seed | 7 |
| files | 4000 |
| laptop_factor | 2.0 |
| reader | routed[tesseract-5.5.3.20260724-fast-none-turn4-sparse8|tesseract-5.5.3.20260724-fast-none-turn4-sparse8] |
| prep_version | 3 |
| held_out_layouts | audit_consolidated, bank_e, card_e, ccapp_e, eaadhaar_letter, gst_reg06_amended, itrv_b, loan_e, partnership_deed, salary_certificate, service_agreement, slip_e, title_report, voter_b, x_migration, xii_supp |
| pipeline | full |
| llm | ollama:qwen3:4b:seed7 |
| budget_per_file | 0.008 |
| pilot | own pilot |
| pilot_files | 974 |
| pilot_share | 0.25 |
| person_share | 0.5 |
| trained_on | 383 |
| spot_share | 0.1 |
| stronger_reader | routed[rapidocr-3.10.0-none|rapidocr-3.10.0-none] |

## The brief's bars

| Bar | The brief asks | This run | Met |
|---|---|---|---|
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | 0.891 | yes |
| The same, with identity and address proofs as one type |  | 0.918 |  |
| Macro-F1 over the files the system labelled itself |  | 0.968 |  |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | 0.839 | no |
| The same, with identity and address as two types |  | 0.713 |  |
| Projected bill for 5,000,000 files | at most ₹1,00,000 | ₹37,455 | yes |
| Files sent to a person | to be reported | 556 of 3026 (18%) |  |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 3026 | 2316 | 154 | 489 | 67 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.89 |
| A file sent to a person is left out | 0.97 |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 409 | 1.00 (0.99 to 1.00) | 0.77 (0.72 to 0.80) | 0.87 |
| Legal Contract | 117 | 1.00 (0.96 to 1.00) | 0.85 (0.77 to 0.90) | 0.92 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 421 | 0.76 (0.71 to 0.80) | 0.65 (0.60 to 0.69) | 0.70 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 383 | 0.82 (0.77 to 0.86) | 0.63 (0.58 to 0.68) | 0.71 |
| Loan application form | 269 | 1.00 (0.98 to 1.00) | 0.87 (0.82 to 0.90) | 0.93 |
| Salary Slip | 249 | 0.98 (0.95 to 0.99) | 0.73 (0.67 to 0.78) | 0.84 |
| ITR | 209 | 0.99 (0.97 to 1.00) | 0.85 (0.80 to 0.89) | 0.92 |
| Property & Collateral Documents (sale deed, title, valuation report) | 134 | 0.99 (0.96 to 1.00) | 0.95 (0.90 to 0.97) | 0.97 |
| Credit Card Application | 114 | 1.00 (0.96 to 1.00) | 0.90 (0.84 to 0.95) | 0.95 |
| Credit Card statement | 153 | 1.00 (0.97 to 1.00) | 0.78 (0.71 to 0.84) | 0.88 |
| Class 10 Marksheet | 56 | 1.00 (0.93 to 1.00) | 0.88 (0.76 to 0.94) | 0.93 |
| Class 12 Marksheet | 55 | 1.00 (0.92 to 1.00) | 0.78 (0.66 to 0.87) | 0.88 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 51 | 0.96 (0.87 to 0.99) | 0.96 (0.87 to 0.99) | 0.96 |
| GST Registration / GST Return | 90 | 1.00 (0.96 to 1.00) | 0.94 (0.88 to 0.98) | 0.97 |
| Audited Financial Statements (Balance Sheet / P&L) | 68 | 1.00 (0.94 to 1.00) | 0.90 (0.80 to 0.95) | 0.95 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 313 | 1.00 (0.99 to 1.00) | 1.00 (0.99 to 1.00) | 1.00 |
| Legal Contract | 102 | 1.00 (0.96 to 1.00) | 0.97 (0.92 to 0.99) | 0.99 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 326 | 0.76 (0.71 to 0.80) | 0.84 (0.79 to 0.87) | 0.80 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 327 | 0.82 (0.77 to 0.86) | 0.74 (0.69 to 0.78) | 0.78 |
| Loan application form | 233 | 1.00 (0.98 to 1.00) | 1.00 (0.98 to 1.00) | 1.00 |
| Salary Slip | 181 | 0.98 (0.95 to 0.99) | 1.00 (0.98 to 1.00) | 0.99 |
| ITR | 178 | 0.99 (0.97 to 1.00) | 1.00 (0.98 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 127 | 0.99 (0.96 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Credit Card Application | 103 | 1.00 (0.96 to 1.00) | 1.00 (0.96 to 1.00) | 1.00 |
| Credit Card statement | 120 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Class 10 Marksheet | 49 | 1.00 (0.93 to 1.00) | 1.00 (0.93 to 1.00) | 1.00 |
| Class 12 Marksheet | 43 | 1.00 (0.92 to 1.00) | 1.00 (0.92 to 1.00) | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 49 | 0.96 (0.87 to 0.99) | 1.00 (0.93 to 1.00) | 0.98 |
| GST Registration / GST Return | 85 | 1.00 (0.96 to 1.00) | 1.00 (0.96 to 1.00) | 1.00 |
| Audited Financial Statements (Balance Sheet / P&L) | 61 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |

## Critical types

The first column is the one held against the brief's 0.90: a critical file that went to a person was not found by the system.

| Type | Recall, a file sent to a person counted as missed | Recall, a file sent to a person not counted as missed |
|---|---|---|
| Legal Contract | 0.85 | 0.97 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 0.65 | 0.87 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 0.63 | 0.78 |
| Property & Collateral Documents (sale deed, title, valuation report) | 0.95 | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 0.96 | 1.00 |

- All critical types together: 0.71 counted as missed, 0.87 not counted as missed.
- Identity and address as one family: 0.81 counted as missed, 1.00 not counted as missed.
- All critical types together, with identity and address as one family: 0.84 counted as missed.

## Files that are none of the 15

- 248 files: 168 labelled none of the 15, 75 sent to a person.
- Wrongly given one of the 15 as a label: Loan application form 1, Salary Slip 3, ITR 1
- Files of the 15 labelled none of the 15, which is a miss: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| budget | 234 |
| damaged | 29 |
| empty | 67 |
| locked | 51 |
| several_parts | 9 |
| unsupported | 6 |
| unsure | 160 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| critical_hint | 2 |
| disagree | 5 |
| no_sign | 153 |

## The LLM

- Model: ollama:qwen3:4b:seed7, a free local model standing in for the brief's LLM API.
- Asked about 576 of 3026 run files (19%), in 587 calls.
- Tokens read 369,430, written 9,171: ₹8.9345 at the brief's rates, ₹0.0152 a call.
- Calls made by the pilot: 625 (₹11.5067); by the spot-checks: 178 (₹4.2931).
- The laptop's time for the stand-in is not billed: it is not part of the design being priced.

## Second looks

What files the cheap checks could not settle were given, and how many of those files ended with a label.

| Second look | Files | Ended with a label |
|---|---|---|
| Each attachment of an email judged | 39 | 31 |
| The LLM asked again, with more text | 3 | 1 |
| The LLM asked | 553 | 402 |
| The next pages read | 148 | 130 |
| Page one read again, sharper | 143 | 75 |
| Page one read by the stronger reader | 12 | 9 |

## How labels were decided

| Decided by | Labels | Right | Wrong |
|---|---|---|---|
| From an email's attachments | 31 | 23 | 8 |
| Signs and small model agreed | 1553 | 1553 | 0 |
| ID role: from what else is in the folder | 92 | 79 | 13 |
| ID role: the pilot's usual role for that kind | 40 | 23 | 17 |
| ID role: the kind has only one | 11 | 10 | 1 |
| The LLM, with a cheap check agreeing | 356 | 348 | 8 |
| ID role: from the file's name | 35 | 35 | 0 |
| ID role: from the side that shows | 218 | 120 | 98 |

## Budget dial

- Money the run could plan with: ₹19.1894 (₹0.006940 a file, after the projection's buffer and the pilot's fixed cost).
- Files settled at each level: level 1: 55 files, level 2: 565 files, level 3: 1705 files, level 4: 440 files.
- From file 2452 the money left covered only the cheapest path for some files, which went to a person as 'budget'.

| Files done | Forecast for the run | Level from then |
|---|---|---|
| 55 | ₹33.7003 | 2 |
| 110 | ₹20.6548 | 3 |
| 880 | ₹20.5103 | 4 |
| 935 | ₹16.1198 | 3 |
| 990 | ₹28.9867 | 4 |
| 1045 | ₹14.1030 | 3 |
| 1100 | ₹25.0819 | 4 |
| 1155 | ₹16.9352 | 3 |
| 1210 | ₹24.6619 | 4 |
| 1265 | ₹15.5925 | 3 |
| 1375 | ₹22.9155 | 4 |
| 1430 | ₹16.0626 | 3 |
| 1485 | ₹20.6341 | 4 |
| 1540 | ₹17.1579 | 3 |
| 1595 | ₹21.6841 | 4 |
| 1650 | ₹17.0822 | 3 |
| 1705 | ₹20.4604 | 4 |
| 1760 | ₹17.4560 | 3 |
| 2255 | ₹20.4239 | 2 |
| 2765 | ₹19.2626 | 2 |

## Spot-checks

- 178 accepted files got a thorough second look (10% in the prototype; the bill prices 0.5%).
- 25 disagreed. The LLM giving the second look had not met the accept target in the pilot, so its disagreement was counted but did not unseat a label.

## Pilot and cut-offs

- 922 pilot files, 461 labelled by a person.
- The LLM's label on a long passage matched the person's on 289 of 383 (75%).
- That is under the accept target, so the small model learned from the person's labels only: taught by a weaker LLM it copies the LLM's mistakes.
- Cut-offs rest on 266 person-labelled files where signs and small model agreed; 0 of them were critical files called something else.
- Where the LLM and a cheap check named the same type, they were right on 63 of 69 pilot files the cheap checks could not settle.
- The LLM alone on those files, by text limit: 300 tokens: 69 of 96, 600 tokens: 70 of 96, 1200 tokens: 69 of 96. Smallest limit as good as the best: 600 tokens.
- A picture with fewer than 22 words is read again.
- Page one alone gave another label than the longer passage on 14% of longer files.
- Usual role of each ID kind: aadhaar Proof of Identity, driving_licence Proof of Address, passport Proof of Address

| Accept target | Lowest confidence that meets it | Critical-hint cut-off |
|---|---|---|
| 0.95 | 0.20 | off: no critical file was missed |
| 0.97 | 0.20 | off: no critical file was missed |
| 0.98 | 0.20 | off: no critical file was missed |
| 0.99 | cannot be certified | off: no critical file was missed |

## People

- 556 of 3026 run files (18%) went to a person. At that rate 5,000,000 files send about 918,705 to a person.
- 461 pilot files were labelled by a person; that number is fixed and does not grow with the bucket.

## The bill by step, for 5,000,000 files

At this stream's mix of formats and before the buffer; the projection further down weights formats as the brief does.

| Step | Rupees |
|---|---|
| decide | ₹120 |
| fix:attachments | ₹59 |
| fix:pages | ₹947 |
| fix:reread | ₹1,001 |
| fix:strong | ₹180 |
| llm | ₹14,645 |
| llm:deeper | ₹118 |
| ocr | ₹13,339 |
| open | ₹895 |
| read | ₹151 |
| spot:fix:pages | ₹20 |
| spot:llm | ₹355 |
| pilot (fixed) | ₹82 |

## Cost

- Total: ₹38.6996 (pilot ₹15.1276, run ₹23.5720)
- Per run file: ₹0.007790
- Per run file as the bill prices it, with spot-checks at the design's share: ₹0.006366

| Step | Rupees |
|---|---|
| decide | 0.0728 |
| fix:attachments | 0.0355 |
| fix:pages | 0.5730 |
| fix:reread | 0.6055 |
| fix:strong | 0.1089 |
| llm | 8.8629 |
| llm:deeper | 0.0716 |
| ocr | 8.0729 |
| open | 0.5414 |
| pilot:cutoffs | 0.0716 |
| pilot:fix:pages | 0.6216 |
| pilot:llm | 11.5067 |
| pilot:ocr | 2.6874 |
| pilot:open | 0.1908 |
| pilot:read | 0.0304 |
| pilot:train | 0.0191 |
| read | 0.0912 |
| spot:fix:pages | 0.2431 |
| spot:llm | 4.2931 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000071 |
| picture | 0.010012 |
| text | 0.005243 |

| Format | Rupees per file |
|---|---|
| csv | 0.021516 |
| docx | 0.005032 |
| eml | 0.006362 |
| jpg | 0.008682 |
| pdf | 0.007861 |
| png | 0.008175 |
| pptx | 0.007509 |
| rtf | 0.000318 |
| tiff | 0.009280 |
| txt | 0.013481 |
| xlsx | 0.008618 |
| zip | 0.000033 |

## OCR

- Pages read: 1674
- Seconds per page on this laptop: mean 2.17, median 1.68

| Source of the page | Pages | Mean seconds a page |
|---|---|---|
| generated | 1638 | 2.09 |
| public | 24 | 6.01 |
| readymade | 12 | 5.89 |

## Projected bill for 5,000,000 files

- Before buffer: ₹32,570
- 15% buffer: ₹4,885
- Total: ₹37,455, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: none
- If every picture took as long to read as the real public pages in this run (6.01 seconds against 2.09 for generated pages, over 24 pages): ₹71,448, within the cap

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 110 | 0 | 0 | 110 |
| duplicates | 189 | 141 | 9 | 39 |
| hard_to_read | 434 | 262 | 20 | 152 |
| id_role | 742 | 472 | 128 | 142 |
| language | 196 | 158 | 1 | 37 |
| lookalike | 1528 | 1287 | 0 | 241 |
| misleading | 109 | 80 | 4 | 25 |
| off_list | 209 | 168 | 3 | 38 |
| several | 135 | 107 | 11 | 17 |
| size | 396 | 331 | 3 | 62 |
| wrapper_first | 309 | 247 | 15 | 47 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bilingual | 114 | 93 | 0 | 21 |
| blurred | 37 | 5 | 2 | 30 |
| copy | 189 | 141 | 9 | 39 |
| damaged | 29 | 0 | 0 | 29 |
| empty | 30 | 0 | 0 | 30 |
| exif_turned | 19 | 14 | 1 | 4 |
| form:csv | 6 | 5 | 0 | 1 |
| form:docx_pictures | 44 | 31 | 5 | 8 |
| form:docx_text | 189 | 179 | 1 | 9 |
| form:eml | 144 | 115 | 15 | 14 |
| form:jpg | 530 | 382 | 26 | 122 |
| form:png | 185 | 159 | 9 | 17 |
| form:pptx_pictures | 38 | 31 | 0 | 7 |
| form:rtf | 2 | 2 | 0 | 0 |
| form:scanned_pdf | 674 | 522 | 40 | 112 |
| form:tiff | 301 | 248 | 18 | 35 |
| form:txt | 67 | 21 | 0 | 46 |
| form:typed_pdf | 720 | 523 | 33 | 164 |
| form:xlsx | 120 | 105 | 0 | 15 |
| form:zip | 6 | 0 | 0 | 6 |
| glare | 43 | 34 | 4 | 5 |
| handwriting | 20 | 19 | 0 | 1 |
| id:back_only | 70 | 44 | 15 | 11 |
| id:both_sides | 156 | 91 | 44 | 21 |
| id:context | 352 | 242 | 38 | 72 |
| id:front_only | 94 | 38 | 41 | 15 |
| id:masked | 30 | 12 | 15 | 3 |
| id:no_context | 390 | 230 | 90 | 70 |
| id:same_doc_both_roles | 11 | 3 | 6 | 2 |
| lang:hi | 38 | 30 | 1 | 7 |
| lang:mr | 21 | 17 | 0 | 4 |
| lang:ta | 23 | 18 | 0 | 5 |
| locked | 51 | 0 | 0 | 51 |
| long | 389 | 325 | 3 | 61 |
| lookalike:bank_card | 536 | 409 | 0 | 127 |
| lookalike:gst_invoice | 22 | 21 | 0 | 1 |
| lookalike:itr_audit | 250 | 213 | 0 | 37 |
| lookalike:legal_family | 267 | 249 | 0 | 18 |
| lookalike:loan_ccapp | 328 | 290 | 0 | 38 |
| lookalike:provisional | 14 | 13 | 0 | 1 |
| lookalike:x_xii | 111 | 92 | 0 | 19 |
| low_res | 45 | 26 | 1 | 18 |
| name:informative | 480 | 392 | 5 | 83 |
| name:misleading | 94 | 69 | 4 | 21 |
| name:uninformative | 2452 | 1862 | 138 | 452 |
| off:account_opening_form | 10 | 10 | 0 | 0 |
| off:blank_page | 16 | 0 | 0 | 16 |
| off:cancelled_cheque | 14 | 14 | 0 | 0 |
| off:degree_certificate | 9 | 9 | 0 | 0 |
| off:form16 | 13 | 13 | 0 | 0 |
| off:form26as | 21 | 19 | 0 | 2 |
| off:gst_invoice | 22 | 21 | 0 | 1 |
| off:house_photo | 13 | 0 | 0 | 13 |
| off:insurance_policy | 19 | 17 | 0 | 2 |
| off:provisional_accounts | 14 | 13 | 0 | 1 |
| off:ration_card | 15 | 14 | 0 | 1 |
| off:salary_certificate | 16 | 13 | 3 | 0 |
| off:semester_marksheet | 14 | 13 | 0 | 1 |
| off:utility_bill | 13 | 12 | 0 | 1 |
| photocopy | 41 | 30 | 5 | 6 |
| poor | 309 | 165 | 15 | 129 |
| several:email_attachments | 46 | 24 | 10 | 12 |
| several:loan_file | 44 | 40 | 0 | 4 |
| several:pan_aadhaar | 45 | 43 | 1 | 1 |
| skewed | 47 | 26 | 1 | 20 |
| source:generated | 2937 | 2258 | 142 | 537 |
| source:public | 57 | 33 | 5 | 19 |
| source:readymade | 32 | 32 | 0 | 0 |
| stamp_over_text | 54 | 43 | 2 | 9 |
| turned | 120 | 82 | 4 | 34 |
| very_long | 7 | 6 | 0 | 1 |
| wrapper:cover_letter | 47 | 34 | 0 | 13 |
| wrapper:email_body | 144 | 115 | 15 | 14 |
| wrapper:fax_sheet | 46 | 36 | 0 | 10 |
| wrapper:report_cover | 3 | 3 | 0 | 0 |
| wrapper:stamp_paper | 69 | 59 | 0 | 10 |
| wrong_extension | 15 | 11 | 0 | 4 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 2937 | 2258 | 142 | 537 |
| public | 57 | 33 | 5 | 19 |
| readymade | 32 | 32 | 0 | 0 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 534 | 372 | 34 | 128 |
| seen | 2492 | 1951 | 113 | 428 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 2236 | 1777 | 44 | 415 |
| hi | 38 | 30 | 1 | 7 |
| hi+en | 616 | 408 | 101 | 107 |
| mr | 21 | 17 | 0 | 4 |
| mr+en | 6 | 6 | 0 | 0 |
| ta | 23 | 18 | 0 | 5 |
| ta+en | 86 | 67 | 1 | 18 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| docx | 233 | 210 | 6 | 17 |
| eml | 144 | 115 | 15 | 14 |
| jpg | 530 | 382 | 26 | 122 |
| other | 81 | 7 | 0 | 74 |
| pdf | 1364 | 1045 | 73 | 246 |
| png | 185 | 159 | 9 | 17 |
| pptx | 38 | 31 | 0 | 7 |
| tiff | 301 | 248 | 18 | 35 |
| txt | 30 | 21 | 0 | 9 |
| xlsx | 120 | 105 | 0 | 15 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 70 | 44 | 15 | 11 |
| aadhaar_both | 82 | 61 | 14 | 7 |
| aadhaar_front | 94 | 38 | 41 | 15 |
| account_opening_form | 10 | 10 | 0 | 0 |
| agreement_to_sell | 13 | 13 | 0 | 0 |
| annual_report | 9 | 9 | 0 | 0 |
| aoa | 12 | 12 | 0 | 0 |
| audit_consolidated | 15 | 15 | 0 | 0 |
| audit_full | 12 | 9 | 0 | 3 |
| audit_llp | 14 | 11 | 0 | 3 |
| audit_small | 12 | 12 | 0 | 0 |
| bank_a | 82 | 73 | 0 | 9 |
| bank_b | 93 | 63 | 0 | 30 |
| bank_c | 82 | 75 | 0 | 7 |
| bank_d | 26 | 24 | 0 | 2 |
| bank_e | 105 | 59 | 0 | 46 |
| blank_page | 16 | 0 | 0 | 16 |
| board_resolution | 11 | 11 | 0 | 0 |
| cancelled_cheque | 14 | 14 | 0 | 0 |
| card_a | 29 | 27 | 0 | 2 |
| card_b | 41 | 21 | 0 | 20 |
| card_c | 26 | 26 | 0 | 0 |
| card_d | 21 | 21 | 0 | 0 |
| card_e | 31 | 20 | 0 | 11 |
| ccapp_a | 28 | 28 | 0 | 0 |
| ccapp_b | 23 | 17 | 0 | 6 |
| ccapp_c | 13 | 12 | 0 | 1 |
| ccapp_d | 16 | 14 | 0 | 2 |
| ccapp_e | 31 | 29 | 0 | 2 |
| coi | 2 | 2 | 0 | 0 |
| degree_certificate | 9 | 9 | 0 | 0 |
| dl_a | 38 | 24 | 6 | 8 |
| dl_b | 32 | 19 | 5 | 8 |
| eaadhaar_letter | 74 | 30 | 30 | 14 |
| form16 | 13 | 13 | 0 | 0 |
| form26as | 21 | 19 | 0 | 2 |
| gst_invoice | 22 | 21 | 0 | 1 |
| gst_reg06 | 15 | 15 | 0 | 0 |
| gst_reg06_amended | 22 | 22 | 0 | 0 |
| gstr1_summary | 23 | 22 | 0 | 1 |
| gstr3b | 8 | 6 | 0 | 2 |
| gstr9_annual | 17 | 17 | 0 | 0 |
| house_photo | 13 | 0 | 0 | 13 |
| insurance_policy | 19 | 17 | 0 | 2 |
| itr1_a | 41 | 30 | 0 | 11 |
| itr4_a | 32 | 27 | 0 | 5 |
| itr_comp_a | 43 | 41 | 0 | 2 |
| itrv_a | 29 | 24 | 0 | 5 |
| itrv_b | 43 | 35 | 0 | 8 |
| leave_licence | 6 | 6 | 0 | 0 |
| loan_a | 65 | 61 | 0 | 4 |
| loan_agreement | 26 | 21 | 0 | 5 |
| loan_b | 62 | 47 | 0 | 15 |
| loan_c | 18 | 17 | 0 | 1 |
| loan_d | 57 | 56 | 0 | 1 |
| loan_e | 15 | 9 | 0 | 6 |
| moa | 15 | 14 | 0 | 1 |
| mortgage_deed | 13 | 12 | 0 | 1 |
| none | 165 | 107 | 11 | 47 |
| pan_a | 73 | 56 | 0 | 17 |
| pan_b | 61 | 44 | 1 | 16 |
| pan_company | 70 | 42 | 0 | 28 |
| partnership_deed | 6 | 5 | 0 | 1 |
| passport_address | 13 | 11 | 1 | 1 |
| passport_data | 45 | 25 | 14 | 6 |
| power_of_attorney | 24 | 22 | 0 | 2 |
| provisional_accounts | 14 | 13 | 0 | 1 |
| public:bob | 2 | 1 | 0 | 1 |
| public:dmeast | 1 | 1 | 0 | 0 |
| public:gstgyaan | 2 | 2 | 0 | 0 |
| public:hcc | 2 | 1 | 0 | 1 |
| public:hsbc | 5 | 1 | 1 | 3 |
| public:ngdrs | 4 | 4 | 0 | 0 |
| public:olaelectric | 6 | 4 | 1 | 1 |
| public:pnb | 1 | 1 | 0 | 0 |
| public:rbl | 2 | 2 | 0 | 0 |
| public:referencer | 1 | 0 | 0 | 1 |
| public:ril | 3 | 3 | 0 | 0 |
| public:scbank | 4 | 0 | 1 | 3 |
| public:startupindia | 6 | 4 | 1 | 1 |
| public:taxguru | 1 | 1 | 0 | 0 |
| public:taxindiaonline | 3 | 2 | 0 | 1 |
| public:unionbank | 9 | 2 | 1 | 6 |
| public:webtel | 3 | 3 | 0 | 0 |
| public:wipro | 2 | 1 | 0 | 1 |
| ration_card | 15 | 14 | 0 | 1 |
| ready:bank_statements | 16 | 16 | 0 | 0 |
| ready:itr | 16 | 16 | 0 | 0 |
| rent_agreement | 26 | 24 | 0 | 2 |
| salary_certificate | 16 | 13 | 3 | 0 |
| sale_deed_en | 14 | 14 | 0 | 0 |
| sale_deed_hi | 17 | 15 | 0 | 2 |
| sale_deed_mr | 16 | 16 | 0 | 0 |
| sale_deed_ta | 16 | 16 | 0 | 0 |
| semester_marksheet | 14 | 13 | 0 | 1 |
| service_agreement | 26 | 24 | 0 | 2 |
| slip_a | 48 | 44 | 0 | 4 |
| slip_b | 66 | 41 | 0 | 25 |
| slip_c | 57 | 49 | 0 | 8 |
| slip_d | 11 | 8 | 0 | 3 |
| slip_e | 66 | 38 | 0 | 28 |
| title_report | 11 | 10 | 0 | 1 |
| utility_bill | 13 | 12 | 0 | 1 |
| valuation_report | 13 | 12 | 0 | 1 |
| voter_a | 39 | 33 | 0 | 6 |
| voter_b | 47 | 41 | 1 | 5 |
| x_board_a | 10 | 9 | 0 | 1 |
| x_board_b | 8 | 7 | 0 | 1 |
| x_board_c | 12 | 10 | 0 | 2 |
| x_grades | 12 | 11 | 0 | 1 |
| x_migration | 14 | 12 | 0 | 2 |
| xii_board_a | 9 | 9 | 0 | 0 |
| xii_board_b | 9 | 6 | 0 | 3 |
| xii_board_c | 12 | 7 | 0 | 5 |
| xii_stream | 13 | 11 | 0 | 2 |
| xii_supp | 12 | 10 | 0 | 2 |
