# Stress set report: development data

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
| set | stress |
| split | dev |
| seed | 7 |
| files | 799 |
| laptop_factor | 2.0 |
| reader | routed[tesseract-5.5.3.20260724-fast-none-turn4-sparse8|tesseract-5.5.3.20260724-fast-none-turn4-sparse8] |
| prep_version | 3 |
| held_out_layouts | audit_consolidated, bank_e, card_e, ccapp_e, eaadhaar_letter, gst_reg06_amended, itrv_b, loan_e, partnership_deed, salary_certificate, service_agreement, slip_e, title_report, voter_b, x_migration, xii_supp |
| pipeline | full |
| llm | ollama:qwen3:4b:seed7 |
| budget_per_file | 0.02 |
| pilot | stream pilot |
| pilot_files | 0 |
| pilot_share | 0.25 |
| person_share | 0.5 |
| trained_on | 383 |
| spot_share | 0.1 |
| stronger_reader | routed[rapidocr-3.10.0-none|rapidocr-3.10.0-none] |

## The brief's bars

| Bar | The brief asks | This run | Met |
|---|---|---|---|
| Macro-F1 over the 15 types, a file sent to a person counted as not classified | at least 0.85 | 0.864 | yes |
| The same, with identity and address proofs as one type |  | 0.898 |  |
| Macro-F1 over the files the system labelled itself |  | 0.951 |  |
| Recall on critical types, a file sent to a person counted as missed, identity and address as one family | at least 0.90 | 0.883 | no |
| The same, with identity and address as two types |  | 0.747 |  |
| Files sent to a person | to be reported | 138 of 799 (17%) |  |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 799 | 624 | 37 | 123 | 15 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.86 |
| A file sent to a person is left out | 0.95 |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 33 | 1.00 (0.85 to 1.00) | 0.67 (0.50 to 0.80) | 0.80 |
| Legal Contract | 30 | 1.00 (0.87 to 1.00) | 0.83 (0.66 to 0.93) | 0.91 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 87 | 0.84 (0.73 to 0.91) | 0.61 (0.50 to 0.71) | 0.71 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 56 | 0.58 (0.46 to 0.69) | 0.68 (0.55 to 0.79) | 0.62 |
| Loan application form | 63 | 1.00 (0.94 to 1.00) | 0.89 (0.79 to 0.95) | 0.94 |
| Salary Slip | 27 | 0.84 (0.65 to 0.94) | 0.78 (0.59 to 0.89) | 0.81 |
| ITR | 30 | 1.00 (0.88 to 1.00) | 0.90 (0.74 to 0.97) | 0.95 |
| Property & Collateral Documents (sale deed, title, valuation report) | 81 | 1.00 (0.95 to 1.00) | 0.89 (0.80 to 0.94) | 0.94 |
| Credit Card Application | 32 | 1.00 (0.88 to 1.00) | 0.84 (0.68 to 0.93) | 0.92 |
| Credit Card statement | 37 | 1.00 (0.88 to 1.00) | 0.76 (0.60 to 0.87) | 0.86 |
| Class 10 Marksheet | 54 | 0.98 (0.89 to 1.00) | 0.83 (0.71 to 0.91) | 0.90 |
| Class 12 Marksheet | 46 | 0.97 (0.85 to 0.99) | 0.70 (0.55 to 0.81) | 0.81 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 27 | 1.00 (0.85 to 1.00) | 0.81 (0.63 to 0.92) | 0.90 |
| GST Registration / GST Return | 25 | 1.00 (0.85 to 1.00) | 0.88 (0.70 to 0.96) | 0.94 |
| Audited Financial Statements (Balance Sheet / P&L) | 48 | 1.00 (0.92 to 1.00) | 0.92 (0.80 to 0.97) | 0.96 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 22 | 1.00 (0.85 to 1.00) | 1.00 (0.85 to 1.00) | 1.00 |
| Legal Contract | 25 | 1.00 (0.87 to 1.00) | 1.00 (0.87 to 1.00) | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 81 | 0.84 (0.73 to 0.91) | 0.65 (0.55 to 0.75) | 0.74 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 48 | 0.58 (0.46 to 0.69) | 0.79 (0.66 to 0.88) | 0.67 |
| Loan application form | 56 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |
| Salary Slip | 21 | 0.84 (0.65 to 0.94) | 1.00 (0.85 to 1.00) | 0.91 |
| ITR | 27 | 1.00 (0.88 to 1.00) | 1.00 (0.88 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 72 | 1.00 (0.95 to 1.00) | 1.00 (0.95 to 1.00) | 1.00 |
| Credit Card Application | 27 | 1.00 (0.88 to 1.00) | 1.00 (0.88 to 1.00) | 1.00 |
| Credit Card statement | 28 | 1.00 (0.88 to 1.00) | 1.00 (0.88 to 1.00) | 1.00 |
| Class 10 Marksheet | 46 | 0.98 (0.89 to 1.00) | 0.98 (0.89 to 1.00) | 0.98 |
| Class 12 Marksheet | 33 | 0.97 (0.85 to 0.99) | 0.97 (0.85 to 0.99) | 0.97 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 22 | 1.00 (0.85 to 1.00) | 1.00 (0.85 to 1.00) | 1.00 |
| GST Registration / GST Return | 22 | 1.00 (0.85 to 1.00) | 1.00 (0.85 to 1.00) | 1.00 |
| Audited Financial Statements (Balance Sheet / P&L) | 44 | 1.00 (0.92 to 1.00) | 1.00 (0.92 to 1.00) | 1.00 |

## Critical types

The first column is the one held against the brief's 0.90: a critical file that went to a person was not found by the system.

| Type | Recall, a file sent to a person counted as missed | Recall, a file sent to a person not counted as missed |
|---|---|---|
| Legal Contract | 0.83 | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 0.61 | 0.68 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 0.68 | 0.82 |
| Property & Collateral Documents (sale deed, title, valuation report) | 0.89 | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 0.81 | 1.00 |

- All critical types together: 0.75 counted as missed, 0.86 not counted as missed.
- Identity and address as one family: 0.90 counted as missed, 1.00 not counted as missed.
- All critical types together, with identity and address as one family: 0.88 counted as missed.

## Files that are none of the 15

- 123 files: 83 labelled none of the 15, 36 sent to a person.
- Wrongly given one of the 15 as a label: Salary Slip 4
- Files of the 15 labelled none of the 15, which is a miss: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 15 |
| empty | 15 |
| locked | 15 |
| several_parts | 3 |
| spend_cap | 37 |
| unsupported | 15 |
| unsure | 38 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| below_cutoff | 1 |
| critical_hint | 3 |
| no_sign | 34 |

## The LLM

- Model: ollama:qwen3:4b:seed7, a free local model standing in for the brief's LLM API.
- Asked about 128 of 799 run files (16%), in 137 calls.
- Tokens read 76,589, written 2,272: ₹1.8849 at the brief's rates, ₹0.0138 a call.
- Calls made by the pilot: 0 (₹0.0000); by the spot-checks: 55 (₹0.8956).
- The laptop's time for the stand-in is not billed: it is not part of the design being priced.

## Second looks

What files the cheap checks could not settle were given, and how many of those files ended with a label.

| Second look | Files | Ended with a label |
|---|---|---|
| Each attachment of an email judged | 20 | 17 |
| The LLM asked again, with more text | 6 | 3 |
| The LLM asked | 113 | 76 |
| The next pages read | 44 | 42 |
| Page one read again, sharper | 99 | 42 |
| Page one read by the stronger reader | 69 | 26 |

## How labels were decided

| Decided by | Labels | Right | Wrong |
|---|---|---|---|
| From an email's attachments | 17 | 16 | 1 |
| Signs and small model agreed | 453 | 453 | 0 |
| ID role: from what else is in the folder | 16 | 11 | 5 |
| ID role: the pilot's usual role for that kind | 19 | 11 | 8 |
| The LLM, with a cheap check agreeing | 75 | 69 | 6 |
| ID role: from the side that shows | 53 | 29 | 24 |

## Budget dial

- Money the run could plan with: ₹12.9565 (₹0.017391 a file, after the projection's buffer and the pilot's fixed cost).
- Files settled at each level: level 1: 430 files, level 2: 315 files.

| Files done | Forecast for the run | Level from then |
|---|---|---|
| 15 | ₹18.8669 | 2 |
| 30 | ₹7.8038 | 1 |
| 45 | ₹11.7895 | 2 |
| 60 | ₹4.2499 | 1 |
| 75 | ₹15.3854 | 2 |
| 90 | ₹5.9675 | 1 |
| 105 | ₹20.2249 | 2 |
| 120 | ₹8.1318 | 1 |
| 135 | ₹12.9899 | 2 |
| 150 | ₹7.5944 | 1 |
| 180 | ₹13.8954 | 2 |
| 195 | ₹6.6118 | 1 |
| 210 | ₹12.0722 | 2 |
| 225 | ₹7.3343 | 1 |
| 240 | ₹17.4584 | 2 |
| 255 | ₹7.1907 | 1 |
| 270 | ₹12.9690 | 2 |
| 285 | ₹6.9979 | 1 |
| 300 | ₹17.8227 | 2 |
| 315 | ₹7.2406 | 1 |
| 330 | ₹18.7927 | 2 |
| 345 | ₹9.3459 | 1 |
| 360 | ₹19.8684 | 2 |
| 375 | ₹9.3032 | 1 |
| 390 | ₹15.0293 | 2 |
| 405 | ₹8.6567 | 1 |
| 420 | ₹20.0269 | 2 |
| 435 | ₹9.2704 | 1 |
| 450 | ₹14.8017 | 2 |
| 465 | ₹10.1105 | 1 |
| 480 | ₹12.4279 | 2 |
| 495 | ₹10.3189 | 1 |
| 510 | ₹15.0493 | 2 |
| 525 | ₹10.7616 | 1 |
| 540 | ₹11.1769 | 2 |
| 555 | ₹10.6394 | 1 |
| 570 | ₹12.6079 | 2 |
| 600 | ₹11.5808 | 1 |
| 660 | ₹13.2008 | 2 |
| 675 | ₹11.9120 | 1 |
| 745 | ₹12.3851 | 1 |

## Spot-checks

- 55 accepted files got a thorough second look (10% in the prototype; the bill prices 0.5%).
- 9 disagreed. The LLM giving the second look had not met the accept target in the pilot, so its disagreement was counted but did not unseat a label.

## Pilot and cut-offs

- 922 pilot files, 0 labelled by a person.
- The LLM's label on a long passage matched the person's on 289 of 383 (75%).
- That is under the accept target, so the small model learned from the person's labels only: taught by a weaker LLM it copies the LLM's mistakes.
- Cut-offs rest on 265 person-labelled files where signs and small model agreed; 0 of them were critical files called something else.
- Where the LLM and a cheap check named the same type, they were right on 63 of 69 pilot files the cheap checks could not settle.
- The LLM alone on those files, by text limit: 300 tokens: 69 of 97, 600 tokens: 70 of 97, 1200 tokens: 69 of 97. Smallest limit as good as the best: 600 tokens.
- A picture with fewer than 23 words is read again.
- Page one alone gave another label than the longer passage on 14% of longer files.
- Usual role of each ID kind: aadhaar Proof of Identity, driving_licence Proof of Address, passport Proof of Address

| Accept target | Lowest confidence that meets it | Critical-hint cut-off |
|---|---|---|
| 0.95 | 0.20 | off: no critical file was missed |
| 0.97 | 0.20 | off: no critical file was missed |
| 0.98 | 0.20 | off: no critical file was missed |
| 0.99 | cannot be certified | off: no critical file was missed |

## People

- 138 of 799 run files (17%) went to a person. At that rate 5,000,000 files send about 863,579 to a person.
- 0 pilot files were labelled by a person; that number is fixed and does not grow with the bucket.

## The bill by step, for 5,000,000 files

At this stream's mix of formats and before the buffer; the projection further down weights formats as the brief does.

| Step | Rupees |
|---|---|
| decide | ₹175 |
| fix:attachments | ₹163 |
| fix:pages | ₹1,255 |
| fix:reread | ₹7,236 |
| fix:strong | ₹36,556 |
| llm | ₹10,919 |
| llm:deeper | ₹876 |
| ocr | ₹18,449 |
| open | ₹1,434 |
| read | ₹154 |
| spot:fix:pages | ₹6 |
| spot:llm | ₹280 |
| pilot (fixed) | ₹0 |

## Cost

- Total: ₹13.2528 (pilot ₹0.0000, run ₹13.2528)
- Per run file: ₹0.016587
- Per run file as the bill prices it, with spot-checks at the design's share: ₹0.015501

| Step | Rupees |
|---|---|
| decide | 0.0279 |
| fix:attachments | 0.0261 |
| fix:pages | 0.2006 |
| fix:reread | 1.1563 |
| fix:strong | 5.8417 |
| llm | 1.7449 |
| llm:deeper | 0.1400 |
| ocr | 2.9482 |
| open | 0.2292 |
| read | 0.0246 |
| spot:fix:pages | 0.0178 |
| spot:llm | 0.8956 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000073 |
| picture | 0.023658 |
| text | 0.005566 |

| Format | Rupees per file |
|---|---|
| eml | 0.013924 |
| jpg | 0.024397 |
| pdf | 0.015355 |
| png | 0.012419 |
| tiff | 0.013257 |
| zip | 0.000034 |

## OCR

- Pages read: 479
- Seconds per page on this laptop: mean 2.77, median 2.70

| Source of the page | Pages | Mean seconds a page |
|---|---|---|
| generated | 479 | 2.77 |

## Projected bill for 5,000,000 files

The stress set is not priced: every hard case is over-represented in it, so it is not a picture of the real bucket.

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 60 | 0 | 0 | 60 |
| duplicates | 60 | 58 | 0 | 2 |
| hard_to_read | 60 | 45 | 3 | 12 |
| id_role | 69 | 40 | 27 | 2 |
| language | 132 | 114 | 1 | 17 |
| lookalike | 60 | 58 | 0 | 2 |
| misleading | 30 | 28 | 0 | 2 |
| off_list | 108 | 83 | 4 | 21 |
| several | 60 | 48 | 6 | 6 |
| size | 60 | 40 | 0 | 20 |
| text_traps | 60 | 58 | 0 | 2 |
| wrapper_first | 80 | 67 | 3 | 10 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bad_text_layer | 20 | 20 | 0 | 0 |
| bilingual | 54 | 47 | 1 | 6 |
| blurred | 6 | 2 | 0 | 4 |
| copy | 30 | 29 | 0 | 1 |
| damaged | 15 | 0 | 0 | 15 |
| empty | 15 | 0 | 0 | 15 |
| exif_turned | 6 | 6 | 0 | 0 |
| form:eml | 32 | 26 | 2 | 4 |
| form:jpg | 183 | 136 | 12 | 35 |
| form:png | 46 | 29 | 12 | 5 |
| form:scanned_pdf | 255 | 211 | 13 | 31 |
| form:tiff | 14 | 10 | 2 | 2 |
| form:typed_pdf | 254 | 205 | 3 | 46 |
| form:zip | 15 | 0 | 0 | 15 |
| glare | 6 | 6 | 0 | 0 |
| handwriting | 6 | 6 | 0 | 0 |
| id:back_only | 9 | 4 | 5 | 0 |
| id:both_sides | 9 | 5 | 4 | 0 |
| id:context | 49 | 29 | 18 | 2 |
| id:front_only | 9 | 6 | 3 | 0 |
| id:masked | 8 | 3 | 5 | 0 |
| id:no_context | 20 | 11 | 9 | 0 |
| id:same_doc_both_roles | 18 | 10 | 6 | 2 |
| lang:hi | 42 | 32 | 0 | 10 |
| lang:mr | 18 | 18 | 0 | 0 |
| lang:ta | 18 | 17 | 0 | 1 |
| locked | 15 | 0 | 0 | 15 |
| long | 20 | 20 | 0 | 0 |
| lookalike:bank_card | 9 | 7 | 0 | 2 |
| lookalike:gst_invoice | 8 | 8 | 0 | 0 |
| lookalike:itr_audit | 8 | 8 | 0 | 0 |
| lookalike:legal_family | 9 | 9 | 0 | 0 |
| lookalike:loan_ccapp | 9 | 9 | 0 | 0 |
| lookalike:provisional | 8 | 8 | 0 | 0 |
| lookalike:x_xii | 9 | 9 | 0 | 0 |
| low_res | 6 | 4 | 0 | 2 |
| name:informative | 15 | 12 | 0 | 3 |
| name:misleading | 15 | 15 | 0 | 0 |
| name:uninformative | 769 | 590 | 44 | 135 |
| off:account_opening_form | 5 | 5 | 0 | 0 |
| off:blank_page | 6 | 0 | 0 | 6 |
| off:cancelled_cheque | 5 | 5 | 0 | 0 |
| off:degree_certificate | 10 | 7 | 0 | 3 |
| off:form16 | 5 | 5 | 0 | 0 |
| off:form26as | 5 | 5 | 0 | 0 |
| off:gst_invoice | 18 | 17 | 0 | 1 |
| off:house_photo | 8 | 0 | 0 | 8 |
| off:insurance_policy | 7 | 7 | 0 | 0 |
| off:provisional_accounts | 14 | 14 | 0 | 0 |
| off:ration_card | 7 | 5 | 0 | 2 |
| off:salary_certificate | 6 | 1 | 4 | 1 |
| off:semester_marksheet | 7 | 7 | 0 | 0 |
| off:utility_bill | 5 | 5 | 0 | 0 |
| old_font_hindi | 20 | 20 | 0 | 0 |
| photocopy | 6 | 6 | 0 | 0 |
| poor | 42 | 28 | 2 | 12 |
| resaved_copy | 30 | 29 | 0 | 1 |
| several:email_attachments | 20 | 16 | 1 | 3 |
| several:loan_file | 20 | 17 | 0 | 3 |
| several:pan_aadhaar | 20 | 15 | 5 | 0 |
| skewed | 6 | 4 | 0 | 2 |
| source:generated | 799 | 617 | 44 | 138 |
| stamp_only_text | 20 | 18 | 0 | 2 |
| stamp_over_text | 6 | 4 | 1 | 1 |
| thumbnail | 20 | 0 | 0 | 20 |
| turned | 6 | 5 | 1 | 0 |
| very_long | 20 | 20 | 0 | 0 |
| wrapper:cover_letter | 12 | 9 | 0 | 3 |
| wrapper:email_body | 32 | 26 | 2 | 4 |
| wrapper:fax_sheet | 12 | 12 | 0 | 0 |
| wrapper:report_cover | 12 | 9 | 0 | 3 |
| wrapper:stamp_paper | 12 | 11 | 1 | 0 |
| wrong_extension | 15 | 13 | 0 | 2 |
| zip | 15 | 0 | 0 | 15 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 799 | 617 | 44 | 138 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 93 | 66 | 5 | 22 |
| seen | 706 | 551 | 39 | 116 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 571 | 440 | 12 | 119 |
| hi | 42 | 32 | 0 | 10 |
| hi+en | 117 | 81 | 31 | 5 |
| mr | 18 | 18 | 0 | 0 |
| mr+en | 8 | 7 | 0 | 1 |
| ta | 18 | 17 | 0 | 1 |
| ta+en | 25 | 22 | 1 | 2 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| eml | 32 | 26 | 2 | 4 |
| jpg | 183 | 136 | 12 | 35 |
| other | 30 | 0 | 0 | 30 |
| pdf | 494 | 416 | 16 | 62 |
| png | 46 | 29 | 12 | 5 |
| tiff | 14 | 10 | 2 | 2 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 15 | 7 | 8 | 0 |
| aadhaar_both | 22 | 11 | 11 | 0 |
| aadhaar_front | 19 | 11 | 6 | 2 |
| account_opening_form | 5 | 5 | 0 | 0 |
| agreement_to_sell | 4 | 3 | 0 | 1 |
| annual_report | 14 | 13 | 0 | 1 |
| aoa | 5 | 5 | 0 | 0 |
| audit_consolidated | 6 | 5 | 0 | 1 |
| audit_full | 13 | 12 | 0 | 1 |
| audit_llp | 5 | 4 | 0 | 1 |
| audit_small | 10 | 10 | 0 | 0 |
| bank_a | 11 | 8 | 0 | 3 |
| bank_b | 5 | 2 | 0 | 3 |
| bank_c | 5 | 5 | 0 | 0 |
| bank_d | 7 | 6 | 0 | 1 |
| bank_e | 3 | 0 | 0 | 3 |
| blank_page | 6 | 0 | 0 | 6 |
| board_resolution | 6 | 5 | 0 | 1 |
| cancelled_cheque | 5 | 5 | 0 | 0 |
| card_a | 8 | 7 | 0 | 1 |
| card_b | 5 | 3 | 0 | 2 |
| card_c | 9 | 9 | 0 | 0 |
| card_d | 5 | 4 | 0 | 1 |
| card_e | 9 | 4 | 0 | 5 |
| ccapp_a | 6 | 6 | 0 | 0 |
| ccapp_b | 8 | 6 | 0 | 2 |
| ccapp_c | 9 | 8 | 0 | 1 |
| ccapp_d | 6 | 5 | 0 | 1 |
| ccapp_e | 3 | 2 | 0 | 1 |
| coi | 3 | 3 | 0 | 0 |
| degree_certificate | 10 | 7 | 0 | 3 |
| dl_a | 10 | 3 | 3 | 4 |
| dl_b | 8 | 2 | 2 | 4 |
| eaadhaar_letter | 5 | 4 | 1 | 0 |
| form16 | 5 | 5 | 0 | 0 |
| form26as | 5 | 5 | 0 | 0 |
| gst_invoice | 18 | 17 | 0 | 1 |
| gst_reg06 | 2 | 2 | 0 | 0 |
| gst_reg06_amended | 7 | 6 | 0 | 1 |
| gstr1_summary | 7 | 6 | 0 | 1 |
| gstr3b | 6 | 5 | 0 | 1 |
| gstr9_annual | 3 | 3 | 0 | 0 |
| house_photo | 8 | 0 | 0 | 8 |
| insurance_policy | 7 | 7 | 0 | 0 |
| itr1_a | 5 | 5 | 0 | 0 |
| itr4_a | 5 | 4 | 0 | 1 |
| itr_comp_a | 12 | 11 | 0 | 1 |
| itrv_a | 4 | 3 | 0 | 1 |
| itrv_b | 4 | 4 | 0 | 0 |
| leave_licence | 8 | 7 | 0 | 1 |
| loan_a | 11 | 10 | 0 | 1 |
| loan_agreement | 6 | 5 | 0 | 1 |
| loan_b | 7 | 6 | 0 | 1 |
| loan_c | 4 | 4 | 0 | 0 |
| loan_d | 13 | 11 | 0 | 2 |
| loan_e | 8 | 8 | 0 | 0 |
| moa | 6 | 3 | 0 | 3 |
| mortgage_deed | 6 | 5 | 0 | 1 |
| none | 75 | 48 | 6 | 21 |
| pan_a | 4 | 4 | 0 | 0 |
| pan_b | 6 | 6 | 0 | 0 |
| pan_company | 2 | 2 | 0 | 0 |
| partnership_deed | 7 | 6 | 0 | 1 |
| passport_address | 4 | 4 | 0 | 0 |
| passport_data | 12 | 9 | 1 | 2 |
| power_of_attorney | 5 | 5 | 0 | 0 |
| provisional_accounts | 14 | 14 | 0 | 0 |
| ration_card | 7 | 5 | 0 | 2 |
| rent_agreement | 5 | 4 | 0 | 1 |
| salary_certificate | 6 | 1 | 4 | 1 |
| sale_deed_en | 10 | 6 | 0 | 4 |
| sale_deed_hi | 5 | 5 | 0 | 0 |
| sale_deed_mr | 18 | 18 | 0 | 0 |
| sale_deed_ta | 18 | 17 | 0 | 1 |
| semester_marksheet | 7 | 7 | 0 | 0 |
| service_agreement | 6 | 4 | 0 | 2 |
| slip_a | 9 | 8 | 0 | 1 |
| slip_b | 4 | 4 | 0 | 0 |
| slip_c | 4 | 3 | 0 | 1 |
| slip_d | 5 | 4 | 0 | 1 |
| slip_e | 4 | 1 | 0 | 3 |
| title_report | 3 | 2 | 0 | 1 |
| utility_bill | 5 | 5 | 0 | 0 |
| valuation_report | 8 | 7 | 0 | 1 |
| voter_a | 5 | 5 | 0 | 0 |
| voter_b | 4 | 4 | 0 | 0 |
| x_board_a | 8 | 7 | 0 | 1 |
| x_board_b | 31 | 26 | 0 | 5 |
| x_board_c | 2 | 1 | 1 | 0 |
| x_grades | 2 | 1 | 0 | 1 |
| x_migration | 11 | 10 | 0 | 1 |
| xii_board_a | 13 | 9 | 0 | 4 |
| xii_board_b | 6 | 1 | 0 | 5 |
| xii_board_c | 11 | 9 | 0 | 2 |
| xii_stream | 9 | 8 | 1 | 0 |
| xii_supp | 7 | 5 | 0 | 2 |
