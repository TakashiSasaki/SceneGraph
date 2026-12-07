"""Prepare candidates, not a frozen evaluation manifest; visual review still required."""
import collections, hashlib, json
from pathlib import Path
import pyarrow.parquet as pq

root=Path(__file__).resolve().parent
source=Path('.local/coco_instances_val2017.json')
data=json.loads(source.read_text(encoding='utf-8'))
annotations=collections.defaultdict(list)
for a in data['annotations']: annotations[a['image_id']].append(a)
images={i['id']:i for i in data['images']}
def rank(i): return hashlib.sha256(f'tufa15-sgg-v1.1|20261207|coco|val2017|{i}'.encode()).hexdigest()
def people(i): return sum(a['category_id']==1 and not a['iscrowd'] for a in annotations[i])
def meal(i):
    cats={a['category_id'] for a in annotations[i]}
    return 67 in cats and bool(cats.intersection(range(46,62)))
selected=[]
for pred in [lambda i:people(i)==0 and meal(i),lambda i:people(i)>0 and meal(i)]:
    options=sorted((i for i in images if i not in selected and pred(i)),key=rank)
    if options: selected.append(options[0])
for n in range(4):
    group=lambda i: min(people(i),3)==n
    needed=2-sum(group(i) for i in selected)
    selected.extend(sorted((i for i in images if i not in selected and group(i)),key=rank)[:max(0,needed)])
table=pq.read_table('.local/data/coco-mirror/data/images/val2017/val2017-00000-of-00001.parquet',filters=[('image_id','in',selected)])
dest=Path('.local/data/coco-candidates'); dest.mkdir(parents=True,exist_ok=True)
manifest=[]
for row in table.to_pylist():
    i=row['image_id']; b=row['image']['bytes']; path=dest/row['file_name']; path.write_bytes(b)
    manifest.append({'image_id':i,'path':str(path),'sha256':hashlib.sha256(b).hexdigest(),'license_id':row['license'],'flickr_url':row['flickr_url'],'coco_url':row['coco_url'],'person_count':people(i),'meal_candidate':meal(i),'selection_hash':rank(i),'annotations':annotations[i]})
manifest.sort(key=lambda x:rank(x['image_id']))
(root/'coco_candidates.json').write_text(json.dumps({'status':'candidates; visual and rights review required','mirror':'srishti-kaushik/COCO-2017@3e3628d52b78d7e18860087b297efeb282b5a6a1','annotation_mirror':'merve/coco','images':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
