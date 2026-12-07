"""Select and fetch a preregistered relation sample; run before any inference."""
import collections,csv,hashlib,json,time,urllib.request
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent;SRC=ROOT/'.local/data/openimages';DST=HERE/'images';DST.mkdir(parents=True,exist_ok=True)
names=dict(csv.reader((SRC/'classes.csv').open(encoding='utf-8')))
people={'Man','Woman','Boy','Girl','Person'}; hats={'Fedora','Sun hat','Cowboy hat'};objects={'Dog','Bicycle','Horse','Chair','Bottle','Cup','Coffee cup','Wine glass','Mug'}
mapping={'Man':'person','Woman':'person','Boy':'person','Girl':'person','Person':'person','Dog':'dog','Bicycle':'bicycle','Horse':'horse','Chair':'chair','Table':'table','Bottle':'bottle','Cup':'cup','Coffee cup':'cup','Mug':'cup','Wine glass':'wine glass','Fedora':'hat','Sun hat':'hat','Cowboy hat':'hat'}
relmap={'holds':'holding','on':'on','ride':'riding','wears':'wearing'}
groups={k:collections.defaultdict(list) for k in ('holding','person_on','wearing','object_on')}
for r in csv.DictReader((SRC/'vrd.csv').open(encoding='utf-8',newline='')):
    a,b=names.get(r['LabelName1']),names.get(r['LabelName2']);rel=r['RelationshipLabel'];group=None
    if a in people and rel=='holds' and b in objects:group='holding'
    elif a in people and rel in ('on','ride') and b in {'Horse','Bicycle','Chair'}:group='person_on'
    elif a in people and rel=='wears' and b in hats:group='wearing'
    elif a in objects and rel=='on' and b=='Table':group='object_on'
    if group:groups[group][r['ImageID']].append(r)
meta={r['ImageID']:r for r in csv.DictReader((SRC/'images.csv').open(encoding='utf-8',newline=''))}
old=[]
for f in ('experiments/001/core_real_manifest.json','experiments/001/extra_real_manifest.json'):
    old.extend(x['id'] for x in json.loads((ROOT/f).read_text(encoding='utf-8'))['records'] if x['dataset'].startswith('openimages'))
excluded=set(old);seen_hash=set();images=[];annotations=[];rejections=[]
def rank(i):return hashlib.sha256(('scenegraph-003|20261208|openimages-v6|validation|'+i).encode()).hexdigest()
for group in groups:
    count=0
    for i in sorted(groups[group],key=rank):
        if i in excluded:continue
        m=meta.get(i,{})
        if not m.get('License','').startswith('https://creativecommons.org/licenses/by/') or not m.get('Author'):
            rejections.append({'id':i,'group':group,'reason':'missing CC BY or author metadata'});continue
        path=DST/(i+'.jpg');url=f'https://open-images-dataset.s3.amazonaws.com/validation/{i}.jpg'
        try:
            if not path.exists():
                with urllib.request.urlopen(url,timeout=30) as h:raw=h.read()
                path.write_bytes(raw)
            else:raw=path.read_bytes()
            digest=hashlib.sha256(raw).hexdigest()
            if digest in seen_hash:rejections.append({'id':i,'group':group,'reason':'duplicate image bytes'});continue
            with Image.open(path) as im:im.verify()
            with Image.open(path) as im:w,h=im.size
        except Exception as e:rejections.append({'id':i,'group':group,'reason':str(e)});continue
        rel=sorted(groups[group][i],key=lambda x:tuple(x[k] for k in ('LabelName1','RelationshipLabel','LabelName2','XMin1','YMin1','XMin2','YMin2')))[0]
        def bbox(n):return [float(rel[f'XMin{n}']),float(rel[f'YMin{n}']),float(rel[f'XMax{n}']),float(rel[f'YMax{n}'])]
        images.append({'id':i,'path':'images/'+path.name,'sha256':digest,'width':w,'height':h,'source_url':url,'metadata':m})
        annotations.append({'id':i,'group':group,'subject':{'label':mapping[names[rel['LabelName1']]],'bbox':bbox(1)},'object':{'label':mapping[names[rel['LabelName2']]],'bbox':bbox(2)},'predicate':relmap[rel['RelationshipLabel']],'original':rel})
        excluded.add(i);seen_hash.add(digest);count+=1;print(group,count,i,flush=True)
        if count==10:break
    if count!=10:raise RuntimeError(f'{group}: obtained {count}/10; see selection-rejections.json')
(HERE/'images.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in images),encoding='utf-8')
(HERE/'annotations.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in annotations),encoding='utf-8')
(HERE/'selection-rejections.json').write_text(json.dumps(rejections,ensure_ascii=False,indent=2),encoding='utf-8')
print('frozen',len(images),'images; annotations separated from model input')
