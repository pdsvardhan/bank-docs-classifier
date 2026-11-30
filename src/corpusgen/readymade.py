"""Ready-made synthetic datasets from the Hugging Face Hub.

Both sets are openly licensed (Apache-2.0) and contain generated documents,
not real people's. Each set is sampled and split into a development part and
a sealed test part before any file is used."""
import random
from math import ceil
from pathlib import Path
from typing import Sequence

from docsort.truth import TruthRow
from docsort.taxonomy import DocType

READYMADE_SETS: dict[str, tuple[str, DocType]] = {
    "bank_statements": ("AgamiAI/Indian-Bank-Statements", DocType.BANK_STATEMENT),
    "itr": ("AgamiAI/Indian-Income-Tax-Returns", DocType.ITR),
}


def choose_split(names: Sequence[str], per_split: int = 20, seed: int = 7) -> dict[str, list[str]]:
    """Picks which files go to development and which are sealed for testing.

    The names are sorted and then shuffled with the seed, so the choice does not
    depend on the order they arrive in. The two lists never overlap."""
    ordered = sorted(names)
    random.Random(seed).shuffle(ordered)
    if len(ordered) >= 2 * per_split:
        return {"dev": ordered[:per_split], "sealed": ordered[per_split:2 * per_split]}
    half = ceil(len(ordered) / 2)
    return {"dev": ordered[:half], "sealed": ordered[half:]}


def list_pdfs(name: str) -> dict[str, int]:
    """File name to size in bytes for every PDF in the set, from the Hub's metadata."""
    from huggingface_hub import HfApi

    repo, _ = READYMADE_SETS[name]
    info = HfApi().dataset_info(repo, files_metadata=True)
    return {s.rfilename: (s.size or 0) for s in info.siblings if s.rfilename.lower().endswith(".pdf")}


def download_set(name: str, dest: Path, per_split: int = 20, seed: int = 7) -> dict[str, Path]:
    """Downloads only the chosen PDFs, into `dest/dev/<name>/` and `dest/sealed/<name>/`."""
    from huggingface_hub import hf_hub_download

    repo, _ = READYMADE_SETS[name]
    chosen = choose_split(list(list_pdfs(name)), per_split, seed)
    folders: dict[str, Path] = {}
    for split, files in chosen.items():
        folder = Path(dest) / split / name
        folder.mkdir(parents=True, exist_ok=True)
        for filename in files:
            hf_hub_download(repo, filename, repo_type="dataset", local_dir=folder)
        folders[split] = folder
    return folders


def register_readymade(folder: Path, name: str, limit: int,
                       rng: random.Random) -> list[tuple[bytes, TruthRow]]:
    """Up to `limit` PDFs from `folder`, each with the truth row the bucket builder needs."""
    _, doc_type = READYMADE_SETS[name]           # KeyError for a set we do not know
    folder = Path(folder)
    paths = sorted((p for p in folder.rglob("*.pdf") if p.is_file()),
                   key=lambda p: p.relative_to(folder).as_posix())
    if len(paths) > limit:
        paths = rng.sample(paths, limit)
    return [(path.read_bytes(),
             TruthRow(path.name, doc_type, f"ready:{name}", "readymade", ("source:readymade",)))
            for path in paths]


# ---------------------------------------------------------------- ready-made image sets

# Synthetic Aadhaar card images (front and back), CC BY 4.0. The role, identity or address,
# is set by the application a card is drawn into, so the set has a kind and no fixed type.
READYMADE_IMAGE_SETS: dict[str, tuple[str, int, str]] = {
    "aadhaar": ("wk6n8fhx3c", 1, "aadhaar"),
}
_MENDELEY_API = "https://data.mendeley.com/public-api/datasets/{dataset}/files?folder_id=root&version={version}"
_IMAGE_ENDINGS = (".jpg", ".jpeg", ".png")


def list_mendeley_files(dataset: str, version: int) -> list[dict]:
    """The dataset's files from Mendeley's public API: name, size, SHA-256 and download link."""
    import json
    import urllib.request
    request = urllib.request.Request(_MENDELEY_API.format(dataset=dataset, version=version),
                                     headers={"User-Agent": "docsort-prototype/0.2"})
    with urllib.request.urlopen(request, timeout=60) as response:
        listing = json.loads(response.read().decode("utf-8"))
    return [{"name": f["filename"], "bytes": f["size"], "sha256": f["content_details"]["sha256_hash"],
             "url": f["content_details"]["download_url"]} for f in listing]


def _fetch_archive(dataset: str, version: int, dest: Path) -> Path:
    """Downloads the dataset's single archive once and checks its SHA-256 against the listing."""
    import hashlib
    import shutil
    import urllib.request
    (entry,) = list_mendeley_files(dataset, version)
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == entry["sha256"]:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(entry["url"], headers={"User-Agent": "docsort-prototype/0.2"})
    partial = dest.with_suffix(".partial")
    with urllib.request.urlopen(request, timeout=600) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    if hashlib.sha256(partial.read_bytes()).hexdigest() != entry["sha256"]:
        partial.unlink()
        raise ValueError(f"{entry['name']}: SHA-256 does not match the dataset listing")
    partial.replace(dest)
    return dest


def download_image_set(name: str, dest: Path, per_split: int = 40, seed: int = 7) -> dict[str, Path]:
    """Splits the archive's images by name into `dest/dev/<name>/` and `dest/sealed/<name>/`.

    The split is chosen from the member names alone, before any image is read, and
    only the chosen images are extracted."""
    import zipfile
    dataset, version, _ = READYMADE_IMAGE_SETS[name]
    dest = Path(dest)
    (dest / "_archive").mkdir(parents=True, exist_ok=True)
    archive = _fetch_archive(dataset, version, dest / "_archive" / f"{name}.zip")
    with zipfile.ZipFile(archive) as z:
        members = [m for m in z.namelist() if m.lower().endswith(_IMAGE_ENDINGS)]
        chosen = choose_split(members, per_split, seed)
        folders: dict[str, Path] = {}
        for split, picked in chosen.items():
            folder = dest / split / name
            folder.mkdir(parents=True, exist_ok=True)
            for member in picked:
                target = folder / member
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(member))
            folders[split] = folder
    return folders


def _side(relative: str) -> str:
    lowered = relative.lower()
    if "front" in lowered:
        return "front"
    if "back" in lowered:
        return "back"
    return "unknown"


def register_images(folder: Path, name: str, limit: int, rng: random.Random) -> list[tuple[bytes, dict]]:
    """Up to `limit` images from `folder`, each with {"kind", "side", "source"}."""
    _, _, kind = READYMADE_IMAGE_SETS[name]
    folder = Path(folder)
    paths = sorted((p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in _IMAGE_ENDINGS),
                   key=lambda p: p.relative_to(folder).as_posix())
    if len(paths) > limit:
        paths = rng.sample(paths, limit)
    return [(p.read_bytes(), {"kind": kind, "side": _side(p.relative_to(folder).as_posix()), "source": "readymade"})
            for p in paths]
