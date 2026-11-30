"""Filling the OCR cache in parallel before a run.

A run reads pictures one at a time. The warm-up reads them across several
processes first and saves each reading; the run then replays the readings and
bills the seconds each one took. Seconds measured while other processes share
the machine can only be longer, so the bill this gives is cautious."""
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable, Sequence

from docsort.bucket import INVENTORY_NAME, Bucket
from docsort.meter import CostMeter
from docsort.opener import Lane, open_file
from docsort.reader import CachedReader, Reader, make_reader
from docsort.runner import TINY_BYTES, ocr_cache_key

_reader: CachedReader | None = None


def _start(cache_dir: str, reader_factory: Callable[[], Reader]) -> None:
    global _reader
    os.environ["OMP_THREAD_LIMIT"] = "1"
    _reader = CachedReader(Path(cache_dir), reader_factory())


def _read_one(job: tuple[str, str]) -> int:
    path, checksum = job
    before = _reader.misses
    try:
        opened = open_file(Path(path).read_bytes())
        if opened.lane is not Lane.PICTURE:
            return 0
        _reader.read(opened.first_page_png, langs="auto", cache_key=ocr_cache_key(checksum))
    except Exception:
        return 0                                   # the run will meet the same file and record why
    return _reader.misses - before


def warm_ocr(bucket_dir: Path, keys: Sequence[str] | None, cache_dir: Path, workers: int = 8,
             reader_factory: Callable[[], Reader] = make_reader) -> int:
    """Reads page one of every picture-lane file (or of `keys`) into the cache; returns pages read now."""
    bucket_dir = Path(bucket_dir)
    rows = Bucket(bucket_dir, CostMeter()).inventory()
    wanted = set(keys) if keys is not None else None
    seen: set[str] = set()
    jobs = []
    for row in rows:
        if row.key == INVENTORY_NAME or row.size < TINY_BYTES or row.checksum in seen:
            continue
        if wanted is not None and row.key not in wanted:
            continue
        seen.add(row.checksum)
        jobs.append((str(bucket_dir / row.key), row.checksum))
    with ProcessPoolExecutor(max_workers=workers, initializer=_start,
                             initargs=(str(cache_dir), reader_factory)) as pool:
        return sum(pool.map(_read_one, jobs, chunksize=4))


_strong: CachedReader | None = None


def _start_both(cache_dir: str, reader_factory: Callable[[], Reader],
                strong_factory: Callable[[], Reader] | None) -> None:
    global _strong
    _start(cache_dir, reader_factory)
    _strong = CachedReader(Path(cache_dir), strong_factory()) if strong_factory is not None else None


def _second_look(job: tuple[str, str]) -> int:
    """Reads ahead what the doubt router would read: the sharper re-read of a picture that showed
    no strong sign and, if that shows none either, the stronger reader's."""
    from docsort.fixes import sharper_reread, strong_reread
    from docsort.signs import find_signs
    path, checksum = job
    try:
        data = Path(path).read_bytes()
        opened = open_file(data)
        if opened.lane is not Lane.PICTURE:
            return 0
        first = _reader.read(opened.first_page_png, langs="auto", cache_key=ocr_cache_key(checksum))
        if any(hit.strong for hit in find_signs(first.text)):
            return 0
        again = sharper_reread(data, checksum, _reader, CostMeter(), path)
        if _strong is not None and again is not None and not any(hit.strong for hit in find_signs(again.text)):
            strong_reread(data, checksum, _strong, CostMeter(), path)
    except Exception:
        return 0                                   # the run will meet the same file and record why
    return 1


def warm_second_looks(bucket_dir: Path, cache_dir: Path, workers: int = 6,
                      reader_factory: Callable[[], Reader] = make_reader,
                      strong_factory: Callable[[], Reader] | None = None, backwards: bool = False) -> int:
    """Reads ahead, across several processes, the second looks a run would otherwise make one at a
    time; returns how many pictures got one. The run replays them and bills the seconds each took."""
    bucket_dir = Path(bucket_dir)
    seen: set[str] = set()
    jobs = []
    for row in Bucket(bucket_dir, CostMeter()).inventory():
        if row.key == INVENTORY_NAME or row.size < TINY_BYTES or row.checksum in seen:
            continue
        seen.add(row.checksum)
        jobs.append((str(bucket_dir / row.key), row.checksum))
    if backwards:                 # a second pass from the far end meets the first in the middle
        jobs.reverse()
    with ProcessPoolExecutor(max_workers=workers, initializer=_start_both,
                             initargs=(str(cache_dir), reader_factory, strong_factory)) as pool:
        return sum(pool.map(_second_look, jobs, chunksize=2))


def strong_reader_factory() -> Reader:
    """The stronger, slower reader, for a worker process to build."""
    from docsort.reader import ReaderChoice
    return make_reader(ReaderChoice("rapid", "rapid"))
