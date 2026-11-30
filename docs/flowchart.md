# Pipeline flowchart

Every box is built and measured. The numbers are from the sealed test run unless a line says otherwise; the report they come from is `reports/stream/sealed/report.md`.

```mermaid
flowchart TD
    S0["Stage 0 · Inventory<br/>List every file: name,<br/>size, checksum (free)"]
    Q0{"Under 1 KB, or an exact<br/>copy of a file already<br/>labelled?"}
    X0["To a person:<br/>empty file"]
    C0["Label copied from the<br/>first copy, free (an ID's<br/>copy gets its own role)"]
    S1["Stage 1 · First look<br/>(about Rs. 0.003)<br/>Open the file once. Typed<br/>text is read directly; a<br/>picture has page one<br/>read by OCR"]
    Q1{"Did the file<br/>open?"}
    X1["To a person: locked,<br/>damaged or unsupported"]
    PILOT["Pilot: a sample treated<br/>thoroughly, half of it<br/>labelled by a person"]
    S2{"Stage 2 · Cheap decision<br/>Do signs and small model<br/>name the same type, with<br/>confidence over the<br/>cut-off and no hint of<br/>a critical type?"}
    A1(["Label accepted:<br/>one of the 15,<br/>or none of the 15"])
    SPOT["Spot-check: a share of<br/>all accepted labels gets<br/>a thorough second look"]
    Q2{"Is it a recognised<br/>Aadhaar, licence<br/>or passport?"}
    F2["Identity-or-address rule<br/>(free): file name, then<br/>folder, then side shown,<br/>then usual role"]
    A2(["Label accepted:<br/>identity proof or<br/>address proof"])
    DIAL["Budget dial: at every 2%<br/>of the run, the forecast<br/>bill moves it one level"]
    Q3{"Money check<br/>Is there money for a<br/>paid second look?"}
    X3["To a person:<br/>spend cap"]
    X4["To a person:<br/>budget"]
    S3{"Stage 3 · Why is it<br/>unsure? The first<br/>reason that applies"}
    F1["Judge each attachment<br/>(Rs. 0.001 and up); the<br/>most critical type<br/>names the file"]
    A3(["Label accepted"])
    X6["To a person:<br/>several parts"]
    F3["Read page one again<br/>(Rs. 0.005 and up):<br/>sharper, the other way<br/>up, then the stronger<br/>reader"]
    F4["Read the next two<br/>pages (up to Rs. 0.01)"]
    BACK(("Back to Stage 2<br/>with the new text"))
    S4["Stage 4 · LLM<br/>(about Rs. 0.015)<br/>on trimmed text, long<br/>numbers blanked"]
    Q4{"Does a cheap check<br/>name the same type?"}
    A4(["Label accepted"])
    X5["To a person:<br/>unsure"]
    F5["One deeper call,<br/>with more text"]

    S0 --> Q0
    Q0 -- "under 1 KB" --> X0
    Q0 -- "exact copy" --> C0
    Q0 -- "neither" --> S1
    S1 --> Q1
    Q1 -- "no" --> X1
    Q1 -- "yes" --> S2
    PILOT -. "trains the small model,<br/>computes every cut-off" .-> S2
    S2 -- "yes: accept" --> A1
    A1 -. "sampled" .-> SPOT
    S2 -- "no: spend more" --> Q2
    Q2 -- "yes" --> F2
    F2 --> A2
    Q2 -- "no" --> Q3
    DIAL -. "sets the accept target and<br/>which second looks are on" .-> Q3
    Q3 -- "no: this file has had 3<br/>second looks or Rs. 0.10" --> X3
    Q3 -- "no: the run is short<br/>of money (budget dial)" --> X4
    Q3 -- "yes" --> S3
    S3 -- "email with several<br/>attachments" --> F1
    S3 -- "picture with<br/>no clear sign" --> F3
    S3 -- "page one is<br/>a wrapper" --> F4
    S3 -- "anything else" --> S4
    F1 -- "every one settled" --> A3
    F1 -- "one not settled" --> X6
    F3 --> BACK
    F4 --> BACK
    S4 --> Q4
    Q4 -- "yes: accept" --> A4
    Q4 -- "no" --> X5
    Q4 -- "LLM unsure, and<br/>more text to show" --> F5
    F5 -- "same rule, once" --> Q4

    classDef stage fill:#e7f0ff,stroke:#2f5fd0,color:#111111
    classDef accept fill:#d8f5dd,stroke:#2b8a3e,color:#111111
    classDef person fill:#ffe9cf,stroke:#d9480f,color:#111111
    classDef steer fill:#f1f3f5,stroke:#868e96,color:#111111
    classDef back fill:#fff9db,stroke:#e67700,color:#111111
    class S0,S1,S2,S3,S4 stage
    class A1,A2,A3,A4,C0 accept
    class X0,X1,X3,X4,X5,X6 person
    class PILOT,DIAL,SPOT steer
    class BACK back
```

The same chart as a picture: [flowchart.png](flowchart.png).

How to read it: blue is a stage a file passes through, green is a label the system gives, orange is a file handed to a person with the reason, grey is what steers the run, and the yellow circle sends a file back to Stage 2 with its new text. Two details the chart leaves out: an email with several attachments is always judged attachment by attachment, even when its own text looked settled; and an ID proof named by the LLM still goes through the identity-or-address rule.

## At each stage: accept, or spend more?

| Stage | Costs about | Accept when | Otherwise | Why the line is there |
|---|---|---|---|---|
| Stage 0 · Inventory | nothing | The file is an exact copy of one already labelled | Open it | A checksum match is certain and free |
| Stages 1 and 2 · First look and cheap decision | Rs. 0.003 | Signs and small model name the same type, the model's confidence clears the cut-off, no strong sign points elsewhere, and a non-critical label has no hint of a critical type | Find out why it is unsure | Two independent cheap checks agreeing was right on every pilot file a person labelled; one alone was not |
| Stage 3 · Sharper re-read, then stronger reader | Rs. 0.005, then Rs. 0.013 measured alone (Rs. 0.09 as billed in the sealed run, under load) | The new reading passes the cheap decision | Next reason, then the LLM | A card on a scanner's glass is too small at working size; the stronger reader is kept for what the first cannot read because it takes four times as long |
| Stage 3 · Next pages | Rs. 0.001 to 0.01 | Page one and the next two pass the cheap decision | The LLM | A cover letter or stamp paper says nothing about the document behind it |
| Stage 3 · Email attachments | Rs. 0.001 and up | Every attachment is settled; the most critical type among them names the file | A person, with reason "several parts" | An email's own text says little about what is attached to it |
| Stage 4 · LLM | Rs. 0.015 | A cheap check names the same type, or the LLM alone met the accept target in the pilot | A person | The stand-in LLM was right on about two files in three it was asked about, and almost never says it is unsure |
| "None of the 15" from the LLM | | A sign of an off-list document is present | A person | Both the LLM and the small model call any unreadable page "none" |
| Identity or address | nothing | Always, with how it was decided recorded | | The document cannot say which proof it is; a person could not either without the upload record |
| Any file | | | A person, once it has had three second looks or cost Rs. 0.10 | No single file may eat the budget of many |

## Cut-offs: the rule, and the value it gave

No cut-off is picked by hand. Each is computed from pilot files a person labelled, and printed in the report.

| Cut-off | Rule | Value |
|---|---|---|
| Accept: small-model confidence | The lowest confidence at which the lower end of the range for "share of accepted pilot labels that were right" still meets the target | 0.15 for target 0.95; 0.15 for target 0.97; 0.15 for target 0.98 |
| A target the pilot cannot certify | Borrows the highest target it can | Not certified: 0.99. The cut-offs rest on 227 pilot files |
| Critical hint: small-model confidence for a critical type | The highest value that still catches 98% of the pilot's critical files the cheap step called something else | Off: no such file among 227. A sign of a critical type still blocks |
| Read a picture again | With the dial open, any unsettled picture with no sign; otherwise one with fewer words than nine in ten settled pilot pictures | 22 words |
| LLM text limit | The smallest limit at which the LLM was as accurate as at the largest | 300 tokens |
| LLM labels used to train the small model | Only if they match the person's on pilot files at the accept target | No; 285 of 373 matched |
| LLM answer trusted on its own | Only if the LLM alone met the accept target on pilot files the cheap checks could not settle | 300 tokens: 69 of 110; 600 tokens: 69 of 110; 1200 tokens: 69 of 110. With a cheap check agreeing: 66 of 70 |
| Spot-check disagreement unseats a label | Only if the LLM giving the second look met the accept target | No |
| Usual role of an ID kind | The role that kind more often had among the pilot's person-labelled files | aadhaar: address, driving licence: address, passport: address |

Fixed settings, each with its reason in the code: files under 1 KB are set aside; a first page under 40 words on a longer file is treated as a wrapper; a file gets three second looks and Rs. 0.10.

## The budget dial

At every 2% of the run the forecast bill is compared with the money the run may plan with. The dial moves at most one level.

| Level | When (forecast over money to plan with) | Accept target, ordinary / critical | LLM text | What changes |
|---|---|---|---|---|
| 0 | under 0.80 | 99% / 99% | 1,200 tokens | Everything on; any unsettled picture is read again; the stronger reader |
| 1, the start | up to 1.00 | 97% / 98% | 600 | The same, at the default targets |
| 2 | up to 1.10 | 97% / 98% | 450 | Re-read only pictures with few words; no stronger reader |
| 3 | up to 1.25 | 95% / 98% | 300 | No deeper LLM call |
| 4 | above | 95% / 98% | 300 | Only files with a hint of a critical type may use the LLM |

15% of the money is held back until the last fifth of the files. When the money left covers only a first look for each file left, unsure files go to a person with reason "budget", so the cap is never passed.

### The dial in three runs

| Run | Money per file | Files settled at each level | Projected bill |
|---|---|---|---|
| Sealed stream | Rs. 0.02 | level 1: 1,442; level 2: 1,320 | Rs. 91,327 |
| Development stream | Rs. 0.02 | level 0: 1,375; level 1: 1,390 | Rs. 75,139 |
| Development stream, two-fifths of the money | Rs. 0.008 | level 1: 55; level 2: 565; level 3: 1,705; level 4: 440; then 234 files to a person with reason "budget" | Rs. 37,455, against Rs. 40,000 |

The sealed run moved back and forth between levels 1 and 2, and the development run between levels 0 and 1; the dial does not settle on one level, because each forecast prices the files left at the present level's cost. With two-fifths of the money the run tightened to the last level, then sent what it could not afford to a person, and stayed under its cap.
