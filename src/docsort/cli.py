"""Command line: build the test buckets, run the pipeline, write the reports.

    python -m docsort.cli build-stream --split dev      # the bucket-like stream, about 4,000 files
    python -m docsort.cli build-stress --split dev      # the stress set, every hard case
    python -m docsort.cli warm-ocr --set stream --split dev
    python -m docsort.cli run --set stream --split dev      # the full pipeline; --pipeline cheap for the cheap checks only
    python -m docsort.cli llm-bakeoff --models A B C        # choosing the stand-in LLM, on development files
    python -m docsort.cli factsheet --report reports/stream/sealed/report.json
    python -m docsort.cli build-slice / run-slice       # plan 1's five-type slice

`--split sealed` builds and runs the sealed test part. It is meant to be run
once, at the end, and its files are never looked at while building."""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

from corpusgen.build import build_slice, read_truth
from corpusgen.readymade import READYMADE_SETS, register_readymade
from docsort.bucket import Bucket
from docsort.factsheet import render_factsheet
from docsort.llm import DEFAULT_LLM
from docsort.meter import CostMeter
from docsort.rates import BUDGET_PER_FILE
from docsort.reader import CachedReader, make_reader, tesseract_available
from docsort.report import build_report, render_markdown
from docsort.model import SmallModel
from docsort.runner import SecondsCache, run_slice, run_with_model, score_other_draws

_SLICE_SEEDS = {"dev": 7, "sealed": 1007}       # the five-type slice of stage 1
# Stage 2's sealed stream and stress set (seeds 1007 and 1008) have been run and reported.
# Stage 3 is judged on sealed sets built fresh, so nothing it is scored on has been run before.
_STREAM_SEEDS = {"dev": 7, "sealed": 2007}
_STRESS_SEEDS = {"dev": 8, "sealed": 2008}
_ENGINE_ID_FILE = "engine_id.txt"
_RESULT_COLUMNS = ("key", "outcome", "label", "reason", "detail", "decided_by", "fixes", "lane", "real_format", "cost")
_FIRST_DRAW_SEED = 1000


def _build(args: argparse.Namespace) -> int:
    seed = args.seed if args.seed is not None else _SLICE_SEEDS[args.split]
    if _refuse_dev_seed(args.split, seed, _SLICE_SEEDS["dev"]):
        return 2
    rng = random.Random(seed)
    extra = []
    for name in READYMADE_SETS:
        folder = Path(args.readymade) / args.split / name
        if folder.is_dir():
            extra += register_readymade(folder, name, args.readymade_per_set, rng)
    out = Path(args.out) / args.split
    rows = build_slice(out, n_per_type=args.n_per_type, seed=seed, extra=extra)
    print(f"Built {len(rows)} files in {out} ({len(extra)} ready-made, seed {seed}).")
    return 0


def _refuse_dev_seed(split: str, seed: int, dev_seed: int) -> bool:
    if split == "sealed" and seed == dev_seed:
        print(f"Refusing to build the sealed split with seed {seed}: that is the development seed, "
              "so the sealed documents would repeat the development ones.", file=sys.stderr)
        return True
    return False


def _sources(args: argparse.Namespace, rng: random.Random):
    from corpusgen.public import read_manifest, register_public
    from corpusgen.stream import Sources
    readymade = []
    for name in READYMADE_SETS:
        folder = Path(args.readymade) / args.split / name
        if folder.is_dir():
            readymade += register_readymade(folder, name, 10_000, rng)
    public = []
    manifest = Path(args.manifest)
    if manifest.exists() and (Path(args.public) / args.split).is_dir():
        public = register_public(Path(args.public) / args.split, read_manifest(manifest), args.split)
    # The ready-made Aadhaar images are not used: their cards carry photographs of faces.
    return Sources(readymade=readymade, public=public)


def _build_stream(args: argparse.Namespace) -> int:
    from corpusgen.stream import build_stream
    seed = args.seed if args.seed is not None else _STREAM_SEEDS[args.split]
    if _refuse_dev_seed(args.split, seed, _STREAM_SEEDS["dev"]):
        return 2
    sources = _sources(args, random.Random(seed))
    out = Path(args.out) / "stream" / args.split
    rows = build_stream(out, n_files=args.n_files, seed=seed, sources=sources, workers=args.workers)
    _print_build(rows, out, seed, sources)
    return 0


def _build_stress(args: argparse.Namespace) -> int:
    from corpusgen.stress import build_stress
    seed = args.seed if args.seed is not None else _STRESS_SEEDS[args.split]
    if _refuse_dev_seed(args.split, seed, _STRESS_SEEDS["dev"]):
        return 2
    out = Path(args.out) / "stress" / args.split
    rows = build_stress(out, per_group=args.per_group, seed=seed, workers=args.workers)
    _print_build(rows, out, seed, None)
    return 0


def _print_build(rows, out: Path, seed: int, sources) -> None:
    from collections import Counter
    from docsort.taxonomy import SHORT_NAMES
    print(f"Built {len(rows)} files in {out} (seed {seed}).")
    if sources is not None:
        print(f"Outside documents available: {len(sources.readymade)} ready-made, {len(sources.public)} public.")
    by_type = Counter(row.doc_type for row in rows)
    print("Files per type: " + "; ".join(f"{SHORT_NAMES[t]} {n}" for t, n in sorted(by_type.items())))
    by_source = Counter(row.source for row in rows)
    print("By source: " + ", ".join(f"{k} {v}" for k, v in sorted(by_source.items())))


def _reader_for(cache: Path) -> tuple[CachedReader, str]:
    """The pipeline's reader with its cache; without Tesseract, replay with the saved engine identity."""
    id_file = cache / _ENGINE_ID_FILE
    if tesseract_available():
        engine = make_reader()
        id_file.write_text(engine.engine_id, encoding="utf-8")
        return CachedReader(cache, engine), engine.engine_id
    saved = id_file.read_text(encoding="utf-8").strip() if id_file.exists() else ""
    return CachedReader(cache, None, replay_engine_id=saved), "none (replay only)"


def _warm(args: argparse.Namespace) -> int:
    import time
    from docsort.warm import warm_ocr
    data = Path(args.data) / args.set / args.split
    cache = Path(args.cache) / args.split
    cache.mkdir(parents=True, exist_ok=True)
    _, engine_id = _reader_for(cache)
    start = time.perf_counter()
    read = warm_ocr(data / "bucket", None, cache, workers=args.workers)
    print(f"Warmed the OCR cache with {engine_id}: {read} pages read now in "
          f"{time.perf_counter() - start:.0f} s with {args.workers} workers.")
    if args.second_looks:
        from docsort.engines import available
        from docsort.warm import strong_reader_factory, warm_second_looks
        start = time.perf_counter()
        strong = strong_reader_factory if available().get("rapid") else None
        looked = warm_second_looks(data / "bucket", cache, workers=args.workers, strong_factory=strong,
                                   backwards=args.backwards)
        print(f"Read ahead the second looks of {looked} pictures that showed no sign, in "
              f"{time.perf_counter() - start:.0f} s.")
    return 0


def _run_set(args: argparse.Namespace) -> int:
    args.data = str(Path(args.data) / args.set)
    args.out = str(Path(args.out) / args.set)
    return _run(args)


def _llm_for(name: str, cache: Path):
    """(the LLM a full run asks, a line saying what it is). Every answer is saved, so a later run can
    replay it without the model."""
    from docsort.llm import CachedLLM, NoLLM, OllamaLLM
    if name == "none":
        return NoLLM(), "none: every file that needs the LLM goes to a person"
    model = OllamaLLM(name)
    if name in OllamaLLM.models():
        return CachedLLM(cache / "llm", model), f"{name}, on the local model runner"
    return (CachedLLM(cache / "llm", None, replay_name=model.name),
            f"{name}, which no local runner holds: saved answers are replayed, and a question with no saved "
            "answer sends its file to a person")


def _run(args: argparse.Namespace) -> int:
    data = Path(args.data) / args.split
    truth = read_truth(data / "truth.csv")
    types = {key: row.doc_type for key, row in truth.items()}
    meter = CostMeter()
    bucket = Bucket(data / "bucket", meter)

    # Each split keeps its own cache, so sealed text never sits among development files.
    cache = Path(args.cache) / args.split
    cache.mkdir(parents=True, exist_ok=True)
    reader, engine_id = _reader_for(cache)
    timings = SecondsCache(cache / "timings" / "open-seconds.json")
    # What each file held is kept by checksum, so a second run opens nothing and bills the same.
    from docsort.evidence import EvidenceStore
    from docsort.runner import PREP_VERSION
    which = getattr(args, "set", "slice")
    store = EvidenceStore(cache / f"evidence-{which}.json", stamp=f"{PREP_VERSION}|{reader.engine_id}")
    held_out = frozenset(key for key, row in truth.items() if row.held_out)
    settings = {
        "set": which, "split": args.split, "seed": args.seed, "files": len(truth),
        "laptop_factor": meter.laptop_factor, "reader": engine_id, "prep_version": PREP_VERSION,
        "held_out_layouts": ", ".join(sorted({row.layout for row in truth.values() if row.held_out})) or "none",
    }
    # The five-type slice is plan 1's run and stays the cheap-checks-only pipeline.
    if which != "slice" and getattr(args, "pipeline", "cheap") == "full":
        report, results, lines = _full(args, which, truth, types, meter, bucket, cache, reader, timings, store,
                                       held_out, settings)
    else:
        report, results, lines = _cheap(args, which, truth, types, meter, bucket, cache, reader, timings, store,
                                        held_out, settings)

    out = Path(args.out) / args.split
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(render_markdown(report), encoding="utf-8")
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as f:       # one row per scored file
        writer = csv.writer(f)
        writer.writerow(_RESULT_COLUMNS)
        for r in results:
            writer.writerow((r.key, r.outcome, int(r.label) if r.label is not None else "", r.reason or "",
                             "|".join(r.detail), r.decided_by or "", "|".join(r.fixes), r.lane or "",
                             r.real_format or "", f"{r.cost:.6f}"))

    files, scores, cost = report["files"], report["scores"], report["cost"]
    print(f"Split: {args.split}. OCR: {engine_id}; "
          f"{reader.hits} pages replayed from the cache, {reader.misses} read now.")
    for line in lines:
        print(line)
    print(f"Files run: {files['run']} (accepted {files['accepted']}, copied {files['copied']}, "
          f"review {files['review']}, set aside {files['set_aside']})")
    for name, label in (("not_classified", "review counted as not classified"),
                        ("left_out", "review left out")):
        low, high = scores[name]["macro_f1_range"]
        draws = scores[name]["draws"]
        if low == high:
            note = "no pilot draws, so no range"
        elif draws > 1:
            note = f"{low:.3f} to {high:.3f} over {draws} pilot draws"
        else:
            note = f"{low:.3f} to {high:.3f}, a bound from the number of files counted"
        print(f"Macro-F1, {label}: {scores[name]['macro_f1']:.3f} ({note})")
    critical = report["critical"]
    if critical.get("pooled_strict_family") is not None:
        print(f"Critical recall, a file sent to a person counted as missed: {critical['pooled_strict_family']:.3f} "
              f"with identity and address as one family, {critical['pooled_strict']:.3f} as two types")
    print(f"Cost per run file: Rs. {cost['per_run_file']:.6f}")
    if report["projection"]:
        print(f"Projected total for 5,000,000 files: Rs. {report['projection']['total']:,.0f}")
    print(f"Report written to {out}")
    return 0


def _cheap(args, which, truth, types, meter, bucket, cache, reader, timings, store, held_out, settings):
    """The cheap checks only: every file they cannot settle goes to a person."""
    stream_model = cache / "models" / "stream.joblib"
    # The stress set is judged with the model the stream's pilot trained, when there is one:
    # it tests the pipeline as the bucket trained it, and every stress file is scored.
    if which == "stress" and stream_model.exists():
        output = run_with_model(bucket, reader, SmallModel.load(stream_model), meter, seed=args.seed,
                                timings=timings, store=store)
        others, model_from = [], "stream pilot"
    else:
        output = run_slice(bucket, reader, types, meter, seed=args.seed, timings=timings,
                           exclude_from_training=held_out, store=store)
        others = score_other_draws(output, types, range(_FIRST_DRAW_SEED, _FIRST_DRAW_SEED + args.draws))
        model_from = "own pilot"
        if which == "stream" and output.model is not None:
            stream_model.parent.mkdir(parents=True, exist_ok=True)
            output.model.save(stream_model)
    from docsort.decide import Cutoffs
    cutoffs = Cutoffs()
    settings = dict(settings, pipeline="cheap", model=model_from, pilot_files=len(output.pilot_keys),
                    pilot_share=0.25, trained_on=len(output.trained_on), accept_cutoff=cutoffs.accept,
                    critical_hint_cutoff=cutoffs.critical_hint, pilot_draws_for_ranges=len(others))
    report = build_report(output.results, truth, meter, split=args.split, other_draws=others, settings=settings)
    return report, output.results, [f"Pipeline: cheap checks only; pilot files: {len(output.pilot_keys)}"]


def _full(args, which, truth, types, meter, bucket, cache, reader, timings, store, held_out, settings):
    """The whole pipeline: pilot, second looks, the LLM, spot-checks, the budget dial."""
    import joblib

    from docsort.pipeline import run_full, run_full_with_pilot, summary
    llm, what = _llm_for(args.llm, cache)
    spot_share = 0.10
    # The stronger, slower reader for pictures the everyday one cannot settle, when it is installed.
    from docsort.engines import available
    from docsort.reader import ReaderChoice
    strong = CachedReader(cache, make_reader(ReaderChoice("rapid", "rapid"))) if available().get("rapid") else None
    stream_pilot = cache / "models" / "stream-pilot.joblib"
    # The stress set is judged with the stream's pilot, when there is one, as the cheap run does.
    if which == "stress" and stream_pilot.exists():
        output = run_full_with_pilot(bucket, reader, llm, joblib.load(stream_pilot), meter, store, seed=args.seed,
                                     budget_per_file=args.budget_per_file, spot_share=spot_share, timings=timings,
                                     strong=strong)
        pilot_from, own_pilot = "stream pilot", False
    else:
        output = run_full(bucket, reader, llm, types, meter, store, seed=args.seed,
                          budget_per_file=args.budget_per_file, exclude=held_out, spot_share=spot_share,
                          timings=timings, strong=strong)
        pilot_from, own_pilot = "own pilot", True
        if which == "stream":
            stream_pilot.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(output.pilot, stream_pilot)
    settings = dict(settings, pipeline="full", llm=llm.name, budget_per_file=args.budget_per_file,
                    pilot=pilot_from, pilot_files=len(output.pilot_keys), pilot_share=0.25, person_share=0.5,
                    trained_on=len(output.pilot.trained_on), spot_share=spot_share,
                    stronger_reader=strong.engine_id if strong is not None else "none")
    run = summary(output, llm.name, spot_share, args.budget_per_file, own_pilot=own_pilot)
    report = build_report(output.results, truth, meter, split=args.split, settings=settings, run=run)
    asked = getattr(llm, "misses", 0), getattr(llm, "hits", 0)
    levels = ", ".join(f"level {level}: {count}" for level, count in sorted(output.levels.items()))
    lines = [f"Pipeline: full. LLM: {what}.",
             f"LLM answers: {asked[0]} asked now, {asked[1]} replayed. Calls for run files: {output.llm_calls}.",
             f"Pilot ({pilot_from}): {output.pilot.files} files, {len(output.pilot.person_keys)} labelled by a person; "
             f"the LLM matched the person on {output.pilot.llm_right} of {output.pilot.llm_asked}.",
             f"Budget dial: files at each level: {levels or 'none'}. Spot-checks: {output.spot_checked} made, "
             f"{output.spot_suspected} disagreed."]
    return report, output.results, lines


def _factsheet(args: argparse.Namespace) -> int:
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    stress = json.loads(Path(args.stress).read_text(encoding="utf-8")) if args.stress else None
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_factsheet(report, stress), encoding="utf-8")
    print(f"Fact sheet written to {out}")
    return 0


def _bakeoff(args: argparse.Namespace) -> int:
    from concurrent.futures import ProcessPoolExecutor

    from docsort.bakeoff import CONFIGS, render_bakeoff, run_config
    names = args.configs or list(CONFIGS)
    scores = {}
    with ProcessPoolExecutor(max_workers=min(len(names), args.workers)) as pool:
        for name, score, seconds in pool.map(run_config, names, [args.n_per_cell] * len(names),
                                             [args.seed] * len(names)):
            scores[name] = score
            print(f"{name}: word recall {score.word_recall:.2f}, type kept {score.type_kept:.2f}, "
                  f"{score.seconds_mean:.2f} s a page ({seconds:.0f} s in all)")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = render_bakeoff({name: scores[name] for name in names})
    text += (f"\nRun: {args.n_per_cell} pages per cell, seed {args.seed}, configurations run side by side "
             f"in {min(len(names), args.workers)} processes, so seconds include some contention.\n")
    out.write_text(text, encoding="utf-8")
    print(f"Bake-off written to {out}")
    return 0


def _llm_bakeoff(args: argparse.Namespace) -> int:
    from collections import Counter

    from docsort import llm_bakeoff as bake
    from docsort.evidence import EvidenceStore
    from docsort.llm import ANSWER_TOKENS, CHARS_PER_TOKEN, CachedLLM, LLMUnavailable, OllamaLLM
    from docsort.runner import PREP_VERSION
    from docsort.taxonomy import SHORT_NAMES

    # Development files only: --split accepts nothing else.
    data = Path(args.data) / "stream" / args.split
    cache = Path(args.cache) / args.split
    results_file = Path(args.reports) / "stream" / args.split / "results.csv"
    store_file = cache / "evidence-stream.json"
    if not (results_file.exists() and store_file.exists()):
        print("No cheap run of the development stream was found. Run this first:\n"
              "    python -m docsort.cli run --set stream --split dev --pipeline cheap", file=sys.stderr)
        return 2
    held = OllamaLLM.held()
    missing = [name for name in args.models if name not in held]
    if missing:
        print(f"The local model runner does not hold: {', '.join(missing)}. Start the runner and fetch them "
              "with `ollama pull <name>`.", file=sys.stderr)
        return 2

    reader, _ = _reader_for(cache)
    store = EvidenceStore(store_file, stamp=f"{PREP_VERSION}|{reader.engine_id}")
    with results_file.open(newline="", encoding="utf-8") as f:
        results = list(csv.DictReader(f))
    truth = {key: row.doc_type for key, row in read_truth(data / "truth.csv").items()}
    checksums = {row.key: row.checksum for row in Bucket(data / "bucket", CostMeter()).inventory()}
    pool = bake.unsure_files(results, truth, checksums, store)
    sample = bake.draw_sample(pool, args.n)
    if not sample:
        print("The cheap run left no unsure file with text to ask about.", file=sys.stderr)
        return 2

    # Parts of the sample, told apart with the test data's own notes: is page one the document
    # itself, or a sheet in front of it, and was enough of it read to judge?
    tags = {key: row.tags for key, row in read_truth(data / "truth.csv").items()}
    in_front = ("wrapper:stamp_paper", "wrapper:cover_letter", "wrapper:fax_sheet", "wrapper:report_cover")
    behind_a_sheet = [item for item in sample if any(tag in in_front for tag in tags[item[0]])]
    itself = [item for item in sample if item not in behind_a_sheet]
    part_files = {
        "The first page is a cover letter, fax sheet, stamp paper or report cover": behind_a_sheet,
        "The first page is the document itself": itself,
        "The first page is the document itself, and 60 or more words of it were read":
            [item for item in itself if len(item[1].split()) >= 60],
        "The first page is the document itself, and fewer than 60 words were read":
            [item for item in itself if len(item[1].split()) < 60],
    }
    scores = {}
    parts: dict[str, dict] = {part: {} for part in part_files}
    for name in args.models:
        model = OllamaLLM(name)
        try:
            model.complete('Reply with {"type": 0}.', 8)       # loads the model, so no timed call waits for that
        except LLMUnavailable:
            pass
        llm = CachedLLM(cache / "llm", model)
        score = bake.score_model(llm, [(text, doc_type) for _, text, doc_type in sample], limit=args.limit)
        scores[name] = score
        for part, files in part_files.items():               # replayed from the answers just saved
            parts[part][name] = bake.score_model(llm, [(text, doc_type) for _, text, doc_type in files],
                                                 limit=args.limit)
        print(f"{name}: right {score.accuracy:.2f}, unsure {score.unsure_share:.2f}, wrong {score.wrong_share:.2f}, "
              f"no answer {score.failed}; {score.tokens_in_mean:.0f} tokens read, {score.seconds_mean:.2f} s a call "
              f"({llm.misses} asked now, {llm.hits} replayed)")
    chosen = bake.choose(scores)

    notes = []
    for name in args.models:
        details = held[name].get("details", {})
        notes.append(f"`{name}`: {held[name].get('size', 0) / 1e9:.1f} GB on disk, "
                     f"{details.get('parameter_size', '?')} parameters, {details.get('quantization_level', '?')}, "
                     f"digest {str(held[name].get('digest', ''))[:12]}, from the Ollama library "
                     f"(https://ollama.com/library/{name.split(':')[0]}).")
    mix = Counter(doc_type for _, _, doc_type in sample)
    notes.append(f"Runner: Ollama {OllamaLLM.version()}, temperature 0, seed {OllamaLLM(args.models[0]).seed}, "
                 f"thinking switched off, the answer held to a JSON form and to {ANSWER_TOKENS} tokens.")
    notes.append(f"Text sent: the first {args.limit} tokens of page one, counted as {CHARS_PER_TOKEN} characters "
                 "a token for English letters and figures and one token for any other character; the bill uses "
                 "the model's own count.")
    notes.append(f"Sample: {len(sample)} files drawn with seed {bake.SAMPLE_SEED} from the {len(pool)} files of the "
                 f"development stream that the cheap checks sent on as unsure and that had text; up to "
                 f"{bake.PER_TYPE} of each type first, then as the unsure files are mixed. "
                 + "; ".join(f"{SHORT_NAMES[t]} {n}" for t, n in sorted(mix.items())) + ".")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(bake.render_llm_bakeoff(scores, chosen, notes, parts), encoding="utf-8")
    print(f"Chosen: {chosen}. Report written to {out}")
    return 0


def _fetch_public(args: argparse.Namespace) -> int:
    from corpusgen.public import assign_splits, fetch, read_manifest, write_manifest
    manifest = Path(args.manifest)
    rows = read_manifest(manifest)
    if args.assign_splits:
        rows = assign_splits(rows, seed=7)
        write_manifest(manifest, rows)
        counts = {split: sum(r.split == split for r in rows) for split in ("dev", "sealed")}
        print(f"Splits assigned: {counts}")
    for split in args.split or []:
        rows = fetch(rows, Path(args.dest), split)
        write_manifest(manifest, rows)
        got = sum(1 for r in rows if r.split == split and r.sha256)
        print(f"{split}: {got} of {sum(r.split == split for r in rows)} files fetched into {args.dest}/{split}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="docsort", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build-slice", help="build the five-type test bucket")
    build.add_argument("--out", default="data/slice")
    build.add_argument("--n-per-type", type=int, default=40)
    build.add_argument("--seed", type=int, default=None)
    build.add_argument("--readymade", default="data/readymade")
    build.add_argument("--readymade-per-set", type=int, default=20)
    build.add_argument("--split", choices=sorted(_SLICE_SEEDS), default="dev")
    build.set_defaults(handler=_build)

    run = commands.add_parser("run-slice", help="run the pipeline on a built bucket and write the report")
    run.add_argument("--data", default="data/slice")
    run.add_argument("--cache", default="cache/ocr")
    run.add_argument("--out", default="reports/slice")
    run.add_argument("--seed", type=int, default=7)
    run.add_argument("--draws", type=int, default=50,
                     help="how many other pilot draws set the range printed beside macro-F1")
    run.add_argument("--split", choices=sorted(_SLICE_SEEDS), default="dev")
    run.set_defaults(handler=_run)

    sheet = commands.add_parser("factsheet", help="write a plain-language fact sheet from a report")
    sheet.add_argument("--report", default="reports/slice/sealed/report.json")
    sheet.add_argument("--stress", default=None, help="a stress-set report.json, to add the hard-case table")
    sheet.add_argument("--out", default="docs/fact-sheet.md")
    sheet.set_defaults(handler=_factsheet)

    bake = commands.add_parser("ocr-bakeoff", help="measure OCR configurations on freshly generated pages")
    bake.add_argument("--n-per-cell", type=int, default=10)
    bake.add_argument("--seed", type=int, default=3)
    bake.add_argument("--out", default="reports/ocr-bakeoff.md")
    bake.add_argument("--configs", nargs="*", default=None)
    bake.add_argument("--workers", type=int, default=6)
    bake.set_defaults(handler=_bakeoff)

    def outside(command: argparse.ArgumentParser) -> None:
        command.add_argument("--out", default="data")
        command.add_argument("--seed", type=int, default=None)
        command.add_argument("--split", choices=sorted(_SLICE_SEEDS), default="dev")
        command.add_argument("--readymade", default="data/readymade")
        command.add_argument("--public", default="data/public")
        command.add_argument("--manifest", default="sources/public_documents.csv")
        command.add_argument("--workers", type=int, default=8, help="processes that build documents")

    stream = commands.add_parser("build-stream", help="build the bucket-like stream")
    outside(stream)
    stream.add_argument("--n-files", type=int, default=4000)
    stream.set_defaults(handler=_build_stream)

    stress = commands.add_parser("build-stress", help="build the stress set")
    outside(stress)
    stress.add_argument("--per-group", type=int, default=60)
    stress.set_defaults(handler=_build_stress)

    warm = commands.add_parser("warm-ocr", help="fill the OCR cache in parallel before a run")
    warm.add_argument("--set", choices=("slice", "stream", "stress"), default="stream")
    warm.add_argument("--split", choices=sorted(_SLICE_SEEDS), default="dev")
    warm.add_argument("--data", default="data")
    warm.add_argument("--cache", default="cache/ocr")
    warm.add_argument("--workers", type=int, default=8)
    warm.add_argument("--backwards", action="store_true",
                      help="with --second-looks: start from the end of the list, to share the work with another pass")
    warm.add_argument("--second-looks", action="store_true",
                      help="also read ahead the sharper and the stronger re-read of pictures that show no sign")
    warm.set_defaults(handler=_warm)

    run_any = commands.add_parser("run", help="run the pipeline on a built set and write its report")
    run_any.add_argument("--set", choices=("slice", "stream", "stress"), default="stream")
    run_any.add_argument("--data", default="data")
    run_any.add_argument("--cache", default="cache/ocr")
    run_any.add_argument("--out", default="reports")
    run_any.add_argument("--seed", type=int, default=7)
    run_any.add_argument("--draws", type=int, default=50,
                         help="cheap pipeline only: other pilot draws that set the range beside macro-F1")
    run_any.add_argument("--pipeline", choices=("full", "cheap"), default="full",
                         help="full: second looks, the LLM, spot-checks and the budget dial; "
                              "cheap: the cheap checks only, every unsure file to a person")
    run_any.add_argument("--budget-per-file", type=float, default=BUDGET_PER_FILE,
                         help="rupees a file the whole bill may come to; the brief's is 0.02")
    run_any.add_argument("--llm", default=DEFAULT_LLM,
                         help="the local model the full pipeline asks; 'none' for no LLM at all")
    run_any.add_argument("--split", choices=sorted(_SLICE_SEEDS), default="dev")
    run_any.set_defaults(handler=_run_set)

    llm_bake = commands.add_parser("llm-bakeoff", help="score candidate stand-in LLMs on development files")
    llm_bake.add_argument("--models", nargs="+", required=True, help="names as the local runner lists them")
    llm_bake.add_argument("--n", type=int, default=320, help="files in the sample: 20 of each of 16 classes")
    llm_bake.add_argument("--limit", type=int, default=600, help="tokens of text a file may send")
    llm_bake.add_argument("--split", choices=("dev",), default="dev", help="development files only")
    llm_bake.add_argument("--data", default="data")
    llm_bake.add_argument("--cache", default="cache/ocr")
    llm_bake.add_argument("--reports", default="reports")
    llm_bake.add_argument("--out", default="reports/llm-bakeoff.md")
    llm_bake.set_defaults(handler=_llm_bakeoff)

    public = commands.add_parser("fetch-public", help="assign splits to, and fetch, the real public documents")
    public.add_argument("--manifest", default="sources/public_documents.csv")
    public.add_argument("--dest", default="data/public")
    public.add_argument("--assign-splits", action="store_true")
    public.add_argument("--split", action="append", choices=("dev", "sealed"))
    public.set_defaults(handler=_fetch_public)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
