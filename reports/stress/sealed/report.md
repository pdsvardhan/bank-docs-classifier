# Stress set report: sealed test data

- Small model trained on the pilot's true labels (temporary; plan 3 uses LLM labels).
- Cut-offs are provisional.
- Unsure files go straight to review: the fixes and the LLM arrive in plan 3.
- Aadhaar, driving licence and passport go to review as 'id_document' until plan 3's identity-or-address rule.
- An email with more than one attachment goes to review ('several_parts') until plan 3 judges every attachment; other files holding several documents are judged from page one.
- Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training.
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected; the sealed ones are never opened.
- OCR seconds were measured while several pages were read in parallel, which can only raise the bill.
- Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed from the first run, while training and decision time are measured live.

## Run settings

| Setting | Value |
|---|---|
| set | stress |
| split | sealed |
| seed | 7 |
| model | stream pilot |
| files | 799 |
| pilot_files | 0 |
| pilot_share | 0.25 |
| trained_on | 0 |
| accept_cutoff | 0.9 |
| critical_hint_cutoff | 0.1 |
| laptop_factor | 2.0 |
| reader | routed[tesseract-5.5.3.20260724-fast-none-turn4-sparse8|tesseract-5.5.3.20260724-fast-none-turn4-sparse8] |
| prep_version | 3 |
| pilot_draws_for_ranges | 0 |
| held_out_layouts | audit_consolidated, bank_e, card_e, ccapp_e, eaadhaar_letter, gst_reg06_amended, itrv_b, loan_e, partnership_deed, salary_certificate, service_agreement, slip_e, title_report, voter_b, x_migration, xii_supp |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 799 | 263 | 15 | 506 | 15 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.56 |
| A file sent to a person is left out | 1.00 (0.99 to 1.00) |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 28 | 1.00 (0.72 to 1.00) | 0.36 (0.21 to 0.54) | 0.53 |
| Legal Contract | 29 | 1.00 (0.83 to 1.00) | 0.66 (0.47 to 0.80) | 0.79 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 79 | 1.00 (0.78 to 1.00) | 0.18 (0.11 to 0.28) | 0.30 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 62 | 1.00 (0.44 to 1.00) | 0.05 (0.02 to 0.13) | 0.09 |
| Loan application form | 63 | 1.00 (0.90 to 1.00) | 0.54 (0.42 to 0.66) | 0.70 |
| Salary Slip | 28 | 1.00 (0.72 to 1.00) | 0.36 (0.21 to 0.54) | 0.53 |
| ITR | 32 | 1.00 (0.78 to 1.00) | 0.44 (0.28 to 0.61) | 0.61 |
| Property & Collateral Documents (sale deed, title, valuation report) | 82 | 1.00 (0.94 to 1.00) | 0.70 (0.59 to 0.78) | 0.82 |
| Credit Card Application | 32 | 1.00 (0.57 to 1.00) | 0.16 (0.07 to 0.32) | 0.27 |
| Credit Card statement | 35 | 1.00 (0.78 to 1.00) | 0.40 (0.26 to 0.56) | 0.57 |
| Class 10 Marksheet | 54 | 1.00 (0.72 to 1.00) | 0.19 (0.10 to 0.31) | 0.31 |
| Class 12 Marksheet | 46 | 1.00 (0.70 to 1.00) | 0.20 (0.11 to 0.33) | 0.33 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 33 | 1.00 (0.85 to 1.00) | 0.67 (0.50 to 0.80) | 0.80 |
| GST Registration / GST Return | 25 | 1.00 (0.81 to 1.00) | 0.64 (0.45 to 0.80) | 0.78 |
| Audited Financial Statements (Balance Sheet / P&L) | 48 | 1.00 (0.91 to 1.00) | 0.85 (0.73 to 0.93) | 0.92 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 10 | 1.00 (0.72 to 1.00) | 1.00 (0.72 to 1.00) | 1.00 |
| Legal Contract | 19 | 1.00 (0.83 to 1.00) | 1.00 (0.83 to 1.00) | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 14 | 1.00 (0.78 to 1.00) | 1.00 (0.78 to 1.00) | 1.00 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 3 | 1.00 (0.44 to 1.00) | 1.00 (0.44 to 1.00) | 1.00 |
| Loan application form | 34 | 1.00 (0.90 to 1.00) | 1.00 (0.90 to 1.00) | 1.00 |
| Salary Slip | 10 | 1.00 (0.72 to 1.00) | 1.00 (0.72 to 1.00) | 1.00 |
| ITR | 14 | 1.00 (0.78 to 1.00) | 1.00 (0.78 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 57 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |
| Credit Card Application | 5 | 1.00 (0.57 to 1.00) | 1.00 (0.57 to 1.00) | 1.00 |
| Credit Card statement | 14 | 1.00 (0.78 to 1.00) | 1.00 (0.78 to 1.00) | 1.00 |
| Class 10 Marksheet | 10 | 1.00 (0.72 to 1.00) | 1.00 (0.72 to 1.00) | 1.00 |
| Class 12 Marksheet | 9 | 1.00 (0.70 to 1.00) | 1.00 (0.70 to 1.00) | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 22 | 1.00 (0.85 to 1.00) | 1.00 (0.85 to 1.00) | 1.00 |
| GST Registration / GST Return | 16 | 1.00 (0.81 to 1.00) | 1.00 (0.81 to 1.00) | 1.00 |
| Audited Financial Statements (Balance Sheet / P&L) | 41 | 1.00 (0.91 to 1.00) | 1.00 (0.91 to 1.00) | 1.00 |

## Critical types

| Type | Recall (review not missed) | Recall (review missed) |
|---|---|---|
| Legal Contract | 1.00 | 0.66 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 1.00 | 0.18 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 1.00 | 0.05 |
| Property & Collateral Documents (sale deed, title, valuation report) | 1.00 | 0.70 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 1.00 | 0.67 |

- Pooled: 1.00 with review not missed, 0.40 with review missed.
- Identity and address as one KYC family: 1.00 (review not missed), 0.12 (review missed).

## Files that are none of the 15

- 123 files; 123 sent to a person, as they should be.
- Wrongly given a label: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 15 |
| empty | 15 |
| id_document | 64 |
| locked | 15 |
| not_on_list | 23 |
| several_parts | 20 |
| unsupported | 15 |
| unsure | 354 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| below_cutoff | 130 |
| critical_hint | 14 |
| disagree | 16 |
| no_sign | 195 |

## Cost

- Total: ₹2.2394 (pilot ₹0.0000, run ₹2.2394)
- Per run file: ₹0.002803

| Step | Rupees |
|---|---|
| decide | 0.0101 |
| ocr | 1.9754 |
| open | 0.2294 |
| read | 0.0245 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000072 |
| picture | 0.004408 |
| text | 0.000062 |

| Format | Rupees per file |
|---|---|
| eml | 0.000212 |
| jpg | 0.003583 |
| pdf | 0.002722 |
| png | 0.003989 |
| tiff | 0.003639 |
| zip | 0.000034 |

## OCR

- Pages read: 472
- Seconds per page on this laptop: mean 1.88, median 1.79

| Source of the page | Pages | Mean seconds a page |
|---|---|---|
| generated | 472 | 1.88 |

## Projected bill for 5,000,000 files

The stress set is not priced: every hard case is over-represented in it, so it is not a picture of the real bucket.

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 60 | 0 | 0 | 60 |
| duplicates | 60 | 33 | 0 | 27 |
| hard_to_read | 60 | 18 | 0 | 42 |
| id_role | 69 | 2 | 0 | 67 |
| language | 132 | 49 | 0 | 83 |
| lookalike | 60 | 27 | 0 | 33 |
| misleading | 30 | 22 | 0 | 8 |
| off_list | 108 | 0 | 0 | 108 |
| several | 60 | 28 | 0 | 32 |
| size | 60 | 40 | 0 | 20 |
| text_traps | 60 | 24 | 0 | 36 |
| wrapper_first | 80 | 4 | 0 | 76 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bad_text_layer | 20 | 14 | 0 | 6 |
| bilingual | 50 | 11 | 0 | 39 |
| blurred | 6 | 0 | 0 | 6 |
| copy | 30 | 14 | 0 | 16 |
| damaged | 15 | 0 | 0 | 15 |
| empty | 15 | 0 | 0 | 15 |
| exif_turned | 6 | 2 | 0 | 4 |
| form:eml | 32 | 4 | 0 | 28 |
| form:jpg | 190 | 56 | 0 | 134 |
| form:png | 39 | 7 | 0 | 32 |
| form:scanned_pdf | 249 | 106 | 0 | 143 |
| form:tiff | 14 | 6 | 0 | 8 |
| form:typed_pdf | 260 | 99 | 0 | 161 |
| form:zip | 15 | 0 | 0 | 15 |
| glare | 6 | 2 | 0 | 4 |
| handwriting | 6 | 5 | 0 | 1 |
| id:back_only | 9 | 0 | 0 | 9 |
| id:both_sides | 9 | 0 | 0 | 9 |
| id:context | 45 | 1 | 0 | 44 |
| id:front_only | 9 | 0 | 0 | 9 |
| id:masked | 8 | 0 | 0 | 8 |
| id:no_context | 24 | 1 | 0 | 23 |
| id:same_doc_both_roles | 18 | 0 | 0 | 18 |
| lang:hi | 47 | 5 | 0 | 42 |
| lang:mr | 18 | 16 | 0 | 2 |
| lang:ta | 17 | 17 | 0 | 0 |
| locked | 15 | 0 | 0 | 15 |
| long | 20 | 20 | 0 | 0 |
| lookalike:bank_card | 9 | 4 | 0 | 5 |
| lookalike:gst_invoice | 8 | 0 | 0 | 8 |
| lookalike:itr_audit | 8 | 6 | 0 | 2 |
| lookalike:legal_family | 9 | 8 | 0 | 1 |
| lookalike:loan_ccapp | 9 | 5 | 0 | 4 |
| lookalike:provisional | 8 | 0 | 0 | 8 |
| lookalike:x_xii | 9 | 4 | 0 | 5 |
| low_res | 6 | 0 | 0 | 6 |
| name:informative | 15 | 4 | 0 | 11 |
| name:misleading | 15 | 13 | 0 | 2 |
| name:uninformative | 769 | 261 | 0 | 508 |
| off:account_opening_form | 9 | 0 | 0 | 9 |
| off:blank_page | 6 | 0 | 0 | 6 |
| off:cancelled_cheque | 7 | 0 | 0 | 7 |
| off:degree_certificate | 7 | 0 | 0 | 7 |
| off:form16 | 6 | 0 | 0 | 6 |
| off:form26as | 5 | 0 | 0 | 5 |
| off:gst_invoice | 15 | 0 | 0 | 15 |
| off:house_photo | 7 | 0 | 0 | 7 |
| off:insurance_policy | 7 | 0 | 0 | 7 |
| off:provisional_accounts | 13 | 0 | 0 | 13 |
| off:ration_card | 7 | 0 | 0 | 7 |
| off:salary_certificate | 7 | 0 | 0 | 7 |
| off:semester_marksheet | 7 | 0 | 0 | 7 |
| off:utility_bill | 5 | 0 | 0 | 5 |
| old_font_hindi | 20 | 0 | 0 | 20 |
| photocopy | 6 | 3 | 0 | 3 |
| poor | 42 | 9 | 0 | 33 |
| resaved_copy | 30 | 19 | 0 | 11 |
| several:email_attachments | 20 | 0 | 0 | 20 |
| several:loan_file | 20 | 17 | 0 | 3 |
| several:pan_aadhaar | 20 | 11 | 0 | 9 |
| skewed | 6 | 3 | 0 | 3 |
| source:generated | 799 | 278 | 0 | 521 |
| stamp_only_text | 20 | 10 | 0 | 10 |
| stamp_over_text | 6 | 1 | 0 | 5 |
| thumbnail | 20 | 0 | 0 | 20 |
| turned | 6 | 2 | 0 | 4 |
| very_long | 20 | 20 | 0 | 0 |
| wrapper:cover_letter | 12 | 0 | 0 | 12 |
| wrapper:email_body | 32 | 4 | 0 | 28 |
| wrapper:fax_sheet | 12 | 0 | 0 | 12 |
| wrapper:report_cover | 12 | 0 | 0 | 12 |
| wrapper:stamp_paper | 12 | 0 | 0 | 12 |
| wrong_extension | 15 | 9 | 0 | 6 |
| zip | 15 | 0 | 0 | 15 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 799 | 278 | 0 | 521 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 101 | 15 | 0 | 86 |
| seen | 698 | 263 | 0 | 435 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 570 | 212 | 0 | 358 |
| hi | 47 | 5 | 0 | 42 |
| hi+en | 117 | 25 | 0 | 92 |
| mr | 18 | 16 | 0 | 2 |
| mr+en | 3 | 2 | 0 | 1 |
| ta | 17 | 17 | 0 | 0 |
| ta+en | 27 | 1 | 0 | 26 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| eml | 32 | 4 | 0 | 28 |
| jpg | 190 | 56 | 0 | 134 |
| other | 30 | 0 | 0 | 30 |
| pdf | 494 | 205 | 0 | 289 |
| png | 39 | 7 | 0 | 32 |
| tiff | 14 | 6 | 0 | 8 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 15 | 0 | 0 | 15 |
| aadhaar_both | 24 | 0 | 0 | 24 |
| aadhaar_front | 19 | 0 | 0 | 19 |
| account_opening_form | 9 | 0 | 0 | 9 |
| agreement_to_sell | 5 | 1 | 0 | 4 |
| annual_report | 17 | 16 | 0 | 1 |
| aoa | 6 | 6 | 0 | 0 |
| audit_consolidated | 4 | 3 | 0 | 1 |
| audit_full | 13 | 10 | 0 | 3 |
| audit_llp | 8 | 7 | 0 | 1 |
| audit_small | 6 | 5 | 0 | 1 |
| bank_a | 4 | 3 | 0 | 1 |
| bank_b | 5 | 0 | 0 | 5 |
| bank_c | 3 | 2 | 0 | 1 |
| bank_d | 7 | 5 | 0 | 2 |
| bank_e | 9 | 0 | 0 | 9 |
| blank_page | 6 | 0 | 0 | 6 |
| board_resolution | 5 | 5 | 0 | 0 |
| cancelled_cheque | 7 | 0 | 0 | 7 |
| card_a | 5 | 4 | 0 | 1 |
| card_b | 6 | 0 | 0 | 6 |
| card_c | 6 | 3 | 0 | 3 |
| card_d | 8 | 7 | 0 | 1 |
| card_e | 7 | 0 | 0 | 7 |
| ccapp_a | 3 | 1 | 0 | 2 |
| ccapp_b | 9 | 0 | 0 | 9 |
| ccapp_c | 11 | 0 | 0 | 11 |
| ccapp_d | 7 | 4 | 0 | 3 |
| ccapp_e | 2 | 0 | 0 | 2 |
| coi | 2 | 0 | 0 | 2 |
| degree_certificate | 7 | 0 | 0 | 7 |
| dl_a | 8 | 0 | 0 | 8 |
| dl_b | 6 | 0 | 0 | 6 |
| eaadhaar_letter | 7 | 0 | 0 | 7 |
| form16 | 6 | 0 | 0 | 6 |
| form26as | 5 | 0 | 0 | 5 |
| gst_invoice | 15 | 0 | 0 | 15 |
| gst_reg06 | 2 | 2 | 0 | 0 |
| gst_reg06_amended | 6 | 4 | 0 | 2 |
| gstr1_summary | 4 | 1 | 0 | 3 |
| gstr3b | 7 | 5 | 0 | 2 |
| gstr9_annual | 6 | 4 | 0 | 2 |
| house_photo | 7 | 0 | 0 | 7 |
| insurance_policy | 7 | 0 | 0 | 7 |
| itr1_a | 8 | 4 | 0 | 4 |
| itr4_a | 6 | 4 | 0 | 2 |
| itr_comp_a | 5 | 5 | 0 | 0 |
| itrv_a | 3 | 1 | 0 | 2 |
| itrv_b | 8 | 0 | 0 | 8 |
| leave_licence | 3 | 2 | 0 | 1 |
| loan_a | 12 | 9 | 0 | 3 |
| loan_agreement | 7 | 6 | 0 | 1 |
| loan_b | 14 | 1 | 0 | 13 |
| loan_c | 1 | 1 | 0 | 0 |
| loan_d | 6 | 6 | 0 | 0 |
| loan_e | 10 | 0 | 0 | 10 |
| moa | 14 | 11 | 0 | 3 |
| mortgage_deed | 7 | 7 | 0 | 0 |
| none | 75 | 28 | 0 | 47 |
| pan_a | 2 | 2 | 0 | 0 |
| pan_b | 2 | 0 | 0 | 2 |
| pan_company | 1 | 1 | 0 | 0 |
| partnership_deed | 6 | 0 | 0 | 6 |
| passport_address | 3 | 0 | 0 | 3 |
| passport_data | 20 | 0 | 0 | 20 |
| power_of_attorney | 2 | 1 | 0 | 1 |
| provisional_accounts | 13 | 0 | 0 | 13 |
| ration_card | 7 | 0 | 0 | 7 |
| rent_agreement | 10 | 6 | 0 | 4 |
| salary_certificate | 7 | 0 | 0 | 7 |
| sale_deed_en | 12 | 8 | 0 | 4 |
| sale_deed_hi | 7 | 5 | 0 | 2 |
| sale_deed_mr | 18 | 16 | 0 | 2 |
| sale_deed_ta | 17 | 17 | 0 | 0 |
| semester_marksheet | 7 | 0 | 0 | 7 |
| service_agreement | 7 | 4 | 0 | 3 |
| slip_a | 8 | 6 | 0 | 2 |
| slip_b | 6 | 0 | 0 | 6 |
| slip_c | 3 | 2 | 0 | 1 |
| slip_d | 6 | 2 | 0 | 4 |
| slip_e | 3 | 0 | 0 | 3 |
| title_report | 3 | 0 | 0 | 3 |
| utility_bill | 5 | 0 | 0 | 5 |
| valuation_report | 5 | 3 | 0 | 2 |
| voter_a | 4 | 3 | 0 | 1 |
| voter_b | 5 | 0 | 0 | 5 |
| x_board_a | 8 | 4 | 0 | 4 |
| x_board_b | 29 | 0 | 0 | 29 |
| x_board_c | 3 | 1 | 0 | 2 |
| x_grades | 7 | 5 | 0 | 2 |
| x_migration | 7 | 0 | 0 | 7 |
| xii_board_a | 9 | 3 | 0 | 6 |
| xii_board_b | 11 | 0 | 0 | 11 |
| xii_board_c | 9 | 0 | 0 | 9 |
| xii_stream | 7 | 2 | 0 | 5 |
| xii_supp | 10 | 4 | 0 | 6 |
