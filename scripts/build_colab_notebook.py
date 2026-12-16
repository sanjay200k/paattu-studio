"""Regenerate notebooks/acestep_colab.ipynb (run: python scripts/build_colab_notebook.py)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb.cells = [
    md("""# paattu-studio: ACE-Step 1.5 takes on Colab

For machines without a usable GPU. **Runtime -> Change runtime type -> T4 GPU**, then run all cells.

1. Locally: `python -m paattu generate RUN --backend colab` writes `RUN/job.json`.
2. Upload that `job.json` when cell 3 asks.
3. Download `takes.zip` at the end, then locally:
   `python -m paattu generate RUN --backend colab --import takes.zip`

ACE-Step 1.5 is MIT-licensed; its outputs may be used commercially."""),
    code("""!nvidia-smi --query-gpu=name,memory.total --format=csv
!git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git /content/ACE-Step-1.5
%cd /content/ACE-Step-1.5
!pip install -q -e ."""),
    code("""import json
from google.colab import files
up = files.upload()  # choose job.json
job = json.loads(next(iter(up.values())).decode('utf-8'))
print(job['run'], '|', job['caption'])
print(len(job['takes']), 'takes,', job['duration'], 's,', job['bpm'], 'bpm')"""),
    code("""import os, shutil
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

dit = AceStepHandler()
dit.initialize_service(project_root='/content/ACE-Step-1.5', config_path=job.get('model', 'acestep-v15-turbo'),
                       device='cuda', offload_to_cpu=True)
llm = LLMHandler()  # DiT-only: lyrics/caption come from paattu, no LM planning needed

os.makedirs('/content/raw', exist_ok=True)
os.makedirs('/content/takes', exist_ok=True)
meta = []
for take in job['takes']:
    params = GenerationParams(
        caption=job['caption'], lyrics=take['lyrics'], instrumental=job['instrumental'],
        vocal_language=job['vocal_language'], bpm=job['bpm'], duration=job['duration'],
        timesignature=job['timesignature'], inference_steps=job['inference_steps'],
        shift=job['shift'], seed=take['seed'], thinking=False,
        use_cot_metas=False, use_cot_caption=False, use_cot_language=False)
    cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[take['seed']], audio_format='wav')
    res = generate_music(dit, llm, params, cfg, save_dir='/content/raw')
    assert res.success, res.error
    dst = f"/content/takes/take_{take['index']:02d}.wav"
    shutil.copy(res.audios[0]['path'], dst)
    meta.append({'index': take['index'], 'seed': take['seed'], 'file': os.path.basename(dst)})
    print('done', dst)
json.dump({'job_run': job['run'], 'takes': meta}, open('/content/takes/colab_meta.json', 'w'), indent=2)"""),
    code("""from IPython.display import Audio, display
import glob
for f in sorted(glob.glob('/content/takes/*.wav')):
    print(f); display(Audio(f))"""),
    code("""!cd /content && rm -f takes.zip && zip -qr takes.zip takes
files.download('/content/takes.zip')"""),
]
nb.metadata["accelerator"] = "GPU"
nb.metadata["colab"] = {"provenance": [], "gpuType": "T4"}
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3"}
out = Path(__file__).resolve().parent.parent / "notebooks" / "acestep_colab.ipynb"
nbf.write(nb, out)
print("wrote", out)
