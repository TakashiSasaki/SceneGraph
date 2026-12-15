"""Recheck source labels, selected images, exclusion order and license receipts."""
import json
from PIL import Image
import prepare as p
import collect as c

H,ROOT,NAMES=p.H,p.ROOT,p.NAMES
def need(value,message):
    if not value:raise ValueError(message)
def verify():
    frozen=json.loads((H/'candidate_order.json').read_text(encoding='utf8'))
    for name,digest in frozen['prior_source_sha256'].items():
        need(p.hashfile(ROOT/name)==digest,'prior source changed: '+name)
    box,positive,negative,meta=c.prepare_data(frozen)
    images=p.lines(H/'images.jsonl'); evals=p.lines(H/'evaluation.jsonl'); credits=p.lines(H/'credits.jsonl')
    selected=p.lines(H/'selection.jsonl'); excluded=p.lines(H/'exclusions.jsonl')
    need(0<len(images)<=90 and len(images)==len(evals)==len(credits)==len(selected),'image coverage')
    need(len({x['id'] for x in images})==len(images)==len({x['sha256'] for x in images}),'duplicate image or SHA')
    need([x['id'] for x in images]==[x['id'] for x in evals]==[x['id'] for x in credits]==[x['id'] for x in selected],
         'different order or image IDs')
    forbidden_ids=set(frozen['excluded_ids']);forbidden_shas=set(frozen['excluded_shas'])
    actual={}
    for im,ev,cr in zip(images,evals,credits):
        ident=im['id'];need(set(im)=={'id','path','sha256','width','height'},'unexpected image schema')
        need(ident not in forbidden_ids and im['sha256'] not in forbidden_shas,'prior ID or SHA overlap')
        need(im['path']=='.local/images/'+ident+'.jpg','unexpected image path')
        path=H/im['path'];need(path.is_file() and p.hashfile(path)==im['sha256']==cr['sha256'],'image SHA mismatch')
        with Image.open(path) as pic:
            need(pic.format=='JPEG' and pic.size==(im['width'],im['height']) and pic.getexif().get(274,1)==1,
                 'image size or orientation')
        expected=[b for label in NAMES for b in box[ident].get(label,[])]
        need(ev['boxes']==expected,'official individual boxes mismatch')
        for b in expected:
            x,y,r,s=b['bbox'];need(0<=x<r<=1 and 0<=y<s<=1 and type(b['occluded']) is bool,'invalid box')
        absent=[x for x in NAMES if x in negative[ident] and not box[ident].get(x) and x not in positive[ident]]
        present=[x for x in NAMES if box[ident].get(x) or x in positive[ident]]
        unknown=[x for x in NAMES if x not in absent and x not in present]
        need(ev['absent']==absent and ev['present']==present and ev['unknown']==unknown,'presence mismatch')
        m=meta[ident];proof=cr['current_page_proof']
        need(cr['id']==ident and cr['author']==m['Author'] and cr['page_url']==m['OriginalLandingURL'] and
             cr['dataset_license']==m['License'] and cr['dataset_license'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0' and
             proof['license'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0' and
             bool(proof['author'].get('name')) and proof['acquireLicensePage'].rstrip('/').split('/')[-1]==cr['page_url'].rstrip('/').split('/')[-1],
             'attribution mismatch')
        actual[ident]=(ev,im)
    selected_keys={(r['id'],r['trigger_class'],r['trigger_kind']):r for r in selected}
    excluded_keys={(r['id'],r['class'],r['kind']):r for r in excluded}
    need(len(selected_keys)==len(selected) and len(excluded_keys)==len(excluded),'duplicate audit entries')
    counts={n:{'positive':0,'absent':0} for n in NAMES};seen=set();used=set()
    for name in frozen['order']:
        for kind,goal in [('positive',6),('absent',3)]:
            for ident in frozen['candidate_lists'][name][kind]:
                if counts[name][kind]>=goal:break
                key=(ident,name,kind)
                if key in excluded_keys:
                    reason=excluded_keys[key]['reason']
                    need((reason=='already_selected_cross_class')==(ident in seen),'wrong selection exclusion')
                    used.add(key);continue
                need(key in selected_keys and ident not in seen and ident in actual,'skipped prior candidate')
                need(selected_keys[key]['rank_sha256']==p.digest(('objects016-v1:'+ident).encode()),'rank mismatch')
                ev,_=actual[ident];seen.add(ident)
                need((kind=='positive' and any(b['label']==name for b in ev['boxes'])) or
                     (kind=='absent' and name in ev['absent']),'selection target mismatch')
                for n in NAMES:
                    if any(b['label']==n for b in ev['boxes']):counts[n]['positive']+=1
                    if n in ev['absent']:counts[n]['absent']+=1
    need(seen==set(actual) and used==set(excluded_keys),'unused selection or exclusion')
    expected_counts={'total':len(images),'counts':counts,
      'shortfalls':{n:{kind:max(0,goal-counts[n][kind]) for kind,goal in [('positive',6),('absent',3)]} for n in NAMES}}
    need(json.loads((H/'counts.json').read_text(encoding='utf8'))==expected_counts,'count mismatch')
    print('verified',len(images),'images',sum(len(e['boxes']) for e in evals),'boxes')
if __name__=='__main__':verify()
