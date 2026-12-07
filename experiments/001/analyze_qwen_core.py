"""Report strict raw JSON/edge/box validity without repairing model output."""
import json,math,sys
from pathlib import Path
root=Path(__file__).resolve().parent
subset=sys.argv[1] if len(sys.argv)>1 else 'openimages'
assert subset in ('openimages','additional','meals','synthetic2d')
for size in ('2b','4b'):
    folder=root/'results'/f'qwen-{size}-{subset}-v1';rows=[]
    for run in map(json.loads,(folder/'runs.jsonl').read_text(encoding='utf-8').splitlines()):
        s=(folder/run['log']).read_text(encoding='utf-8');prompt=json.loads((folder/'config.json').read_text(encoding='utf-8'))['prompt']
        pos=s.find(prompt)
        if pos<0: raise ValueError('prompt not found in log')
        s=s[pos+len(prompt):].lstrip()
        if s.startswith('```'):
            s=s[s.find('\n')+1:].lstrip()
        row={'image_id':run['image_id'],'json_valid':False,'schema_valid':False}
        try:
            def reject_constant(value):raise ValueError('non-JSON numeric constant: '+value)
            obj,_=json.JSONDecoder(parse_constant=reject_constant).raw_decode(s);row['json_valid']=True
            if not isinstance(obj,dict):raise ValueError('top-level JSON must be object')
            nodes=obj.get('nodes');edges=obj.get('edges')
            if not isinstance(nodes,list) or not isinstance(edges,list):raise ValueError('nodes and edges must be arrays')
            ids=[str(n['id']) for n in nodes]; problems=[]
            if len(ids)!=len(set(ids)):problems.append('duplicate_node_id')
            for n in nodes:
                if not isinstance(n.get('label'),str) or not n['label'].strip():problems.append('invalid_label')
                b=n.get('bbox_xyxy_0_to_1000')
                if not isinstance(b,list) or len(b)!=4 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=1000 for v in b) or not (b[0]<b[2] and b[1]<b[3]):problems.append('invalid_bbox')
            for e in edges:
                if not isinstance(e.get('predicate'),str) or not e['predicate'].strip():problems.append('invalid_predicate')
                if str(e.get('subject_id')) not in ids or str(e.get('object_id')) not in ids:problems.append('dangling_edge')
            row.update({'node_count':len(nodes),'edge_count':len(edges),'problems':problems,'schema_valid':not problems})
        except Exception as e:row['error']=str(e)
        rows.append(row)
    (folder/'format-analysis.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
