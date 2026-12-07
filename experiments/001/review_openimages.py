"""Rank relationship candidates before inspecting pixels or model output."""
import collections,csv,hashlib,io,json,urllib.request
from pathlib import Path
from PIL import Image,ImageDraw

base=Path('.local/data/openimages')
names=dict(csv.reader((base/'classes.csv').open(encoding='utf-8')))
people={'Person','Man','Woman','Boy','Girl'}
objects={'Chair','Table','Dog','Cat','Car','Bicycle','Bottle','Cup','Horse','Book'}
valid={'on','holds','wears','under','inside of'}
groups=[{},{}]
with (base/'vrd.csv').open(newline='',encoding='utf-8') as f:
    for row in csv.DictReader(f):
        a,b=names.get(row['LabelName1']),names.get(row['LabelName2'])
        if row['RelationshipLabel'] not in valid or not a or not b: continue
        category=0 if (a in people and b in objects) or (b in people and a in objects) else 1 if a in objects and b in objects else None
        if category is not None: groups[category].setdefault(row['ImageID'],[]).append(row)
def rank(i): return hashlib.sha256(f'tufa15-sgg-v1.1|20261207|openimages|validation|{i}'.encode()).hexdigest()
metadata={}
with (base/'images.csv').open(newline='',encoding='utf-8') as f:
    for x in csv.DictReader(f): metadata[x['ImageID']]=x
selected=[]; errors=[]
for cat in range(2):
    found=0
    for i in sorted(groups[cat],key=rank):
        if i in selected or i not in metadata: continue
        path=base/(i+'.jpg'); url=f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg'
        try:
            if not path.exists():
                with urllib.request.urlopen(url,timeout=20) as response: path.write_bytes(response.read())
            im=Image.open(path); im.verify()
        except Exception as e:
            errors.append({'id':i,'reason':str(e)}); continue
        selected.append(i); found+=1
        if found==6: break
sheet=Image.new('RGB',(1200,900),'white');d=ImageDraw.Draw(sheet)
for n,i in enumerate(selected):
    im=Image.open(base/(i+'.jpg')).convert('RGB');im.thumbnail((390,260));x=(n%3)*400;y=(n//3)*225
    im.thumbnail((390,200));sheet.paste(im,(x,y));r=groups[n//6][i][0]; d.text((x,y+202),f"{n} {i} {names.get(r['LabelName1'])} {r['RelationshipLabel']} {names.get(r['LabelName2'])}",fill='black')
sheet.save('.local/openimages-review.jpg',quality=90)
payload=[{'id':i,'category':'person-object' if n<6 else 'object-object','source_url':f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg','metadata':metadata[i],'relations':groups[n//6][i], 'sha256':hashlib.sha256((base/(i+'.jpg')).read_bytes()).hexdigest()} for n,i in enumerate(selected)]
(base/'review.json').write_text(json.dumps({'candidates':payload,'download_errors':errors},indent=2),encoding='utf-8')
