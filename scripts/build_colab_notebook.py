"""Regenerate notebooks/acestep_colab.ipynb (run: python scripts/build_colab_notebook.py).

The generation logic lives in notebooks/colab_generate.py. The notebook downloads it from GitHub
and falls back to an embedded copy (a %%writefile cell) that this script fills in from the file,
so the two never drift apart (tests/test_colab.py checks it).
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
NB_PATH = ROOT / "notebooks" / "acestep_colab.ipynb"
SCRIPT_PATH = ROOT / "notebooks" / "colab_generate.py"
GITHUB_REPO = "sanjay200k/paattu-studio"
GITHUB_BRANCHES = ("main", "rebuild-v0.1")  # tried in this order, then the embedded copy
EMBEDDED_PATH = "/content/colab_generate_embedded.py"

# Section titles, in order (tests check these)
TITLES = [
    "1. Check GPU",
    "2. Optional: keep model weights on Google Drive",
    "3. Setup: Python 3.11 venv + ACE-Step 1.5 + CUDA torch",
    "4. Upload job.json",
    "5. Get the generator script",
    "6. Generate the takes",
    "7. Download takes.zip",
    "8. Optional: preview the takes here",
]

INTRO = f"""# paattu-studio: ACE-Step 1.5 takes on Colab (free T4)

1. **Runtime > Change runtime type > T4 GPU**, then **Runtime > Run all**.
2. Cell 4 asks for `job.json`: pick `runs\\<RUN>\\job.json` from your PC
   (written by `python -m paattu resume RUN --backend colab`).
3. Cell 7 downloads `takes.zip`. Then on your PC:
   `python -m paattu resume RUN --import takes.zip` (it also finds it in Downloads).

Colab runs Python 3.13, but ACE-Step needs 3.11 or 3.12. So the setup cell builds a Python 3.11
venv with `uv` in `/content/acevenv`. The first run downloads about 10 to 20 GB of model
weights. Cell 2 can keep them on Google Drive so the next session skips that download.

Free Colab limits: sessions stop after about 90 min idle or 12 h total, and the daily GPU
quota varies. If you get "cannot connect to GPU", try again later. ACE-Step 1.5 is MIT
licensed, and its outputs may be used commercially.
Source: https://github.com/{GITHUB_REPO} (branch `{GITHUB_BRANCHES[0]}`)"""

CHECK = """import subprocess, sys, shutil
print('Kernel Python', sys.version.split()[0])
if not shutil.which('nvidia-smi') or subprocess.run(['nvidia-smi'], capture_output=True).returncode != 0:
    raise SystemExit('No GPU! Runtime > Change runtime type > T4 GPU, then Runtime > Run all.')
out = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv,noheader'],
                     capture_output=True, text=True).stdout.strip()
print('GPU:', out)
print(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout.splitlines()[2])  # CUDA version line"""

DRIVE = """USE_DRIVE = False  # set True to keep the ~10-20 GB of model weights in Google Drive (asks for permission)

CACHE = '/content/hf_cache'
if USE_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
    CACHE = '/content/drive/MyDrive/paattu_cache'
import os
os.makedirs(CACHE, exist_ok=True)
open('/content/paattu_cache_dir.txt', 'w').write(CACHE)
print('Model cache:', CACHE)"""

SETUP = """import os, re, subprocess, sys, shutil
VENV, REPO = '/content/acevenv', '/content/ACE-Step-1.5'
VPY = f'{VENV}/bin/python'
TORCH = {'torch': '2.10.0', 'torchvision': '0.25.0', 'torchaudio': '2.10.0'}  # ACE-Step 1.5 pins these

def sh(cmd):
    print('$', cmd, flush=True)
    return subprocess.run(cmd, shell=True).returncode == 0

def works(py):
    r = subprocess.run([py, '-c', 'import torch, acestep; print(torch.__version__, torch.cuda.is_available())'],
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip().endswith('True')

# torch build that matches the Colab driver (driver CUDA version from nvidia-smi)
smi = subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout
m = re.search(r'CUDA Version:\\s*(\\d+)\\.(\\d+)', smi)
cuda = (int(m.group(1)), int(m.group(2))) if m else (12, 8)
tag = 'cu128' if cuda >= (12, 8) else 'cu126'
if cuda < (12, 6):
    print(f'WARNING: driver CUDA {cuda} is older than 12.6; trying cu126 anyway')
print(f'driver CUDA {cuda[0]}.{cuda[1]} -> torch index {tag}')

if not os.path.exists(f'{REPO}/pyproject.toml'):
    sh(f'git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git {REPO}')

PY = VPY
if os.path.exists(VPY) and works(VPY):
    print('venv already set up, skipping install')
else:
    ok = shutil.which('uv') or sh('pip install -q uv')
    ok = ok and (os.path.exists(VPY) or sh(f'uv venv -p 3.11 {VENV}'))
    pins = ' '.join(f'{k}=={v}' for k, v in TORCH.items())
    ok = ok and sh(f'uv pip install --python {VPY} {pins} --index-url https://download.pytorch.org/whl/{tag}')
    # ACE-Step pins torch==2.10.0+cu128; override to plain 2.10.0 so the build installed above is kept
    open('/content/torch_overrides.txt', 'w').write('\\n'.join(f'{k}=={v}' for k, v in TORCH.items()))
    ok = ok and sh(f'cd {REPO} && uv pip install --python {VPY} --no-sources '
                   f'--override /content/torch_overrides.txt -e .')
    if not (ok and works(VPY)):
        print('\\nuv route failed -> fallback: install into the Colab kernel Python (ignoring the version pin)')
        sh(f'cd {REPO} && pip install -q -e . --ignore-requires-python')
        PY = sys.executable
        if not works(PY):
            raise SystemExit('ACE-Step install failed (see the log above). Runtime > Restart session, then run all.')

open('/content/paattu_python.txt', 'w').write(PY)
r = subprocess.run([PY, '-c', 'import sys, torch, acestep; print("ACE-Step OK | python", sys.version.split()[0], '
                    '"| torch", torch.__version__, "| cuda", torch.cuda.is_available())'],
                   capture_output=True, text=True)
print(r.stdout or r.stderr)
if r.returncode != 0:
    raise SystemExit('ACE-Step import failed')"""

UPLOAD = """import json, os
from google.colab import files
up = files.upload()  # pick runs\\<RUN>\\job.json  (Cancel = reuse the one uploaded earlier)
if up:
    open('/content/job.json', 'wb').write(next(iter(up.values())))
elif not os.path.exists('/content/job.json'):
    raise SystemExit('No job.json uploaded. Run this cell again and pick runs\\\\<RUN>\\\\job.json')
job = json.load(open('/content/job.json', encoding='utf-8'))
print('run:     ', job['run'])
print('takes:   ', len(job['takes']), '| seeds', [t['seed'] for t in job['takes']])
print('duration:', job['duration'], 's | bpm', job['bpm'], '| model', job.get('model'))
print('caption: ', job['caption'])"""

EMBED_HEADER = f"%%writefile {EMBEDDED_PATH}\n"

FETCH = f"""import shutil, urllib.request
BRANCHES = {list(GITHUB_BRANCHES)!r}  # first one that answers wins; else the embedded copy below
SCRIPT = '/content/colab_generate.py'
for branch in BRANCHES:
    URL = f'https://raw.githubusercontent.com/{GITHUB_REPO}/{{branch}}/notebooks/colab_generate.py'
    try:
        code = urllib.request.urlopen(URL, timeout=20).read().decode('utf-8')
        if 'def run_job' not in code:
            raise ValueError('unexpected content')
        open(SCRIPT, 'w').write(code)
        print('using colab_generate.py from GitHub branch', branch, ':', URL)
        break
    except Exception as e:
        print(f'GitHub branch {{branch}} failed ({{e}})')
else:
    shutil.copy('{EMBEDDED_PATH}', SCRIPT)
    print('using the copy embedded in this notebook')"""

GENERATE = """import os, subprocess
PY = open('/content/paattu_python.txt').read().strip()
CACHE = open('/content/paattu_cache_dir.txt').read().strip() if os.path.exists('/content/paattu_cache_dir.txt') else '/content/hf_cache'
env = dict(os.environ, PYTHONUNBUFFERED='1')
if not env.get('HF_TOKEN'):
    try:  # optional: Colab secret named HF_TOKEN (key icon on the left). Never printed.
        from google.colab import userdata
        env['HF_TOKEN'] = userdata.get('HF_TOKEN')
    except Exception:
        pass
cmd = [PY, '/content/colab_generate.py', '/content/job.json', '--cache', CACHE,
       '--project-root', '/content/ACE-Step-1.5', '--out', '/content/takes', '--zip', '/content/takes.zip']
print('$', ' '.join(cmd), flush=True)
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
for line in p.stdout:
    print(line, end='', flush=True)
if p.wait() != 0:
    raise SystemExit(f'generation failed (exit {p.returncode}); see the log above')"""

DOWNLOAD = """from google.colab import files
files.download('/content/takes.zip')
print('Then on your PC:  python -m paattu resume RUN --import takes.zip')"""

PREVIEW = """import glob, json
from IPython.display import Audio, display
meta = json.load(open('/content/takes/meta.json'))
for t in meta['takes']:
    print(f"{t['file']}  seed {t['seed']}  {t.get('script', '')}  {t.get('model', '')}  {t.get('seconds', '?')} s")
    display(Audio(f"/content/takes/{t['file']}"))
for t in meta.get('failed', []):
    print(f"take_{t['index']:02d} FAILED: {t.get('error')}")"""


def build() -> nbf.NotebookNode:
    md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
    script = SCRIPT_PATH.read_text(encoding="utf-8")
    nb = nbf.v4.new_notebook()
    nb.cells = [
        md(INTRO),
        md(f"## {TITLES[0]}\nStops with a clear message if this runtime has no GPU."), code(CHECK),
        md(f"## {TITLES[1]}\nLeave `USE_DRIVE = False` to use `/content/hf_cache` (lost when the session ends). "
           "With `True`, weights go to `MyDrive/paattu_cache` and later sessions skip the download."), code(DRIVE),
        md(f"## {TITLES[2]}\nSafe to re-run: finished steps are skipped. Ends with `ACE-Step OK`."), code(SETUP),
        md(f"## {TITLES[3]}\nPick `runs\\<RUN>\\job.json` from your PC."), code(UPLOAD),
        md(f"## {TITLES[4]}\nDownloads `colab_generate.py` from GitHub. The next cell is an embedded copy, used "
           "if GitHub can't be reached. Don't edit it here: it is generated from `notebooks/colab_generate.py`."),
        code(EMBED_HEADER + script), code(FETCH),
        md(f"## {TITLES[5]}\nRuns the script in the Python 3.11 venv and streams its progress. On the first run "
           "the model download takes a while. Each take of a 60 s song takes about 1 to 2 min on a T4."), code(GENERATE),
        md(f"## {TITLES[6]}"), code(DOWNLOAD),
        md(f"## {TITLES[7]}"), code(PREVIEW),
    ]
    nb.metadata["accelerator"] = "GPU"
    nb.metadata["colab"] = {"provenance": [], "gpuType": "T4"}
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3"}
    return nb


if __name__ == "__main__":
    nbf.write(build(), NB_PATH)
    print("wrote", NB_PATH)
