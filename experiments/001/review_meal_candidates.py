"""Prepare a ranked review sheet without changing the evaluation set."""
import collections,hashlib,io,json
from pathlib import Path
import pyarrow.parquet as pq
from PIL import Image,ImageDraw

root=Path(__file__).resolve().parent
data=json.loads(Path('.local/coco_instances_val2017.json').read_text(encoding='utf-8'))
ann=collections.defaultdict(list)
for x in data['annotations']: ann[x['image_id']].append(x)
def count(i): return sum(a['category_id']==1 and not a['iscrowd'] for a in ann[i])
def rank(i): return hashlib.sha256(f'tufa15-sgg-v1.1|20261207|coco|val2017|{i}'.encode()).hexdigest()
ids=[]
for people in (False,True):
    candidates=[]
    for i,a in ann.items():
        cats={x['category_id'] for x in a}
        if (count(i)>0)==people and 67 in cats and cats.intersection(range(46,62)):
            candidates.append(i)
    ids.extend(sorted(candidates,key=rank)[:16])
table=pq.read_table('.local/data/coco-mirror/data/images/val2017/val2017-00000-of-00001.parquet',filters=[('image_id','in',ids)])
rows={x['image_id']:x for x in table.to_pylist()}
sheet=Image.new('RGB',(1200,1600),'white'); draw=ImageDraw.Draw(sheet)
for n,i in enumerate(ids):
    im=Image.open(io.BytesIO(rows[i]['image']['bytes'])).convert('RGB'); im.thumbnail((290,175))
    x=(n%4)*300;y=(n//4)*200;sheet.paste(im,(x,y));draw.text((x,y+177),f'{n} id={i} persons={count(i)}',fill='black')
sheet.save('.local/coco-meal-review.jpg',quality=90)
Path('.local/coco-meal-ranked.json').write_text(json.dumps(ids),encoding='utf-8')
