import random

import pytest
from corpusgen.readymade import READYMADE_SETS, choose_split, register_readymade
from docsort.taxonomy import DocType as T


def fill(folder, n):
    (folder / "sub").mkdir(parents=True)
    for i in range(n):
        (folder / "sub" / f"s{i}.pdf").write_bytes(b"%PDF-1.7 " + bytes([65 + i]) * 3000)
    (folder / "notes.json").write_text("{}")


def test_register_picks_pdfs_and_labels_them(tmp_path):
    fill(tmp_path, 5)
    items = register_readymade(tmp_path, "itr", limit=3, rng=random.Random(7))
    assert len(items) == 3
    for data, row in items:
        assert data.startswith(b"%PDF") and row.doc_type == T.ITR
        assert (row.layout, row.source, row.tags) == ("ready:itr", "readymade", ("source:readymade",))


def test_choice_depends_only_on_the_seed(tmp_path):
    fill(tmp_path, 5)
    pick = lambda seed: [d for d, _ in register_readymade(tmp_path, "itr", 3, random.Random(seed))]
    assert pick(7) == pick(7)


def test_fewer_files_than_the_limit_returns_all(tmp_path):
    fill(tmp_path, 2)
    assert len(register_readymade(tmp_path, "bank_statements", 10, random.Random(7))) == 2


def test_unknown_set_is_rejected(tmp_path):
    with pytest.raises(KeyError):
        register_readymade(tmp_path, "aadhaar", 1, random.Random(7))
    assert READYMADE_SETS["bank_statements"] == ("AgamiAI/Indian-Bank-Statements", T.BANK_STATEMENT)


def test_choose_split_is_disjoint_sized_and_seeded():
    names = [f"f{i:03d}.pdf" for i in range(100)]
    split = choose_split(names, per_split=20, seed=7)
    assert len(split["dev"]) == len(split["sealed"]) == 20
    assert set(split["dev"]).isdisjoint(split["sealed"])
    assert split == choose_split(list(reversed(names)), per_split=20, seed=7)   # input order does not matter
    assert split != choose_split(names, per_split=20, seed=8)


def test_choose_split_with_few_names_shares_them_evenly_dev_first():
    split = choose_split(["a.pdf", "b.pdf", "c.pdf"], per_split=20, seed=7)
    assert len(split["dev"]) == 2 and len(split["sealed"]) == 1
    assert set(split["dev"]) | set(split["sealed"]) == {"a.pdf", "b.pdf", "c.pdf"}


# ---- plan 2: the Aadhaar image set ----
import io
import zipfile

from corpusgen import readymade


def _archive(names):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in names:
            z.writestr(name, b"\xff\xd8\xff" + name.encode() * 50)
        z.writestr("folder/readme.txt", b"not an image")
    return out.getvalue()


NAMES = [f"set/front/card{i:03d}.jpg" for i in range(30)] + [f"set/back/card{i:03d}.jpg" for i in range(30)]


def test_image_split_is_disjoint_seeded_and_only_extracts_chosen(tmp_path, monkeypatch):
    archive = _archive(NAMES)
    monkeypatch.setattr(readymade, "_fetch_archive", lambda dataset, version, dest: (dest.write_bytes(archive), dest)[1])
    folders = readymade.download_image_set("aadhaar", tmp_path, per_split=10, seed=7)
    dev = sorted(p.name for p in folders["dev"].rglob("*.jpg"))
    sealed = sorted(p.name for p in folders["sealed"].rglob("*.jpg"))
    assert len(dev) == len(sealed) == 10 and not set(map(str, folders["dev"].rglob("*.jpg"))) & set(
        map(str, folders["sealed"].rglob("*.jpg")))
    again = readymade.download_image_set("aadhaar", tmp_path / "again", per_split=10, seed=7)
    assert sorted(p.name for p in again["dev"].rglob("*.jpg")) == dev


def test_register_images_reads_the_side_from_the_path(tmp_path):
    (tmp_path / "front").mkdir()
    (tmp_path / "back").mkdir()
    (tmp_path / "front" / "a.jpg").write_bytes(b"\xff\xd8\xff" + b"0" * 2000)
    (tmp_path / "back" / "b.jpg").write_bytes(b"\xff\xd8\xff" + b"1" * 2000)
    (tmp_path / "c.jpg").write_bytes(b"\xff\xd8\xff" + b"2" * 2000)
    items = readymade.register_images(tmp_path, "aadhaar", limit=5, rng=random.Random(1))
    sides = sorted(meta["side"] for _, meta in items)
    assert sides == ["back", "front", "unknown"]
    assert all(meta["kind"] == "aadhaar" and meta["source"] == "readymade" for _, meta in items)
