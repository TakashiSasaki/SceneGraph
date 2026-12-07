import requests,hashlib,zipfile,json
from pathlib import Path
root=Path('C:/SceneGraph');dst=root/'.local/runtime/b13056';dst.mkdir(parents=True,exist_ok=True);u='https://github.com/ggml-org/llama.cpp/releases/download/b13056/llama-b13056-bin-win-cuda-12.4-x64.zip';p=dst/'llama-b13056.zip';h=hashlib.sha256()
with requests.get(u,stream=True,timeout=(30,180)) as r:
 r.raise_for_status()
 with p.open('wb') as o:
  for block in r.iter_content(4*1024*1024):
   if block:o.write(block);h.update(block)
assert h.hexdigest()=='784b39ee721631fdb149415d634531bf5f4cfe79b454bfbfadb64027d4efeecc'
with zipfile.ZipFile(p) as z:
 for n in z.namelist():
  assert (dst/n).resolve().is_relative_to(dst.resolve())
 z.extractall(dst)
print('verified and extracted',p,flush=True)
(root/'experiments/007/runtime.json').write_text(json.dumps({'url':u,'sha256':h.hexdigest(),'bytes':p.stat().st_size,'version':'b13056'},indent=2),encoding='utf8')
