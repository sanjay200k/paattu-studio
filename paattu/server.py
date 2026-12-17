"""Client for the persistent ACE-Step worker (`python -m paattu server start|stop|status`).

The worker is notebooks/colab_generate.py --serve, run with the separate ACE-Step venv. It keeps
the model loaded between jobs, so only the first job pays the ~7 minute model load. Folder queue
under <model cache>/server/:

  server.json        pid, state (starting|loading|idle|busy|stopped), model, heartbeat (unix time)
  queue/<id>.json    request: {"job": {...}, "out_dir": "...", "only": [..]}
  running/<id>.json  the request being generated
  done/<id>.json     result: {"status": "done"|"cancelled"|"error", "ok": n, "failed": n, ...}
  logs/<id>.log      the generator's log for that request
  stop, cancel/<id>  flag files
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Callable

from . import config

HEARTBEAT_MAX_AGE_S = 30.0  # the worker beats every 5 s; older than this = dead or hung
LIVE_STATES = ("starting", "loading", "idle", "busy")


class ServerError(RuntimeError):
    pass


def server_dir() -> Path:
    return config.model_cache() / "server"


def read_status(root: Path | None = None, tries: int = 3) -> dict:
    p = (root or server_dir()) / "server.json"
    for i in range(tries):
        if not p.exists():
            return {}
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):  # caught mid-write: try again
            if i < tries - 1:
                time.sleep(0.05)
    return {}


def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415

        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)  # signal 0 only checks; never used on Windows (it would kill)
    except OSError:
        return False
    return True


def heartbeat_age(status: dict, now: float | None = None) -> float | None:
    hb = status.get("heartbeat")
    return None if hb is None else (now if now is not None else time.time()) - float(hb)


def is_running(root: Path | None = None, now: float | None = None, alive=pid_alive) -> bool:
    """Worker process exists, says it is live, and its heartbeat is fresh."""
    st = read_status(root)
    if st.get("state") not in LIVE_STATES or not alive(st.get("pid")):
        return False
    age = heartbeat_age(st, now)
    return age is not None and age < HEARTBEAT_MAX_AGE_S


def is_idle(root: Path | None = None) -> bool:
    """Running with a model already loaded: the next job skips the load time."""
    st = read_status(root)
    return is_running(root) and st.get("state") in ("idle", "busy") and bool(st.get("model"))


def serve_command(root: Path, idle_minutes: float) -> list[str]:
    return [str(config.acestep_python()), str(config.GENERATOR_SCRIPT), "--serve", str(root),
            "--cache", str(config.model_cache()), "--project-root", str(config.acestep_root()),
            "--idle-minutes", f"{idle_minutes:g}"]


def start(idle_minutes: float = 120.0, wait: bool = False, timeout: float = 1800.0,
          on_line: Callable[[str], None] | None = None) -> dict:
    """Start the worker in the background (survives this terminal). wait=True: block until the
    model is loaded (first start: ~7 minutes)."""
    from .generate import local_env  # noqa: PLC0415

    root = server_dir()
    if is_running(root):
        return read_status(root)
    for d in ("queue", "running", "done", "logs", "cancel"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "stop").unlink(missing_ok=True)
    (root / "server.json").unlink(missing_ok=True)
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    log = open(root / "server.log", "w", encoding="utf-8")  # noqa: SIM115 - handed to the child
    p = subprocess.Popen(serve_command(root, idle_minutes), stdout=log, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, env=local_env(), cwd=str(config.model_cache()),
                         creationflags=flags, close_fds=True)
    log.close()
    (root / "launcher.pid").write_text(str(p.pid), encoding="utf-8")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 60:  # the worker writes server.json within seconds
        if read_status(root).get("state") or p.poll() is not None:
            break
        time.sleep(0.5)
    if p.poll() is not None and not is_running(root):
        raise ServerError(f"the worker exited at once (code {p.returncode}); see {root / 'server.log'}")
    if wait:
        warm_up(root, timeout, on_line)
    return read_status(root)


def warm_up(root: Path, timeout: float, on_line: Callable[[str], None] | None = None) -> None:
    """Load the model now with a 10 s instrumental job, so the first real job starts at once."""
    job = {"version": 1, "run": "server-warmup", "caption": "instrumental, calm piano, no vocals",
           "instrumental": True, "vocal_language": "unknown", "duration": 10, "bpm": 90, "keyscale": "",
           "timesignature": "4", "inference_steps": 4, "guidance_scale": 7.0, "shift": 3.0, "thinking": False,
           "model": "acestep-v15-turbo", "base_seed": 1,
           "takes": [{"index": 1, "seed": 1, "lyrics": "[Instrumental]", "script": "none"}]}
    rid = submit(job, root / "warmup", root=root)
    res = wait_done(rid, on_line=on_line, root=root, timeout=timeout)
    if res.get("status") != "done":
        raise ServerError(f"warm-up failed: {res.get('error') or res.get('status')}; see {root / 'server.log'}")


def stop(force: bool = False, timeout: float = 60.0) -> bool:
    """Ask the worker to stop after the current take; force=True kills it. True if it stopped."""
    root = server_dir()
    st = read_status(root)
    if not st or not pid_alive(st.get("pid")):
        return True
    if not force:
        (root / "stop").write_text("stop", encoding="utf-8")
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if not pid_alive(st.get("pid")):
                return True
            time.sleep(0.5)
        return False
    pids = [st.get("pid")]
    try:
        pids.append(int((root / "launcher.pid").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    for pid in [p for p in pids if p]:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            try:
                os.kill(pid, 9)
            except OSError:
                pass
    data = read_status(root) | {"state": "stopped"}
    (root / "server.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    return True


def submit(job: dict, out_dir: Path, only: list[int] | None = None, root: Path | None = None) -> str:
    root = root or server_dir()
    rid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    req = {"id": rid, "job": job, "out_dir": str(out_dir), "only": list(only or job.get("only") or [])}
    tmp = root / "queue" / f"{rid}.tmp"
    tmp.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
    tmp.replace(root / "queue" / f"{rid}.json")
    return rid


def cancel(rid: str, root: Path | None = None) -> None:
    root = root or server_dir()
    (root / "cancel").mkdir(parents=True, exist_ok=True)
    (root / "cancel" / rid).write_text("cancel", encoding="utf-8")
    (root / "queue" / f"{rid}.json").unlink(missing_ok=True)  # not started yet: just drop it


def wait_done(rid: str, on_line: Callable[[str], None] | None = None, root: Path | None = None,
              poll: float = 1.0, timeout: float | None = None, alive: Callable[[], bool] | None = None) -> dict:
    """Follow logs/<id>.log (each new line -> on_line) until done/<id>.json appears."""
    root = root or server_dir()
    alive = alive or (lambda: is_running(root))
    log_p, done_p = root / "logs" / f"{rid}.log", root / "done" / f"{rid}.json"
    pos, t0, dead_since = 0, time.monotonic(), None
    while True:
        if log_p.exists():
            with open(log_p, encoding="utf-8", errors="replace") as f:
                f.seek(pos)
                chunk = f.read()
                pos = f.tell()
            for line in chunk.splitlines():
                if on_line:
                    on_line(line)
        if done_p.exists():
            try:
                return json.loads(done_p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass  # being written
        if not alive():
            dead_since = dead_since or time.monotonic()
            if time.monotonic() - dead_since > 3 * poll + 2:
                raise ServerError(f"the worker stopped before finishing request {rid}; see {root / 'server.log'}")
        else:
            dead_since = None
        if timeout and time.monotonic() - t0 > timeout:
            raise ServerError(f"request {rid} timed out after {timeout:.0f} s")
        time.sleep(poll)


def describe(root: Path | None = None) -> list[str]:
    """Human status lines for `server status`."""
    root = root or server_dir()
    st = read_status(root)
    if not st:
        return ["server: not started (python -m paattu server start)"]
    running = is_running(root)
    age = heartbeat_age(st)
    state = st.get("state", "?") if running else ("stopped" if st.get("state") == "stopped" else "not running (stale)")
    out = [f"server: {state}" + (f" (pid {st.get('pid')})" if running else "")]
    if running:
        up = time.time() - float(st.get("started_ts") or time.time())
        out.append(f"model: {st.get('model') or '(loading)'} | dtype {st.get('dtype')} | GPU {st.get('gpu')}")
        out.append(f"up {up / 60:.0f} min | heartbeat {age:.0f} s ago | jobs served {st.get('served', 0)}"
                   + (f" | working on {st['current']}" if st.get("current") else ""))
        q = sorted(p.stem for p in (root / "queue").glob("*.json"))
        out.append(f"queue: {len(q)} waiting" + (f" ({', '.join(q[:5])})" if q else ""))
        if st.get("idle_minutes"):
            out.append(f"stops by itself after {st['idle_minutes']:g} idle minutes")
    out.append(f"log: {root / 'server.log'}")
    return out
