"""OCR engines other than Tesseract, behind the same `Reader` interface.

RapidOCR runs PaddleOCR's models on ONNX Runtime on a plain CPU. It has its own
recognition models for Latin, Devanagari and Tamil text. It is held to one
thread, so its wall time is the core time billed."""
import io
import time
from importlib import metadata
from pathlib import Path
from typing import Callable, Literal

from PIL import Image

from docsort.reader import Reader, ReadResult, TesseractReader, prepare

_ROOT = Path(__file__).resolve().parents[2]
_MODEL_DIR = _ROOT / "tools" / "models"
# Languages a page may be asked in -> RapidOCR's recognition model and the script it reads.
_RAPID_LANGS: dict[str, tuple[str, str]] = {
    "auto": ("EN", "Latin"),
    "eng": ("EN", "Latin"),
    "hin+mar+eng": ("DEVANAGARI", "Devanagari"),
    "hin+eng": ("DEVANAGARI", "Devanagari"),
    "mar+eng": ("DEVANAGARI", "Devanagari"),
    "hin": ("DEVANAGARI", "Devanagari"),
    "tam+eng": ("TA", "Tamil"),
    "tam": ("TA", "Tamil"),
}


def available() -> dict[str, bool]:
    """Which optional engines are installed."""
    found = {}
    for name, package in (("rapid", "rapidocr"), ("easyocr", "easyocr")):
        try:
            metadata.version(package)
            found[name] = True
        except metadata.PackageNotFoundError:
            found[name] = False
    return found


class RapidReader:
    name = "rapid"

    def __init__(self, prep: Literal["none", "clean"] = "none") -> None:
        self.prep = prep
        self.engine_id = f"rapidocr-{metadata.version('rapidocr')}-{prep}"
        self._engines: dict[str, object] = {}

    def _engine(self, model: str):
        if model not in self._engines:
            from rapidocr import RapidOCR
            from rapidocr.utils.typings import LangRec, ModelType, OCRVersion
            _MODEL_DIR.mkdir(parents=True, exist_ok=True)
            # The newest models read Latin script only; the Indian-script ones are PP-OCRv5 mobile.
            version = {} if model == "EN" else {"Rec.ocr_version": OCRVersion.PPOCRV5,
                                                "Rec.model_type": ModelType.MOBILE}
            self._engines[model] = RapidOCR(params={**version,
                "Global.log_level": "error",
                "Global.model_root_dir": str(_MODEL_DIR),
                "EngineConfig.onnxruntime.intra_op_num_threads": 1,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
                "Rec.lang_type": LangRec[model],
            })
        return self._engines[model]

    def read(self, png: bytes, langs: str = "auto") -> ReadResult:
        if langs not in _RAPID_LANGS:
            raise ValueError(f"RapidOCR has no model for {langs!r}")
        model, script = _RAPID_LANGS[langs]
        engine = self._engine(model)               # loading a model is not billed per page
        image = Image.open(io.BytesIO(prepare(png, self.prep))).convert("RGB")
        start = time.perf_counter()
        output = engine(image)
        seconds = time.perf_counter() - start
        texts = list(output.txts or ())
        scores = list(output.scores or ())
        quality = sum(scores) / len(scores) if scores else 0.0
        used = "eng" if langs == "auto" else langs
        return ReadResult("\n".join(texts), float(quality), 0, seconds, self.name, False, script, used)


def _tesseract(tessdata: str, prep: str) -> Callable[[], Reader]:
    return lambda: TesseractReader(tessdata=tessdata, prep=prep)


def _rapid(prep: str) -> Callable[[], Reader]:
    return lambda: RapidReader(prep=prep)


# Every reader configuration the bake-off measures, and the pipeline can be told to use.
CONFIGS: dict[str, Callable[[], Reader]] = {
    "tess-best": _tesseract("best", "none"),
    "tess-fast": _tesseract("fast", "none"),
    "tess-best-clean": _tesseract("best", "clean"),
    "tess-fast-clean": _tesseract("fast", "clean"),
    "rapid": _rapid("none"),
    "rapid-clean": _rapid("clean"),
}
