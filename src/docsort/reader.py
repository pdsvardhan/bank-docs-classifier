"""Stage 2: read a picture with OCR.

Results are saved to a cache, so a run can be replayed later with the same
text and the same measured seconds, even on a machine with no OCR program.
A cache entry is keyed by the page, the languages asked for and the engine's
identity (program, version, language data and page preparation), so a
different engine never replays another engine's reading."""
import hashlib
import io
import json
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import cv2
import numpy as np
import pytesseract
from PIL import Image

_INSTALL_HINT = ("Tesseract OCR was not found. Install it with "
                 "`winget install -e --id UB-Mannheim.TesseractOCR` on Windows or "
                 "`sudo apt install tesseract-ocr` on Linux, or set TESSERACT_CMD to its full path.")
_WINDOWS_PLACES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
)
# A page is turned only when the orientation detector is this sure. Measured on the development
# stream's 1,720 pictures the detector could judge: at 1.0, 44 of 1,603 upright pages (2.7%) were
# turned and became unreadable; at 3.0, 10 (0.6%); at 4.0, 2 (0.1%), while the detector still
# turned 80 of 103 truly turned pages (93 at 1.0). The rule: the lowest whole value at which
# under 0.5% of upright pages are turned.
_MIN_TURN_CONFIDENCE = 4.0
# When page analysis finds fewer words than this, the page is read once more as sparse text.
# On the development stream 186 of 2,247 pictures (8%) fell under 8 words, most of them ID cards;
# the second read found 8 or more words on 84% of them, a correct sign on 6%, a wrong sign on
# none, for under a second each.
SPARSE_RETRY_BELOW_WORDS = 8
_ROOT = Path(__file__).resolve().parents[2]

# Languages to read a page in, by the script OSD reports. Only those whose data is present are used.
LANGS_FOR_SCRIPT: dict[str, str] = {"Latin": "eng", "Devanagari": "hin+mar+eng", "Tamil": "tam+eng"}
_PREP_UPSCALE_TO = 1600


@dataclass(frozen=True)
class ReadResult:
    text: str
    quality: float       # mean word confidence, 0.0 to 1.0
    turned: int          # 0, 90, 180 or 270: the turn that was undone before reading
    seconds: float       # wall time of the engine call; the stored value on a cache hit
    engine: str
    from_cache: bool
    script: str = "unknown"    # "Latin", "Devanagari", "Tamil" or "unknown"
    langs: str = "eng"         # the languages actually used


class ReaderUnavailable(RuntimeError):
    """No OCR program, and no saved result to replay."""


class Reader(Protocol):
    name: str
    engine_id: str

    def read(self, png: bytes, langs: str = "auto") -> ReadResult: ...


def prepare(png: bytes, mode: Literal["none", "clean"]) -> bytes:
    """`clean`: grey, small pages scaled up to 1,600 pixels, a 3-pixel median filter, Otsu threshold."""
    if mode == "none":
        return png
    if mode != "clean":
        raise ValueError(f"unknown preparation {mode!r}")
    grey = np.asarray(Image.open(io.BytesIO(png)).convert("L"))
    height, width = grey.shape
    longest = max(height, width)
    if longest < _PREP_UPSCALE_TO:
        factor = _PREP_UPSCALE_TO / longest
        grey = cv2.resize(grey, (round(width * factor), round(height * factor)), interpolation=cv2.INTER_CUBIC)
    grey = cv2.medianBlur(grey, 3)
    _, binary = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    out = io.BytesIO()
    Image.fromarray(binary).save(out, format="PNG")
    return out.getvalue()


def tessdata_dir(choice: Literal["best", "fast", "system"]) -> Path | None:
    """The folder of language data for `choice`; None means Tesseract's own."""
    if choice == "system":
        return None
    given = os.environ.get("DOCSORT_TESSDATA")
    folder = Path(given) / choice if given else _ROOT / "tools" / "tessdata" / choice
    return folder if (folder / "eng.traineddata").is_file() else None


def installed_langs(folder: Path | None) -> set[str]:
    """Languages whose data is present in `folder` (or in Tesseract's own folder)."""
    if folder is None:
        try:
            return set(pytesseract.get_languages(config=""))
        except Exception:
            return {"eng"}
    return {p.stem for p in Path(folder).glob("*.traineddata")}


def _find_tesseract(tesseract_cmd: str | None = None) -> str | None:
    if tesseract_cmd is not None:
        if Path(tesseract_cmd).is_file():
            return tesseract_cmd
        return shutil.which(tesseract_cmd)
    for candidate in (os.environ.get("TESSERACT_CMD"), shutil.which("tesseract"), *_WINDOWS_PLACES):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def tesseract_available() -> bool:
    return _find_tesseract() is not None


class TesseractReader:
    name = "tesseract"

    def __init__(self, tesseract_cmd: str | None = None,
                 tessdata: Literal["best", "fast", "system"] = "best",
                 prep: Literal["none", "clean"] = "none") -> None:
        found = _find_tesseract(tesseract_cmd)
        if found is None:
            raise ReaderUnavailable(_INSTALL_HINT)
        pytesseract.pytesseract.tesseract_cmd = found
        os.environ["OMP_THREAD_LIMIT"] = "1"      # one core, so wall time equals core time
        self.prep = prep
        self.folder = tessdata_dir(tessdata)
        self.tessdata = tessdata if self.folder is not None else "system"
        version = str(pytesseract.get_tesseract_version())
        self.engine_id = (f"tesseract-{version}-{self.tessdata}-{prep}"
                          f"-turn{_MIN_TURN_CONFIDENCE:g}-sparse{SPARSE_RETRY_BELOW_WORDS}")

    def _config(self, extra: str) -> str:
        # The folder goes through TESSDATA_PREFIX, not --tessdata-dir: the project path may hold
        # spaces, and the option is split on them on Windows.
        if self.folder is None:
            os.environ.pop("TESSDATA_PREFIX", None)
        else:
            os.environ["TESSDATA_PREFIX"] = str(self.folder)
        return extra

    def _orientation(self, image: Image.Image) -> tuple[int, str]:
        """(clockwise degrees needed to set the page upright, script); (0, "unknown") when unsure."""
        try:
            # Default sample size: with fewer characters the detector's confidence collapses.
            osd = pytesseract.image_to_osd(image, config=self._config("--psm 0"),
                                           output_type=pytesseract.Output.DICT)
        except pytesseract.TesseractError:
            return 0, "unknown"
        rotate = int(osd.get("rotate", 0))
        if rotate not in (90, 180, 270) or float(osd.get("orientation_conf", 0.0)) < _MIN_TURN_CONFIDENCE:
            rotate = 0
        script = str(osd.get("script", "unknown"))
        return rotate, script if script in LANGS_FOR_SCRIPT else ("unknown" if script == "" else script)

    def _usable(self, langs: str) -> str:
        present = installed_langs(self.folder)
        kept = [lang for lang in langs.split("+") if lang in present]
        return "+".join(kept) if kept else "eng"

    def detect(self, png: bytes) -> tuple[int, str]:
        """(turn needed, script) for a page, from one OSD call."""
        image = Image.open(io.BytesIO(png))
        if image.mode not in ("L", "RGB"):
            image = image.convert("RGB")
        return self._orientation(image)

    def read(self, png: bytes, langs: str = "auto", orient: bool = True) -> ReadResult:
        image = Image.open(io.BytesIO(prepare(png, self.prep)))
        if image.mode not in ("L", "RGB"):
            image = image.convert("RGB")
        start = time.perf_counter()
        turned, script = self._orientation(image) if orient else (0, "unknown")
        if turned:
            image = image.rotate(-turned, expand=True)       # PIL turns counter-clockwise
        wanted = LANGS_FOR_SCRIPT.get(script, "eng") if langs == "auto" else langs
        used = self._usable(wanted)
        text, quality = self._words(image, used, "--psm 3")
        if len(text.split()) < SPARSE_RETRY_BELOW_WORDS:
            # Page analysis found next to nothing, as it does on a photo of a card on a desk.
            # Reading once more as sparse text often finds the words; both reads are billed.
            sparse_text, sparse_quality = self._words(image, used, "--psm 11")
            if len(sparse_text.split()) > len(text.split()):
                text, quality = sparse_text, sparse_quality
        seconds = time.perf_counter() - start
        return ReadResult(text, quality, turned, seconds, self.name, False, script, used)

    def _words(self, image: Image.Image, langs: str, mode: str) -> tuple[str, float]:
        """(text in reading lines, mean word confidence from 0 to 1) for one Tesseract pass."""
        data = pytesseract.image_to_data(image, lang=langs, config=self._config(mode),
                                         output_type=pytesseract.Output.DICT)
        lines: list[str] = []
        current: tuple[int, int, int] | None = None
        confidences: list[float] = []
        for i, word in enumerate(data["text"]):
            if not word.strip():
                continue
            place = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            if place != current:
                lines.append(word)
                current = place
            else:
                lines[-1] += " " + word
            confidence = float(data["conf"][i])
            if confidence >= 0:
                confidences.append(confidence)
        quality = sum(confidences) / len(confidences) / 100 if confidences else 0.0
        return "\n".join(lines), quality


class RoutingReader:
    """Reads Latin-script pages with one engine and Devanagari or Tamil pages with another.

    One Tesseract OSD call sets the page upright and names its script; the chosen
    engine then reads the upright page in that script's languages."""
    name = "routed"

    def __init__(self, latin: Reader, indic: Reader, detect=None) -> None:
        self.latin, self.indic = latin, indic
        self._detect = detect
        self.engine_id = f"routed[{latin.engine_id}|{indic.engine_id}]"

    def _orientation(self, png: bytes) -> tuple[int, str]:
        if self._detect is None:
            self._detect = TesseractReader(prep="none").detect
        return self._detect(png)

    def read(self, png: bytes, langs: str = "auto") -> ReadResult:
        start = time.perf_counter()
        turned, script = self._orientation(png)
        detect_seconds = time.perf_counter() - start
        if turned:
            image = Image.open(io.BytesIO(png)).rotate(-turned, expand=True)
            out = io.BytesIO()
            image.save(out, format="PNG")
            png = out.getvalue()
        indian = script in ("Devanagari", "Tamil")
        engine = self.indic if indian else self.latin
        wanted = LANGS_FOR_SCRIPT[script] if indian else ("eng" if langs == "auto" else langs)
        try:
            if isinstance(engine, TesseractReader):
                result = engine.read(png, wanted, orient=False)        # the page is already upright
            else:
                result = engine.read(png, wanted)
        except ValueError:                             # the engine has no model for these languages
            fallback = TesseractReader(prep="none")
            result = fallback.read(png, wanted, orient=False)
        return ReadResult(result.text, result.quality, turned, detect_seconds + result.seconds,
                          f"{self.name}:{result.engine}", False, script if script != "unknown" else result.script,
                          result.langs)


@dataclass(frozen=True)
class ReaderChoice:
    latin: str      # a key of bakeoff.CONFIGS
    indic: str


# Chosen by the OCR bake-off (reports/ocr-bakeoff.md); see the plan 2 ledger for the rule applied.
DEFAULT_READER = ReaderChoice(latin="tess-fast", indic="tess-fast")


def make_reader(choice: ReaderChoice = DEFAULT_READER) -> Reader:
    """The reader the pipeline uses. A missing engine falls back to Tesseract, with a warning."""
    import sys
    from docsort.engines import CONFIGS

    def build(name: str) -> Reader:
        try:
            return CONFIGS[name]()
        except Exception as error:                      # ImportError, ReaderUnavailable, ...
            print(f"OCR engine {name!r} unavailable ({error}); using Tesseract instead.", file=sys.stderr)
            return TesseractReader()

    latin = build(choice.latin)
    indic = latin if choice.indic == choice.latin else build(choice.indic)
    return RoutingReader(latin, indic)


class CachedReader:
    """Wraps a reader with a disk cache. With `engine=None` it can only replay,
    and `replay_engine_id` says which engine's readings to replay."""

    def __init__(self, cache_dir: Path, engine: Reader | None, replay_engine_id: str | None = None) -> None:
        self.cache_dir = Path(cache_dir)
        self.engine = engine
        if engine is not None:
            self.engine_id = getattr(engine, "engine_id", engine.name)
        else:
            self.engine_id = replay_engine_id or ""
        self.hits = 0        # results replayed from the cache
        self.misses = 0      # results read by the engine now

    def _path(self, png: bytes, langs: str, cache_key: str | None) -> Path:
        key = cache_key if cache_key is not None else hashlib.sha256(png).hexdigest()
        # Hashed so the name is valid on every operating system (keys contain ":").
        name = hashlib.sha256(f"{key}|{langs}|{self.engine_id}".encode("utf-8")).hexdigest()
        return self.cache_dir / (name + ".json")

    def read(self, png: bytes, langs: str = "auto", cache_key: str | None = None) -> ReadResult:
        path = self._path(png, langs, cache_key)
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.hits += 1
            return ReadResult(saved["text"], saved["quality"], saved["turned"], saved["seconds"],
                              saved["engine"], True, saved.get("script", "unknown"), saved.get("langs", langs))
        if self.engine is None:
            raise ReaderUnavailable("No saved OCR result for this picture. " + _INSTALL_HINT)
        result = self.engine.read(png, langs)
        self.misses += 1
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        body = json.dumps({"text": result.text, "quality": result.quality, "turned": result.turned,
                           "seconds": result.seconds, "engine": result.engine, "script": result.script,
                           "langs": result.langs}, ensure_ascii=False)
        handle, temporary = tempfile.mkstemp(dir=self.cache_dir, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as f:
                f.write(body)
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        return result
