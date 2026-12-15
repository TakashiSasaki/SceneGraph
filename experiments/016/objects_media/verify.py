"""Verify local bytes and annotations against frozen Open Images CSV files."""
import csv, hashlib, json
from pathlib import Path
from collections import defaultdict
from PIL import Image
H=Path(__file__).resolve().parent
ROOT=H.parents[2]
D=ROOT/'.local/data/openimages'
N=['box','bottle','book','shelf','bookcase','drawer','table','chair','desk','suitcase']
def read(n):return [json.loads(s) for s in (H/n).read_text(encoding='utf8').splitlines()]
images=read('images.jsonl'); evals=read('evaluation.jsonl'); credits=read('credits.jsonl')
assert len(images)==len(evals)==len(credits)>0
assert len({r['id'] for r in images})==len(images)
assert len({r['sha256'] for r in images})==len(images)
assert [r['id'] for r in images]==[r['id'] for r in evals]==[r['id'] for r in credits]
classes={i:n.lower() for i,n in csv.reader((D/'classes.csv').open(encoding='utf8')) if n.lower() in N}
ids={r['id'] for r in images}; expected=defaultdict(list); negative=defaultdict(set); positive=defaultdict(set)
with (D/'bbox.csv').open(encoding='utf8',newline='') as f:
 for r in csv.DictReader(f):
  if r['ImageID'] in ids and r['LabelName'] in classes and all(r[k]=='0' for k in ('IsGroupOf','IsDepiction','IsInside')):
   expected[r['ImageID']].append({'label':classes[r['LabelName']],'bbox':[float(r[k]) for k in ('XMin','YMin','XMax','YMax')],'occluded':r['IsOccluded']=='1'})
with (D/'validation-annotations-human-imagelabels.csv').open(encoding='utf8',newline='') as f:
 for r in csv.DictReader(f):
  if r['ImageID'] in ids and r['LabelName'] in classes:
   (negative if r['Confidence']=='0' else positive)[r['ImageID']].add(classes[r['LabelName']])
for im,ev,cr in zip(images,evals,credits):
 assert set(im)=={'id','path','sha256','width','height'}
 p=(H/im['path']).resolve(); assert H.resolve() in p.parents and p.is_file()
 assert hashlib.sha256(p.read_bytes()).hexdigest()==im['sha256']==cr['sha256']
 with Image.open(p) as image: assert image.size==(im['width'],im['height']) and image.getexif().get(274,1)==1
 assert sorted(ev['boxes'],key=lambda x:(x['label'],x['bbox']))==sorted(expected[im['id']],key=lambda x:(x['label'],x['bbox']))
 found={b['label'] for b in ev['boxes']}; assert set(ev['absent']) == negative[im['id']] - found - positive[im['id']]
 assert set(ev['present']) == found | positive[im['id']]
 assert set(ev['unknown']) == set(N)-set(ev['absent'])-set(ev['present'])
 assert cr['dataset_license'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0'
 assert cr['current_page_proof']['license'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0'
 for b in ev['boxes']:
  x1,y1,x2,y2=b['bbox']; assert 0<=x1<x2<=1 and 0<=y1<y2<=1 and type(b['occluded']) is bool
print('verified',len(images),'images and',sum(len(x['boxes']) for x in evals),'boxes')
