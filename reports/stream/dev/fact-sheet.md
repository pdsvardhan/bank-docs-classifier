Draft from the bucket-like stream (plan 2). These numbers will change.
Scores are from the development data.

## What happened to the files

- 3026 files were run: 1023 accepted, 73 copied, 1863 sent to review, 67 set aside. [files]
- Sent to review because damaged: 29. [review_by_reason]
- Sent to review because empty: 67. [review_by_reason]
- Sent to review because id document: 288. [review_by_reason]
- Sent to review because locked: 51. [review_by_reason]
- Sent to review because not on list: 58. [review_by_reason]
- Sent to review because several parts: 46. [review_by_reason]
- Sent to review because unsupported: 6. [review_by_reason]
- Sent to review because unsure: 1385. [review_by_reason]
- Unsure because signs and model agreed but confidence was under the cut-off: 384. [unsure_by_cause]
- Unsure because there was a hint of a critical type: 69. [unsure_by_cause]
- Unsure because signs and model named different types: 47. [unsure_by_cause]
- Unsure because no strong sign was found: 891. [unsure_by_cause]

## Accuracy

- Macro-F1 when a file sent to a person counts as not classified: 0.60 (0.56 to 0.62). [scores.not_classified.macro_f1]
- Macro-F1 when files sent to a person are left out: 1.00 (1.00 to 1.00). [scores.left_out.macro_f1]
- Weakest types by F1: Proof of Address (Aadhaar/DL/Passport/Voter ID) 0.02, Class 10 Marksheet 0.49, Class 12 Marksheet 0.49. [scores.not_classified.per_type]
- Critical types pooled: recall 1.00 when review is not a miss, 0.29 when it is. [critical.pooled]
- Identity and address as one KYC family: 1.00 (review not a miss), 0.20 (review a miss). [critical.kyc_family]
- Files that are none of the 15: 248, of which 248 went to a person; wrongly labelled as: none. [off_list]
- Layouts seen in training: 2492 files, 1034 labelled correctly, 0 wrongly, 1458 sent to a person. [by_layout_seen.seen]
- Layouts held out of training: 534 files, 62 labelled correctly, 0 wrongly, 472 sent to a person. [by_layout_seen.held_out]
- Files in language hi: 38 files, 14 labelled correctly, 0 wrongly, 24 sent to a person. [by_language.hi]
- Files in language hi+en: 616 files, 156 labelled correctly, 0 wrongly, 460 sent to a person. [by_language.hi+en]
- Files in language mr: 21 files, 8 labelled correctly, 0 wrongly, 13 sent to a person. [by_language.mr]
- Files in language mr+en: 6 files, 3 labelled correctly, 0 wrongly, 3 sent to a person. [by_language.mr+en]
- Files in language ta: 23 files, 0 labelled correctly, 0 wrongly, 23 sent to a person. [by_language.ta]
- Files in language ta+en: 86 files, 3 labelled correctly, 0 wrongly, 83 sent to a person. [by_language.ta+en]
- Generated files: 2937 files, 1079 labelled correctly, 0 wrongly, 1858 sent to a person. [by_source.generated]
- Ready-made dataset files: 32 files, 16 labelled correctly, 0 wrongly, 16 sent to a person. [by_source.readymade]
- Real public documents: 57 files, 1 labelled correctly, 0 wrongly, 56 sent to a person. [by_source.public]
- Poor-quality pictures: 309 files, 61 labelled correctly, 0 wrongly, 248 sent to a person. [by_tag.poor]
- Sideways or upside-down pictures: 120 files, 34 labelled correctly, 0 wrongly, 86 sent to a person. [by_tag.turned]

## Cost

- OCR took a mean of 2.69 and a median of 2.47 seconds a page on this laptop, over 1674 pages. [ocr]
- Reading a page took a mean of 6.01 seconds on real public documents (24 pages) and 2.62 on generated ones (1638 pages). [ocr.by_source]
- Cost per run file: ₹0.003511, against a budget of ₹0.02 a file. [cost.per_run_file]
- Largest costs by step: ocr ₹10.0229, pilot:ocr ₹3.3103, open ₹0.4663. [cost.by_step]
- Projected bill for 5,000,000 files: ₹20,423, within the ₹1,00,000 cap, including a 15% buffer of ₹2,664. Formats not measured and priced at the measured average: none. [projection]
- If every picture took as long to read as the real public pages did (2.3 times as long as generated pages, measured on 24 pages), the projected bill would be ₹45,303, within the cap. [projection.if_pictures_read_like_public]

## Hard cases, from the stress set

- 799 stress files were run: 257 accepted, 18 copied, 509 sent to review, 15 set aside. The stress set over-represents every hard case; it is never used for the headline or the bill. [stress.files]
- Files that cannot be opened: 60 files, 0 labelled correctly, 0 wrongly, 60 sent to a person. [stress.by_tag_group.cannot_open]
- Text traps (stamp-only text, old-font Hindi, bad text layer): 60 files, 22 labelled correctly, 0 wrongly, 38 sent to a person. [stress.by_tag_group.text_traps]
- Misleading or uninformative names and extensions: 30 files, 20 labelled correctly, 0 wrongly, 10 sent to a person. [stress.by_tag_group.misleading]
- Hard-to-read pictures: 60 files, 20 labelled correctly, 0 wrongly, 40 sent to a person. [stress.by_tag_group.hard_to_read]
- Indian-language and bilingual files: 132 files, 35 labelled correctly, 0 wrongly, 97 sent to a person. [stress.by_tag_group.language]
- Wrapper first pages: 80 files, 6 labelled correctly, 0 wrongly, 74 sent to a person. [stress.by_tag_group.wrapper_first]
- Several documents in one file: 60 files, 29 labelled correctly, 0 wrongly, 31 sent to a person. [stress.by_tag_group.several]
- Look-alike types: 60 files, 31 labelled correctly, 0 wrongly, 29 sent to a person. [stress.by_tag_group.lookalike]
- Identity-or-address cases: 69 files, 3 labelled correctly, 0 wrongly, 66 sent to a person. [stress.by_tag_group.id_role]
- Documents that are none of the 15: 108 files, 0 labelled correctly, 0 wrongly, 108 sent to a person. [stress.by_tag_group.off_list]
- Exact and re-saved copies: 60 files, 35 labelled correctly, 0 wrongly, 25 sent to a person. [stress.by_tag_group.duplicates]
- Thumbnails and very long files: 60 files, 40 labelled correctly, 0 wrongly, 20 sent to a person. [stress.by_tag_group.size]

## Read these numbers with care

- Small model trained on the pilot's true labels (temporary; plan 3 uses LLM labels). [notes]
- Cut-offs are provisional. [notes]
- Unsure files go straight to review: the fixes and the LLM arrive in plan 3. [notes]
- Aadhaar, driving licence and passport go to review as 'id_document' until plan 3's identity-or-address rule. [notes]
- An email with more than one attachment goes to review ('several_parts') until plan 3 judges every attachment; other files holding several documents are judged from page one. [notes]
- Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training. [notes]
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected; the sealed ones are never opened. [notes]
- OCR seconds were measured while several pages were read in parallel, which can only raise the bill. [notes]
- Costs repeat between runs to within about 1%: file-opening and OCR seconds are replayed from the first run, while training and decision time are measured live. [notes]
