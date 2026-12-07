"""Verify saved inputs and model artifacts against recorded SHA-256."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()
checks=[]
for filename in ('core_real_manifest.json','extra_real_manifest.json'):
    for r in json.loads((root/filename).read_text(encoding='utf-8'))['records']:
        path=Path(r['path']) if r['dataset']=='coco2017' else root/r['path'];checks.append((path,r['sha256']))
for x in json.loads((root/'images/synthetic/manifest.json').read_text(encoding='utf-8')):checks.append((root/x['path'],x['sha256']))
for x in json.loads((root/'images/synthetic3d/manifest.json').read_text(encoding='utf-8')):
    checks.append((root/'images/synthetic3d'/x['image'],x['sha256']));checks.append((root/'images/synthetic3d'/x['blend'],x['blend_sha256']))
for size in ('2b','4b'):
    info=json.loads((root/f'results/qwen-{size}/model.json').read_text(encoding='utf-8'))
    for r in info['files']:checks.append((Path(f'.local/weights/qwen-{size}')/r['name'],r['sha256']))
info=json.loads((root/'results/dino-smoke/model.json').read_text(encoding='utf-8'))
for r in info['files']:checks.append((Path('.local/weights/grounding-dino-tiny')/r['name'],r['sha256']))
info=json.loads((root/'results/model-sources.json').read_text(encoding='utf-8'))
checks.append((Path('.local/weights/reltr-vg.pth'),info['reltr']['checkpoint_sha256']))
checks.append((Path('.local/weights/pgsg/vg_ov_sgg.pth'),info['pgsg']['checkpoint_sha256']))
for path,expected in checks:
    actual=digest(path)
    if actual!=expected:raise ValueError(f'hash mismatch: {path} expected {expected} got {actual}')
print(f'verified {len(checks)} image, scene and model files')
