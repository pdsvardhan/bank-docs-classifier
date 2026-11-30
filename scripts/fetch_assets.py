"""Fetches the fonts and OCR language data the prototype needs into tools/.

    python scripts/fetch_assets.py

Every asset's URL, size and SHA-256 is written to assets.lock.json. On a later
fetch, a file whose hash differs from the lock is an error, so a rerun uses
exactly the same assets. Nothing fetched here is committed."""
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
LOCK = ROOT / "assets.lock.json"
_NOTO = "https://github.com/notofonts/notofonts.github.io/raw/main/fonts"
_TESS = "https://github.com/tesseract-ocr/{repo}/raw/main/{lang}.traineddata"

ASSETS: dict[str, str] = {
    "fonts/NotoSansDevanagari-Regular.ttf": f"{_NOTO}/NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Regular.ttf",
    "fonts/NotoSansDevanagari-Bold.ttf": f"{_NOTO}/NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Bold.ttf",
    "fonts/NotoSansTamil-Regular.ttf": f"{_NOTO}/NotoSansTamil/hinted/ttf/NotoSansTamil-Regular.ttf",
    "fonts/NotoSansTamil-Bold.ttf": f"{_NOTO}/NotoSansTamil/hinted/ttf/NotoSansTamil-Bold.ttf",
    "fonts/Caveat.ttf": "https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf",
}
for _repo, _folder in (("tessdata_best", "best"), ("tessdata_fast", "fast")):
    for _lang in ("hin", "mar", "tam"):
        ASSETS[f"tessdata/{_folder}/{_lang}.traineddata"] = _TESS.format(repo=_repo, lang=_lang)

_SYSTEM_TESSDATA = (Path(r"C:\Program Files\Tesseract-OCR\tessdata"), Path("/usr/share/tesseract-ocr/5/tessdata"),
                    Path("/usr/share/tessdata"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "docsort-prototype/0.2"})
    partial = dest.with_suffix(dest.suffix + ".partial")
    with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    partial.replace(dest)


def _copy_system_tessdata() -> None:
    source = next((p for p in _SYSTEM_TESSDATA if (p / "eng.traineddata").is_file()), None)
    if source is None:
        print("No installed Tesseract language data found; eng and osd not copied.", file=sys.stderr)
        return
    for folder in ("best", "fast"):
        for lang in ("eng", "osd"):
            dest = TOOLS / "tessdata" / folder / f"{lang}.traineddata"
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / f"{lang}.traineddata", dest)


def main() -> int:
    lock = json.loads(LOCK.read_text(encoding="utf-8")) if LOCK.exists() else {}
    for name, url in ASSETS.items():
        dest = TOOLS / name
        if not dest.exists():
            print(f"fetching {name}")
            _download(url, dest)
        digest, size = _sha256(dest), dest.stat().st_size
        known = lock.get(name)
        if known and known["sha256"] != digest:
            print(f"{name}: hash {digest} differs from the lock ({known['sha256']}).", file=sys.stderr)
            return 1
        lock[name] = {"url": url, "bytes": size, "sha256": digest}
    _copy_system_tessdata()
    LOCK.write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n", encoding="utf-8")
    print(f"{len(ASSETS)} assets ready in {TOOLS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
