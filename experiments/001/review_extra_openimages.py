"""Collect pre-inference candidates for indoor and tool diagnostic images."""
import collections,csv,hashlib,json,urllib.request
from pathlib import Path
from PIL import Image,ImageDraw
base=Path('.local/data/openimages'); names=dict(csv.reader((base/'classes.csv').open(encoding='utf-8')))
targets={'indoor':{'Desk','Shelf'},'screwdriver':{'Screwdriver'},'wrench':{'Wrench'}}
ids={k:set() for k in targets}; anns=collections.defaultdict(list)
with (base/'bbox.csv').open(newline='',encoding='utf-8') as f:
    for r in csv.DictReader(f):
        name=names.get(r['LabelName']);
        if name in set.union(*targets.values()):
            anns[r['ImageID']].append(r)
            for group,terms in targets.items():
                if name in terms:ids[group].add(r['ImageID'])
meta={}
with (base/'images.csv').open(newline='',encoding='utf-8') as f:
    for r in csv.DictReader(f):meta[r['ImageID']]=r
def rank(i):return hashlib.sha256(f'tufa15-sgg-v1.1|20261207|openimages|validation|{i}'.encode()).hexdigest()
rows=[]
for group in targets:
    found=0
    for i in sorted(ids[group],key=rank):
        if any(x['id']==i for x in rows) or i not in meta:continue
        p=base/(i+'.jpg');url=f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg'
        try:
            if not p.exists():
                with urllib.request.urlopen(url,timeout=20) as r:p.write_bytes(r.read())
            with Image.open(p) as im:im.verify()
        except Exception:continue
        rows.append({'id':i,'group':group,'source_url':url,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'metadata':meta[i],'annotations':anns[i]});found+=1
        if found==6:break
sheet=Image.new('RGB',(1200,1200),'white');d=ImageDraw.Draw(sheet)
for n,row in enumerate(rows):
    im=Image.open(base/(row['id']+'.jpg')).convert('RGB');im.thumbnail((390,175));x=(n%3)*400;y=(n//3)*200;sheet.paste(im,(x,y));d.text((x,y+177),f"{n} {row['group']} {row['id']}",fill='black')
sheet.save('.local/openimages-extra-review.jpg',quality=90)
(base/'extra-review.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
