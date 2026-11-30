"""Choosing the stand-in LLM, on development files only.

The files asked about are ones the cheap checks sent on as unsure, with the text of
their first page: the kind of file an LLM is asked about in a run. Every candidate
gets the same question about the same text. The most accurate model is chosen;
among models within one point of the best, the fastest.

Identity and address proofs count as one family here. Which of the two an Aadhaar
card is, is decided by the role rule, not by the model."""
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from docsort.evidence import EvidenceStore
from docsort.llm import LLM, Completion, ask
from docsort.meter import CostMeter
from docsort.rates import BRIEF_RATES
from docsort.taxonomy import KYC_FAMILY, SHORT_NAMES, DocType

SAMPLE_SEED = 11
PER_TYPE = 20            # files of each type in the sample, where the stream has that many unsure ones
WITHIN = 0.01            # models this close to the best in accuracy are told apart by speed

Candidate = tuple[str, str, DocType]      # key, page-one text, true type


@dataclass(frozen=True)
class ModelScore:
    asked: int
    right: int
    wrong: int
    unsure: int
    failed: int                               # the call gave nothing back
    tokens_in_mean: float                     # over the calls that answered
    tokens_out_mean: float
    seconds_mean: float
    per_type: Mapping[str, tuple[int, int]]   # short type name -> (right, asked)
    tokens_in_max: int = 0

    def _share(self, count: int) -> float:
        return count / self.asked if self.asked else 0.0

    @property
    def accuracy(self) -> float:
        return self._share(self.right)

    @property
    def unsure_share(self) -> float:
        return self._share(self.unsure)

    @property
    def wrong_share(self) -> float:
        return self._share(self.wrong)

    @property
    def rupees_per_call(self) -> float:
        return self.tokens_in_mean * BRIEF_RATES.token_in + self.tokens_out_mean * BRIEF_RATES.token_out


class _Timed:
    """Passes calls through and keeps how long each took."""

    def __init__(self, llm: LLM) -> None:
        self.llm = llm
        self.name = llm.name
        self.seconds: list[float] = []

    def complete(self, prompt: str, max_tokens: int) -> Completion:
        done = self.llm.complete(prompt, max_tokens)
        self.seconds.append(done.seconds)
        return done


def _same(answer: DocType, truth: DocType) -> bool:
    return answer == truth or (answer in KYC_FAMILY and truth in KYC_FAMILY)


def score_model(llm: LLM, sample: Sequence[tuple[str, DocType]], limit: int = 600) -> ModelScore:
    """Asks about each (text, true type) once, with the text trimmed to `limit` tokens."""
    timed = _Timed(llm)
    right = wrong = unsure = failed = 0
    tokens_in: list[int] = []
    tokens_out: list[int] = []
    by_type: dict[DocType, list[int]] = defaultdict(lambda: [0, 0])
    for number, (text, truth) in enumerate(sample):
        answer = ask(timed, text, limit, CostMeter(), str(number))
        by_type[truth][1] += 1
        if answer.failed:
            failed += 1
            continue
        tokens_in.append(answer.tokens_in)
        tokens_out.append(answer.tokens_out)
        if answer.unsure or answer.label is None:
            unsure += 1
        elif _same(answer.label, truth):
            right += 1
            by_type[truth][0] += 1
        else:
            wrong += 1

    def mean(values: Sequence[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    return ModelScore(len(sample), right, wrong, unsure, failed, mean(tokens_in), mean(tokens_out),
                      mean(timed.seconds), {SHORT_NAMES[t]: (r, n) for t, (r, n) in sorted(by_type.items())},
                      max(tokens_in, default=0))


def choose(scores: Mapping[str, ModelScore]) -> str:
    """The most accurate model; among those within one point of it, the fastest."""
    best = max(score.accuracy for score in scores.values())
    close = [name for name, score in scores.items() if best - score.accuracy <= WITHIN + 1e-9]
    return min(close, key=lambda name: (scores[name].seconds_mean, name))


def unsure_files(results: Iterable[Mapping[str, str]], truth: Mapping[str, DocType],
                 checksums: Mapping[str, str], store: EvidenceStore) -> list[Candidate]:
    """Files a cheap run sent on as unsure, with the text it read from them and their true type."""
    found: list[Candidate] = []
    for row in results:
        if row["outcome"] != "review" or row["reason"] != "unsure":
            continue
        kept = store.get(checksums.get(row["key"], ""))
        if kept is None or not kept.found.text.strip():
            continue
        found.append((row["key"], kept.found.text, truth[row["key"]]))
    return sorted(found)


def draw_sample(files: Sequence[Candidate], n: int, per_type: int = PER_TYPE,
                seed: int = SAMPLE_SEED) -> list[Candidate]:
    """`n` files: up to `per_type` of every type first, the rest as the unsure files themselves are mixed."""
    ordered = sorted(files)                     # so the draw does not depend on the order given
    if len(ordered) <= n:
        return ordered
    rng = random.Random(seed)
    groups: dict[DocType, list[Candidate]] = defaultdict(list)
    for item in ordered:
        groups[item[2]].append(item)
    floor = min(per_type, n // len(groups))
    chosen: list[Candidate] = []
    rest: list[Candidate] = []
    for doc_type in sorted(groups):
        group = groups[doc_type]
        rng.shuffle(group)
        chosen += group[:floor]
        rest += group[floor:]
    rng.shuffle(rest)
    return sorted(chosen + rest[: n - len(chosen)])


def render_llm_bakeoff(scores: Mapping[str, ModelScore], chosen: str | None = None,
                       notes: Sequence[str] = (),
                       parts: Mapping[str, Mapping[str, ModelScore]] | None = None) -> str:
    """`parts` maps the name of a part of the sample to each model's score on that part alone."""
    lines = ["# Choosing the stand-in LLM", "",
             "The brief's price list has an \"LLM API\" priced per token. This prototype has no key for one, "
             "so a free model on the laptop answers in its place. Each candidate was asked about the same "
             "development files: ones the cheap checks sent on as unsure, with the text of their first page, "
             "long numbers blanked. No sealed file was used.", "",
             "Right means the model named the true type; identity and address proofs count as one family, "
             "because which of the two an ID is, is decided by a separate rule. Unsure means the model said "
             "so, or its reply was not one of the allowed answers. Rupees a call is at the brief's rates, "
             f"Rs. {BRIEF_RATES.llm_in_rs_per_mtok:.0f} per million tokens read and "
             f"Rs. {BRIEF_RATES.llm_out_rs_per_mtok:.0f} per million written, using each model's own token "
             "counts. Seconds are on this laptop's graphics card. The laptop's time is not billed: it stands "
             "in for a service the brief prices by the token.", "",
             "| Model | Files asked | Share right | Share unsure | Share wrong | No answer | Tokens read | "
             "Largest question | Tokens written | Rupees a call | Seconds a call |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, score in scores.items():
        lines.append(f"| {name} | {score.asked} | {score.accuracy:.2f} | {score.unsure_share:.2f} | "
                     f"{score.wrong_share:.2f} | {score.failed} | {score.tokens_in_mean:.0f} | "
                     f"{score.tokens_in_max} | {score.tokens_out_mean:.1f} | {score.rupees_per_call:.4f} | "
                     f"{score.seconds_mean:.2f} |")
    if chosen is not None:
        best = max(score.accuracy for score in scores.values())
        lines += ["", f"Chosen: {chosen}. The rule: the most accurate model; among models within one point "
                      f"of the best ({best:.2f}), the fastest."]
        if scores[chosen].accuracy < 0.80:
            lines += ["", f"The chosen model is right on {scores[chosen].accuracy:.0%} of these files, which is "
                          "under 80%. That is the first sign that a free local model may be too weak for this "
                          "step, and that a paid LLM key may be needed to reach the brief's accuracy bars."]
    if parts:
        lines += ["", "## Share right on parts of the sample", "",
                  "The whole-sample figure mixes files no model could get right from page one with files it can. "
                  "The choice above uses the whole sample.", "",
                  "| Part of the sample | " + " | ".join(scores) + " |", "|---|" + "---|" * len(scores)]
        for part_name, by_model in parts.items():
            cells = [f"{by_model[name].accuracy:.2f} ({by_model[name].right} of {by_model[name].asked})"
                     if name in by_model else "" for name in scores]
            lines.append(f"| {part_name} | " + " | ".join(cells) + " |")
    types = sorted({name for score in scores.values() for name in score.per_type})
    if types:
        lines += ["", "## Right answers by type", "",
                  "| Type | " + " | ".join(scores) + " |", "|---|" + "---|" * len(scores)]
        for type_name in types:
            cells = []
            for score in scores.values():
                right, asked = score.per_type.get(type_name, (0, 0))
                cells.append(f"{right} of {asked}")
            lines.append(f"| {type_name} | " + " | ".join(cells) + " |")
    if notes:
        lines += ["", "## The models and the sample", ""] + [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n"
