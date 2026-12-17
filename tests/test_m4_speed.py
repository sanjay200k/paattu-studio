"""Milestone 4: persistent worker (server), batch, ETA. No GPU: fake engines and backends."""
import importlib.util
import json
import time
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config, server, timings
from paattu import generate as G
from paattu.cli import app
from tests.test_m1_fixes import BASE, FakeBackend, new_run, runs_root  # noqa: F401

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]


def load_generator():
    spec = importlib.util.spec_from_file_location("colab_generate_m4", ROOT / "notebooks" / "colab_generate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeEngine:
    def __init__(self, models, vram, dtype):
        self.model, self.dtype, self.max_vram_peak_gb, self.last_vram_peak_gb = models[0], dtype, 0.0, 1.5

    def generate(self, params, save_dir):
        save_dir.mkdir(parents=True, exist_ok=True)
        p = save_dir / f"raw_{params['seed']}.wav"
        p.write_bytes(b"wav")
        self.max_vram_peak_gb = 1.5
        return p

    def recover(self, kind):
        return False


def job(run="r1", n=2, model="acestep-v15-turbo"):
    return {"run": run, "caption": "c", "duration": 10, "bpm": 90, "model": model, "inference_steps": 8,
            "takes": [{"index": i, "seed": 100 + i, "lyrics": "[Instrumental]", "script": "none"} for i in range(1, n + 1)]}


def queue(root: Path, rid: str, j: dict, out: Path, only=None):
    (root / "queue").mkdir(parents=True, exist_ok=True)
    (root / "queue" / f"{rid}.json").write_text(json.dumps({"job": j, "out_dir": str(out), "only": only or []}),
                                                encoding="utf-8")


# ----------------------------------------------------------------------------- 23. worker loop
def test_serve_reuses_loaded_model(tmp_path):
    g = load_generator()
    root, loads = tmp_path / "server", []

    def make(models, vram, dtype):
        loads.append(models[0])
        return FakeEngine(models, vram, dtype)

    queue(root, "a1", job("r1"), tmp_path / "out1")
    queue(root, "a2", job("r2"), tmp_path / "out2")
    rc = g.serve(root, make, gpu="fake", vram=4.0, idle_minutes=0, sleep=lambda s: None, heartbeat=False,
                 max_requests=2)
    assert rc == 0 and loads == ["acestep-v15-turbo"]  # one load for two jobs
    d1 = json.loads((root / "done" / "a1.json").read_text(encoding="utf-8"))
    d2 = json.loads((root / "done" / "a2.json").read_text(encoding="utf-8"))
    assert d1["status"] == d2["status"] == "done" and d1["ok"] == 2
    assert d2["load_seconds"] == 0.0
    meta = json.loads((tmp_path / "out2" / "meta.json").read_text(encoding="utf-8"))
    assert meta["server"] is True and len(meta["takes"]) == 2 and meta["job_run"] == "r2"
    assert (tmp_path / "out1" / "take_02.wav").exists()
    assert "already loaded" in (root / "logs" / "a2.log").read_text(encoding="utf-8")
    st = json.loads((root / "server.json").read_text(encoding="utf-8"))
    assert st["state"] == "stopped" and st["served"] == 2
    assert not list((root / "running").iterdir())


def test_serve_reloads_when_model_differs(tmp_path):
    g = load_generator()
    root, loads = tmp_path / "server", []

    def make(models, vram, dtype):
        loads.append(models[0])
        return FakeEngine(models, vram, dtype)

    queue(root, "b1", job(model="acestep-v15-turbo"), tmp_path / "o1")
    (root / "queue" / "b1.json").touch()
    time.sleep(0.01)
    queue(root, "b2", job(model="acestep-v15-xl-turbo"), tmp_path / "o2")
    g.serve(root, make, vram=24.0, idle_minutes=0, sleep=lambda s: None, heartbeat=False, max_requests=2)
    assert loads == ["acestep-v15-turbo", "acestep-v15-xl-turbo"]


def test_serve_only_and_merge_keep_other_takes(tmp_path):
    g = load_generator()
    root, out = tmp_path / "server", tmp_path / "out"
    out.mkdir()
    (out / "take_01.wav").write_bytes(b"old")
    g.write_meta(out, job(), [{"index": 1, "file": "take_01.wav", "status": "ok", "seed": 101}])
    queue(root, "c1", job(), out, only=[2])
    g.serve(root, FakeEngine, idle_minutes=0, sleep=lambda s: None, heartbeat=False, max_requests=1)
    assert (out / "take_01.wav").read_bytes() == b"old" and (out / "take_02.wav").read_bytes() == b"wav"
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert [t["index"] for t in meta["takes"]] == [1, 2]


def test_serve_cancel_stops_between_takes(tmp_path):
    g = load_generator()
    root = tmp_path / "server"
    queue(root, "d1", job(n=3), tmp_path / "out")
    (root / "cancel").mkdir(parents=True)
    (root / "cancel" / "d1").write_text("x")
    g.serve(root, FakeEngine, idle_minutes=0, sleep=lambda s: None, heartbeat=False, max_requests=1)
    d = json.loads((root / "done" / "d1.json").read_text(encoding="utf-8"))
    assert d["status"] == "cancelled" and d["ok"] == 0 and not (root / "cancel" / "d1").exists()


def test_serve_stop_flag_and_idle_timeout(tmp_path):
    g = load_generator()
    root = tmp_path / "server"
    root.mkdir()
    t = [0.0]

    def clock():
        t[0] += 61.0
        return t[0]

    assert g.serve(root, FakeEngine, idle_minutes=1, clock=clock, sleep=lambda s: None, heartbeat=False) == 0
    assert json.loads((root / "server.json").read_text(encoding="utf-8"))["state"] == "stopped"

    calls = []

    def sleep(s):
        calls.append(s)
        (root / "stop").write_text("stop")

    assert g.serve(root, FakeEngine, idle_minutes=0, sleep=sleep, heartbeat=False) == 0
    assert calls and not (root / "stop").exists()


def test_serve_bad_request_does_not_kill_worker(tmp_path):
    g = load_generator()
    root = tmp_path / "server"
    (root / "queue").mkdir(parents=True)
    (root / "queue" / "e1.json").write_text("{not json")
    queue(root, "e2", {"run": "x"}, tmp_path / "o")  # invalid job: missing keys
    queue(root, "e3", job(), tmp_path / "o3")
    g.serve(root, FakeEngine, idle_minutes=0, sleep=lambda s: None, heartbeat=False, max_requests=2)
    assert json.loads((root / "done" / "e1.json").read_text())["status"] == "error"
    e2 = json.loads((root / "done" / "e2.json").read_text())
    assert e2["status"] == "error" and "missing keys" in e2["error"]
    assert json.loads((root / "done" / "e3.json").read_text())["status"] == "done"


def test_generator_cli_accepts_serve_without_job():
    g = load_generator()
    a = g.parse_args(["--serve", "x", "--idle-minutes", "0"])
    assert a.serve == Path("x") and a.idle_minutes == 0 and a.job is None


# ----------------------------------------------------------------------------- client
def copy_wav(src: Path, dst: Path) -> Path:
    dst.write_bytes(src.read_bytes())
    return dst


def write_status(root: Path, **kw):
    root.mkdir(parents=True, exist_ok=True)
    (root / "server.json").write_text(json.dumps({"pid": 123, "state": "idle", "model": "m", "heartbeat": time.time(),
                                                  "started_ts": time.time(), **kw}), encoding="utf-8")


def test_is_running_needs_fresh_heartbeat_and_live_pid(tmp_path):
    root = tmp_path / "s"
    write_status(root)
    assert server.is_running(root, alive=lambda pid: True)
    assert not server.is_running(root, alive=lambda pid: False)
    write_status(root, heartbeat=time.time() - 120)
    assert not server.is_running(root, alive=lambda pid: True)  # stale: hung or crashed
    write_status(root, state="stopped")
    assert not server.is_running(root, alive=lambda pid: True)
    assert not server.is_running(tmp_path / "nothing")


def test_pid_alive_for_this_process():
    import os

    assert server.pid_alive(os.getpid()) and not server.pid_alive(None)


def test_submit_and_wait_done_streams_log(tmp_path):
    root = tmp_path / "s"
    for d in ("queue", "logs", "done"):
        (root / d).mkdir(parents=True)
    rid = server.submit(job(), tmp_path / "out", root=root)
    req = json.loads((root / "queue" / f"{rid}.json").read_text(encoding="utf-8"))
    assert req["out_dir"] == str(tmp_path / "out") and req["job"]["run"] == "r1"
    (root / "logs" / f"{rid}.log").write_text("take 1/2 started\ntake 1/2 done in 5s\n", encoding="utf-8")
    (root / "done" / f"{rid}.json").write_text(json.dumps({"status": "done", "ok": 2}), encoding="utf-8")
    lines = []
    res = server.wait_done(rid, on_line=lines.append, root=root, poll=0.01, alive=lambda: True)
    assert res["ok"] == 2 and lines == ["take 1/2 started", "take 1/2 done in 5s"]


def test_wait_done_raises_when_worker_dies(tmp_path):
    root = tmp_path / "s"
    (root / "logs").mkdir(parents=True)
    with pytest.raises(server.ServerError):
        server.wait_done("x", root=root, poll=0.01, alive=lambda: False)


def test_cancel_drops_queued_request(tmp_path):
    root = tmp_path / "s"
    (root / "queue").mkdir(parents=True)
    rid = server.submit(job(), tmp_path, root=root)
    server.cancel(rid, root=root)
    assert not (root / "queue" / f"{rid}.json").exists() and (root / "cancel" / rid).exists()


def test_local_backend_uses_server_when_running(tmp_path, monkeypatch):
    out = tmp_path / "takes"
    b = G.LocalBackend(log=lambda s: None)
    monkeypatch.setattr(b, "available", lambda: (True, "ok"))
    monkeypatch.setattr(server, "is_running", lambda root=None: True)
    sent = {}

    def fake_submit(j, o, only=None, root=None):
        sent["job"], sent["out"] = j, o
        return "rid1"

    def fake_wait(rid, on_line=None, **kw):
        out.mkdir(parents=True, exist_ok=True)
        (out / "take_01.wav").write_bytes(b"x")
        (out / "meta.json").write_text(json.dumps({"generated": "2999", "server": True, "load_seconds": 0,
                                                   "takes": [{"index": 1, "file": "take_01.wav", "status": "ok"}]}))
        on_line("take 1/1 done in 100s")
        return {"status": "done", "ok": 1}

    monkeypatch.setattr(server, "submit", fake_submit)
    monkeypatch.setattr(server, "wait_done", fake_wait)
    monkeypatch.setattr(G, "to_wav", copy_wav)
    monkeypatch.setattr(b, "_generate_subprocess", lambda *a: pytest.fail("subprocess used"))
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path / "cache")
    j = job(n=1)
    files = b.generate(j, out)
    assert [f.name for f in files] == ["take_01.wav"] and sent["out"] == out
    assert j["generation"]["server"] is True
    assert "take 1/1 done" in (tmp_path / "local_generate.log").read_text(encoding="utf-8")


def test_local_backend_falls_back_to_subprocess(tmp_path, monkeypatch):
    b = G.LocalBackend(log=lambda s: None)
    monkeypatch.setattr(b, "available", lambda: (True, "ok"))
    monkeypatch.setattr(server, "is_running", lambda root=None: False)
    used = []

    def fake_sub(j, out, lf):
        used.append(1)
        out.mkdir(parents=True, exist_ok=True)
        (out / "take_01.wav").write_bytes(b"x")
        (out / "meta.json").write_text(json.dumps({"generated": "2999", "takes": [
            {"index": 1, "file": "take_01.wav", "status": "ok"}]}))
        return 0, []

    monkeypatch.setattr(b, "_generate_subprocess", fake_sub)
    monkeypatch.setattr(G, "to_wav", copy_wav)
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path / "cache")
    b.generate(job(n=1), tmp_path / "takes")
    assert used == [1]


def test_server_status_command_when_not_started(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path)
    r = runner.invoke(app, ["server", "status"])
    assert r.exit_code == 0 and "not started" in r.output
    r = runner.invoke(app, ["server", "stop"])
    assert r.exit_code == 0 and "not running" in r.output


def test_server_command_line(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path)
    cmd = server.serve_command(tmp_path / "server", 30)
    assert "--serve" in cmd and cmd[cmd.index("--idle-minutes") + 1] == "30"
    assert cmd[1].endswith("colab_generate.py")


# ----------------------------------------------------------------------------- 25. ETA
def test_record_meta_and_estimate(tmp_path):
    p = tmp_path / "timings.json"
    meta = {"gpu": "GTX", "generated": "t", "load_seconds": 400.0, "takes": [
        {"index": 1, "model": "m", "steps": 8, "duration": 60.0, "seconds": 600.0},
        {"index": 2, "model": "m", "steps": 8, "duration": 60.0, "seconds": 360.0}]}
    assert timings.record_meta(meta, path=p) == 3
    assert timings.record_meta({"gpu": "GTX", "load_seconds": 0, "takes": [
        {"index": 1, "model": "m", "steps": 8, "duration": 30.0, "seconds": 135.0}]}, path=p) == 1
    recs = timings.load(p)
    est = timings.estimate(2, 60.0, "m", 8, records=recs)
    # similar-length takes (60 s) are used as they are: median(600, 360) = 480; load 400
    assert est["per_take"] == pytest.approx(480.0) and est["load"] == 400.0 and est["total"] == pytest.approx(1360.0)
    assert est["history"] == 2
    warm = timings.estimate(2, 60.0, "m", 8, with_load=False, records=recs)
    assert warm["total"] == pytest.approx(960.0)
    text = timings.eta_text(est)
    assert text.startswith("ETA ~ 23 min (load 7 + 2 x 8.0 min, from 2 past takes")
    assert "already loaded" in timings.eta_text(warm, server_warm=True)
    # no take of a similar length: scale seconds-per-second-of-music: median(10, 6, 4.5) = 6 -> 120 s takes
    short = timings.estimate(1, 20.0, "m", 8, with_load=False, records=recs)
    assert short["per_take"] == pytest.approx(120.0) and short["history"] == 3
    assert timings.estimate(1, 60.0, "other", 8, records=recs) is None
    assert "no timing history" in timings.eta_text(None)


def test_record_meta_only_counts_takes_made_now(tmp_path):
    p = tmp_path / "t.json"
    meta = {"load_seconds": 0, "takes": [{"index": 1, "model": "m", "steps": 8, "duration": 60.0, "seconds": 600.0},
                                         {"index": 2, "model": "m", "steps": 8, "duration": 60.0, "seconds": 300.0}]}
    assert timings.record_meta(meta, only={2}, path=p) == 1
    assert timings.load(p)[0]["seconds"] == 300.0


def test_generate_prints_eta_for_local(runs_root, monkeypatch, tmp_path):
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    fb = FakeBackend()
    fb.name = "local"
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path / "cache")
    monkeypatch.setattr(G, "run_generation", lambda run, job, b: b.generate(job, run.takes_dir))
    r = runner.invoke(app, ["generate", run.name, "--takes", "1", "--override-qa"], env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert "ETA: no timing history" in r.output


# ----------------------------------------------------------------------------- 24. batch
def write_brief(path: Path, **kw):
    import yaml

    path.write_text(yaml.safe_dump({**BASE, **kw}, allow_unicode=True), encoding="utf-8")
    return path


def test_expand_inputs_globs(tmp_path):
    from paattu.cli_speed import expand_inputs

    for n in ("a", "b"):
        write_brief(tmp_path / f"{n}.yaml")
    got = expand_inputs([str(tmp_path / "*.yaml"), "123731"])
    assert [Path(g).name for g in got[:2]] == ["a.yaml", "b.yaml"] and got[2] == "123731"


def test_batch_lyrics_first_then_generation_then_scores(runs_root, monkeypatch, tmp_path):
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    write_brief(briefs / "one.yaml", recipient_name="Priya")
    write_brief(briefs / "two.yaml", recipient_name="Kavin")
    (briefs / "bad.yaml").write_text("preset: nope\n", encoding="utf-8")
    order = []

    def fake_lyrics(run, b, backend="auto"):
        order.append(("lyrics", b.recipient_name))
        run.lyrics_ta.write_text(f"[verse]\nகாலை\n[chorus]\n{b.recipient_name} {b.recipient_name}\n", encoding="utf-8")
        run.mark_stage("lyrics")

    fb = FakeBackend()
    gen_calls = []

    def fake_generate(path, takes=4, backend="auto", seed=None, **kw):
        r = cp.open_run(path)
        order.append(("generate", r.brief().recipient_name))
        gen_calls.append(kw)
        if r.brief().recipient_name == "Kavin":
            raise RuntimeError("GPU fell over")
        r.takes_dir.mkdir(exist_ok=True)
        (r.takes_dir / "take_01.wav").write_bytes(b"x")
        r.mark_stage("generate")
        return r

    def fake_score(path):
        r = cp.open_run(path)
        order.append(("score", r.brief().recipient_name))
        rows = [{"take": "take_01", "total": 80.0, "recall": 0.6, "recall_lenient": 0.72, "name_heard": True,
                 "max_inner_silence": 0.0}]
        r.set_flag("verdict", {"stage": "pre-master", "pass": False, "lenient_would_pass": True})
        return r, rows

    monkeypatch.setattr(cp, "write_lyrics_into", fake_lyrics)
    monkeypatch.setattr(cp, "do_generate", fake_generate)
    monkeypatch.setattr(cp, "do_score", fake_score)
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    r = runner.invoke(app, ["batch", str(briefs / "*.yaml"), "--takes", "2", "--yes", "--override-qa", "--clarity",
                            "--bpm", "100"], env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    kinds = [k for k, _ in order]
    assert kinds.index("generate") > max(i for i, k in enumerate(kinds) if k == "lyrics")  # all lyrics first
    assert ("score", "Priya") in order and ("score", "Kavin") not in order  # failure did not stop the batch
    assert gen_calls[0]["clarity"] is True and gen_calls[0]["bpm"] == 100
    assert "skip" in r.output and "bad.yaml" in r.output
    assert "generation failed: GPU fell over" in r.output
    assert "(lenient: pass)" in r.output and "listen" in r.output


def test_batch_starts_and_stops_server_for_local(runs_root, monkeypatch, tmp_path):
    briefs = tmp_path / "b"
    briefs.mkdir()
    write_brief(briefs / "one.yaml")
    fb = FakeBackend()
    fb.name = "local"
    events = []
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    monkeypatch.setattr(server, "is_running", lambda root=None: False)
    monkeypatch.setattr(server, "is_idle", lambda root=None: False)
    monkeypatch.setattr(server, "start", lambda **kw: events.append("start"))
    monkeypatch.setattr(server, "stop", lambda **kw: events.append("stop") or True)
    monkeypatch.setattr(config, "model_cache", lambda: tmp_path / "cache")

    def fake_lyrics(run, b, backend="auto"):
        run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
        run.mark_stage("lyrics")

    monkeypatch.setattr(cp, "write_lyrics_into", fake_lyrics)
    monkeypatch.setattr(cp, "do_generate", lambda *a, **k: events.append("generate"))
    monkeypatch.setattr(cp, "do_score", lambda p: (_ for _ in ()).throw(typer.Exit(1)))
    r = runner.invoke(app, ["batch", str(briefs / "one.yaml"), "--yes", "--override-qa"], env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert events == ["start", "generate", "stop"]
