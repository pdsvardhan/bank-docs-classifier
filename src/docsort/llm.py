"""The LLM step: what a file the cheap checks cannot settle is asked, and how it is billed.

The brief's price list has an "LLM API" priced per token. This prototype has no key
for one, so a free model running on the laptop stands in for it. Every call is
billed at the brief's token prices, using the token counts the model reports. The
laptop's own time is not billed: it is not part of the design being priced.

The model sees text only, trimmed to a limit, with long numbers blanked. It may
answer with one of the 15 types, "none of these" or "unsure"; any other reply
counts as unsure. Every reply is saved, so a run can be replayed without a model."""
import hashlib
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol, Sequence

from docsort.meter import CostMeter
from docsort.taxonomy import BRIEF_NAMES, SHORT_NAMES, THE_15, DocType

ANSWER_TOKENS = 24              # room for {"type": 12, "id": "driving_licence"} and nothing more
CHARS_PER_TOKEN = 4             # for ASCII text, a cautious estimate for trimming; the bill uses the model's own count
ID_KINDS = ("aadhaar", "pan", "passport", "driving_licence", "voter_id")

# Chosen by the bake-off on development files (reports/llm-bakeoff.md): of three models that fit
# the laptop's graphics card it was right most often, on 66% of the files the cheap checks were
# unsure of and on 85% of those whose first page was the document itself with 60 words or more read.
# Letting it think before answering was tried too and dropped: about 900 tokens written and 45
# seconds a call, most calls ending before any answer.
DEFAULT_LLM = "qwen3:4b"


@dataclass(frozen=True)
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    seconds: float


class LLMUnavailable(RuntimeError):
    """No model to ask, and no saved reply to replay."""


class LLM(Protocol):
    name: str

    def complete(self, prompt: str, max_tokens: int) -> Completion: ...


@dataclass(frozen=True)
class LLMAnswer:
    label: DocType | None          # one of the 15, DocType.NONE, or None when unsure
    unsure: bool
    failed: bool                   # the call itself failed; nothing was billed
    tokens_in: int
    tokens_out: int
    id_kind: str | None = None     # for an identity or address proof: which document it is, when the model says


# ------------------------------------------------------------------ blanking and trimming

_DIGIT_RUN = re.compile(r"(?<![0-9A-Za-z])\d(?:[ -]?\d){7,}(?![0-9A-Za-z])")
_CODE = re.compile(r"(?<![0-9A-Za-z])(?=[0-9A-Z]{10,}(?![0-9A-Za-z]))(?=[0-9A-Z]*[A-Z])(?=[0-9A-Z]*\d)[0-9A-Z]+")
_DIGIT = re.compile(r"\d")


def mask_numbers(text: str) -> str:
    """Blanks identifiers and keeps their shape, so the kind of number can still be seen.

    Blanked: a run of eight or more digits, single spaces or hyphens inside it ignored
    (Aadhaar, account, card and phone numbers), and the digits of a code of ten or more
    capitals and digits (PAN, GSTIN, IFSC, CIN). Amounts and dates written with commas,
    points or slashes are left alone."""
    blanked = _DIGIT_RUN.sub(lambda m: _DIGIT.sub("X", m.group()), text)
    return _CODE.sub(lambda m: _DIGIT.sub("X", m.group()), blanked)


def trim_to_tokens(text: str, limit: int) -> str:
    """The start of the text, about `limit` tokens long, cut back to the end of a word.

    An ASCII character is counted as a quarter of a token and any other character as a whole
    token. Measured on the chosen model, English runs at about five characters a token, while
    Hindi, Marathi and Tamil run at about one. Counted like English, a page of Hindi sent four
    times the tokens asked for, and a long passage of it no longer fitted the model."""
    room = float(limit)
    cut_at = None
    for position, char in enumerate(text):
        room -= 1.0 if ord(char) > 127 else 1.0 / CHARS_PER_TOKEN
        if room < 0:
            cut_at = position
            break
    if cut_at is None:
        return text
    cut = text[:cut_at]
    if not text[cut_at].isspace():
        last_gap = max(cut.rfind(" "), cut.rfind("\n"), cut.rfind("\t"))
        if last_gap > 0:
            cut = cut[:last_gap]
    return cut.rstrip()


# ------------------------------------------------------------------ the question and the answer

# The question is kept short: the brief's own names for the 15 types and nothing more. A longer
# one, with a note on each look-alike type and a hint that a PAN card is an identity proof, was
# tried on development files and dropped. On files whose first page is the document itself the
# best candidate was right on 192 of 260 with it and on 197 of 260 without, and every call read
# about 180 tokens more (reports/llm-bakeoff.md).
_TYPES = "\n".join(f"{int(t)}. {BRIEF_NAMES[t]}" for t in THE_15)
_ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"type": {"anyOf": [{"type": "integer", "minimum": 0, "maximum": 15}, {"const": "unsure"}]},
                   "id": {"enum": list(ID_KINDS) + ["other"]}},
    "required": ["type"],
}


def build_prompt(text: str, candidates: Sequence[DocType] = ()) -> str:
    """The question for one document. `candidates` names the types the cheap checks could not choose between."""
    hint = ""
    if candidates:
        names = ", ".join(SHORT_NAMES[t] for t in candidates)
        hint = f"The cheaper checks think it is most likely one of: {names}. Choose another only if you are sure.\n\n"
    return ("You sort documents held by an Indian bank. Decide which one type the document below is.\n\n"
            f"Types:\n{_TYPES}\n0. None of these\n\n"
            f"{hint}"
            'Answer with JSON only: {"type": <number from 0 to 15>}, or {"type": "unsure"} when the text does not '
            'let you tell. For type 3 or 4 also say which document it is, for example {"type": 4, "id": "aadhaar"}; '
            f"id is one of {', '.join(ID_KINDS)}.\n"
            "Long numbers in the text have been replaced by X. The text may be imperfect OCR.\n\n"
            f'Document text:\n"""\n{text}\n"""')


_JSON_OBJECT = re.compile(r"\{[^{}]*\}")


def _reply(raw: str) -> dict:
    for candidate in _JSON_OBJECT.findall(raw or ""):
        try:
            found = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(found, dict):
            return found
    return {}


def parse_answer(raw: str) -> tuple[DocType | None, bool]:
    """(type, unsure). Only a number from 0 to 15 is an answer; anything else is "unsure"."""
    value = _reply(raw).get("type")
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 15:
        return None, True
    return DocType(value), False


def parse_id_kind(raw: str) -> str | None:
    value = _reply(raw).get("id")
    if not isinstance(value, str):
        return None
    kind = "_".join(value.strip().lower().replace("-", " ").split())
    kind = {"driving_license": "driving_licence", "voter": "voter_id", "aadhar": "aadhaar"}.get(kind, kind)
    return kind if kind in ID_KINDS else None


def ask(llm: LLM, text: str, limit: int, meter: CostMeter, file_key: str, step: str = "llm",
        candidates: Sequence[DocType] = ()) -> LLMAnswer:
    """Blanks long numbers, trims to `limit` tokens, asks once, and bills the tokens to the file.

    A call that fails for any reason costs nothing and comes back as failed and unsure; it never
    stops the run."""
    prompt = build_prompt(trim_to_tokens(mask_numbers(text), limit), candidates)
    try:
        done = llm.complete(prompt, ANSWER_TOKENS)
    except Exception:                                   # LLMUnavailable, a timeout, a broken reply
        return LLMAnswer(None, True, True, 0, 0)
    meter.tokens(step, done.tokens_in, done.tokens_out, file_key)
    label, unsure = parse_answer(done.text)
    return LLMAnswer(label, unsure, False, done.tokens_in, done.tokens_out, parse_id_kind(done.text))


# ------------------------------------------------------------------ back ends

class FakeLLM:
    """For tests: a fixed reply, or one worked out from the prompt. Tokens are counted as words."""
    name = "fake"

    def __init__(self, answer: "Callable[[str], str] | str") -> None:
        self._answer = answer
        self.calls = 0

    def complete(self, prompt: str, max_tokens: int) -> Completion:
        self.calls += 1
        text = self._answer(prompt) if callable(self._answer) else self._answer
        return Completion(text, len(prompt.split()), max(1, len(text.split())), 0.0)


class NoLLM:
    """No LLM at all: every call fails, so every file that needs one goes to a person. For running
    the pipeline where no model can be reached, and for seeing what the cheap steps do alone."""
    name = "none"

    def complete(self, prompt: str, max_tokens: int) -> Completion:
        raise LLMUnavailable("the run was started with no LLM")


class OllamaLLM:
    """A model served by a local Ollama runner. Temperature 0 and a fixed seed, so a file gets one answer."""

    def __init__(self, model: str, host: str = "http://127.0.0.1:11434", seed: int = 7,
                 timeout: float = 120.0, num_ctx: int = 4096) -> None:
        if not model:
            raise LLMUnavailable("no model named: run `llm-bakeoff`, or pass --llm")
        self.model = model
        self.host = host.rstrip("/")
        self.seed = seed
        self.timeout = timeout
        self.num_ctx = num_ctx          # tokens the model may hold: the question and its answer
        self.name = f"ollama:{model}:seed{seed}"

    def _body(self, prompt: str, max_tokens: int) -> dict:
        return {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "format": _ANSWER_SCHEMA,
            # A question that does not fit is refused. Left to itself the runner cuts the start of
            # it, which is where the instructions are, and the model answers all the same.
            "truncate": False,
            "options": {"temperature": 0, "seed": self.seed, "num_predict": max_tokens, "num_ctx": self.num_ctx},
        }

    @staticmethod
    def version(host: str = "http://127.0.0.1:11434", timeout: float = 2.0) -> str:
        """The runner's version, or "" when it cannot be reached."""
        try:
            with urllib.request.urlopen(host.rstrip("/") + "/api/version", timeout=timeout) as response:
                return str(json.loads(response.read().decode("utf-8")).get("version", ""))
        except (OSError, ValueError):
            return ""

    @staticmethod
    def reachable(host: str = "http://127.0.0.1:11434", timeout: float = 2.0) -> bool:
        return bool(OllamaLLM.version(host, timeout))

    @staticmethod
    def held(host: str = "http://127.0.0.1:11434", timeout: float = 2.0) -> dict[str, dict]:
        """What the runner says about each model it holds, by name. Empty when it cannot be reached."""
        try:
            with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=timeout) as response:
                listed = json.loads(response.read().decode("utf-8")).get("models", [])
        except (OSError, ValueError):
            return {}
        return {entry["name"]: entry for entry in listed if isinstance(entry, dict) and "name" in entry}

    @staticmethod
    def models(host: str = "http://127.0.0.1:11434", timeout: float = 2.0) -> list[str]:
        """The names of the models the runner holds. Empty when it cannot be reached."""
        return list(OllamaLLM.held(host, timeout))

    def complete(self, prompt: str, max_tokens: int) -> Completion:
        body = json.dumps(self._body(prompt, max_tokens)).encode("utf-8")
        request = urllib.request.Request(self.host + "/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                reply = json.loads(response.read().decode("utf-8"))
        except (OSError, ValueError) as error:          # URLError and timeouts are OSErrors
            raise LLMUnavailable(f"{self.model}: {error}") from error
        if "message" not in reply:
            raise LLMUnavailable(f"{self.model}: {str(reply)[:200]}")
        return Completion(reply["message"].get("content", ""), int(reply.get("prompt_eval_count", 0)),
                          int(reply.get("eval_count", 0)), time.perf_counter() - start)


class CachedLLM:
    """Saves every reply. With `llm=None` it can only replay, and `replay_name` says whose replies."""

    def __init__(self, cache_dir: Path, llm: LLM | None, replay_name: str | None = None) -> None:
        self.cache_dir = Path(cache_dir)
        self.llm = llm
        self.name = llm.name if llm is not None else (replay_name or "")
        self.hits = 0
        self.misses = 0

    def _path(self, prompt: str, max_tokens: int) -> Path:
        key = hashlib.sha256(f"{self.name}|{max_tokens}|{prompt}".encode("utf-8")).hexdigest()
        return self.cache_dir / (key + ".json")

    def complete(self, prompt: str, max_tokens: int) -> Completion:
        path = self._path(prompt, max_tokens)
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.hits += 1
            return Completion(saved["text"], saved["tokens_in"], saved["tokens_out"], saved["seconds"])
        if self.llm is None:
            raise LLMUnavailable("no saved reply for this question, and no model to ask")
        done = self.llm.complete(prompt, max_tokens)
        self.misses += 1
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.cache_dir, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as f:
                json.dump({"text": done.text, "tokens_in": done.tokens_in, "tokens_out": done.tokens_out,
                           "seconds": done.seconds}, f, ensure_ascii=False)
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        return done
