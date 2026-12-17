import zipfile

import yaml

from paattu import config, generate as G
from paattu.brief import Brief, load_brief
from paattu.runs import create_run
from tests.conftest import TAMIL_OK, TANGLISH_OK, make_wav, needs_ffmpeg


def _brief(**kw):
    return load_brief(config.BRIEFS_DIR / "example_birthday.yaml").model_copy(update=kw)


def test_to_model_tags():
    out = G.to_model_tags("[intro]\n[verse]\nline one\n[inst]\n[chorus]\nhey")
    assert out.splitlines()[0] == "[Intro]"
    assert "[Instrumental]" in out and "[Chorus]" in out
    assert "\n\n[Verse]" in out


def test_build_job_seeds_and_scripts(tmp_path):
    b = _brief(language="both")
    run = create_run(b, root=tmp_path)
    job = G.build_job(run, b, n_takes=4, base_seed=100, tamil=TAMIL_OK, tanglish=TANGLISH_OK)
    assert [t["seed"] for t in job["takes"]] == [100, 101, 102, 103]
    assert [t["script"] for t in job["takes"]] == ["tamil", "tanglish", "tamil", "tanglish"]
    assert job["vocal_language"] == "ta" and job["duration"] == 60 and job["bpm"] == 110
    assert "female" in job["caption"] and "[Chorus]" in job["takes"][0]["lyrics"]


def test_build_job_instrumental(tmp_path):
    b = Brief(preset="reel_background", title="bg")
    job = G.build_job(create_run(b, root=tmp_path), b, n_takes=2, base_seed=1)
    assert all(t["lyrics"] == "[Instrumental]" for t in job["takes"])
    assert "no vocals" in job["caption"] and job["instrumental"]


def test_caption_deduplicates():
    cap = G.caption_for(Brief(preset="reel_background", title="x"))
    tags = [t.strip().lower() for t in cap.split(",")]
    assert len(tags) == len(set(tags))


def test_space_kwargs_follow_map(tmp_path):
    b = _brief(language="tamil")
    job = G.build_job(create_run(b, root=tmp_path), b, n_takes=1, base_seed=42, tamil=TAMIL_OK, tanglish=TANGLISH_OK,
                      model="acestep-v15-xl-turbo")
    mapping = yaml.safe_load(G.SPACE_MAP.read_text(encoding="utf-8"))
    kw = G.HFSpaceBackend.build_kwargs(job, job["takes"][0], mapping)
    a = mapping["args"]
    assert kw[a["seed"]] == "42"
    assert kw[a["lyrics"]].startswith("[Intro]")
    assert kw[a["vocal_language"]] == "ta"
    assert kw["selected_model"] == "acestep-v15-xl-turbo"
    assert kw["param_12"] is False   # random seed off


def test_backend_selection():
    assert G.get_backend("colab").name == "colab"
    st = G.backend_status()
    assert set(st) == {"hf_space", "local", "colab"}


@needs_ffmpeg
def test_import_takes(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for i in (1, 2):
        make_wav(src / f"take_{i:02d}.wav", "", [f"sine=f={300 * i}:d=1:sample_rate=48000"])
    z = tmp_path / "takes.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in src.iterdir():
            zf.write(f, f"takes/{f.name}")
    out = G.import_takes(z, tmp_path / "run_takes")
    assert [p.name for p in out] == ["take_01.wav", "take_02.wav"]
