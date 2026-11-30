from docsort.cli import main


def test_build_and_run_keep_each_split_in_its_own_folders(tmp_path):
    common = ["--out", str(tmp_path / "slice"), "--readymade", str(tmp_path / "none"), "--n-per-type", "1"]
    assert main(["build-slice", "--split", "dev", *common]) == 0
    assert (tmp_path / "slice" / "dev" / "bucket" / "inventory.csv").exists()
    assert not (tmp_path / "slice" / "sealed").exists()

    assert main(["run-slice", "--split", "dev", "--data", str(tmp_path / "slice"),
                 "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports"), "--draws", "2"]) == 0
    assert (tmp_path / "reports" / "dev" / "report.json").exists()
    assert (tmp_path / "reports" / "dev" / "report.md").exists()
    assert (tmp_path / "cache" / "dev").is_dir() and not (tmp_path / "cache" / "sealed").exists()


def test_the_sealed_split_refuses_the_development_seed(tmp_path, capsys):
    code = main(["build-slice", "--split", "sealed", "--seed", "7", "--out", str(tmp_path / "slice"),
                 "--readymade", str(tmp_path / "none"), "--n-per-type", "1"])
    assert code == 2 and not (tmp_path / "slice").exists()
    assert "seed" in capsys.readouterr().err


def test_stream_and_stress_build_and_run(tmp_path, monkeypatch):
    import docsort.cli as cli
    common = ["--out", str(tmp_path / "data"), "--readymade", str(tmp_path / "none"), "--public", str(tmp_path / "none")]
    assert main(["build-stream", "--split", "dev", "--n-files", "60", *common]) == 0
    assert (tmp_path / "data" / "stream" / "dev" / "bucket" / "inventory.csv").exists()
    assert main(["build-stress", "--split", "dev", "--per-group", "2", *common]) == 0
    assert (tmp_path / "data" / "stress" / "dev" / "truth.csv").exists()
    assert main(["build-stream", "--split", "sealed", "--seed", "7", "--n-files", "60", *common]) == 2
    assert main(["run", "--set", "stream", "--split", "dev", "--data", str(tmp_path / "data"),
                 "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports"), "--draws", "2",
                 "--pipeline", "cheap"]) == 0
    assert (tmp_path / "reports" / "stream" / "dev" / "report.md").exists()
    results = (tmp_path / "reports" / "stream" / "dev" / "results.csv").read_text(encoding="utf-8").splitlines()
    assert results[0] == "key,outcome,label,reason,detail,decided_by,fixes,lane,real_format,cost" and len(results) > 10
    assert (tmp_path / "cache" / "dev" / "models" / "stream.joblib").exists()

    import json
    assert main(["run", "--set", "stress", "--split", "dev", "--data", str(tmp_path / "data"),
                 "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports"), "--draws", "2",
                 "--pipeline", "cheap"]) == 0
    report = json.loads((tmp_path / "reports" / "stress" / "dev" / "report.json").read_text(encoding="utf-8"))
    truth_rows = (tmp_path / "data" / "stress" / "dev" / "truth.csv").read_text(encoding="utf-8").splitlines()
    assert report["settings"]["model"] == "stream pilot" and report["files"]["run"] == len(truth_rows) - 1
    assert report["projection"] is None


def test_stage_3_builds_fresh_sealed_sets_and_the_slice_keeps_its_own(tmp_path, capsys):
    # Stage 2's sealed sets have been run and reported; stage 3 must be judged on files never run before.
    common = ["--out", str(tmp_path / "data"), "--readymade", str(tmp_path / "none"), "--public", str(tmp_path / "none")]
    assert main(["build-stream", "--split", "sealed", "--n-files", "60", *common]) == 0
    assert "(seed 2007)" in capsys.readouterr().out
    assert main(["build-stress", "--split", "sealed", "--per-group", "1", *common]) == 0
    assert "(seed 2008)" in capsys.readouterr().out
    import docsort.cli as cli
    assert cli._SLICE_SEEDS == {"dev": 7, "sealed": 1007}


def test_a_second_run_needs_no_files_and_gives_the_same_results(tmp_path):
    common = ["--out", str(tmp_path / "data"), "--readymade", str(tmp_path / "none"), "--public", str(tmp_path / "none")]
    assert main(["build-stream", "--split", "dev", "--n-files", "60", *common]) == 0
    run = ["run", "--set", "stream", "--split", "dev", "--data", str(tmp_path / "data"),
           "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports"), "--draws", "0", "--pipeline", "cheap"]
    assert main(run) == 0
    results = tmp_path / "reports" / "stream" / "dev" / "results.csv"
    first = [line.rsplit(",", 1)[0] for line in results.read_text(encoding="utf-8").splitlines()]   # all but the cost
    assert (tmp_path / "cache" / "dev" / "evidence-stream.json").exists()
    bucket = tmp_path / "data" / "stream" / "dev" / "bucket"
    for path in bucket.rglob("*"):
        if path.is_file() and path.name != "inventory.csv":
            path.unlink()
    assert main(run) == 0
    assert [line.rsplit(",", 1)[0] for line in results.read_text(encoding="utf-8").splitlines()] == first


def test_the_full_pipeline_runs_from_the_command_line_even_with_no_llm(tmp_path, capsys):
    import json
    common = ["--out", str(tmp_path / "data"), "--readymade", str(tmp_path / "none"), "--public", str(tmp_path / "none")]
    assert main(["build-stream", "--split", "dev", "--n-files", "60", *common]) == 0
    assert main(["build-stress", "--split", "dev", "--per-group", "1", *common]) == 0

    def run(which):
        return main(["run", "--set", which, "--split", "dev", "--data", str(tmp_path / "data"),
                     "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports"), "--llm", "none"])

    assert run("stream") == 0                                  # the full pipeline is the default
    report = json.loads((tmp_path / "reports" / "stream" / "dev" / "report.json").read_text(encoding="utf-8"))
    assert report["pipeline"] == "full" and report["settings"]["llm"] == "none"
    assert report["llm"]["run"]["calls"] == 0 and report["review_by_reason"].get("llm_failed", 0) > 0
    assert report["pilot"]["person_labelled"] > 0 and report["dial"]["path"]
    results = (tmp_path / "reports" / "stream" / "dev" / "results.csv").read_text(encoding="utf-8").splitlines()
    assert results[0] == "key,outcome,label,reason,detail,decided_by,fixes,lane,real_format,cost"
    assert (tmp_path / "cache" / "dev" / "models" / "stream-pilot.joblib").exists()
    assert "## The brief's bars" in (tmp_path / "reports" / "stream" / "dev" / "report.md").read_text(encoding="utf-8")
    assert "Pipeline: full" in capsys.readouterr().out

    assert run("stress") == 0                                  # judged with the stream's pilot
    stress = json.loads((tmp_path / "reports" / "stress" / "dev" / "report.json").read_text(encoding="utf-8"))
    assert stress["pipeline"] == "full" and stress["settings"]["pilot"] == "stream pilot"
    assert stress["human"]["pilot_person_labelled"] == 0 and stress["projection"] is None


def test_a_reduced_budget_can_be_asked_for_and_is_recorded(tmp_path):
    import json
    common = ["--out", str(tmp_path / "data"), "--readymade", str(tmp_path / "none"), "--public", str(tmp_path / "none")]
    assert main(["build-stream", "--split", "dev", "--n-files", "60", *common]) == 0
    assert main(["run", "--set", "stream", "--split", "dev", "--data", str(tmp_path / "data"),
                 "--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "reports" / "squeezed"),
                 "--llm", "none", "--budget-per-file", "0.004"]) == 0
    report = json.loads((tmp_path / "reports" / "squeezed" / "stream" / "dev" / "report.json").read_text(encoding="utf-8"))
    assert report["settings"]["budget_per_file"] == 0.004
    assert report["dial"]["per_file"] < 0.004                 # less the projection's buffer and the pilot's fixed cost
