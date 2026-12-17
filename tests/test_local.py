"""Local GPU backend (separate ACE-Step venv run as a subprocess). No GPU needed."""
import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from paattu import config
from paattu import generate as G
from paattu.brief import Brief
from paattu.cli import app
from paattu.report import write_report
from paattu.runs import create_run
from tests.conftest import needs_ffmpeg

runner = CliRunner()


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "model_cache"
    monkeypatch.setenv("PAATTU_MODEL_CACHE", str(c))
    return c


def test_default_backend_is_local(monkeypatch):
    monkeypatch.delenv("MUSIC_BACKEND", raising=False)
    assert config.music_backend() == "local"
    monkeypatch.setenv("MUSIC_BACKEND", "hf_space")
    assert G.get_backend("auto").name == "hf_space"
    assert G.get_backend("colab").name == "colab"  # optional flags still work


def test_local_not_ready_suggests_optional_backends(monkeypatch, tmp_path):
    monkeypatch.delenv("MUSIC_BACKEND", raising=False)
    monkeypatch.setenv("ACESTEP_VENV", str(tmp_path / "nope"))
    with pytest.raises(G.GenerationError, match="--backend hf_space.*--backend colab"):
        G.get_backend("auto")


def test_paths_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("ACESTEP_VENV", str(tmp_path / "v"))
    monkeypatch.setenv("ACESTEP_ROOT", str(tmp_path / "r"))
    assert config.acestep_python().parent.parent == tmp_path / "v"
    assert config.acestep_root() == tmp_path / "r"
    monkeypatch.delenv("ACESTEP_VENV")
    assert config.acestep_python().parent.parent == config.WORKSPACE / "acestep-venv"


def test_local_env_keeps_all_caches_in_model_cache(cache):
    env = G.local_env()
    for k in ("HF_HOME", "HF_HUB_CACHE", "ACESTEP_CHECKPOINTS_DIR", "TMP", "TEMP", "ACESTEP_TMPDIR",
              "TORCH_HOME", "TRITON_CACHE_DIR", "PIP_CACHE_DIR", "UV_CACHE_DIR"):
        assert Path(env[k]).is_relative_to(cache), k
    assert env["PYTHONIOENCODING"] == "utf-8"


def test_local_command(cache):
    cmd = G.local_command(Path("job.json"), Path("takes"), model="acestep-v15-turbo", steps=6)
    assert cmd[0] == str(config.acestep_python()) and cmd[1] == str(config.GENERATOR_SCRIPT)
    assert cmd[cmd.index("--zip") + 1] == ""
    assert cmd[cmd.index("--cache") + 1] == str(cache)
    assert cmd[-4:] == ["--model", "acestep-v15-turbo", "--steps", "6"]


def test_model_cached(cache):
    assert not G.model_cached()
    for p in ("acestep-v15-turbo", "vae", "Qwen3-Embedding-0.6B", "acestep-5Hz-lm-1.7B"):
        (cache / "checkpoints" / p).mkdir(parents=True)
        (cache / "checkpoints" / p / "model.safetensors").write_bytes(b"x")
    assert G.model_cached()


def test_build_job_default_local_model_is_2b_turbo():
    assert G.DEFAULT_MODEL["local"] == "acestep-v15-turbo"


FAKE_GENERATOR = r'''
import json, shutil, sys, wave
from pathlib import Path
args = sys.argv[1:]
job = json.loads(Path(args[0]).read_text(encoding="utf-8"))
out = Path(args[args.index("--out") + 1]); out.mkdir(parents=True, exist_ok=True)
print("job fake", flush=True); print("noise line from acestep", flush=True)
takes, failed = [], []
for t in job["takes"]:
    if t["index"] == 2:
        failed.append({"index": 2, "seed": t["seed"], "status": "failed", "error": "RuntimeError: CUDA out of memory",
                       "fallbacks": ["inference steps 8 -> 4", "duration 60 s -> 45 s (song 60 s)"]})
        print("take 2/2 FAILED", flush=True); continue
    with wave.open(str(out / f"take_{t['index']:02d}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(b"\0\0" * 4410)
    takes.append({"index": t["index"], "seed": t["seed"], "file": f"take_{t['index']:02d}.wav", "status": "ok",
                  "model": "acestep-v15-turbo", "steps": 8, "duration": 60.0, "seconds": 95.0,
                  "vram_peak_gb": 3.7, "fallbacks": []})
    print(f"take 1/2 done in 95s, VRAM peak 3.7 GB -> take_{t['index']:02d}.wav", flush=True)
(out / "meta.json").write_text(json.dumps({"job_run": job["run"], "base_seed": job["base_seed"], "gpu": "GTX 1650",
    "vram_gb": 4.3, "vram_peak_gb": 3.7, "total_seconds": 200, "takes": takes, "failed": failed}))
'''


@pytest.fixture
def fake_local(tmp_path, monkeypatch, cache):
    script = tmp_path / "fake_gen.py"
    script.write_text(FAKE_GENERATOR, encoding="utf-8")
    venv = tmp_path / "venv"
    monkeypatch.setenv("ACESTEP_VENV", str(venv))
    monkeypatch.setattr(config, "acestep_python", lambda: Path(sys.executable))
    monkeypatch.setattr(config, "GENERATOR_SCRIPT", script)
    root = tmp_path / "ace"
    (root / "acestep").mkdir(parents=True)
    monkeypatch.setenv("ACESTEP_ROOT", str(root))
    monkeypatch.setattr(config, "detect_gpu", lambda: config.GPUInfo(name="GTX 1650", vram_mb=4096))
    return script


@needs_ffmpeg
def test_local_backend_runs_subprocess_and_reports(tmp_path, fake_local, monkeypatch):
    root = tmp_path / "runs"
    root.mkdir()
    monkeypatch.setattr(config, "RUNS_DIR", root)
    brief = Brief(recipient_name="Priya", occasion="b", relationship="f", memories=["a", "b", "c"], preset="birthday")
    run = create_run(brief, root=root)
    job = G.build_job(run, brief, 2, 100, "local", "[verse]\nபிரியா", "[verse]\nPriya", model="acestep-v15-turbo")
    lines = []
    b = G.LocalBackend(log=lines.append)
    files = G.run_generation(run, job, b)
    assert [f.name for f in files] == ["take_01.wav"]
    assert any("VRAM peak 3.7 GB" in l for l in lines) and not any("noise line" in l for l in lines)
    assert "noise line" in (run.path / "local_generate.log").read_text(encoding="utf-8")
    saved = json.loads(run.job_file.read_text(encoding="utf-8"))
    assert saved["generation"]["vram_peak_gb"] == 3.7 and "take_02" in saved["generation"]["fallbacks"]
    text = write_report(run, [{"take": "take_01", "total": 50.0}])
    assert "## Generation" in text and "VRAM peak 3.7 GB" in text
    assert "OOM fallback: inference steps 8 -> 4" in text and "take_02: **FAILED**" in text


def test_local_backend_no_takes_raises_with_log_tail(tmp_path, fake_local, monkeypatch):
    fake_local.write_text("import sys; print('ERROR: no CUDA GPU'); sys.exit(2)", encoding="utf-8")
    brief = Brief(title="t", preset="reel_background")
    run = create_run(brief, root=tmp_path)
    job = G.build_job(run, brief, 1, 1, "local")
    with pytest.raises(G.GenerationError, match="(?s)no takes.*ERROR: no CUDA GPU"):
        G.LocalBackend(log=lambda s: None).generate(job, run.takes_dir)


def test_doctor_shows_local_rows():
    r = runner.invoke(app, ["doctor"], env={"COLUMNS": "220"})
    assert r.exit_code == 0
    for s in ("MUSIC_BACKEND", "ACE-Step venv", "model cache path", "model cached"):
        assert s in r.output


def test_doctor_probe_rows(monkeypatch, tmp_path):
    py = tmp_path / "python.exe"
    py.write_text("")
    monkeypatch.setattr(config, "acestep_python", lambda: py)
    r = runner.invoke(app, ["doctor"], env={"COLUMNS": "220"})
    assert "torch CUDA (ACE-Step venv)" in r.output and "GTX 1650" in r.output and "ACE-Step import" in r.output


def test_help_lists_local_test():
    assert "local-test" in runner.invoke(app, ["--help"]).output
