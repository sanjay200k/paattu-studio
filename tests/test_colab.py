"""Colab backend: generator script, notebook, takes.zip import (no GPU, no network)."""
import importlib.util
import json
import zipfile
from pathlib import Path

import nbformat
import pytest
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config
from paattu import generate as G
from paattu.brief import Brief
from paattu.cli import app
from paattu.runs import create_run
from tests.conftest import make_wav, needs_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "notebooks" / "colab_generate.py"
NOTEBOOK = ROOT / "notebooks" / "acestep_colab.ipynb"
runner = CliRunner()


def load_script():
    spec = importlib.util.spec_from_file_location("colab_generate", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CG = load_script()


def job_dict(run="20261216-123731_birthday-priya", base_seed=100, n=2, model="acestep-v15-xl-turbo"):
    return {
        "version": 1, "created": "2026-12-16T13:06:43", "run": run, "backend": "colab", "model": model,
        "caption": "tamil pop, happy", "instrumental": False, "vocal_language": "ta", "duration": 60, "bpm": 110,
        "keyscale": "", "timesignature": "4", "inference_steps": 8, "guidance_scale": 7.0, "shift": 3.0,
        "thinking": False, "base_seed": base_seed,
        "takes": [{"index": i + 1, "seed": base_seed + i, "lyrics": f"[Verse]\nline {i}", "script": "tamil"}
                  for i in range(n)],
    }


# ----------------------------------------------------------------------------- script: args / job
def test_script_imports_without_gpu_libraries():
    src = SCRIPT.read_text(encoding="utf-8")
    top = src.split("class JobError")[0]
    assert "import torch" not in top and "import acestep" not in top


def test_parse_args_defaults_and_options(tmp_path):
    a = CG.parse_args(["/content/job.json"])
    assert a.job == Path("/content/job.json") and a.out == Path("/content/takes")
    assert a.zip_path == Path("/content/takes.zip") and a.cache is None and a.only_set == set()
    a = CG.parse_args(["j.json", "--cache", "/content/hf_cache", "--model", "acestep-v15-turbo",
                       "--steps", "6", "--only", "1,3", "--dry-run"])
    assert a.cache == Path("/content/hf_cache") and a.model == "acestep-v15-turbo"
    assert a.steps == 6 and a.only_set == {1, 3} and a.dry_run


def test_load_job_and_take_params(tmp_path):
    p = tmp_path / "job.json"
    p.write_text(json.dumps(job_dict(), ensure_ascii=False), encoding="utf-8")
    job = CG.load_job(p)
    kw = CG.take_params(job, job["takes"][1])
    assert kw["lyrics"] == "[Verse]\nline 1" and kw["seed"] == 101 and kw["caption"] == "tamil pop, happy"
    assert kw["duration"] == 60.0 and kw["bpm"] == 110 and kw["inference_steps"] == 8 and kw["shift"] == 3.0
    assert kw["vocal_language"] == "ta" and kw["instrumental"] is False and kw["timesignature"] == "4"
    assert kw["thinking"] is False and not kw["use_cot_caption"] and not kw["use_cot_metas"]
    assert CG.take_params(job, job["takes"][0], steps=4)["inference_steps"] == 4


@pytest.mark.parametrize("content,msg", [
    ("not json", "not valid JSON"),
    (json.dumps({"run": "x"}), "missing keys"),
    (json.dumps({**job_dict(), "takes": []}), "non-empty"),
    (json.dumps({**job_dict(), "takes": [{"index": 1}]}), "missing"),
])
def test_load_job_errors(tmp_path, content, msg):
    p = tmp_path / "job.json"
    p.write_text(content, encoding="utf-8")
    with pytest.raises(CG.JobError, match=msg):
        CG.load_job(p)


def test_dry_run_main(tmp_path, capsys):
    p = tmp_path / "job.json"
    p.write_text(json.dumps(job_dict()), encoding="utf-8")
    assert CG.main([str(p), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "2 takes" in out and "take_02 seed 101" in out
    assert CG.main([str(tmp_path / "missing.json")]) == 2


# ----------------------------------------------------------------------------- script: model choice
def test_model_plan():
    assert CG.model_plan("", 15.8) == ["acestep-v15-xl-turbo", "acestep-v15-turbo"]  # T4
    assert CG.model_plan("acestep-v15-xl-turbo", 12.0) == ["acestep-v15-turbo"]
    assert CG.model_plan("acestep-v15-turbo", 40.0) == ["acestep-v15-turbo"]


def test_init_options():
    t4 = CG.init_options("acestep-v15-xl-turbo", 15.8)
    assert t4["offload_to_cpu"] and t4["quantization"] == "int8_weight_only"
    assert CG.init_options("acestep-v15-turbo", 15.8) == {"offload_to_cpu": False, "offload_dit_to_cpu": False}
    assert CG.init_options("acestep-v15-turbo", 15.8, low_memory=True)["offload_to_cpu"]
    assert "quantization" not in CG.init_options("acestep-v15-xl-turbo", 24.0)


def test_is_oom():
    assert CG.is_oom(RuntimeError("CUDA out of memory. Tried to allocate 2.00 GiB"))
    assert CG.is_oom("torch.OutOfMemoryError: ...")
    assert not CG.is_oom(ValueError("bad lyrics"))


# ----------------------------------------------------------------------------- script: generation loop
class FakeEngine:
    def __init__(self, tmp, plan, recover_ok=True):
        self.tmp, self.plan, self.model, self.recovered, self.calls = tmp, plan, "acestep-v15-xl-turbo", [], []
        self.recover_ok = recover_ok
        self.last_vram_peak_gb = 3.7
        self.cleanups = 0

    def generate(self, params, save_dir):
        self.calls.append((params["seed"], params["inference_steps"], params["duration"], self.model))
        action = self.plan.pop(0)
        if action == "oom":
            raise RuntimeError("CUDA out of memory")
        if action == "err":
            raise ValueError("broken lyrics")
        save_dir.mkdir(parents=True, exist_ok=True)
        f = save_dir / f"{params['seed']}.wav"
        f.write_bytes(b"RIFF")
        return f

    def recover(self, kind):
        self.recovered.append(kind)
        if kind == "smaller_model" and self.recover_ok:
            self.model = "acestep-v15-turbo"
        return self.recover_ok

    def cleanup(self):
        self.cleanups += 1


def test_run_job_ladder_order_and_skip(tmp_path, capsys):
    job = job_dict(n=3)
    # take1 ok; take2 OOM -> fewer steps -> ok; take3 OOM x4 (shorter, offload, smaller model) then OOM -> skip
    eng = FakeEngine(tmp_path, ["ok", "oom", "ok", "oom", "oom", "oom", "oom"])
    ticks = iter(range(0, 1000, 7))
    res = CG.run_job(job, tmp_path / "takes", eng, clock=lambda: next(ticks))
    assert [r["status"] for r in res] == ["ok", "ok", "failed"]
    assert [c[1] for c in eng.calls] == [8, 8, 4, 4, 4, 4, 4]            # steps halved once, then kept
    assert [c[2] for c in eng.calls] == [60, 60, 60, 60, 45, 45, 45]     # duration cut once
    assert eng.recovered == ["more_offload", "smaller_model"]
    assert res[1]["fallbacks"] == ["inference steps 8 -> 4"]
    assert res[2]["fallbacks"][0].startswith("duration 60 s -> 45 s")
    assert "offload more" in res[2]["fallbacks"][1] and "smaller model" in res[2]["fallbacks"][2]
    assert "out of memory" in res[2]["error"]
    assert eng.cleanups == 3  # empty_cache between takes
    assert sorted(p.name for p in (tmp_path / "takes").glob("take_*.wav")) == ["take_01.wav", "take_02.wav"]
    out = capsys.readouterr().out
    assert "take 1/3 done in 7s, VRAM peak 3.7 GB" in out and "take 3/3 FAILED" in out


def test_fallbacks_persist_for_next_takes(tmp_path):
    eng = FakeEngine(tmp_path, ["oom", "ok", "ok"])
    res = CG.run_job(job_dict(n=2), tmp_path / "takes", eng)
    assert [c[1] for c in eng.calls] == [8, 4, 4] and res[1]["fallbacks"] == []
    assert res[0]["steps"] == 4 and res[0]["vram_peak_gb"] == 3.7


def test_run_job_non_oom_error_skips_without_retry(tmp_path):
    eng = FakeEngine(tmp_path, ["err", "ok"])
    res = CG.run_job(job_dict(n=2), tmp_path / "takes", eng)
    assert [r["status"] for r in res] == ["failed", "ok"] and eng.recovered == []


def test_run_job_only(tmp_path):
    eng = FakeEngine(tmp_path, ["ok"])
    res = CG.run_job(job_dict(n=3), tmp_path / "takes", eng, only={2})
    assert [r["index"] for r in res] == [2]


def test_low_vram_options_gtx1650():
    opts = CG.init_options("acestep-v15-turbo", 4.0)
    assert opts == {"offload_to_cpu": True, "offload_dit_to_cpu": True, "quantization": "int8_weight_only",
                    "compile_model": False}
    assert CG.model_plan("acestep-v15-turbo", 4.0) == ["acestep-v15-turbo"]
    assert CG.model_plan("acestep-v15-xl-turbo", 4.0) == ["acestep-v15-turbo"]


def test_parse_args_probe_and_no_zip():
    a = CG.parse_args(["--probe"])
    assert a.probe and a.job is None
    a = CG.parse_args(["job.json", "--zip", ""])
    assert a.zip_path is None


def test_meta_and_zip(tmp_path):
    job = job_dict(n=2)
    out = tmp_path / "takes"
    out.mkdir()
    (out / "take_01.wav").write_bytes(b"RIFF")
    results = [{"index": 1, "seed": 100, "file": "take_01.wav", "status": "ok"},
               {"index": 2, "seed": 101, "file": "take_02.wav", "status": "failed", "error": "OOM"}]
    CG.write_meta(out, job, results)
    jp = tmp_path / "job.json"
    jp.write_text(json.dumps(job), encoding="utf-8")
    z = CG.zip_takes(out, tmp_path / "takes.zip", jp)
    names = zipfile.ZipFile(z).namelist()
    assert names == ["takes/take_01.wav", "takes/meta.json", "takes/job.json"]
    meta = G.read_zip_meta(z)
    assert meta["job_run"] == job["run"] and meta["base_seed"] == 100
    assert [t["index"] for t in meta["takes"]] == [1] and meta["failed"][0]["error"] == "OOM"


# ----------------------------------------------------------------------------- local: meta validation
def meta_for(job, ok=(1, 2), failed=()):
    return {"job_run": job["run"], "base_seed": job["base_seed"],
            "takes": [{"index": i, "seed": job["base_seed"] + i - 1, "file": f"take_{i:02d}.wav"} for i in ok],
            "failed": [{"index": i, "error": "CUDA out of memory"} for i in failed]}


def test_validate_meta_ok_and_warnings():
    job = job_dict()
    assert G.validate_meta(meta_for(job), job) == []
    w = G.validate_meta(meta_for(job, ok=(1,), failed=(2,)), job)
    assert "take_02 failed" in w[0]


def test_validate_meta_other_run():
    job = job_dict()
    with pytest.raises(G.GenerationError, match="(?s)belongs to run 'other-run'.*resume other-run"):
        G.validate_meta(meta_for(job_dict(run="other-run")), job)


def test_validate_meta_old_job_seed():
    with pytest.raises(G.GenerationError, match="older job.json"):
        G.validate_meta(meta_for(job_dict(base_seed=5)), job_dict(base_seed=100))


def test_validate_meta_no_successful_takes():
    job = job_dict()
    with pytest.raises(G.GenerationError, match="no successful takes"):
        G.validate_meta(meta_for(job, ok=(), failed=(1, 2)), job)


def test_validate_meta_missing_meta_is_warning():
    assert "no meta.json" in G.validate_meta(None, job_dict())[0]


# ----------------------------------------------------------------------------- local: zip import
def build_zip(tmp_path, job, name="takes.zip", ok=(1, 2)):
    src = tmp_path / "zsrc"
    src.mkdir(exist_ok=True)
    z = tmp_path / name
    with zipfile.ZipFile(z, "w") as zf:
        for i in ok:
            make_wav(src / f"take_{i:02d}.wav", "", [f"sine=f={300 * i}:d=1:sample_rate=48000"])
            zf.write(src / f"take_{i:02d}.wav", f"takes/take_{i:02d}.wav")
        zf.writestr("takes/meta.json", json.dumps(meta_for(job, ok=ok)))
    return z


@pytest.fixture
def colab_run(tmp_path, monkeypatch):
    root = tmp_path / "runs"
    root.mkdir()
    monkeypatch.setattr(config, "RUNS_DIR", root)
    monkeypatch.setenv("PAATTU_DOWNLOADS", str(tmp_path / "Downloads"))
    brief = Brief(recipient_name="Priya", tamil_name="பிரியா", occasion="b", relationship="f",
                  memories=["a", "b", "c"], preset="birthday")
    run = create_run(brief, root=root)
    job = job_dict(run=run.name)
    run.write_json(run.job_file, job)
    run.lyrics_ta.write_text("[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    return run, job


@needs_ffmpeg
def test_import_validated_zip_into_run(tmp_path, colab_run):
    run, job = colab_run
    run.takes_dir.mkdir()
    (run.takes_dir / "take_09.wav").write_bytes(b"old")  # stale take from an earlier attempt
    out = G.import_takes(build_zip(tmp_path, job), run.takes_dir, job)
    assert sorted(p.name for p in run.takes_dir.glob("take_*.wav")) == ["take_01.wav", "take_02.wav"]
    assert len(out) == 2 and (run.takes_dir / "meta.json").exists()


@needs_ffmpeg
def test_import_wrong_run_changes_nothing(tmp_path, colab_run):
    run, job = colab_run
    z = build_zip(tmp_path, job_dict(run="20260101-000000_other"))
    with pytest.raises(G.GenerationError, match="belongs to run"):
        G.import_takes(z, run.takes_dir, job)
    assert not run.takes_dir.exists() or not list(run.takes_dir.glob("take_*.wav"))


@needs_ffmpeg
def test_find_zip_in_downloads(tmp_path, colab_run):
    run, job = colab_run
    dl = tmp_path / "Downloads"
    dl.mkdir()
    build_zip(dl, job_dict(run="someone-else"), name="takes.zip")
    mine = build_zip(dl, job, name="takes (1).zip")
    assert G.find_takes_zip(Path("takes.zip"), run.name) == mine  # takes.zip in Downloads is another run's
    with pytest.raises(G.GenerationError, match="not found"):
        G.find_takes_zip(Path("nope.zip"), "no-such-run")


@needs_ffmpeg
def test_resume_import_continues_to_score_and_pick(tmp_path, colab_run, monkeypatch):
    run, job = colab_run
    dl = tmp_path / "Downloads"
    dl.mkdir()
    build_zip(dl, job)
    calls = []

    def score(run_ref):
        calls.append("score")
        rows = [{"take": "take_02", "total": 70.0}, {"take": "take_01", "total": 50.0}]
        r = cp.open_run(run_ref)
        r.scores_json.write_text(json.dumps(rows), encoding="utf-8")
        return r, rows

    monkeypatch.setattr(cp, "do_score", score)
    monkeypatch.setattr(cp, "do_pick", lambda run_ref, n, *a, **k: calls.append(f"pick{n}"))
    monkeypatch.setattr(cp, "print_scores", lambda *a, **k: None)
    r = runner.invoke(app, ["resume", run.name, "--import", "takes.zip", "--yes"])
    assert r.exit_code == 0, r.output
    assert "Imported 2 takes" in r.output and calls == ["score", "pick2"]
    assert "generate" in run.completed_stages()


@needs_ffmpeg
def test_resume_import_wrong_run_clear_error(tmp_path, colab_run):
    run, job = colab_run
    z = build_zip(tmp_path, job_dict(run="20260101-000000_other"))
    r = runner.invoke(app, ["resume", run.name, "--import", str(z), "--yes"])
    assert r.exit_code == 1 and "belongs to run '20260101-000000_other'" in r.output


# ----------------------------------------------------------------------------- notebook
def test_notebook_valid_and_cells_in_order():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import build_colab_notebook as B

    nb = nbformat.read(NOTEBOOK, as_version=4)
    nbformat.validate(nb)
    titles = [c.source.splitlines()[0][3:] for c in nb.cells
              if c.cell_type == "markdown" and c.source.startswith("## ")]
    assert titles == B.TITLES
    code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
    for needle in ("nvidia-smi", "uv venv -p 3.11", "/content/acevenv", "--ignore-requires-python", "ACE-Step OK",
                   "files.upload", "raw.githubusercontent.com/sanjay200k/paattu-studio/", "colab_generate.py",
                   "files.download('/content/takes.zip')", "IPython.display", "drive.mount", "/content/hf_cache"):
        assert needle in code, needle
    # order: check < setup < upload < fetch < generate < download < preview
    order = ["nvidia-smi", "uv venv", "files.upload", "raw.githubusercontent", "subprocess.Popen",
             "files.download", "Audio("]
    pos = [code.index(n) for n in order]
    assert pos == sorted(pos)


def test_notebook_cells_compile():
    nb = nbformat.read(NOTEBOOK, as_version=4)
    for c in nb.cells:
        if c.cell_type == "code":
            src = c.source.split("\n", 1)[1] if c.source.startswith("%%writefile") else c.source
            compile(src, "cell", "exec")


def test_embedded_script_equals_file():
    nb = nbformat.read(NOTEBOOK, as_version=4)
    cells = [c.source for c in nb.cells if c.cell_type == "code" and c.source.startswith("%%writefile")]
    assert len(cells) == 1
    embedded = cells[0].split("\n", 1)[1]
    assert embedded.rstrip("\n") == SCRIPT.read_text(encoding="utf-8").rstrip("\n"), \
        "run: python scripts/build_colab_notebook.py"


def test_notebook_has_no_secrets():
    text = NOTEBOOK.read_text(encoding="utf-8")
    assert "hf_" not in text.replace("hf_cache", "").replace("HF_TOKEN", "")


# ----------------------------------------------------------------------------- fp16 NaN on pre-Ampere
def test_choose_dtype():
    assert CG.choose_dtype("auto", 7) == "bfloat16"  # GTX 1650 / T4: fp16 overflows to NaN
    assert CG.choose_dtype("auto", 8) == ""          # Ampere+: ACE-Step default (bf16)
    assert CG.choose_dtype("float16", 7) == "float16"
    assert CG.parse_args(["j.json", "--dtype", "bfloat16"]).dtype == "bfloat16"


def test_is_nan_error():
    msg = "Generation produced NaN or Inf latents (shape=[1, 750, 64], dtype=torch.float16, nan=48000, inf=0)."
    assert CG.is_nan_error(RuntimeError(msg)) and not CG.is_oom(RuntimeError(msg))
    assert not CG.is_nan_error(RuntimeError("CUDA out of memory"))


def test_nan_output_reloads_in_float32_once(tmp_path):
    class NanEngine(FakeEngine):
        def generate(self, params, save_dir):
            if self.plan and self.plan[0] == "nan":
                self.plan.pop(0)
                raise RuntimeError("Generation produced NaN or Inf latents (nan=48000)")
            return super().generate(params, save_dir)

    eng = NanEngine(tmp_path, ["nan", "ok", "nan"])
    res = CG.run_job(job_dict(n=2), tmp_path / "takes", eng)
    assert res[0]["status"] == "ok" and res[0]["fallbacks"] == ["NaN output -> reload in float32"]
    assert res[1]["status"] == "failed" and "NaN" in res[1]["error"]  # float32 rung used once only
    assert eng.recovered == ["float32"]
