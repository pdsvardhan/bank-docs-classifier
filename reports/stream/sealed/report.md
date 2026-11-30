# Stream report: sealed test data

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
| split | sealed |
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
| pilot_files | 980 |
| pilot_share | 0.25 |
| person_share | 0.5 |
| trained_on | 373 |
| spot_share | 0.1 |
| stronger_reader | routed[rapidocr-3.10.0-none|rapidocr-3.10.0-none] |

## The brief's bars

| Bar | The brief asks | This run | Met |
|---|---|---|---|
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | 0.917 | yes |
| The same, with identity and address proofs as one type |  | 0.939 |  |
| Macro-F1 over the files the system labelled itself |  | 0.973 |  |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | 0.890 | no |
| The same, with identity and address as two types |  | 0.774 |  |
| Projected bill for 5,000,000 files | at most ₹1,00,000 | ₹91,327 | yes |
| Files sent to a person | to be reported | 465 of 3020 (15%) |  |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 3020 | 2390 | 165 | 396 | 69 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.92 |
| A file sent to a person is left out | 0.97 |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 401 | 1.00 (0.99 to 1.00) | 0.81 (0.77 to 0.85) | 0.90 |
| Legal Contract | 112 | 1.00 (0.96 to 1.00) | 0.89 (0.82 to 0.94) | 0.94 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 426 | 0.83 (0.79 to 0.87) | 0.70 (0.66 to 0.75) | 0.76 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 367 | 0.81 (0.76 to 0.85) | 0.74 (0.70 to 0.79) | 0.78 |
| Loan application form | 280 | 1.00 (0.98 to 1.00) | 0.93 (0.89 to 0.95) | 0.96 |
| Salary Slip | 264 | 0.98 (0.94 to 0.99) | 0.77 (0.71 to 0.82) | 0.86 |
| ITR | 210 | 0.99 (0.97 to 1.00) | 0.89 (0.84 to 0.92) | 0.94 |
| Property & Collateral Documents (sale deed, title, valuation report) | 119 | 1.00 (0.97 to 1.00) | 0.94 (0.88 to 0.97) | 0.97 |
| Credit Card Application | 113 | 1.00 (0.96 to 1.00) | 0.86 (0.78 to 0.91) | 0.92 |
| Credit Card statement | 154 | 1.00 (0.97 to 1.00) | 0.75 (0.68 to 0.81) | 0.86 |
| Class 10 Marksheet | 54 | 0.98 (0.90 to 1.00) | 0.93 (0.82 to 0.97) | 0.95 |
| Class 12 Marksheet | 59 | 1.00 (0.94 to 1.00) | 0.95 (0.86 to 0.98) | 0.97 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 48 | 1.00 (0.92 to 1.00) | 0.94 (0.83 to 0.98) | 0.97 |
| GST Registration / GST Return | 89 | 0.99 (0.94 to 1.00) | 0.98 (0.92 to 0.99) | 0.98 |
| Audited Financial Statements (Balance Sheet / P&L) | 67 | 1.00 (0.94 to 1.00) | 0.97 (0.90 to 0.99) | 0.98 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 326 | 1.00 (0.99 to 1.00) | 1.00 (0.99 to 1.00) | 1.00 |
| Legal Contract | 101 | 1.00 (0.96 to 1.00) | 0.99 (0.95 to 1.00) | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 363 | 0.83 (0.79 to 0.87) | 0.83 (0.78 to 0.86) | 0.83 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 334 | 0.81 (0.76 to 0.85) | 0.82 (0.77 to 0.86) | 0.81 |
| Loan application form | 259 | 1.00 (0.98 to 1.00) | 1.00 (0.99 to 1.00) | 1.00 |
| Salary Slip | 203 | 0.98 (0.94 to 0.99) | 1.00 (0.98 to 1.00) | 0.99 |
| ITR | 186 | 0.99 (0.97 to 1.00) | 1.00 (0.98 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 112 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Credit Card Application | 97 | 1.00 (0.96 to 1.00) | 1.00 (0.96 to 1.00) | 1.00 |
| Credit Card statement | 116 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Class 10 Marksheet | 50 | 0.98 (0.90 to 1.00) | 1.00 (0.93 to 1.00) | 0.99 |
| Class 12 Marksheet | 57 | 1.00 (0.94 to 1.00) | 0.98 (0.91 to 1.00) | 0.99 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 45 | 1.00 (0.92 to 1.00) | 1.00 (0.92 to 1.00) | 1.00 |
| GST Registration / GST Return | 87 | 0.99 (0.94 to 1.00) | 1.00 (0.96 to 1.00) | 0.99 |
| Audited Financial Statements (Balance Sheet / P&L) | 65 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |

## Critical types

The first column is the one held against the brief's 0.90: a critical file that went to a person was not found by the system.

| Type | Recall, a file sent to a person counted as missed | Recall, a file sent to a person not counted as missed |
|---|---|---|
| Legal Contract | 0.89 | 0.99 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 0.70 | 0.85 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 0.74 | 0.83 |
| Property & Collateral Documents (sale deed, title, valuation report) | 0.94 | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 0.94 | 1.00 |

- All critical types together: 0.77 counted as missed, 0.88 not counted as missed.
- Identity and address as one family: 0.88 counted as missed, 1.00 not counted as missed.
- All critical types together, with identity and address as one family: 0.89 counted as missed.

## Files that are none of the 15

- 257 files: 146 labelled none of the 15, 103 sent to a person.
- Wrongly given one of the 15 as a label: Proof of Address 1, Salary Slip 5, ITR 1, GST Registration / GST Return 1
- Files of the 15 labelled none of the 15, which is a miss: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 22 |
| empty | 69 |
| locked | 48 |
| several_parts | 8 |
| spend_cap | 134 |
| unsupported | 6 |
| unsure | 178 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| critical_hint | 4 |
| disagree | 33 |
| no_sign | 141 |

## The LLM

- Model: ollama:qwen3:4b:seed7, a free local model standing in for the brief's LLM API.
- Asked about 611 of 3020 run files (20%), in 625 calls.
- Tokens read 398,447, written 9,565: ₹9.6076 at the brief's rates, ₹0.0154 a call.
- Calls made by the pilot: 651 (₹11.7204); by the spot-checks: 203 (₹4.8102).
- The laptop's time for the stand-in is not billed: it is not part of the design being priced.

## Second looks

What files the cheap checks could not settle were given, and how many of those files ended with a label.

| Second look | Files | Ended with a label |
|---|---|---|
| Each attachment of an email judged | 38 | 30 |
| The LLM asked again, with more text | 11 | 7 |
| The LLM asked | 580 | 410 |
| The next pages read | 152 | 132 |
| Page one read again, sharper | 372 | 188 |
| Page one read by the stronger reader | 247 | 105 |

## How labels were decided

| Decided by | Labels | Right | Wrong |
|---|---|---|---|
| From an email's attachments | 30 | 24 | 6 |
| Signs and small model agreed | 1604 | 1604 | 0 |
| ID role: from what else is in the folder | 99 | 87 | 12 |
| ID role: the pilot's usual role for that kind | 71 | 45 | 26 |
| ID role: the kind has only one | 9 | 8 | 1 |
| The LLM, with a cheap check agreeing | 381 | 372 | 9 |
| ID role: from the file's name | 36 | 35 | 1 |
| ID role: from the side that shows | 191 | 112 | 79 |

## Budget dial

- Money the run could plan with: ₹47.9874 (₹0.017374 a file, after the projection's buffer and the pilot's fixed cost).
- Files settled at each level: level 1: 1442 files, level 2: 1320 files.
- After 275 files the spot-checks made the run stricter by one target.

| Files done | Forecast for the run | Level from then |
|---|---|---|
| 55 | ₹112.5372 | 2 |
| 110 | ₹27.5171 | 1 |
| 165 | ₹64.8380 | 2 |
| 220 | ₹23.4243 | 1 |
| 275 | ₹91.2009 | 2 |
| 330 | ₹24.1831 | 1 |
| 385 | ₹88.1762 | 2 |
| 440 | ₹29.2570 | 1 |
| 550 | ₹60.5420 | 2 |
| 605 | ₹32.0353 | 1 |
| 660 | ₹52.1535 | 2 |
| 715 | ₹29.1534 | 1 |
| 770 | ₹73.4519 | 2 |
| 825 | ₹31.4898 | 1 |
| 880 | ₹58.2221 | 2 |
| 935 | ₹33.6726 | 1 |
| 990 | ₹63.9304 | 2 |
| 1045 | ₹38.9705 | 1 |
| 1100 | ₹72.4862 | 2 |
| 1155 | ₹32.5699 | 1 |
| 1210 | ₹59.3452 | 2 |
| 1265 | ₹35.9234 | 1 |
| 1320 | ₹61.1832 | 2 |
| 1375 | ₹36.1706 | 1 |
| 1430 | ₹79.2270 | 2 |
| 1485 | ₹36.4040 | 1 |
| 1540 | ₹52.6043 | 2 |
| 1595 | ₹39.6452 | 1 |
| 1650 | ₹56.0625 | 2 |
| 1705 | ₹39.7900 | 1 |
| 1760 | ₹51.9106 | 2 |
| 1815 | ₹39.5268 | 1 |
| 1870 | ₹51.7524 | 2 |
| 1925 | ₹40.5736 | 1 |
| 1980 | ₹49.5046 | 2 |
| 2255 | ₹40.5307 | 1 |
| 2310 | ₹52.8540 | 2 |
| 2365 | ₹42.5567 | 1 |
| 2475 | ₹48.3809 | 2 |
| 2530 | ₹44.8783 | 1 |
| 2762 | ₹46.8956 | 1 |

## Spot-checks

- 203 accepted files got a thorough second look (10% in the prototype; the bill prices 0.5%).
- 32 disagreed. The LLM giving the second look had not met the accept target in the pilot, so its disagreement was counted but did not unseat a label.

## Pilot and cut-offs

- 921 pilot files, 460 labelled by a person.
- The LLM's label on a long passage matched the person's on 285 of 373 (76%).
- That is under the accept target, so the small model learned from the person's labels only: taught by a weaker LLM it copies the LLM's mistakes.
- Cut-offs rest on 227 person-labelled files where signs and small model agreed; 0 of them were critical files called something else.
- Where the LLM and a cheap check named the same type, they were right on 66 of 70 pilot files the cheap checks could not settle.
- The LLM alone on those files, by text limit: 300 tokens: 69 of 110, 600 tokens: 69 of 110, 1200 tokens: 69 of 110. Smallest limit as good as the best: 300 tokens.
- A picture with fewer than 22 words is read again.
- Page one alone gave another label than the longer passage on 24% of longer files.
- Usual role of each ID kind: aadhaar Proof of Address, driving_licence Proof of Address, passport Proof of Address

| Accept target | Lowest confidence that meets it | Critical-hint cut-off |
|---|---|---|
| 0.95 | 0.15 | off: no critical file was missed |
| 0.97 | 0.15 | off: no critical file was missed |
| 0.98 | 0.15 | off: no critical file was missed |
| 0.99 | cannot be certified | off: no critical file was missed |

## People

- 465 of 3020 run files (15%) went to a person. At that rate 5,000,000 files send about 769,868 to a person.
- 460 pilot files were labelled by a person; that number is fixed and does not grow with the bucket.

## The bill by step, for 5,000,000 files

At this stream's mix of formats and before the buffer; the projection further down weights formats as the brief does.

| Step | Rupees |
|---|---|
| decide | ₹138 |
| fix:attachments | ₹64 |
| fix:pages | ₹1,021 |
| fix:reread | ₹7,916 |
| fix:strong | ₹36,944 |
| llm | ₹15,483 |
| llm:deeper | ₹424 |
| ocr | ₹14,174 |
| open | ₹908 |
| read | ₹151 |
| spot:fix:pages | ₹21 |
| spot:llm | ₹398 |
| pilot (fixed) | ₹86 |

## Cost

- Total: ₹67.5182 (pilot ₹15.8141, run ₹51.7041)
- Per run file: ₹0.017121
- Per run file as the bill prices it, with spot-checks at the design's share: ₹0.015528

| Step | Rupees |
|---|---|
| decide | 0.0834 |
| fix:attachments | 0.0384 |
| fix:pages | 0.6167 |
| fix:reread | 4.7814 |
| fix:strong | 22.3142 |
| llm | 9.3516 |
| llm:deeper | 0.2559 |
| ocr | 8.5612 |
| open | 0.5483 |
| pilot:cutoffs | 0.1534 |
| pilot:fix:pages | 0.8098 |
| pilot:llm | 11.7204 |
| pilot:ocr | 2.8863 |
| pilot:open | 0.1955 |
| pilot:read | 0.0304 |
| pilot:train | 0.0183 |
| read | 0.0911 |
| spot:fix:pages | 0.2514 |
| spot:llm | 4.8102 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000075 |
| picture | 0.024424 |
| text | 0.007180 |

| Format | Rupees per file |
|---|---|
| csv | 0.036606 |
| docx | 0.007010 |
| eml | 0.008631 |
| jpg | 0.025423 |
| pdf | 0.016953 |
| png | 0.015413 |
| pptx | 0.012562 |
| rtf | 0.000323 |
| tiff | 0.023167 |
| txt | 0.015592 |
| xlsx | 0.012674 |
| zip | 0.000033 |

## OCR

- Pages read: 1680
- Seconds per page on this laptop: mean 2.29, median 2.05

| Source of the page | Pages | Mean seconds a page |
|---|---|---|
| generated | 1638 | 2.23 |
| public | 20 | 4.97 |
| readymade | 22 | 4.71 |

## Projected bill for 5,000,000 files

- Before buffer: ₹79,415
- 15% buffer: ₹11,912
- Total: ₹91,327, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: none
- If every picture took as long to read as the real public pages in this run (4.97 seconds against 2.23 for generated pages, over 20 pages): ₹177,923, over the cap

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 100 | 0 | 0 | 100 |
| duplicates | 185 | 156 | 5 | 24 |
| hard_to_read | 453 | 290 | 29 | 134 |
| id_role | 734 | 529 | 117 | 88 |
| language | 194 | 161 | 0 | 33 |
| lookalike | 1525 | 1321 | 3 | 201 |
| misleading | 118 | 88 | 8 | 22 |
| off_list | 219 | 146 | 6 | 67 |
| several | 132 | 110 | 7 | 15 |
| size | 373 | 335 | 0 | 38 |
| wrapper_first | 310 | 268 | 11 | 31 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bilingual | 125 | 109 | 0 | 16 |
| blurred | 56 | 20 | 3 | 33 |
| copy | 185 | 156 | 5 | 24 |
| damaged | 22 | 0 | 0 | 22 |
| empty | 30 | 0 | 0 | 30 |
| exif_turned | 24 | 17 | 2 | 5 |
| form:csv | 7 | 5 | 0 | 2 |
| form:docx_pictures | 38 | 35 | 1 | 2 |
| form:docx_text | 198 | 196 | 2 | 0 |
| form:eml | 148 | 129 | 11 | 8 |
| form:jpg | 536 | 414 | 24 | 98 |
| form:png | 180 | 147 | 7 | 26 |
| form:pptx_pictures | 48 | 47 | 0 | 1 |
| form:rtf | 4 | 3 | 0 | 1 |
| form:scanned_pdf | 702 | 546 | 47 | 109 |
| form:tiff | 289 | 219 | 16 | 54 |
| form:txt | 71 | 34 | 0 | 37 |
| form:typed_pdf | 673 | 530 | 26 | 117 |
| form:xlsx | 120 | 116 | 0 | 4 |
| form:zip | 6 | 0 | 0 | 6 |
| glare | 42 | 33 | 3 | 6 |
| handwriting | 16 | 16 | 0 | 0 |
| id:back_only | 70 | 52 | 12 | 6 |
| id:both_sides | 144 | 86 | 46 | 12 |
| id:context | 375 | 281 | 43 | 51 |
| id:front_only | 78 | 47 | 19 | 12 |
| id:masked | 26 | 20 | 5 | 1 |
| id:no_context | 359 | 248 | 74 | 37 |
| id:same_doc_both_roles | 9 | 8 | 1 | 0 |
| lang:hi | 31 | 22 | 0 | 9 |
| lang:mr | 23 | 18 | 0 | 5 |
| lang:ta | 15 | 12 | 0 | 3 |
| locked | 48 | 0 | 0 | 48 |
| long | 364 | 326 | 0 | 38 |
| lookalike:bank_card | 531 | 420 | 0 | 111 |
| lookalike:gst_invoice | 17 | 0 | 1 | 16 |
| lookalike:itr_audit | 255 | 231 | 0 | 24 |
| lookalike:legal_family | 254 | 236 | 1 | 17 |
| lookalike:loan_ccapp | 338 | 312 | 0 | 26 |
| lookalike:provisional | 17 | 16 | 0 | 1 |
| lookalike:x_xii | 113 | 106 | 1 | 6 |
| low_res | 36 | 24 | 3 | 9 |
| name:informative | 504 | 414 | 12 | 78 |
| name:misleading | 102 | 74 | 8 | 20 |
| name:uninformative | 2414 | 1933 | 114 | 367 |
| off:account_opening_form | 11 | 1 | 0 | 10 |
| off:blank_page | 19 | 0 | 0 | 19 |
| off:cancelled_cheque | 14 | 13 | 0 | 1 |
| off:degree_certificate | 12 | 11 | 0 | 1 |
| off:form16 | 20 | 20 | 0 | 0 |
| off:form26as | 13 | 12 | 0 | 1 |
| off:gst_invoice | 17 | 0 | 1 | 16 |
| off:house_photo | 14 | 0 | 0 | 14 |
| off:insurance_policy | 14 | 13 | 0 | 1 |
| off:provisional_accounts | 17 | 16 | 0 | 1 |
| off:ration_card | 12 | 11 | 0 | 1 |
| off:salary_certificate | 17 | 11 | 5 | 1 |
| off:semester_marksheet | 24 | 24 | 0 | 0 |
| off:utility_bill | 15 | 14 | 0 | 1 |
| photocopy | 54 | 44 | 3 | 7 |
| poor | 335 | 193 | 23 | 119 |
| several:email_attachments | 39 | 25 | 6 | 8 |
| several:loan_file | 45 | 41 | 0 | 4 |
| several:pan_aadhaar | 48 | 44 | 1 | 3 |
| skewed | 47 | 30 | 6 | 11 |
| source:generated | 2951 | 2372 | 132 | 447 |
| source:public | 35 | 15 | 2 | 18 |
| source:readymade | 34 | 34 | 0 | 0 |
| stamp_over_text | 53 | 40 | 5 | 8 |
| turned | 113 | 82 | 4 | 27 |
| very_long | 9 | 9 | 0 | 0 |
| wrapper:cover_letter | 47 | 37 | 0 | 10 |
| wrapper:email_body | 148 | 129 | 11 | 8 |
| wrapper:fax_sheet | 52 | 40 | 0 | 12 |
| wrapper:report_cover | 5 | 5 | 0 | 0 |
| wrapper:stamp_paper | 58 | 57 | 0 | 1 |
| wrong_extension | 16 | 14 | 0 | 2 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 2951 | 2372 | 132 | 447 |
| public | 35 | 15 | 2 | 18 |
| readymade | 34 | 34 | 0 | 0 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 510 | 389 | 36 | 85 |
| seen | 2510 | 2032 | 98 | 380 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 2270 | 1851 | 54 | 365 |
| hi | 31 | 22 | 0 | 9 |
| hi+en | 600 | 444 | 79 | 77 |
| mr | 23 | 18 | 0 | 5 |
| mr+en | 7 | 6 | 0 | 1 |
| ta | 15 | 12 | 0 | 3 |
| ta+en | 74 | 68 | 1 | 5 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| docx | 236 | 231 | 3 | 2 |
| eml | 148 | 129 | 11 | 8 |
| jpg | 536 | 414 | 24 | 98 |
| other | 84 | 8 | 0 | 76 |
| pdf | 1345 | 1076 | 73 | 196 |
| png | 180 | 147 | 7 | 26 |
| pptx | 48 | 47 | 0 | 1 |
| tiff | 289 | 219 | 16 | 54 |
| txt | 34 | 34 | 0 | 0 |
| xlsx | 120 | 116 | 0 | 4 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 70 | 52 | 12 | 6 |
| aadhaar_both | 57 | 41 | 16 | 0 |
| aadhaar_front | 78 | 47 | 19 | 12 |
| account_opening_form | 11 | 1 | 0 | 10 |
| agreement_to_sell | 12 | 12 | 0 | 0 |
| annual_report | 9 | 9 | 0 | 0 |
| aoa | 7 | 6 | 0 | 1 |
| audit_consolidated | 16 | 16 | 0 | 0 |
| audit_full | 12 | 11 | 0 | 1 |
| audit_llp | 15 | 15 | 0 | 0 |
| audit_small | 12 | 12 | 0 | 0 |
| bank_a | 75 | 72 | 0 | 3 |
| bank_b | 105 | 72 | 0 | 33 |
| bank_c | 80 | 75 | 0 | 5 |
| bank_d | 22 | 18 | 0 | 4 |
| bank_e | 98 | 68 | 0 | 30 |
| blank_page | 19 | 0 | 0 | 19 |
| board_resolution | 8 | 7 | 0 | 1 |
| cancelled_cheque | 14 | 13 | 0 | 1 |
| card_a | 30 | 26 | 0 | 4 |
| card_b | 31 | 18 | 0 | 13 |
| card_c | 29 | 26 | 0 | 3 |
| card_d | 36 | 30 | 0 | 6 |
| card_e | 25 | 15 | 0 | 10 |
| ccapp_a | 27 | 23 | 0 | 4 |
| ccapp_b | 27 | 20 | 0 | 7 |
| ccapp_c | 17 | 16 | 0 | 1 |
| ccapp_d | 21 | 20 | 0 | 1 |
| ccapp_e | 17 | 15 | 0 | 2 |
| coi | 7 | 7 | 0 | 0 |
| degree_certificate | 12 | 11 | 0 | 1 |
| dl_a | 45 | 27 | 15 | 3 |
| dl_b | 34 | 25 | 8 | 1 |
| eaadhaar_letter | 87 | 45 | 30 | 12 |
| form16 | 20 | 20 | 0 | 0 |
| form26as | 13 | 12 | 0 | 1 |
| gst_invoice | 17 | 0 | 1 | 16 |
| gst_reg06 | 14 | 14 | 0 | 0 |
| gst_reg06_amended | 20 | 20 | 0 | 0 |
| gstr1_summary | 22 | 21 | 0 | 1 |
| gstr3b | 16 | 15 | 0 | 1 |
| gstr9_annual | 16 | 16 | 0 | 0 |
| house_photo | 14 | 0 | 0 | 14 |
| insurance_policy | 14 | 13 | 0 | 1 |
| itr1_a | 44 | 41 | 0 | 3 |
| itr4_a | 39 | 32 | 0 | 7 |
| itr_comp_a | 34 | 29 | 0 | 5 |
| itrv_a | 38 | 32 | 0 | 6 |
| itrv_b | 36 | 34 | 0 | 2 |
| leave_licence | 7 | 6 | 0 | 1 |
| loan_a | 53 | 52 | 0 | 1 |
| loan_agreement | 23 | 18 | 1 | 4 |
| loan_b | 72 | 66 | 0 | 6 |
| loan_c | 22 | 22 | 0 | 0 |
| loan_d | 68 | 65 | 0 | 3 |
| loan_e | 14 | 13 | 0 | 1 |
| moa | 11 | 11 | 0 | 0 |
| mortgage_deed | 18 | 18 | 0 | 0 |
| none | 162 | 110 | 7 | 45 |
| pan_a | 64 | 50 | 1 | 13 |
| pan_b | 78 | 67 | 0 | 11 |
| pan_company | 68 | 53 | 0 | 15 |
| partnership_deed | 11 | 11 | 0 | 0 |
| passport_address | 17 | 15 | 2 | 0 |
| passport_data | 47 | 25 | 13 | 9 |
| power_of_attorney | 26 | 24 | 0 | 2 |
| provisional_accounts | 17 | 16 | 0 | 1 |
| public:abcaus | 1 | 0 | 0 | 1 |
| public:hcc | 2 | 0 | 0 | 2 |
| public:hsbc | 6 | 1 | 0 | 5 |
| public:ngdrs | 3 | 2 | 0 | 1 |
| public:olaelectric | 3 | 3 | 0 | 0 |
| public:pnb | 1 | 0 | 0 | 1 |
| public:rbl | 3 | 2 | 0 | 1 |
| public:ril | 1 | 0 | 0 | 1 |
| public:scbank | 1 | 0 | 0 | 1 |
| public:startupindia | 3 | 3 | 0 | 0 |
| public:taxindiaonline | 1 | 1 | 0 | 0 |
| public:unionbank | 7 | 0 | 2 | 5 |
| public:webtel | 1 | 1 | 0 | 0 |
| public:wipro | 2 | 2 | 0 | 0 |
| ration_card | 12 | 11 | 0 | 1 |
| ready:bank_statements | 18 | 18 | 0 | 0 |
| ready:itr | 16 | 16 | 0 | 0 |
| rent_agreement | 26 | 24 | 0 | 2 |
| salary_certificate | 17 | 11 | 5 | 1 |
| sale_deed_en | 9 | 8 | 0 | 1 |
| sale_deed_hi | 16 | 15 | 0 | 1 |
| sale_deed_mr | 18 | 17 | 0 | 1 |
| sale_deed_ta | 12 | 11 | 0 | 1 |
| semester_marksheet | 24 | 24 | 0 | 0 |
| service_agreement | 27 | 26 | 0 | 1 |
| slip_a | 51 | 44 | 0 | 7 |
| slip_b | 57 | 40 | 0 | 17 |
| slip_c | 63 | 55 | 0 | 8 |
| slip_d | 20 | 12 | 0 | 8 |
| slip_e | 71 | 50 | 0 | 21 |
| title_report | 9 | 8 | 0 | 1 |
| utility_bill | 15 | 14 | 0 | 1 |
| valuation_report | 7 | 7 | 0 | 0 |
| voter_a | 46 | 44 | 0 | 2 |
| voter_b | 38 | 33 | 1 | 4 |
| x_board_a | 13 | 10 | 0 | 3 |
| x_board_b | 2 | 1 | 0 | 1 |
| x_board_c | 10 | 10 | 0 | 0 |
| x_grades | 16 | 16 | 0 | 0 |
| x_migration | 13 | 13 | 0 | 0 |
| xii_board_a | 13 | 12 | 1 | 0 |
| xii_board_b | 6 | 4 | 0 | 2 |
| xii_board_c | 12 | 12 | 0 | 0 |
| xii_stream | 17 | 17 | 0 | 0 |
| xii_supp | 11 | 11 | 0 | 0 |
