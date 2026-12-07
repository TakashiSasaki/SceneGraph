"""Evaluate one fixed positive triplet/image; GT is read here only."""
import json,math,statistics
from collections import Counter,defaultdict
from pathlib import Path
H=Path(__file__).resolve().parent;cfg=json.loads((H/'config.json').read_text());img=[json.loads(x) for x in (H/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={x['id']:x for x in map(json.loads,(H/'annotations.jsonl').read_text(encoding='utf8').splitlines())}
aliases=cfg['class_aliases'];rels=cfg['predicate_aliases'];threshold=cfg['evaluation']['bbox_iou']
def norm(s,mapping):
    s=' '.join(str(s).lower().strip().replace('_',' ').split())
    if s.startswith('a '):s=s[2:]
    return mapping.get(s,s)
def iou(a,b):
    intersection=max(0.,min(a[2],b[2])-max(a[0],b[0]))*max(0.,min(a[3],b[3])-max(a[1],b[1]))
    def area(x):return max(0.,x[2]-x[0])*max(0.,x[3]-x[1])
    den=area(a)+area(b)-intersection
    return intersection/den if den>0 else 0.
def wilson(k,n):
    z=1.959963984540054;ph=k/n;d=1+z*z/n;c=(ph+z*z/(2*n))/d;m=z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/d
    return [max(0,c-m),min(1,c+m)]
def score(graph,target):
    if not isinstance(graph,dict):return False,False,{'reason':'no_graph'}
    nodes=graph.get('nodes',[]);edges=graph.get('edges',[]);lookup={x['id']:x for x in nodes}
    def matched(n,side):
        try:return norm(n['label'],aliases)==target[side]['label'] and iou(n['bbox'],target[side]['bbox'])>=threshold
        except (KeyError,TypeError,IndexError):return False
    subjects=[n['id'] for n in nodes if matched(n,'subject')];objects=[n['id'] for n in nodes if matched(n,'object')]
    both=any(a!=b for a in subjects for b in objects);passed=[]
    for e in edges:
        try:
            a,b=lookup[e['subject_id']],lookup[e['object_id']]
            if e['subject_id']!=e['object_id'] and matched(a,'subject') and matched(b,'object') and norm(e['predicate'],rels)==target['predicate']:passed.append(e)
        except (KeyError,TypeError):continue
    return both,bool(passed),{'subject_matches':subjects,'object_matches':objects,'correct_edge_count':len(passed),'reason':'matched' if passed else 'relation_or_direction_mismatch' if both else 'target_node_missing'}
rows=[]
for item in img:
    i=item['id'];target=gt[i];paths={'direct':H/'runs/qwen'/(i+'-direct.json'),'cascade':H/'runs/qwen'/(i+'-cascade.json'),'reltr':H/'runs/reltr'/(i+'.json')};dino_path=H/'runs/dino'/(i+'.json');dino=json.loads(dino_path.read_text(encoding='utf8')) if dino_path.exists() else None
    row={'id':i,'group':target['group'],'gt':{'subject':target['subject']['label'],'predicate':target['predicate'],'object':target['object']['label']},'methods':{}}
    for method,path in paths.items():
        if not path.exists():row['methods'][method]={'status':'not_run','both_nodes':False,'relation_recalled':False,'reason':'not_run'};continue
        result=json.loads(path.read_text(encoding='utf8'));status=result['status'];graph=({'nodes':result.get('nodes',[]),'edges':result.get('edges',[])} if method=='reltr' else result.get('graph'))
        if status!='ok':
            reason=status
            if method in ('direct','cascade'):
                response=H/'runs/qwen'/(i+'-'+method+'-response.txt')
                if response.exists():
                    try:
                        value=json.loads(response.read_text(encoding='utf8'));finish=value.get('choices',[{}])[0].get('finish_reason')
                        if finish=='length':reason='generation_limit'
                        elif result.get('http_status')==200:reason='invalid_json_or_graph'
                        else:reason='http_error'
                    except Exception:reason='http_or_response_error'
            elapsed=result.get('wall_seconds')
            if method=='cascade' and dino and elapsed is not None:elapsed+=dino.get('elapsed_seconds',0)
            row['methods'][method]={'status':status,'both_nodes':False,'relation_recalled':False,'reason':reason,'elapsed_seconds':elapsed};continue
        both,hit,details=score(graph,target);elapsed=result.get('elapsed_seconds') if method=='reltr' else result.get('wall_seconds')
        if method=='cascade' and dino:elapsed=elapsed+dino.get('elapsed_seconds',0) if elapsed is not None else None
        row['methods'][method]={'status':status,'both_nodes':both,'relation_recalled':hit,**details,'elapsed_seconds':elapsed,'nodes':len(graph.get('nodes',[])),'edges':len(graph.get('edges',[]))}
    rows.append(row)
assert len(img)==cfg['evaluation']['target_images'] and len(rows)==len(gt)==len(img)
summary={}
for method in ('direct','cascade','reltr'):
    for group in ('all','holding','person_on','wearing','object_on'):
        rr=[x['methods'][method] for x in rows if group=='all' or x['group']==group];n=len(rr);hits=sum(x['relation_recalled'] for x in rr);both=sum(x['both_nodes'] for x in rr);times=[x['elapsed_seconds'] for x in rr if x.get('elapsed_seconds') is not None and x['status']=='ok'];attempted=[x['elapsed_seconds'] for x in rr if x.get('elapsed_seconds') is not None]
        summary.setdefault(method,{})[group]={'n':n,'relation_recalled':hits,'relation_recall':hits/n,'wilson_95_descriptive':wilson(hits,n),'both_nodes':both,'status_counts':dict(Counter(x['status'] for x in rr)),'failure_reasons':dict(Counter(x['reason'] for x in rr if not x['relation_recalled'])),'median_seconds_successful':statistics.median(times) if times else None,'median_seconds_attempted':statistics.median(attempted) if attempted else None}
paired={}
for other in ('direct','reltr'):
    counts=Counter((x['methods']['cascade']['relation_recalled'],x['methods'][other]['relation_recalled']) for x in rows)
    paired[other]={'both':counts[(True,True)],'cascade_only':counts[(True,False)],'other_only':counts[(False,True)],'neither':counts[(False,False)]}
out=H/'analysis';out.mkdir(exist_ok=True);(out/'per-image.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8');(out/'summary.json').write_text(json.dumps({'scope':'one preselected positive relation per image; missing/unrun counted as not recalled; no exhaustive precision','summary':summary,'paired':paired},indent=2),encoding='utf8')
for method in summary:print(method,summary[method]['all'])
