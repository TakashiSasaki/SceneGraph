"""Freeze a rare-class-first Open Images validation sample with CC BY page checks."""
import csv, json, hashlib, re, urllib.request, urllib.error, time, io, os
from pathlib import Path
from collections import defaultdict
from PIL import Image, ImageOps

H=Path(__file__).resolve().parent
ROOT=H.parents[2]
D=ROOT/'.local/data/openimages'
NAMES=['box','bottle','book','shelf','bookcase','drawer','table','chair','desk','suitcase']
classes={n.lower():i for i,n in csv.reader((D/'classes.csv').open(encoding='utf8')) if n.lower() in NAMES}
reverse={v:k for k,v in classes.items()}
def rows(path):
 with path.open(encoding='utf8',newline='') as f: yield from csv.DictReader(f)
box=defaultdict(lambda:defaultdict(list))
for r in rows(D/'bbox.csv'):
 if r['LabelName'] in reverse and all(r[k]=='0' for k in ('IsGroupOf','IsDepiction','IsInside')):
  box[r['ImageID']][reverse[r['LabelName']]].append({'label':reverse[r['LabelName']],'bbox':[float(r[k]) for k in ('XMin','YMin','XMax','YMax')],'occluded':r['IsOccluded']=='1'})
absent=defaultdict(set); positive=defaultdict(set)
for r in rows(D/'validation-annotations-human-imagelabels.csv'):
 if r['LabelName'] in reverse:
  (absent if r['Confidence']=='0' else positive)[r['ImageID']].add(reverse[r['LabelName']])
meta={r['ImageID']:r for r in rows(D/'images.csv') if r['Subset']=='validation' and r['License'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0'}
existing_ids=set(); existing_shas=set()
media_dirs=[p for p in (ROOT/'experiments/016').iterdir() if p.is_dir() and p.name.endswith('_media') and p!=H]
bases=[ROOT/'experiments/001',ROOT/'experiments/003',ROOT/'experiments/015/dataset']+media_dirs
for base in bases:
 for directory, dirs, files in os.walk(base):
  dirs[:]=[d for d in dirs if d not in ('.local','runs','__pycache__')]
  for name in files:
   p=Path(directory)/name
   if not p.is_file(): continue
   if p.suffix.lower() in ('.jpg','.jpeg','.png'):
    existing_ids.update(re.findall(r'(?<![0-9a-f])[0-9a-f]{16}(?![0-9a-f])',p.name.lower()))
    existing_shas.add(hashlib.sha256(p.read_bytes()).hexdigest())
   elif p.suffix.lower() in ('.json','.jsonl','.csv','.md') and p.stat().st_size<20_000_000:
    text=p.read_text(encoding='utf8',errors='ignore').lower()
    existing_ids.update(re.findall(r'(?<![0-9a-f])[0-9a-f]{16}(?![0-9a-f])',text))
    existing_shas.update(re.findall(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])',text))
rank=lambda i:hashlib.sha256(('objects016-v1:'+i).encode()).hexdigest()
byclass={n:{'positive':sorted((i for i in meta if box[i].get(n)),key=rank),'absent':sorted((i for i in meta if n in absent[i] and n not in box[i] and n not in positive[i]),key=rank)} for n in NAMES}
order=sorted(NAMES,key=lambda n:(len(byclass[n]['positive']),len(byclass[n]['absent']),NAMES.index(n)))
plan={'seed':'objects016-v1:', 'order':order,'class_ids':classes,'candidate_lists':byclass,'old_id_count':len(existing_ids),'old_sha_count':len(existing_shas)}
(H/'candidate_order.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
output=[]; evaluation=[]; credits=[]; excluded=[]; selected=set(); shas=set(); targets={n:{'positive':0,'absent':0} for n in NAMES}
imgdir=H/'.local/images';imgdir.mkdir(parents=True,exist_ok=True)
def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; OpenImages research attribution)'})
 with urllib.request.urlopen(req,timeout=25) as r:return r.read()
def pagelicense(url):
 html=get(url).decode('utf8','replace')
 for m in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',html,re.I|re.S):
  try: j=json.loads(m.group(1))
  except ValueError: continue
  items=j if isinstance(j,list) else j.get('@graph',[j])
  for obj in items:
   if isinstance(obj,dict) and obj.get('@type')=='ImageObject' and obj.get('license','').rstrip('/')=='https://creativecommons.org/licenses/by/2.0':
    return {'license':obj['license'],'author':obj.get('author'),'contentUrl':obj.get('contentUrl'),'acquireLicensePage':obj.get('acquireLicensePage')}
 raise ValueError('no verified CC BY 2.0 ImageObject on photo page')
for n in order:
 for kind,goal in [('positive',6),('absent',3)]:
  for i in byclass[n][kind]:
   if targets[n][kind]>=goal: break
   reason=None
   if i in selected: reason='already_selected'
   elif i in existing_ids: reason='prior_image_id'
   if reason: excluded.append({'id':i,'class':n,'kind':kind,'reason':reason});continue
   try:
    proof=pagelicense(meta[i]['OriginalLandingURL'])
    data=get(f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg')
    sha=hashlib.sha256(data).hexdigest()
    if sha in existing_shas or sha in shas: raise ValueError('prior_or_selected_sha256')
    image=Image.open(io.BytesIO(data)); image.load()
    if image.getexif().get(274,1)!=1: raise ValueError('exif_orientation_not_1')
    width,height=image.size
   except Exception as e:
    excluded.append({'id':i,'class':n,'kind':kind,'reason':type(e).__name__+': '+str(e)});continue
   (imgdir/(i+'.jpg')).write_bytes(data)
   b=[v for label in NAMES for v in box[i].get(label,[])]
   absent_labels=[label for label in NAMES if label in absent[i] and not box[i].get(label) and label not in positive[i]]
   presence=[label for label in NAMES if box[i].get(label) or label in positive[i]]
   unknown=[label for label in NAMES if label not in absent_labels and label not in presence]
   output.append({'id':i,'path':'.local/images/'+i+'.jpg','sha256':sha,'width':width,'height':height})
   evaluation.append({'id':i,'boxes':b,'absent':absent_labels,'present':presence,'unknown':unknown})
   credits.append({'id':i,'sha256':sha,'author':meta[i]['Author'],'author_url':meta[i]['AuthorProfileURL'],'title':meta[i]['Title'],'original_url':meta[i]['OriginalURL'],'page_url':meta[i]['OriginalLandingURL'],'dataset_license':meta[i]['License'],'current_page_proof':proof,'download_url':f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg'})
   selected.add(i);shas.add(sha)
   for label in NAMES:
    if box[i].get(label): targets[label]['positive']+=1
    if label in absent_labels: targets[label]['absent']+=1
   print('accepted',i,n,kind,len(output),flush=True)
  if targets[n][kind]<goal: print('SHORTFALL',n,kind,targets[n][kind],flush=True)
def write(name,rows): (H/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
write('images.jsonl',output);write('evaluation.jsonl',evaluation);write('credits.jsonl',credits);write('exclusions.jsonl',excluded)
(H/'counts.json').write_text(json.dumps({'counts':targets,'total':len(output),'shortfalls':{n:{k:max(0,goal-targets[n][k]) for k,goal in [('positive',6),('absent',3)]} for n in NAMES}},indent=2)+'\n',encoding='utf8')
