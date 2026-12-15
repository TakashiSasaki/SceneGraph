"""Select from the pre-frozen candidate order; verify individual photo licenses."""
import csv
import io
import json
import re
import urllib.request
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image
import prepare as p

H,ROOT,DATA,NAMES=p.H,p.ROOT,p.DATA,p.NAMES
def rows(path):
    with path.open(encoding='utf8',newline='') as f:yield from csv.DictReader(f)
def write(name,data):
    path=H/name
    raw=b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode('utf8') for r in data)
    if path.exists() and path.read_bytes()!=raw:raise ValueError('refuse to overwrite '+name)
    if not path.exists():path.write_bytes(raw)
def read_url(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (Open Images research attribution)'})
    with urllib.request.urlopen(req,timeout=25) as response:return response.read()
def page_license(url):
    html=read_url(url).decode('utf8','replace')
    for m in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',html,re.I|re.S):
        try:j=json.loads(m.group(1))
        except ValueError:continue
        for ob in (j if isinstance(j,list) else j.get('@graph',[j])):
            if not isinstance(ob,dict) or ob.get('@type')!='ImageObject':continue
            license=ob.get('license','')
            author=ob.get('author')
            if license.rstrip('/')!='https://creativecommons.org/licenses/by/2.0':continue
            if not isinstance(author,dict) or not str(author.get('name','')).strip():continue
            if str(ob.get('acquireLicensePage','')).rstrip('/').split('/')[-1]!=url.rstrip('/').split('/')[-1]:continue
            return {'license':license,'author':author,'contentUrl':ob.get('contentUrl'),
                    'acquireLicensePage':ob.get('acquireLicensePage')}
    raise ValueError('current photo page has no attributable CC BY 2.0 ImageObject')

def prepare_data(frozen):
    for name,expected in frozen['data_sha256'].items():
        if p.hashfile(ROOT/name)!=expected:raise ValueError('changed source '+name)
    reverse={mid:name for name,mid in frozen['class_ids'].items()}
    box=defaultdict(lambda:defaultdict(list));positive=defaultdict(set);absent=defaultdict(set)
    for r in rows(DATA/'bbox.csv'):
        if r['LabelName'] in reverse and all(r[k]=='0' for k in ('IsGroupOf','IsDepiction','IsInside')):
            box[r['ImageID']][reverse[r['LabelName']]].append(
                dict(label=reverse[r['LabelName']],bbox=[float(r[k]) for k in ('XMin','YMin','XMax','YMax')],
                     occluded=r['IsOccluded']=='1'))
    for r in rows(DATA/'validation-annotations-human-imagelabels.csv'):
        if r['LabelName'] in reverse:
            (absent if r['Confidence']=='0' else positive)[r['ImageID']].add(reverse[r['LabelName']])
    meta={r['ImageID']:r for r in rows(DATA/'images.csv')
          if r['Subset']=='validation' and r['License'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0'}
    return box,positive,absent,meta

def collect():
    frozen=json.loads((H/'candidate_order.json').read_text(encoding='utf8'))
    # Freeze is independent of model predictions. Stop if prior image manifests drift.
    for name,expected in frozen['prior_source_sha256'].items():
        if p.hashfile(ROOT/name)!=expected:raise ValueError('changed prior source '+name)
    box,positive,absent,meta=prepare_data(frozen)
    imgdir=H/'.local/images';imgdir.mkdir(parents=True,exist_ok=True)
    output=[];evaluation=[];credits=[];excluded=[];selections=[]
    selected=set();shas=set();prior_shas=set(frozen['excluded_shas'])
    counts={n:{'positive':0,'absent':0} for n in NAMES}
    for name in frozen['order']:
        for kind,target in [('positive',6),('absent',3)]:
            for ident in frozen['candidate_lists'][name][kind]:
                if counts[name][kind]>=target:break
                if ident in selected:
                    excluded.append(dict(id=ident,**{'class':name},kind=kind,reason='already_selected_cross_class'))
                    continue
                if ident not in meta:raise ValueError('candidate missing source metadata')
                try:
                    if not meta[ident]['Author'].strip():raise ValueError('dataset author missing')
                    proof=page_license(meta[ident]['OriginalLandingURL'])
                    data=read_url('https://open-images-dataset.s3.amazonaws.com/validation/'+ident+'.jpg')
                    digest=p.digest(data)
                    if digest in prior_shas or digest in shas:raise ValueError('prior_or_selected_sha256')
                    image=Image.open(io.BytesIO(data));image.load()
                    if image.format!='JPEG' or image.getexif().get(274,1)!=1:raise ValueError('invalid JPEG or orientation')
                    width,height=image.size
                except Exception as error:
                    excluded.append(dict(id=ident,**{'class':name},kind=kind,
                                         reason=type(error).__name__+': '+str(error)))
                    continue
                target_path=imgdir/(ident+'.jpg')
                if target_path.exists() and p.hashfile(target_path)!=digest:raise ValueError('different local bytes')
                if not target_path.exists():target_path.write_bytes(data)
                boxes=[b for label in NAMES for b in box[ident].get(label,[])]
                absent_labels=[label for label in NAMES if label in absent[ident] and
                               not box[ident].get(label) and label not in positive[ident]]
                present=[label for label in NAMES if box[ident].get(label) or label in positive[ident]]
                unknown=[label for label in NAMES if label not in present and label not in absent_labels]
                if (kind=='positive' and not box[ident].get(name)) or (kind=='absent' and name not in absent_labels):
                    raise ValueError('frozen candidate contradicts source annotations')
                output.append(dict(id=ident,path='.local/images/'+ident+'.jpg',sha256=digest,width=width,height=height))
                evaluation.append(dict(id=ident,boxes=boxes,absent=absent_labels,present=present,unknown=unknown))
                credits.append(dict(id=ident,sha256=digest,author=meta[ident]['Author'],
                    author_url=meta[ident]['AuthorProfileURL'],title=meta[ident]['Title'],
                    original_url=meta[ident]['OriginalURL'],page_url=meta[ident]['OriginalLandingURL'],
                    dataset_license=meta[ident]['License'],current_page_proof=proof,
                    checked_at_jst=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds'),
                    download_url='https://open-images-dataset.s3.amazonaws.com/validation/'+ident+'.jpg'))
                selections.append(dict(id=ident,trigger_class=name,trigger_kind=kind,
                    rank_sha256=p.digest(('objects016-v1:'+ident).encode())))
                selected.add(ident);shas.add(digest)
                for label in NAMES:
                    if box[ident].get(label):counts[label]['positive']+=1
                    if label in absent_labels:counts[label]['absent']+=1
                print('accepted',ident,name,kind,len(output),flush=True)
    for name,data in [('images.jsonl',output),('evaluation.jsonl',evaluation),('credits.jsonl',credits),
                      ('exclusions.jsonl',excluded),('selection.jsonl',selections)]:write(name,data)
    p.put(H/'counts.json',{'total':len(output),'counts':counts,
        'shortfalls':{n:{k:max(0,target-counts[n][k]) for k,target in [('positive',6),('absent',3)]} for n in NAMES}})
    print('completed',len(output),json.dumps(counts,ensure_ascii=True),flush=True)
if __name__=='__main__':collect()
