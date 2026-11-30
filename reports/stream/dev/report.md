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
| budget_per_file | 0.02 |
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
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | 0.923 | yes |
| The same, with identity and address proofs as one type |  | 0.948 |  |
| Macro-F1 over the files the system labelled itself |  | 0.970 |  |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | 0.938 | yes |
| The same, with identity and address as two types |  | 0.802 |  |
| Projected bill for 5,000,000 files | at most ₹1,00,000 | ₹75,139 | yes |
| Files sent to a person | to be reported | 332 of 3026 (11%) |  |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 3026 | 2517 | 177 | 265 | 67 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.92 |
| A file sent to a person is left out | 0.97 |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 409 | 1.00 (0.99 to 1.00) | 0.84 (0.81 to 0.88) | 0.92 |
| Legal Contract | 117 | 1.00 (0.96 to 1.00) | 0.87 (0.80 to 0.92) | 0.93 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 421 | 0.78 (0.74 to 0.82) | 0.78 (0.74 to 0.82) | 0.78 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 383 | 0.82 (0.78 to 0.86) | 0.71 (0.67 to 0.76) | 0.76 |
| Loan application form | 269 | 0.99 (0.97 to 1.00) | 0.92 (0.88 to 0.95) | 0.95 |
| Salary Slip | 249 | 0.99 (0.96 to 1.00) | 0.85 (0.80 to 0.89) | 0.91 |
| ITR | 209 | 0.99 (0.97 to 1.00) | 0.88 (0.83 to 0.92) | 0.93 |
| Property & Collateral Documents (sale deed, title, valuation report) | 134 | 0.99 (0.96 to 1.00) | 0.98 (0.94 to 0.99) | 0.98 |
| Credit Card Application | 114 | 1.00 (0.97 to 1.00) | 0.96 (0.90 to 0.98) | 0.98 |
| Credit Card statement | 153 | 1.00 (0.97 to 1.00) | 0.86 (0.80 to 0.91) | 0.93 |
| Class 10 Marksheet | 56 | 1.00 (0.93 to 1.00) | 0.93 (0.83 to 0.97) | 0.96 |
| Class 12 Marksheet | 55 | 1.00 (0.92 to 1.00) | 0.78 (0.66 to 0.87) | 0.88 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 51 | 0.96 (0.87 to 0.99) | 1.00 (0.93 to 1.00) | 0.98 |
| GST Registration / GST Return | 90 | 1.00 (0.96 to 1.00) | 0.99 (0.94 to 1.00) | 0.99 |
| Audited Financial Statements (Balance Sheet / P&L) | 68 | 1.00 (0.94 to 1.00) | 0.91 (0.82 to 0.96) | 0.95 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 345 | 1.00 (0.99 to 1.00) | 1.00 (0.99 to 1.00) | 1.00 |
| Legal Contract | 105 | 1.00 (0.96 to 1.00) | 0.97 (0.92 to 0.99) | 0.99 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 389 | 0.78 (0.74 to 0.82) | 0.85 (0.81 to 0.88) | 0.81 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 364 | 0.82 (0.78 to 0.86) | 0.75 (0.70 to 0.79) | 0.78 |
| Loan application form | 247 | 0.99 (0.97 to 1.00) | 1.00 (0.98 to 1.00) | 0.99 |
| Salary Slip | 212 | 0.99 (0.96 to 1.00) | 1.00 (0.98 to 1.00) | 0.99 |
| ITR | 184 | 0.99 (0.97 to 1.00) | 1.00 (0.98 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 131 | 0.99 (0.96 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Credit Card Application | 109 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Credit Card statement | 132 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Class 10 Marksheet | 52 | 1.00 (0.93 to 1.00) | 1.00 (0.93 to 1.00) | 1.00 |
| Class 12 Marksheet | 43 | 1.00 (0.92 to 1.00) | 1.00 (0.92 to 1.00) | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 51 | 0.96 (0.87 to 0.99) | 1.00 (0.93 to 1.00) | 0.98 |
| GST Registration / GST Return | 89 | 1.00 (0.96 to 1.00) | 1.00 (0.96 to 1.00) | 1.00 |
| Audited Financial Statements (Balance Sheet / P&L) | 62 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |

## Critical types

The first column is the one held against the brief's 0.90: a critical file that went to a person was not found by the system.

| Type | Recall, a file sent to a person counted as missed | Recall, a file sent to a person not counted as missed |
|---|---|---|
| Legal Contract | 0.87 | 0.97 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 0.78 | 0.86 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 0.71 | 0.76 |
| Property & Collateral Documents (sale deed, title, valuation report) | 0.98 | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 1.00 | 1.00 |

- All critical types together: 0.80 counted as missed, 0.86 not counted as missed.
- Identity and address as one family: 0.94 counted as missed, 1.00 not counted as missed.
- All critical types together, with identity and address as one family: 0.94 counted as missed.

## Files that are none of the 15

- 248 files: 172 labelled none of the 15, 69 sent to a person.
- Wrongly given one of the 15 as a label: Loan application form 3, Salary Slip 3, ITR 1
- Files of the 15 labelled none of the 15, which is a miss: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 29 |
| empty | 67 |
| locked | 51 |
| several_parts | 6 |
| spend_cap | 52 |
| unsupported | 6 |
| unsure | 121 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| critical_hint | 7 |
| disagree | 5 |
| no_sign | 109 |

## The LLM

- Model: ollama:qwen3:4b:seed7, a free local model standing in for the brief's LLM API.
- Asked about 591 of 3026 run files (20%), in 618 calls.
- Tokens read 527,421, written 9,631: ₹12.4508 at the brief's rates, ₹0.0201 a call.
- Calls made by the pilot: 625 (₹11.5067); by the spot-checks: 205 (₹4.9132).
- The laptop's time for the stand-in is not billed: it is not part of the design being priced.

## Second looks

What files the cheap checks could not settle were given, and how many of those files ended with a label.

| Second look | Files | Ended with a label |
|---|---|---|
| Each attachment of an email judged | 42 | 36 |
| The LLM asked again, with more text | 15 | 7 |
| The LLM asked | 563 | 446 |
| The next pages read | 164 | 142 |
| Page one read again, sharper | 559 | 416 |
| Page one read by the stronger reader | 461 | 320 |

## How labels were decided

| Decided by | Labels | Right | Wrong |
|---|---|---|---|
| From an email's attachments | 36 | 26 | 10 |
| Signs and small model agreed | 1643 | 1643 | 0 |
| ID role: from what else is in the folder | 118 | 105 | 13 |
| ID role: the pilot's usual role for that kind | 58 | 31 | 27 |
| ID role: the kind has only one | 2 | 2 | 0 |
| The LLM, with a cheap check agreeing | 432 | 423 | 9 |
| ID role: from the file's name | 38 | 38 | 0 |
| ID role: from the side that shows | 212 | 115 | 97 |

## Budget dial

- Money the run could plan with: ₹48.0416 (₹0.017375 a file, after the projection's buffer and the pilot's fixed cost).
- Files settled at each level: level 0: 1375 files, level 1: 1390 files.
- After 220 files the spot-checks made the run stricter by one target.

| Files done | Forecast for the run | Level from then |
|---|---|---|
| 55 | ₹33.6868 | 1 |
| 110 | ₹29.6309 | 0 |
| 1375 | ₹32.7692 | 1 |
| 2255 | ₹36.7512 | 0 |
| 2310 | ₹38.5699 | 1 |
| 2420 | ₹37.4363 | 0 |
| 2475 | ₹40.1733 | 1 |
| 2765 | ₹38.4927 | 1 |

## Spot-checks

- 205 accepted files got a thorough second look (10% in the prototype; the bill prices 0.5%).
- 36 disagreed. The LLM giving the second look had not met the accept target in the pilot, so its disagreement was counted but did not unseat a label.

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

- 332 of 3026 run files (11%) went to a person. At that rate 5,000,000 files send about 548,579 to a person.
- 461 pilot files were labelled by a person; that number is fixed and does not grow with the bucket.

## The bill by step, for 5,000,000 files

At this stream's mix of formats and before the buffer; the projection further down weights formats as the brief does.

| Step | Rupees |
|---|---|
| decide | ₹123 |
| fix:attachments | ₹66 |
| fix:pages | ₹1,179 |
| fix:reread | ₹8,015 |
| fix:strong | ₹18,835 |
| llm | ₹19,964 |
| llm:deeper | ₹609 |
| ocr | ₹13,339 |
| open | ₹895 |
| read | ₹151 |
| spot:fix:pages | ₹22 |
| spot:llm | ₹406 |
| pilot (fixed) | ₹82 |

## Cost

- Total: ₹58.5319 (pilot ₹15.1229, run ₹43.4090)
- Per run file: ₹0.014345
- Per run file as the bill prices it, with spot-checks at the design's share: ₹0.012721

| Step | Rupees |
|---|---|
| decide | 0.0747 |
| fix:attachments | 0.0397 |
| fix:pages | 0.7138 |
| fix:reread | 4.8504 |
| fix:strong | 11.3991 |
| llm | 12.0822 |
| llm:deeper | 0.3685 |
| ocr | 8.0729 |
| open | 0.5414 |
| pilot:cutoffs | 0.0703 |
| pilot:fix:pages | 0.6216 |
| pilot:llm | 11.5067 |
| pilot:ocr | 2.6874 |
| pilot:open | 0.1908 |
| pilot:read | 0.0304 |
| pilot:train | 0.0156 |
| read | 0.0912 |
| spot:fix:pages | 0.2618 |
| spot:llm | 4.9132 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000071 |
| picture | 0.019459 |
| text | 0.007989 |

| Format | Rupees per file |
|---|---|
| csv | 0.037344 |
| docx | 0.007496 |
| eml | 0.009051 |
| jpg | 0.018998 |
| pdf | 0.014545 |
| png | 0.011833 |
| pptx | 0.011801 |
| rtf | 0.000360 |
| tiff | 0.016666 |
| txt | 0.026804 |
| xlsx | 0.014730 |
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

- Before buffer: ₹65,338
- 15% buffer: ₹9,801
- Total: ₹75,139, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: none
- If every picture took as long to read as the real public pages in this run (6.01 seconds against 2.09 for generated pages, over 24 pages): ₹165,753, over the cap

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 110 | 0 | 0 | 110 |
| duplicates | 189 | 161 | 12 | 16 |
| hard_to_read | 434 | 320 | 25 | 89 |
| id_role | 742 | 559 | 136 | 47 |
| language | 196 | 167 | 1 | 28 |
| lookalike | 1528 | 1374 | 0 | 154 |
| misleading | 109 | 90 | 5 | 14 |
| off_list | 209 | 172 | 3 | 34 |
| several | 135 | 108 | 14 | 13 |
| size | 396 | 349 | 3 | 44 |
| wrapper_first | 309 | 263 | 18 | 28 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bilingual | 114 | 103 | 0 | 11 |
| blurred | 37 | 16 | 3 | 18 |
| copy | 189 | 161 | 12 | 16 |
| damaged | 29 | 0 | 0 | 29 |
| empty | 30 | 0 | 0 | 30 |
| exif_turned | 19 | 16 | 1 | 2 |
| form:csv | 6 | 5 | 0 | 1 |
| form:docx_pictures | 44 | 33 | 5 | 6 |
| form:docx_text | 189 | 187 | 1 | 1 |
| form:eml | 144 | 120 | 18 | 6 |
| form:jpg | 530 | 447 | 33 | 50 |
| form:png | 185 | 165 | 9 | 11 |
| form:pptx_pictures | 38 | 38 | 0 | 0 |
| form:rtf | 2 | 2 | 0 | 0 |
| form:scanned_pdf | 674 | 555 | 43 | 76 |
| form:tiff | 301 | 266 | 18 | 17 |
| form:txt | 67 | 30 | 0 | 37 |
| form:typed_pdf | 720 | 566 | 33 | 121 |
| form:xlsx | 120 | 120 | 0 | 0 |
| form:zip | 6 | 0 | 0 | 6 |
| glare | 43 | 35 | 4 | 4 |
| handwriting | 20 | 19 | 0 | 1 |
| id:back_only | 70 | 51 | 17 | 2 |
| id:both_sides | 156 | 95 | 45 | 16 |
| id:context | 352 | 294 | 37 | 21 |
| id:front_only | 94 | 49 | 44 | 1 |
| id:masked | 30 | 12 | 17 | 1 |
| id:no_context | 390 | 265 | 99 | 26 |
| id:same_doc_both_roles | 11 | 3 | 6 | 2 |
| lang:hi | 38 | 30 | 1 | 7 |
| lang:mr | 21 | 16 | 0 | 5 |
| lang:ta | 23 | 18 | 0 | 5 |
| locked | 51 | 0 | 0 | 51 |
| long | 389 | 343 | 3 | 43 |
| lookalike:bank_card | 536 | 453 | 0 | 83 |
| lookalike:gst_invoice | 22 | 22 | 0 | 0 |
| lookalike:itr_audit | 250 | 220 | 0 | 30 |
| lookalike:legal_family | 267 | 257 | 0 | 10 |
| lookalike:loan_ccapp | 328 | 314 | 0 | 14 |
| lookalike:provisional | 14 | 13 | 0 | 1 |
| lookalike:x_xii | 111 | 95 | 0 | 16 |
| low_res | 45 | 36 | 2 | 7 |
| name:informative | 480 | 420 | 7 | 53 |
| name:misleading | 94 | 77 | 5 | 12 |
| name:uninformative | 2452 | 2037 | 148 | 267 |
| off:account_opening_form | 10 | 10 | 0 | 0 |
| off:blank_page | 16 | 0 | 0 | 16 |
| off:cancelled_cheque | 14 | 14 | 0 | 0 |
| off:degree_certificate | 9 | 9 | 0 | 0 |
| off:form16 | 13 | 13 | 0 | 0 |
| off:form26as | 21 | 20 | 0 | 1 |
| off:gst_invoice | 22 | 22 | 0 | 0 |
| off:house_photo | 13 | 0 | 0 | 13 |
| off:insurance_policy | 19 | 17 | 0 | 2 |
| off:provisional_accounts | 14 | 13 | 0 | 1 |
| off:ration_card | 15 | 15 | 0 | 0 |
| off:salary_certificate | 16 | 13 | 3 | 0 |
| off:semester_marksheet | 14 | 14 | 0 | 0 |
| off:utility_bill | 13 | 12 | 0 | 1 |
| photocopy | 41 | 29 | 5 | 7 |
| poor | 309 | 209 | 19 | 81 |
| several:email_attachments | 46 | 27 | 13 | 6 |
| several:loan_file | 44 | 37 | 0 | 7 |
| several:pan_aadhaar | 45 | 44 | 1 | 0 |
| skewed | 47 | 38 | 2 | 7 |
| source:generated | 2937 | 2469 | 153 | 315 |
| source:public | 57 | 33 | 7 | 17 |
| source:readymade | 32 | 32 | 0 | 0 |
| stamp_over_text | 54 | 45 | 3 | 6 |
| turned | 120 | 103 | 6 | 11 |
| very_long | 7 | 6 | 0 | 1 |
| wrapper:cover_letter | 47 | 36 | 0 | 11 |
| wrapper:email_body | 144 | 120 | 18 | 6 |
| wrapper:fax_sheet | 46 | 39 | 0 | 7 |
| wrapper:report_cover | 3 | 3 | 0 | 0 |
| wrapper:stamp_paper | 69 | 65 | 0 | 4 |
| wrong_extension | 15 | 13 | 0 | 2 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 2937 | 2469 | 153 | 315 |
| public | 57 | 33 | 7 | 17 |
| readymade | 32 | 32 | 0 | 0 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 534 | 425 | 35 | 74 |
| seen | 2492 | 2109 | 125 | 258 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 2236 | 1916 | 51 | 269 |
| hi | 38 | 30 | 1 | 7 |
| hi+en | 616 | 470 | 107 | 39 |
| mr | 21 | 16 | 0 | 5 |
| mr+en | 6 | 6 | 0 | 0 |
| ta | 23 | 18 | 0 | 5 |
| ta+en | 86 | 78 | 1 | 7 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| docx | 233 | 220 | 6 | 7 |
| eml | 144 | 120 | 18 | 6 |
| jpg | 530 | 447 | 33 | 50 |
| other | 81 | 7 | 0 | 74 |
| pdf | 1364 | 1121 | 76 | 167 |
| png | 185 | 165 | 9 | 11 |
| pptx | 38 | 38 | 0 | 0 |
| tiff | 301 | 266 | 18 | 17 |
| txt | 30 | 30 | 0 | 0 |
| xlsx | 120 | 120 | 0 | 0 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 70 | 51 | 17 | 2 |
| aadhaar_both | 82 | 63 | 14 | 5 |
| aadhaar_front | 94 | 49 | 44 | 1 |
| account_opening_form | 10 | 10 | 0 | 0 |
| agreement_to_sell | 13 | 13 | 0 | 0 |
| annual_report | 9 | 9 | 0 | 0 |
| aoa | 12 | 12 | 0 | 0 |
| audit_consolidated | 15 | 15 | 0 | 0 |
| audit_full | 12 | 9 | 0 | 3 |
| audit_llp | 14 | 12 | 0 | 2 |
| audit_small | 12 | 12 | 0 | 0 |
| bank_a | 82 | 75 | 0 | 7 |
| bank_b | 93 | 76 | 0 | 17 |
| bank_c | 82 | 76 | 0 | 6 |
| bank_d | 26 | 24 | 0 | 2 |
| bank_e | 105 | 75 | 0 | 30 |
| blank_page | 16 | 0 | 0 | 16 |
| board_resolution | 11 | 11 | 0 | 0 |
| cancelled_cheque | 14 | 14 | 0 | 0 |
| card_a | 29 | 27 | 0 | 2 |
| card_b | 41 | 30 | 0 | 11 |
| card_c | 26 | 26 | 0 | 0 |
| card_d | 21 | 21 | 0 | 0 |
| card_e | 31 | 23 | 0 | 8 |
| ccapp_a | 28 | 28 | 0 | 0 |
| ccapp_b | 23 | 23 | 0 | 0 |
| ccapp_c | 13 | 13 | 0 | 0 |
| ccapp_d | 16 | 14 | 0 | 2 |
| ccapp_e | 31 | 29 | 0 | 2 |
| coi | 2 | 2 | 0 | 0 |
| degree_certificate | 9 | 9 | 0 | 0 |
| dl_a | 38 | 29 | 7 | 2 |
| dl_b | 32 | 25 | 6 | 1 |
| eaadhaar_letter | 74 | 32 | 31 | 11 |
| form16 | 13 | 13 | 0 | 0 |
| form26as | 21 | 20 | 0 | 1 |
| gst_invoice | 22 | 22 | 0 | 0 |
| gst_reg06 | 15 | 15 | 0 | 0 |
| gst_reg06_amended | 22 | 22 | 0 | 0 |
| gstr1_summary | 23 | 22 | 0 | 1 |
| gstr3b | 8 | 8 | 0 | 0 |
| gstr9_annual | 17 | 17 | 0 | 0 |
| house_photo | 13 | 0 | 0 | 13 |
| insurance_policy | 19 | 17 | 0 | 2 |
| itr1_a | 41 | 31 | 0 | 10 |
| itr4_a | 32 | 27 | 0 | 5 |
| itr_comp_a | 43 | 42 | 0 | 1 |
| itrv_a | 29 | 25 | 0 | 4 |
| itrv_b | 43 | 38 | 0 | 5 |
| leave_licence | 6 | 6 | 0 | 0 |
| loan_a | 65 | 62 | 0 | 3 |
| loan_agreement | 26 | 22 | 0 | 4 |
| loan_b | 62 | 56 | 0 | 6 |
| loan_c | 18 | 18 | 0 | 0 |
| loan_d | 57 | 56 | 0 | 1 |
| loan_e | 15 | 15 | 0 | 0 |
| moa | 15 | 15 | 0 | 0 |
| mortgage_deed | 13 | 13 | 0 | 0 |
| none | 165 | 108 | 14 | 43 |
| pan_a | 73 | 65 | 0 | 8 |
| pan_b | 61 | 55 | 0 | 6 |
| pan_company | 70 | 64 | 0 | 6 |
| partnership_deed | 6 | 6 | 0 | 0 |
| passport_address | 13 | 12 | 1 | 0 |
| passport_data | 45 | 27 | 15 | 3 |
| power_of_attorney | 24 | 22 | 0 | 2 |
| provisional_accounts | 14 | 13 | 0 | 1 |
| public:bob | 2 | 1 | 0 | 1 |
| public:dmeast | 1 | 1 | 0 | 0 |
| public:gstgyaan | 2 | 2 | 0 | 0 |
| public:hcc | 2 | 1 | 0 | 1 |
| public:hsbc | 5 | 1 | 1 | 3 |
| public:ngdrs | 4 | 3 | 0 | 1 |
| public:olaelectric | 6 | 4 | 1 | 1 |
| public:pnb | 1 | 1 | 0 | 0 |
| public:rbl | 2 | 1 | 0 | 1 |
| public:referencer | 1 | 1 | 0 | 0 |
| public:ril | 3 | 3 | 0 | 0 |
| public:scbank | 4 | 0 | 3 | 1 |
| public:startupindia | 6 | 4 | 1 | 1 |
| public:taxguru | 1 | 1 | 0 | 0 |
| public:taxindiaonline | 3 | 3 | 0 | 0 |
| public:unionbank | 9 | 2 | 1 | 6 |
| public:webtel | 3 | 3 | 0 | 0 |
| public:wipro | 2 | 1 | 0 | 1 |
| ration_card | 15 | 15 | 0 | 0 |
| ready:bank_statements | 16 | 16 | 0 | 0 |
| ready:itr | 16 | 16 | 0 | 0 |
| rent_agreement | 26 | 24 | 0 | 2 |
| salary_certificate | 16 | 13 | 3 | 0 |
| sale_deed_en | 14 | 14 | 0 | 0 |
| sale_deed_hi | 17 | 16 | 0 | 1 |
| sale_deed_mr | 16 | 16 | 0 | 0 |
| sale_deed_ta | 16 | 16 | 0 | 0 |
| semester_marksheet | 14 | 14 | 0 | 0 |
| service_agreement | 26 | 26 | 0 | 0 |
| slip_a | 48 | 44 | 0 | 4 |
| slip_b | 66 | 53 | 0 | 13 |
| slip_c | 57 | 52 | 0 | 5 |
| slip_d | 11 | 8 | 0 | 3 |
| slip_e | 66 | 54 | 0 | 12 |
| title_report | 11 | 10 | 0 | 1 |
| utility_bill | 13 | 12 | 0 | 1 |
| valuation_report | 13 | 13 | 0 | 0 |
| voter_a | 39 | 39 | 0 | 0 |
| voter_b | 47 | 44 | 1 | 2 |
| x_board_a | 10 | 10 | 0 | 0 |
| x_board_b | 8 | 7 | 0 | 1 |
| x_board_c | 12 | 12 | 0 | 0 |
| x_grades | 12 | 11 | 0 | 1 |
| x_migration | 14 | 12 | 0 | 2 |
| xii_board_a | 9 | 9 | 0 | 0 |
| xii_board_b | 9 | 5 | 0 | 4 |
| xii_board_c | 12 | 7 | 0 | 5 |
| xii_stream | 13 | 11 | 0 | 2 |
| xii_supp | 12 | 11 | 0 | 1 |
