"""Exploratory relation check; accepts only matching directed visible GT edge."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
gt={r['id']:r['relations'][0]['RelationshipLabel'] for r in json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))['records'] if r['dataset']=='openimages-v6-validation'}
for size in ('2b','4b'):
    folder=root/'results'/f'qwen-{size}-conditioned-v1';rows=[]
    for run in map(json.loads,(folder/'runs.jsonl').read_text().splitlines()):
        i=run['id'];inp=json.loads((folder/(i+'-input.json')).read_text(encoding='utf-8'));log=(folder/(i+'.log')).read_text(encoding='utf-8');pos=log.find(inp['prompt']);row={'image_id':i,'json_valid':False,'schema_valid':False,'expected_gt_relation':gt[i]}
        try:
            if pos<0:raise ValueError('prompt missing')
            s=log[pos+len(inp['prompt']):].lstrip()
            if s.startswith('```'):s=s[s.find('\n')+1:].lstrip()
            def reject(v):raise ValueError('non-JSON constant '+v)
            obj,_=json.JSONDecoder(parse_constant=reject).raw_decode(s);row['json_valid']=True
            edges=obj.get('edges') if isinstance(obj,dict) else None
            if not isinstance(edges,list):raise ValueError('edges array missing')
            if not all(isinstance(e,dict) and e.get('subject_id') in ('n1','n2') and e.get('object_id') in ('n1','n2') and isinstance(e.get('predicate'),str) for e in edges):raise ValueError('invalid edge fields or IDs')
            row['schema_valid']=True
            accepted={'holds':{'holds','holding'},'on':{'on'}}.get(gt[i],{gt[i]})
            row['directed_gt_relation_recalled']=any(e['subject_id']=='n1' and e['object_id']=='n2' and e['predicate'].lower().strip() in accepted for e in edges)
            row['edges']=edges
        except Exception as e:row['error']=str(e)
        rows.append(row)
    (folder/'analysis.json').write_text(json.dumps({'scope':'post-hoc exact predicate mapping; one positive per image; no precision claim','records':rows},indent=2),encoding='utf-8')
