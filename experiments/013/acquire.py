import json,hashlib
from pathlib import Path
from huggingface_hub import hf_hub_download
H=Path(__file__).resolve().parent;root=H.parents[1];repo='unsloth/gemma-4-E4B-it-GGUF';rev='bfc15c382204943c3a8fff0c750b94ae2364d7a3';name='mmproj-F16.gguf';target=root/'.local/weights/gemma4-e4b';p=Path(hf_hub_download(repo,name,revision=rev,local_dir=target));h=hashlib.sha256()
with p.open('rb') as f:
 for x in iter(lambda:f.read(8388608),b''):h.update(x)
assert p.stat().st_size==990372672 and h.hexdigest()=='ddf46c21d7078e95338cfc22306b19b276a29a5ad089023449dd54d4b6170a51';out={'repo':repo,'revision':rev,'model':{'name':'gemma-4-E4B-it-Q4_K_M.gguf','location':'C:/LocalLLM/models/gemma-4-E4B-it-Q4_K_M.gguf','sha256':'85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87','url':f'https://huggingface.co/{repo}/resolve/{rev}/gemma-4-E4B-it-Q4_K_M.gguf'},'projector':{'name':name,'sha256':h.hexdigest(),'bytes':p.stat().st_size,'url':f'https://huggingface.co/{repo}/resolve/{rev}/{name}'}};(H/'model.json').write_text(json.dumps(out,indent=2),encoding='utf8');print('verified',p,flush=True)
