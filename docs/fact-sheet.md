From the bucket-like stream, run with the full pipeline: second looks, the LLM, spot-checks and the budget dial.
Scores are from the sealed test data.

## What happened to the files

- 3020 files were run: 2390 accepted, 165 copied, 396 sent to review, 69 set aside. [files]
- 13% of files went to review. On 5,000,000 files that is about 655,629 files, or 5,464 hours of a person's time at 30 seconds a file (the 30 seconds is an assumption). [files]
- Sent to review because damaged: 22. [review_by_reason]
- Sent to review because empty: 69. [review_by_reason]
- Sent to review because locked: 48. [review_by_reason]
- Sent to review because several parts: 8. [review_by_reason]
- Sent to review because spend cap: 134. [review_by_reason]
- Sent to review because unsupported: 6. [review_by_reason]
- Sent to review because unsure: 178. [review_by_reason]
- Unsure because there was a hint of a critical type: 4. [unsure_by_cause]
- Unsure because signs and model named different types: 33. [unsure_by_cause]
- Unsure because no strong sign was found: 141. [unsure_by_cause]

## Accuracy

- Macro-F1 when a file sent to a person counts as not classified: 0.92. [scores.not_classified.macro_f1]
- Macro-F1 when files sent to a person are left out: 0.97. [scores.left_out.macro_f1]
- The same strict macro-F1 with identity and address proofs as one type: 0.94. [scores.not_classified.macro_f1_kyc_family]
- Weakest types by F1: Proof of Identity (Aadhaar/DL/Passport/PAN) 0.76, Proof of Address (Aadhaar/DL/Passport/Voter ID) 0.78, Credit Card statement 0.86. [scores.not_classified.per_type]
- Recall on critical types, held against the brief's 0.90 with a file sent to a person counted as missed: 0.89 with identity and address as one family, 0.77 as two types. [critical.pooled_strict_family]
- Critical types pooled: recall 0.88 when review is not a miss, 0.77 when it is. [critical.pooled]
- Identity and address as one KYC family: 1.00 (review not a miss), 0.88 (review a miss). [critical.kyc_family]
- Files that are none of the 15: 257, of which 146 were labelled none of the 15 and 103 went to a person; wrongly labelled as: Proof of Address (Aadhaar/DL/Passport/Voter ID) 1, Salary Slip 5, ITR 1, GST Registration / GST Return 1. [off_list]
- Layouts seen in training: 2510 files, 2032 labelled correctly, 98 wrongly, 380 sent to a person. [by_layout_seen.seen]
- Layouts held out of training: 510 files, 389 labelled correctly, 36 wrongly, 85 sent to a person. [by_layout_seen.held_out]
- Files in language hi: 31 files, 22 labelled correctly, 0 wrongly, 9 sent to a person. [by_language.hi]
- Files in language hi+en: 600 files, 444 labelled correctly, 79 wrongly, 77 sent to a person. [by_language.hi+en]
- Files in language mr: 23 files, 18 labelled correctly, 0 wrongly, 5 sent to a person. [by_language.mr]
- Files in language mr+en: 7 files, 6 labelled correctly, 0 wrongly, 1 sent to a person. [by_language.mr+en]
- Files in language ta: 15 files, 12 labelled correctly, 0 wrongly, 3 sent to a person. [by_language.ta]
- Files in language ta+en: 74 files, 68 labelled correctly, 1 wrongly, 5 sent to a person. [by_language.ta+en]
- Generated files: 2951 files, 2372 labelled correctly, 132 wrongly, 447 sent to a person. [by_source.generated]
- Ready-made dataset files: 34 files, 34 labelled correctly, 0 wrongly, 0 sent to a person. [by_source.readymade]
- Real public documents: 35 files, 15 labelled correctly, 2 wrongly, 18 sent to a person. [by_source.public]
- Poor-quality pictures: 335 files, 193 labelled correctly, 23 wrongly, 119 sent to a person. [by_tag.poor]
- Sideways or upside-down pictures: 113 files, 82 labelled correctly, 4 wrongly, 27 sent to a person. [by_tag.turned]

## How the files were settled

- The LLM was asked about 611 of 3020 run files (20%), in 625 calls, reading 398,447 tokens and writing 9,565: ₹9.6076, or ₹0.0154 a call. [llm.run]
- The LLM is ollama:qwen3:4b:seed7, a free local model standing in for the brief's LLM API. Its calls are billed at the brief's token prices; the laptop's time for it is not billed. [llm.model]
- Second looks: each attachment of an email judged on 38 files, 30 of which ended with a label; the LLM asked again with more text on 11 files, 7 of which ended with a label; the LLM asked on 580 files, 410 of which ended with a label; the next pages read on 152 files, 132 of which ended with a label; page one read again, sharper on 372 files, 188 of which ended with a label; page one read by the stronger reader on 247 files, 105 of which ended with a label. [fixes]
- How labels were decided: an email's attachments: 30 labels, 6 wrong; signs and small model agreeing: 1604 labels, 0 wrong; what else is in an ID's folder: 99 labels, 12 wrong; the pilot's usual role for an ID kind: 71 labels, 26 wrong; an ID kind that has one role: 9 labels, 1 wrong; the LLM with a cheap check agreeing: 381 labels, 9 wrong; an ID's file name: 36 labels, 1 wrong; the side of an ID that shows: 191 labels, 79 wrong. [decided_by]
- Budget dial: ₹47.9874 to plan with for the run's files; files settled at each level: level 1: 1442, level 2: 1320; the last forecast was ₹46.8956. [dial]
- Spot-checks: 203 accepted files got a thorough second look (10% in the prototype, 0.5% in the bill); 32 disagreed, which was counted but did not unseat a label, because the LLM giving the second look had not met the accept target in the pilot. [spot_checks]
- Pilot: 921 files, 460 labelled by a person. The LLM's label on a long passage matched the person's on 285 of 373, so the small model learned from the person's labels only. [pilot]
- Cut-offs computed from the pilot. Lowest confidence accepted, by target: target 0.95: 0.15; target 0.97: 0.15; target 0.98: 0.15; target 0.99: cannot be certified. A picture with fewer than 22 words is read again. The LLM is sent at most 300 tokens of text beyond which it got no better. [pilot.cutoffs]
- People: 465 of 3020 run files (15%) went to a person, about 769,868 of 5,000,000 at that rate; the pilot needed 460 files labelled by a person, a number that does not grow with the bucket. [human]

## Cost

- OCR took a mean of 2.29 and a median of 2.05 seconds a page on this laptop, over 1680 pages. [ocr]
- Reading a page took a mean of 4.97 seconds on real public documents (20 pages) and 2.23 on generated ones (1638 pages). [ocr.by_source]
- Cost per run file: ₹0.017121, against a budget of ₹0.02 a file. [cost.per_run_file]
- Cost per run file as the bill prices it, with spot-checks at the design's share of accepted files: ₹0.015528. [cost.priced_per_run_file]
- Largest costs by step: fix:strong ₹22.3142, pilot:llm ₹11.7204, llm ₹9.3516. [cost.by_step]
- Projected bill for 5,000,000 files: ₹91,327, within the ₹1,00,000 cap, including a 15% buffer of ₹11,912. Formats not measured and priced at the measured average: none. [projection]
- If every picture took as long to read as the real public pages did (2.2 times as long as generated pages, measured on 20 pages), the projected bill would be ₹177,923, over the cap. [projection.if_pictures_read_like_public]

## Hard cases, from the stress set (development data)

- 799 stress files were run: 624 accepted, 37 copied, 123 sent to review, 15 set aside. The stress set over-represents every hard case; it is never used for the headline or the bill. [stress.files]
- Files that cannot be opened: 60 files, 0 labelled correctly, 0 wrongly, 60 sent to a person. [stress.by_tag_group.cannot_open]
- Text traps (stamp-only text, old-font Hindi, bad text layer): 60 files, 58 labelled correctly, 0 wrongly, 2 sent to a person. [stress.by_tag_group.text_traps]
- Misleading or uninformative names and extensions: 30 files, 28 labelled correctly, 0 wrongly, 2 sent to a person. [stress.by_tag_group.misleading]
- Hard-to-read pictures: 60 files, 45 labelled correctly, 3 wrongly, 12 sent to a person. [stress.by_tag_group.hard_to_read]
- Indian-language and bilingual files: 132 files, 114 labelled correctly, 1 wrongly, 17 sent to a person. [stress.by_tag_group.language]
- Wrapper first pages: 80 files, 67 labelled correctly, 3 wrongly, 10 sent to a person. [stress.by_tag_group.wrapper_first]
- Several documents in one file: 60 files, 48 labelled correctly, 6 wrongly, 6 sent to a person. [stress.by_tag_group.several]
- Look-alike types: 60 files, 58 labelled correctly, 0 wrongly, 2 sent to a person. [stress.by_tag_group.lookalike]
- Identity-or-address cases: 69 files, 40 labelled correctly, 27 wrongly, 2 sent to a person. [stress.by_tag_group.id_role]
- Documents that are none of the 15: 108 files, 83 labelled correctly, 4 wrongly, 21 sent to a person. [stress.by_tag_group.off_list]
- Exact and re-saved copies: 60 files, 58 labelled correctly, 0 wrongly, 2 sent to a person. [stress.by_tag_group.duplicates]
- Thumbnails and very long files: 60 files, 40 labelled correctly, 0 wrongly, 20 sent to a person. [stress.by_tag_group.size]

## Read these numbers with care

- The LLM is a free model on this laptop that stands in for the brief's LLM API. Every call is billed at the brief's token prices, from the model's own token counts. The laptop's time for it is not billed. [notes]
- The pilot's labels come from the LLM on a long passage; a person's label replaces it on half the pilot files, and the test data's true labels stand in for that person. Every cut-off is computed from those person-given labels. [notes]
- A critical file sent to a person counts as missed in the recall held against the brief's 0.90. Identity and address proofs are scored both as two types and as one family: the brief lists Aadhaar, driving licence and passport under both, so the document cannot say which it was handed in as. [notes]
- The prototype spot-checks one accepted file in ten so that the mechanism has something to show; the bill prices one in two hundred, as the design does. [notes]
- A scan that holds several documents is judged from its first pages; an email is judged from every attachment. [notes]
- Pilot files with a held-out layout are neither trained on nor scored, so those layouts are unseen in training. [notes]
- Real public documents are labelled from their publishers' titles. The development ones were also read, and one label was corrected; the sealed ones are never opened. [notes]
- OCR seconds were measured while several pages were read in parallel, which can only raise the bill. [notes]
- Costs repeat between runs to within about 1%: file-opening, OCR and LLM answers are replayed from the first run, while training and decision time are measured live. [notes]
