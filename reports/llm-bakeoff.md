# Choosing the stand-in LLM

The brief's price list has an "LLM API" priced per token. This prototype has no key for one, so a free model on the laptop answers in its place. Each candidate was asked about the same development files: ones the cheap checks sent on as unsure, with the text of their first page, long numbers blanked. No sealed file was used.

Right means the model named the true type; identity and address proofs count as one family, because which of the two an ID is, is decided by a separate rule. Unsure means the model said so, or its reply was not one of the allowed answers. Rupees a call is at the brief's rates, Rs. 22 per million tokens read and Rs. 88 per million written, using each model's own token counts. Seconds are on this laptop's graphics card. The laptop's time is not billed: it stands in for a service the brief prices by the token.

| Model | Files asked | Share right | Share unsure | Share wrong | No answer | Tokens read | Largest question | Tokens written | Rupees a call | Seconds a call |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma3:4b | 320 | 0.61 | 0.01 | 0.38 | 0 | 562 | 1928 | 8.6 | 0.0131 | 0.70 |
| qwen3:4b | 320 | 0.66 | 0.00 | 0.34 | 0 | 593 | 2894 | 15.7 | 0.0144 | 1.64 |
| llama3.2:3b | 320 | 0.56 | 0.00 | 0.44 | 0 | 572 | 3472 | 7.5 | 0.0132 | 0.81 |

Chosen: qwen3:4b. The rule: the most accurate model; among models within one point of the best (0.66), the fastest.

The chosen model is right on 66% of these files, which is under 80%. That is the first sign that a free local model may be too weak for this step, and that a paid LLM key may be needed to reach the brief's accuracy bars.

## Share right on parts of the sample

The whole-sample figure mixes files no model could get right from page one with files it can. The choice above uses the whole sample.

| Part of the sample | gemma3:4b | qwen3:4b | llama3.2:3b |
|---|---|---|---|
| The first page is a cover letter, fax sheet, stamp paper or report cover | 0.27 (16 of 60) | 0.23 (14 of 60) | 0.23 (14 of 60) |
| The first page is the document itself | 0.69 (179 of 260) | 0.76 (197 of 260) | 0.63 (165 of 260) |
| The first page is the document itself, and 60 or more words of it were read | 0.70 (105 of 149) | 0.85 (127 of 149) | 0.67 (100 of 149) |
| The first page is the document itself, and fewer than 60 words were read | 0.67 (74 of 111) | 0.63 (70 of 111) | 0.59 (65 of 111) |

## Right answers by type

| Type | gemma3:4b | qwen3:4b | llama3.2:3b |
|---|---|---|---|
| Audited Financial Statements | 10 of 13 | 12 of 13 | 10 of 13 |
| Bank Statement | 9 of 24 | 18 of 24 | 8 of 24 |
| Class 10 Marksheet | 4 of 20 | 14 of 20 | 17 of 20 |
| Class 12 Marksheet | 15 of 20 | 8 of 20 | 0 of 20 |
| Company Constitution & Board Resolution | 6 of 16 | 11 of 16 | 11 of 16 |
| Credit Card Application | 16 of 20 | 17 of 20 | 17 of 20 |
| Credit Card statement | 19 of 20 | 18 of 20 | 14 of 20 |
| GST Registration / GST Return | 14 of 20 | 14 of 20 | 14 of 20 |
| ITR | 12 of 20 | 13 of 20 | 12 of 20 |
| Legal Contract | 17 of 21 | 1 of 21 | 0 of 21 |
| Loan application form | 18 of 20 | 17 of 20 | 18 of 20 |
| None of the 15 | 2 of 21 | 11 of 21 | 3 of 21 |
| Proof of Address | 18 of 23 | 15 of 23 | 16 of 23 |
| Proof of Identity | 10 of 21 | 5 of 21 | 4 of 21 |
| Property & Collateral Documents | 8 of 20 | 20 of 20 | 19 of 20 |
| Salary Slip | 17 of 21 | 17 of 21 | 16 of 21 |

## The models and the sample

- `gemma3:4b`: 3.4 GB on disk, 3.9B parameters, Q4_K_M, digest 68ceab7e468a, from the Ollama library (https://ollama.com/library/gemma3).
- `qwen3:4b`: 2.5 GB on disk, 4.0B parameters, Q4_K_M, digest 359d7dd4bcda, from the Ollama library (https://ollama.com/library/qwen3).
- `llama3.2:3b`: 2.0 GB on disk, 3.2B parameters, Q4_K_M, digest a80c4f17acd5, from the Ollama library (https://ollama.com/library/llama3.2).
- Runner: Ollama 0.40.19, temperature 0, seed 7, thinking switched off, the answer held to a JSON form and to 24 tokens.
- Text sent: the first 600 tokens of page one, counted as 4 characters a token; the bill uses the model's own count.
- Sample: 320 files drawn with seed 11 from the 1397 files of the development stream that the cheap checks sent on as unsure and that had text; up to 20 of each type first, then as the unsure files are mixed. None of the 15 21; Bank Statement 24; Legal Contract 21; Proof of Identity 21; Proof of Address 23; Loan application form 20; Salary Slip 21; ITR 20; Property & Collateral Documents 20; Credit Card Application 20; Credit Card statement 20; Class 10 Marksheet 20; Class 12 Marksheet 20; Company Constitution & Board Resolution 16; GST Registration / GST Return 20; Audited Financial Statements 13.
