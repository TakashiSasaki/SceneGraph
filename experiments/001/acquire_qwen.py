import hashlib, json, sys, traceback
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download

size=sys.argv[1]
assert size in ('2B','4B')
repo=f'Qwen/Qwen3-VL-{size}-Instruct-GGUF'
files=[f'Qwen3VL-{size}-Instruct-Q4_K_M.gguf',f'mmproj-Qwen3VL-{size}-Instruct-F16.gguf']
out=Path('experiments/001/results')/f'qwen-{size.lower()}'
out.mkdir(parents=True,exist_ok=True)
try:
    rev=HfApi().model_info(repo).sha
    entries=[]
    for name in files:
        p=Path(hf_hub_download(repo,name,revision=rev,local_dir=f'.local/weights/qwen-{size.lower()}'))
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(8*1024*1024),b''): h.update(chunk)
        entries.append({'name':name,'bytes':p.stat().st_size,'sha256':h.hexdigest(),'url':f'https://huggingface.co/{repo}/resolve/{rev}/{name}'})
    (out/'model.json').write_text(json.dumps({'repo':repo,'revision':rev,'files':entries},indent=2))
except Exception:
    (out/'acquisition-error.txt').write_text(traceback.format_exc(),encoding='utf-8'); raise
