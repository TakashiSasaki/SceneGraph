"""Re-audit original logs without modifying archived results."""
import collections,json,math
from pathlib import Path
root=Path(__file__).resolve().parents[2];src=root/'experiments/001/results';out=root/'experiments/002/audit';out.mkdir(parents=True,exist_ok=True)
def parse(log,prompt):
    pos=log.find(prompt)
    if pos<0: return None,'prompt_missing'
    s=log[pos+len(prompt):].lstrip()
    if s.startswith('```'):s=s[s.find('\n')+1:].lstrip()
    def bad(x):raise ValueError('non-JSON numeric constant '+x)
    try:return json.JSONDecoder(parse_constant=bad).raw_decode(s)[0],None
    except Exception as e:return None,str(e)
rows=[]
for size in ('2b','4b'):
    for subset in ('openimages','additional','meals','synthetic2d'):
        p=src/f'qwen-{size}-{subset}-v1';prompt=json.loads((p/'config.json').read_text())['prompt']
        saved={x['image_id']:x for x in json.loads((p/'format-analysis.json').read_text())}
        for run in map(json.loads,(p/'runs.jsonl').read_text().splitlines()):
            text=(p/run['log']).read_text(encoding='utf-8');obj,error=parse(text,prompt)
            kind=type(obj).__name__ if obj is not None else 'parse_error';shapes=[];keys=[];nodes=[]
            if isinstance(obj,list):
                shapes.append('top_level_list');nodes=obj
            elif isinstance(obj,dict):
                keys=sorted(obj.keys());nodes=obj.get('nodes',[]) if isinstance(obj.get('nodes'),list) else []
                if not isinstance(obj.get('nodes'),list):shapes.append('nodes_not_array')
                if not isinstance(obj.get('edges'),list):shapes.append('edges_not_array')
            if nodes and all(isinstance(x,dict) for x in nodes):
                boxkeys=collections.Counter(k for x in nodes for k in x if 'bbox' in k.lower())
            else:boxkeys={}
            rows.append({'model':size,'subset':subset,'image_id':run['image_id'],'saved_json_valid':saved[run['image_id']]['json_valid'],'saved_schema_valid':saved[run['image_id']]['schema_valid'],'parsed_type':kind,'top_level_keys':keys,'observed_shape':shapes,'bbox_key_counts':dict(boxkeys),'parse_error':error,'log':str((p/run['log']).relative_to(root))})
conditioned=[]
for size in ('2b','4b'):
    p=src/f'qwen-{size}-conditioned-v1'
    for run in map(json.loads,(p/'runs.jsonl').read_text().splitlines()):
        i=run['id'];cfg=json.loads((p/(i+'-input.json')).read_text(encoding='utf-8'));obj,error=parse((p/run['log']).read_text(encoding='utf-8'),cfg['prompt'])
        inner=obj[0] if isinstance(obj,list) and len(obj)==1 else obj
        if isinstance(obj,list) and all(isinstance(v,dict) and all(k in v for k in ('subject_id','predicate','object_id')) for v in obj):
            edges=obj;shape='edge_array'
        else:
            edges=inner.get('edges') if isinstance(inner,dict) else None
            shape='singleton_wrapper' if isinstance(obj,list) and len(obj)==1 else 'object'
        allowed={'on':{'on','is on','is_on'},'holds':{'holds','holding'}}
        gt={'1a04c113301b09f8':'on','71c3ba0d76771bd1':'holds','d90df9e98df1fc17':'on','e990dc4d8efe963c':'on'}[i]
        matches=[e for e in edges or [] if e.get('subject_id')=='n1' and e.get('object_id')=='n2' and str(e.get('predicate','')).strip().lower() in allowed[gt]]
        conditioned.append({'model':size,'image_id':i,'parsed_type':type(obj).__name__ if obj is not None else 'parse_error','shape':shape,'singleton_array_wrapper':isinstance(obj,list) and len(obj)==1,'edges_if_unwrapped':edges,'conservative_normalized_gt_match':bool(matches),'parse_error':error})
payload={'scope':'independent post-hoc audit of saved logs; no original result changed','records':rows,'conditioned':conditioned}
(out/'saved-output-audit.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
for size in ('2b','4b'):
    x=[r for r in rows if r['model']==size]
    print(size,'parsed types:',dict(collections.Counter(r['parsed_type'] for r in x)))
    print(size,'bbox keys:',dict(collections.Counter({k:sum(r['bbox_key_counts'].get(k,0) for r in x) for k in {k for r in x for k in r['bbox_key_counts']}})))
    c=[r for r in conditioned if r['model']==size];print(size,'conditioned wrappers:',sum(r['singleton_array_wrapper'] for r in c),'edges:',[r['edges_if_unwrapped'] for r in c])
