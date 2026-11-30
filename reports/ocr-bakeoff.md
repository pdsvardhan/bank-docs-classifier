# OCR bake-off

Pages are generated for this test only: five Latin-script types plus Hindi and Tamil pages, each clean, mildly damaged and poor. Word recall is the share of the page's own words (three letters or more) found in the reading. Type kept is the share of pages whose strong type sign survives reading, among pages that have one. Seconds are on one core of this laptop; rupees double them, as the cost meter does.

| Configuration | Pages | Word recall | Type kept | Seconds a page | Rupees a page |
|---|---|---|---|---|---|
| tess-best (all) | 210 | 0.65 | 0.70 | 1.83 | 0.00407 |
| tess-best tier:clean | 70 | 0.99 | 1.00 | 2.19 | |
| tess-best tier:mild | 70 | 0.97 | 1.00 | 2.66 | |
| tess-best tier:poor | 70 | 0.00 | 0.09 | 0.65 | |
| tess-best script:Devanagari | 30 | 0.63 | 0.00 | 3.40 | |
| tess-best script:Latin | 150 | 0.66 | 0.70 | 1.60 | |
| tess-best script:Tamil | 30 | 0.66 | 0.00 | 1.45 | |
| tess-fast (all) | 210 | 0.65 | 0.70 | 1.68 | 0.00373 |
| tess-fast tier:clean | 70 | 0.99 | 1.00 | 2.09 | |
| tess-fast tier:mild | 70 | 0.97 | 1.00 | 2.28 | |
| tess-fast tier:poor | 70 | 0.00 | 0.09 | 0.66 | |
| tess-fast script:Devanagari | 30 | 0.63 | 0.00 | 2.12 | |
| tess-fast script:Latin | 150 | 0.66 | 0.70 | 1.60 | |
| tess-fast script:Tamil | 30 | 0.66 | 0.00 | 1.64 | |
| tess-best-clean (all) | 210 | 0.62 | 0.67 | 1.66 | 0.00368 |
| tess-best-clean tier:clean | 70 | 0.95 | 1.00 | 1.97 | |
| tess-best-clean tier:mild | 70 | 0.92 | 1.00 | 2.25 | |
| tess-best-clean tier:poor | 70 | 0.00 | 0.00 | 0.75 | |
| tess-best-clean script:Devanagari | 30 | 0.59 | 0.00 | 3.06 | |
| tess-best-clean script:Latin | 150 | 0.63 | 0.67 | 1.40 | |
| tess-best-clean script:Tamil | 30 | 0.63 | 0.00 | 1.53 | |
| tess-fast-clean (all) | 210 | 0.62 | 0.67 | 1.47 | 0.00327 |
| tess-fast-clean tier:clean | 70 | 0.95 | 1.00 | 1.80 | |
| tess-fast-clean tier:mild | 70 | 0.92 | 1.00 | 1.88 | |
| tess-fast-clean tier:poor | 70 | 0.00 | 0.00 | 0.74 | |
| tess-fast-clean script:Devanagari | 30 | 0.59 | 0.00 | 1.76 | |
| tess-fast-clean script:Latin | 150 | 0.63 | 0.67 | 1.40 | |
| tess-fast-clean script:Tamil | 30 | 0.63 | 0.00 | 1.53 | |
| rapid (all) | 210 | 0.62 | 0.73 | 20.69 | 0.04598 |
| rapid tier:clean | 70 | 0.87 | 1.00 | 27.35 | |
| rapid tier:mild | 70 | 0.88 | 1.00 | 24.77 | |
| rapid tier:poor | 70 | 0.09 | 0.20 | 9.96 | |
| rapid script:Devanagari | 30 | 0.47 | 0.00 | 23.34 | |
| rapid script:Latin | 150 | 0.65 | 0.73 | 20.32 | |
| rapid script:Tamil | 30 | 0.59 | 0.00 | 19.90 | |
| rapid-clean (all) | 210 | 0.56 | 0.65 | 22.65 | 0.05034 |
| rapid-clean tier:clean | 70 | 0.87 | 1.00 | 26.90 | |
| rapid-clean tier:mild | 70 | 0.83 | 0.94 | 26.19 | |
| rapid-clean tier:poor | 70 | 0.00 | 0.00 | 14.88 | |
| rapid-clean script:Devanagari | 30 | 0.37 | 0.00 | 23.89 | |
| rapid-clean script:Latin | 150 | 0.61 | 0.65 | 22.58 | |
| rapid-clean script:Tamil | 30 | 0.53 | 0.00 | 21.79 | |

## Projected OCR bill

Page one of every picture (58% of 5,000,000 files), with 20% of pictures poor.

| Configuration | Rupees for the bucket |
|---|---|
| tess-best | 14,628 |
| tess-fast | 12,706 |
| tess-best-clean | 12,674 |
| tess-fast-clean | 10,721 |
| rapid | 141,498 |
| rapid-clean | 155,279 |

Run: 10 pages per cell, seed 3, configurations run side by side in 6 processes, so seconds include some contention.
