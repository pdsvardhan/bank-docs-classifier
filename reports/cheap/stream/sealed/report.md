# Stream report: sealed test data

- This is the cheap-checks-only design, kept for comparison: a file the signs and the small model cannot settle goes straight to a person.
- Its small model is trained on the pilot's true labels, and its cut-offs are fixed at 0.90 and 0.10, not computed from the pilot.
- Aadhaar, driving licence and passport go to a person as 'id_document', and an email with more than one attachment as 'several_parts'; other files holding several documents are judged from page one.
- Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training.
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected; the sealed ones are never opened.
- OCR seconds were measured while several pages were read in parallel, which can only raise the bill.
- Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed from the first run, while training and decision time are measured live.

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
| pipeline | cheap |
| model | own pilot |
| pilot_files | 980 |
| pilot_share | 0.25 |
| trained_on | 739 |
| accept_cutoff | 0.9 |
| critical_hint_cutoff | 0.1 |
| pilot_draws_for_ranges | 0 |

## Files

| Run | Accepted | Copied | Sent to review | Set aside |
|---|---|---|---|---|
| 3020 | 1078 | 66 | 1807 | 69 |

## Scores

Ranges are in brackets. No pilot was drawn from this set, so macro-F1 and each type's F1 carry no range, except that a perfect macro-F1 carries a bound from the number of files counted. For precision and recall the range is a Wilson interval.

| How review is counted | Macro-F1 |
|---|---|
| A file sent to a person counts as not classified | 0.60 |
| A file sent to a person is left out | 1.00 (1.00 to 1.00) |

### Per type: a file sent to a person counts as not classified

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 401 | 1.00 (0.97 to 1.00) | 0.37 (0.32 to 0.42) | 0.54 |
| Legal Contract | 112 | 1.00 (0.94 to 1.00) | 0.51 (0.42 to 0.60) | 0.67 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 426 | 1.00 (0.97 to 1.00) | 0.35 (0.30 to 0.39) | 0.51 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 367 | 1.00 (0.21 to 1.00) | 0.00 (0.00 to 0.02) | 0.01 |
| Loan application form | 280 | 1.00 (0.97 to 1.00) | 0.51 (0.45 to 0.57) | 0.68 |
| Salary Slip | 264 | 1.00 (0.96 to 1.00) | 0.38 (0.33 to 0.44) | 0.55 |
| ITR | 210 | 1.00 (0.97 to 1.00) | 0.65 (0.58 to 0.71) | 0.79 |
| Property & Collateral Documents (sale deed, title, valuation report) | 119 | 1.00 (0.94 to 1.00) | 0.47 (0.38 to 0.56) | 0.64 |
| Credit Card Application | 113 | 1.00 (0.90 to 1.00) | 0.31 (0.23 to 0.40) | 0.47 |
| Credit Card statement | 154 | 1.00 (0.95 to 1.00) | 0.48 (0.40 to 0.56) | 0.65 |
| Class 10 Marksheet | 54 | 1.00 (0.78 to 1.00) | 0.26 (0.16 to 0.39) | 0.41 |
| Class 12 Marksheet | 59 | 1.00 (0.91 to 1.00) | 0.66 (0.53 to 0.77) | 0.80 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 48 | 1.00 (0.82 to 1.00) | 0.35 (0.23 to 0.50) | 0.52 |
| GST Registration / GST Return | 89 | 1.00 (0.95 to 1.00) | 0.81 (0.72 to 0.88) | 0.89 |
| Audited Financial Statements (Balance Sheet / P&L) | 67 | 1.00 (0.94 to 1.00) | 0.84 (0.73 to 0.91) | 0.91 |

### Per type: a file sent to a person is left out

| Type | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| Bank Statement | 148 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Legal Contract | 57 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 147 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 1 | 1.00 (0.21 to 1.00) | 1.00 (0.21 to 1.00) | 1.00 |
| Loan application form | 143 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Salary Slip | 101 | 1.00 (0.96 to 1.00) | 1.00 (0.96 to 1.00) | 1.00 |
| ITR | 136 | 1.00 (0.97 to 1.00) | 1.00 (0.97 to 1.00) | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 56 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |
| Credit Card Application | 35 | 1.00 (0.90 to 1.00) | 1.00 (0.90 to 1.00) | 1.00 |
| Credit Card statement | 74 | 1.00 (0.95 to 1.00) | 1.00 (0.95 to 1.00) | 1.00 |
| Class 10 Marksheet | 14 | 1.00 (0.78 to 1.00) | 1.00 (0.78 to 1.00) | 1.00 |
| Class 12 Marksheet | 39 | 1.00 (0.91 to 1.00) | 1.00 (0.91 to 1.00) | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 17 | 1.00 (0.82 to 1.00) | 1.00 (0.82 to 1.00) | 1.00 |
| GST Registration / GST Return | 72 | 1.00 (0.95 to 1.00) | 1.00 (0.95 to 1.00) | 1.00 |
| Audited Financial Statements (Balance Sheet / P&L) | 56 | 1.00 (0.94 to 1.00) | 1.00 (0.94 to 1.00) | 1.00 |

## Critical types

The first column is the one held against the brief's 0.90: a critical file that went to a person was not found by the system.

| Type | Recall, a file sent to a person counted as missed | Recall, a file sent to a person not counted as missed |
|---|---|---|
| Legal Contract | 0.51 | 1.00 |
| Proof of Identity (Aadhaar/DL/Passport/PAN) | 0.35 | 1.00 |
| Proof of Address (Aadhaar/DL/Passport/Voter ID) | 0.00 | 1.00 |
| Property & Collateral Documents (sale deed, title, valuation report) | 0.47 | 1.00 |
| Company Constitution & Board Resolution (MOA/AOA, incorporation, BR) | 0.35 | 1.00 |

- All critical types together: 0.26 counted as missed, 1.00 not counted as missed.
- Identity and address as one family: 0.19 counted as missed, 1.00 not counted as missed.
- All critical types together, with identity and address as one family: 0.26 counted as missed.

## Files that are none of the 15

- 257 files: 48 labelled none of the 15, 209 sent to a person.
- Wrongly given one of the 15 as a label: none
- Files of the 15 labelled none of the 15, which is a miss: none

## Sent to a person, by reason

| Reason | Files |
|---|---|
| damaged | 22 |
| empty | 69 |
| id_document | 321 |
| locked | 48 |
| several_parts | 39 |
| unsupported | 6 |
| unsure | 1371 |

### Why the cheap step was unsure

A file can fail more than one condition, so these can add up to more than the unsure count.

| Condition that failed | Files |
|---|---|
| below_cutoff | 390 |
| critical_hint | 105 |
| disagree | 36 |
| no_sign | 870 |

## Cost

- Total: ₹12.4131 (pilot ₹3.1450, run ₹9.2680)
- Per run file: ₹0.003069

| Step | Rupees |
|---|---|
| decide | 0.0673 |
| ocr | 8.5612 |
| open | 0.5483 |
| pilot:ocr | 2.8863 |
| pilot:open | 0.1955 |
| pilot:read | 0.0304 |
| pilot:train | 0.0328 |
| read | 0.0911 |

| Lane | Rupees per file |
|---|---|
| cannot_open | 0.000075 |
| picture | 0.005090 |
| text | 0.000088 |

| Format | Rupees per file |
|---|---|
| csv | 0.000429 |
| docx | 0.000828 |
| eml | 0.000207 |
| jpg | 0.004419 |
| pdf | 0.003155 |
| png | 0.004629 |
| pptx | 0.004712 |
| rtf | 0.000313 |
| tiff | 0.004603 |
| txt | 0.000351 |
| xlsx | 0.000205 |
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

- Before buffer: ₹15,602
- 15% buffer: ₹2,340
- Total: ₹17,942, within the ₹1,00,000 cap
- Formats not measured, priced at the measured average: none
- If every picture took as long to read as the real public pages in this run (4.97 seconds against 2.23 for generated pages, over 20 pages): ₹38,338, within the cap

## By tag group

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| cannot_open | 100 | 0 | 0 | 100 |
| duplicates | 185 | 66 | 0 | 119 |
| hard_to_read | 453 | 115 | 0 | 338 |
| id_role | 734 | 128 | 0 | 606 |
| language | 194 | 66 | 0 | 128 |
| lookalike | 1525 | 729 | 0 | 796 |
| misleading | 118 | 47 | 0 | 71 |
| off_list | 219 | 48 | 0 | 171 |
| several | 132 | 55 | 0 | 77 |
| size | 373 | 197 | 0 | 176 |
| wrapper_first | 310 | 52 | 0 | 258 |

## By tag

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| bilingual | 125 | 40 | 0 | 85 |
| blurred | 56 | 0 | 0 | 56 |
| copy | 185 | 66 | 0 | 119 |
| damaged | 22 | 0 | 0 | 22 |
| empty | 30 | 0 | 0 | 30 |
| exif_turned | 24 | 10 | 0 | 14 |
| form:csv | 7 | 0 | 0 | 7 |
| form:docx_pictures | 38 | 15 | 0 | 23 |
| form:docx_text | 198 | 115 | 0 | 83 |
| form:eml | 148 | 52 | 0 | 96 |
| form:jpg | 536 | 207 | 0 | 329 |
| form:png | 180 | 73 | 0 | 107 |
| form:pptx_pictures | 48 | 28 | 0 | 20 |
| form:rtf | 4 | 3 | 0 | 1 |
| form:scanned_pdf | 702 | 254 | 0 | 448 |
| form:tiff | 289 | 99 | 0 | 190 |
| form:txt | 71 | 16 | 0 | 55 |
| form:typed_pdf | 673 | 217 | 0 | 456 |
| form:xlsx | 120 | 65 | 0 | 55 |
| form:zip | 6 | 0 | 0 | 6 |
| glare | 42 | 14 | 0 | 28 |
| handwriting | 16 | 12 | 0 | 4 |
| id:back_only | 70 | 0 | 0 | 70 |
| id:both_sides | 144 | 0 | 0 | 144 |
| id:context | 375 | 58 | 0 | 317 |
| id:front_only | 78 | 0 | 0 | 78 |
| id:masked | 26 | 0 | 0 | 26 |
| id:no_context | 359 | 70 | 0 | 289 |
| id:same_doc_both_roles | 9 | 0 | 0 | 9 |
| lang:hi | 31 | 13 | 0 | 18 |
| lang:mr | 23 | 13 | 0 | 10 |
| lang:ta | 15 | 0 | 0 | 15 |
| locked | 48 | 0 | 0 | 48 |
| long | 364 | 189 | 0 | 175 |
| lookalike:bank_card | 531 | 222 | 0 | 309 |
| lookalike:gst_invoice | 17 | 0 | 0 | 17 |
| lookalike:itr_audit | 255 | 176 | 0 | 79 |
| lookalike:legal_family | 254 | 130 | 0 | 124 |
| lookalike:loan_ccapp | 338 | 145 | 0 | 193 |
| lookalike:provisional | 17 | 3 | 0 | 14 |
| lookalike:x_xii | 113 | 53 | 0 | 60 |
| low_res | 36 | 0 | 0 | 36 |
| name:informative | 504 | 186 | 0 | 318 |
| name:misleading | 102 | 38 | 0 | 64 |
| name:uninformative | 2414 | 920 | 0 | 1494 |
| off:account_opening_form | 11 | 8 | 0 | 3 |
| off:blank_page | 19 | 0 | 0 | 19 |
| off:cancelled_cheque | 14 | 0 | 0 | 14 |
| off:degree_certificate | 12 | 4 | 0 | 8 |
| off:form16 | 20 | 20 | 0 | 0 |
| off:form26as | 13 | 10 | 0 | 3 |
| off:gst_invoice | 17 | 0 | 0 | 17 |
| off:house_photo | 14 | 0 | 0 | 14 |
| off:insurance_policy | 14 | 0 | 0 | 14 |
| off:provisional_accounts | 17 | 3 | 0 | 14 |
| off:ration_card | 12 | 0 | 0 | 12 |
| off:salary_certificate | 17 | 0 | 0 | 17 |
| off:semester_marksheet | 24 | 0 | 0 | 24 |
| off:utility_bill | 15 | 3 | 0 | 12 |
| photocopy | 54 | 19 | 0 | 35 |
| poor | 335 | 61 | 0 | 274 |
| several:email_attachments | 39 | 0 | 0 | 39 |
| several:loan_file | 45 | 33 | 0 | 12 |
| several:pan_aadhaar | 48 | 22 | 0 | 26 |
| skewed | 47 | 11 | 0 | 36 |
| source:generated | 2951 | 1128 | 0 | 1823 |
| source:public | 35 | 0 | 0 | 35 |
| source:readymade | 34 | 16 | 0 | 18 |
| stamp_over_text | 53 | 17 | 0 | 36 |
| turned | 113 | 43 | 0 | 70 |
| very_long | 9 | 8 | 0 | 1 |
| wrapper:cover_letter | 47 | 0 | 0 | 47 |
| wrapper:email_body | 148 | 52 | 0 | 96 |
| wrapper:fax_sheet | 52 | 0 | 0 | 52 |
| wrapper:report_cover | 5 | 0 | 0 | 5 |
| wrapper:stamp_paper | 58 | 0 | 0 | 58 |
| wrong_extension | 16 | 9 | 0 | 7 |

## By source

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| generated | 2951 | 1128 | 0 | 1823 |
| public | 35 | 0 | 0 | 35 |
| readymade | 34 | 16 | 0 | 18 |

## Seen and held-out layouts

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| held_out | 510 | 56 | 0 | 454 |
| seen | 2510 | 1088 | 0 | 1422 |

## By language

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| en | 2270 | 981 | 0 | 1289 |
| hi | 31 | 13 | 0 | 18 |
| hi+en | 600 | 125 | 0 | 475 |
| mr | 23 | 13 | 0 | 10 |
| mr+en | 7 | 6 | 0 | 1 |
| ta | 15 | 0 | 0 | 15 |
| ta+en | 74 | 6 | 0 | 68 |

## By format, as the brief counts them

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| docx | 236 | 130 | 0 | 106 |
| eml | 148 | 52 | 0 | 96 |
| jpg | 536 | 207 | 0 | 329 |
| other | 84 | 3 | 0 | 81 |
| pdf | 1345 | 471 | 0 | 874 |
| png | 180 | 73 | 0 | 107 |
| pptx | 48 | 28 | 0 | 20 |
| tiff | 289 | 99 | 0 | 190 |
| txt | 34 | 16 | 0 | 18 |
| xlsx | 120 | 65 | 0 | 55 |

## By layout

|  | Files | Correct | Wrong | Sent to a person |
|---|---|---|---|---|
| aadhaar_back | 70 | 0 | 0 | 70 |
| aadhaar_both | 57 | 0 | 0 | 57 |
| aadhaar_front | 78 | 0 | 0 | 78 |
| account_opening_form | 11 | 8 | 0 | 3 |
| agreement_to_sell | 12 | 7 | 0 | 5 |
| annual_report | 9 | 8 | 0 | 1 |
| aoa | 7 | 0 | 0 | 7 |
| audit_consolidated | 16 | 11 | 0 | 5 |
| audit_full | 12 | 11 | 0 | 1 |
| audit_llp | 15 | 15 | 0 | 0 |
| audit_small | 12 | 11 | 0 | 1 |
| bank_a | 75 | 65 | 0 | 10 |
| bank_b | 105 | 0 | 0 | 105 |
| bank_c | 80 | 65 | 0 | 15 |
| bank_d | 22 | 18 | 0 | 4 |
| bank_e | 98 | 0 | 0 | 98 |
| blank_page | 19 | 0 | 0 | 19 |
| board_resolution | 8 | 1 | 0 | 7 |
| cancelled_cheque | 14 | 0 | 0 | 14 |
| card_a | 30 | 24 | 0 | 6 |
| card_b | 31 | 0 | 0 | 31 |
| card_c | 29 | 22 | 0 | 7 |
| card_d | 36 | 28 | 0 | 8 |
| card_e | 25 | 0 | 0 | 25 |
| ccapp_a | 27 | 20 | 0 | 7 |
| ccapp_b | 27 | 0 | 0 | 27 |
| ccapp_c | 17 | 0 | 0 | 17 |
| ccapp_d | 21 | 15 | 0 | 6 |
| ccapp_e | 17 | 0 | 0 | 17 |
| coi | 7 | 7 | 0 | 0 |
| degree_certificate | 12 | 4 | 0 | 8 |
| dl_a | 45 | 0 | 0 | 45 |
| dl_b | 34 | 0 | 0 | 34 |
| eaadhaar_letter | 87 | 0 | 0 | 87 |
| form16 | 20 | 20 | 0 | 0 |
| form26as | 13 | 10 | 0 | 3 |
| gst_invoice | 17 | 0 | 0 | 17 |
| gst_reg06 | 14 | 12 | 0 | 2 |
| gst_reg06_amended | 20 | 16 | 0 | 4 |
| gstr1_summary | 22 | 19 | 0 | 3 |
| gstr3b | 16 | 13 | 0 | 3 |
| gstr9_annual | 16 | 12 | 0 | 4 |
| house_photo | 14 | 0 | 0 | 14 |
| insurance_policy | 14 | 0 | 0 | 14 |
| itr1_a | 44 | 39 | 0 | 5 |
| itr4_a | 39 | 30 | 0 | 9 |
| itr_comp_a | 34 | 25 | 0 | 9 |
| itrv_a | 38 | 26 | 0 | 12 |
| itrv_b | 36 | 0 | 0 | 36 |
| leave_licence | 7 | 6 | 0 | 1 |
| loan_a | 53 | 47 | 0 | 6 |
| loan_agreement | 23 | 14 | 0 | 9 |
| loan_b | 72 | 1 | 0 | 71 |
| loan_c | 22 | 0 | 0 | 22 |
| loan_d | 68 | 62 | 0 | 6 |
| loan_e | 14 | 0 | 0 | 14 |
| moa | 11 | 9 | 0 | 2 |
| mortgage_deed | 18 | 12 | 0 | 6 |
| none | 162 | 55 | 0 | 107 |
| pan_a | 64 | 46 | 0 | 18 |
| pan_b | 78 | 51 | 0 | 27 |
| pan_company | 68 | 28 | 0 | 40 |
| partnership_deed | 11 | 0 | 0 | 11 |
| passport_address | 17 | 0 | 0 | 17 |
| passport_data | 47 | 0 | 0 | 47 |
| power_of_attorney | 26 | 6 | 0 | 20 |
| provisional_accounts | 17 | 3 | 0 | 14 |
| public:abcaus | 1 | 0 | 0 | 1 |
| public:hcc | 2 | 0 | 0 | 2 |
| public:hsbc | 6 | 0 | 0 | 6 |
| public:ngdrs | 3 | 0 | 0 | 3 |
| public:olaelectric | 3 | 0 | 0 | 3 |
| public:pnb | 1 | 0 | 0 | 1 |
| public:rbl | 3 | 0 | 0 | 3 |
| public:ril | 1 | 0 | 0 | 1 |
| public:scbank | 1 | 0 | 0 | 1 |
| public:startupindia | 3 | 0 | 0 | 3 |
| public:taxindiaonline | 1 | 0 | 0 | 1 |
| public:unionbank | 7 | 0 | 0 | 7 |
| public:webtel | 1 | 0 | 0 | 1 |
| public:wipro | 2 | 0 | 0 | 2 |
| ration_card | 12 | 0 | 0 | 12 |
| ready:bank_statements | 18 | 0 | 0 | 18 |
| ready:itr | 16 | 16 | 0 | 0 |
| rent_agreement | 26 | 13 | 0 | 13 |
| salary_certificate | 17 | 0 | 0 | 17 |
| sale_deed_en | 9 | 6 | 0 | 3 |
| sale_deed_hi | 16 | 13 | 0 | 3 |
| sale_deed_mr | 18 | 13 | 0 | 5 |
| sale_deed_ta | 12 | 0 | 0 | 12 |
| semester_marksheet | 24 | 0 | 0 | 24 |
| service_agreement | 27 | 18 | 0 | 9 |
| slip_a | 51 | 39 | 0 | 12 |
| slip_b | 57 | 0 | 0 | 57 |
| slip_c | 63 | 52 | 0 | 11 |
| slip_d | 20 | 10 | 0 | 10 |
| slip_e | 71 | 0 | 0 | 71 |
| title_report | 9 | 0 | 0 | 9 |
| utility_bill | 15 | 3 | 0 | 12 |
| valuation_report | 7 | 5 | 0 | 2 |
| voter_a | 46 | 1 | 0 | 45 |
| voter_b | 38 | 0 | 0 | 38 |
| x_board_a | 13 | 0 | 0 | 13 |
| x_board_b | 2 | 0 | 0 | 2 |
| x_board_c | 10 | 2 | 0 | 8 |
| x_grades | 16 | 12 | 0 | 4 |
| x_migration | 13 | 0 | 0 | 13 |
| xii_board_a | 13 | 10 | 0 | 3 |
| xii_board_b | 6 | 0 | 0 | 6 |
| xii_board_c | 12 | 4 | 0 | 8 |
| xii_stream | 17 | 14 | 0 | 3 |
| xii_supp | 11 | 11 | 0 | 0 |
