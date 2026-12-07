import hashlib,json,os,sys,time
from pathlib import Path
from huggingface_hub import hf_hub_download
root=Path(__file__).resolve().parents[2];dst=root/'.local/weights/qwen4-q2';dst.mkdir(parents=True,exist_ok=True);revision='c0ed44a4ed75bb02d04979975250f6de0ee31df0';repo='ngquocvinh/Qwen4-35B-A3B-GGUF';files={'Qwen4-35B-A3B-Q2_K.gguf':(24989776448,'708f0e8261de47d435e65bb41ddc794d5488bc9cc360e7e1ce81a7fa88ff9898'),'mmproj-Qwen4-35B-A3B-Q8_0.gguf':(614194304,'34d25eb106f789079a538099ed447e9ff11e033d0aee90b9bb384e214ce61d87')};out=[]
for name,(size,expected) in files.items():
 p=Path(hf_hub_download(repo,name,revision=revision,local_dir=dst));h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 assert p.stat().st_size==size and h.hexdigest()==expected,(name,p.stat().st_size,h.hexdigest());out.append({'name':name,'bytes':size,'sha256':expected,'url':f'https://huggingface.co/{repo}/resolve/{revision}/{name}'});print('verified',name,flush=True)
(root/'experiments/007/model.json').write_text(json.dumps({'repo':repo,'revision':revision,'files':out},indent=2),encoding='utf8')
