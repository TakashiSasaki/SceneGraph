"""Replay dense synthetic counting requests and score frozen reference objects."""
import argparse
import importlib.util
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import trial

HERE,ROOT,DEST,RUN=trial.HERE,trial.ROOT,trial.DEST,trial.RUN
EXP=ROOT/'experiments/016'
REFERENCE=EXP/'dense_media/reference.jsonl'
REPORT=HERE/'reports'/RUN
GRAPH=EXP/'bin_media/graph_compare'
# trace_graph imports graph_compare/trial.py by the generic name "trial".
saved=sys.modules.get('trial')
try:
    sys.modules['trial']=trial.GRAPH
    with patch.dict(os.environ,{}):
        spec=importlib.util.spec_from_file_location('_dense_count_trace',GRAPH/'trace_graph.py')
        trace=importlib.util.module_from_spec(spec);spec.loader.exec_module(trace)
finally:
    if saved is None:sys.modules.pop('trial',None)
    else:sys.modules['trial']=saved
with patch.dict(os.environ,{}):
    from archive import Archive
    from sg_log import digest,sha,packed


def need(condition,message):
    if not condition:raise ValueError(message)


def validate_run(folder,cfg):
    """Reconstruct image, request, selected attempt, wire payload and response."""
    arc=Archive(folder)
    need(arc.name==RUN and {k:v for k,v in arc.cfg.items() if k!='assets'}==cfg,'changed run config')
    need(digest(arc.cfg['assets'])==cfg['assets_digest'],'changed model/runtime assets')
    ids=[s['id'] for s in cfg['sources']]
    expected={c+'/'+i for i in ids for c in trial.CODES}
    need(len(ids)==len(set(ids))==32 and len(expected)==128 and set(arc.tasks)==set(arc.pred)==expected,
         'requires all 128 terminal tasks and exports')
    planned={x['task_id']:x for x in trial.stream_rows(trial.TASKS)}
    need(len(planned)==128 and set(planned)==expected,'planned request set changed')
    observations=[]
    for src in cfg['sources']:
        raw=arc.raw(src['id'])
        for code in trial.CODES:
            tid=code+'/'+src['id']; task=arc.tasks[tid]; row=arc.row(tid)
            need(task['state']=='finished' and not task.get('reused_from') and
                 not task.get('cacheable') and task['parent_task_ids']==[] and
                 task['input_artifact_ids']==[src['sha256']],'unexpected task state or inputs: '+tid)
            req,out,ref,duration=arc.evidence(tid)
            expected_req=trial.make(code,raw)
            need(req==expected_req and digest(req)==planned[tid]['request'] and
                 trace.payload_sha(req,raw)==planned[tid]['canonical'],
                 'changed request or wire bytes: '+tid)
            need(not row.get('nodes') and not row.get('edges'),'unexpected graph: '+tid)
            proof=trace.validate_call(arc,row,raw,req,out,ref,code[-1])
            need(duration is None or (type(duration) in (int,float) and math.isfinite(duration)
                 and duration>=0),'invalid attempt duration: '+tid)
            proof['duration_s']=duration
            count=classes=None
            if row['outcome']=='ok':
                if code.startswith('B-'):
                    classes=trial.categories(out['data'])
                    count=sum(classes.values())
                    need(row['class_counts']==out['class_counts']==classes and
                         row['direct_count']==out['count']==count,'changed per-class count: '+tid)
                else:
                    count=trial.number(out['data'])
                    need(row['direct_count']==out['count']==count and
                         row['class_counts'] is None,'changed total count: '+tid)
            else:
                need(row['direct_count'] is None and row['class_counts'] is None,
                     'failed result used in scoring: '+tid)
            observations.append(dict(id=src['id'],condition=code,task_id=tid,
                source_sha256=src['sha256'],outcome=row['outcome'],count=count,
                class_counts=classes,evidence=proof))
    arc.check_pin()
    return observations,dict(files=arc.pin,config=arc.fp,
        selected_tasks_sha256=digest([trace.selected(arc,k) for k in sorted(expected)]),
        predictions_sha256=digest(observations))


def references(path,ids):
    """Load synthetic truth only after predictions have been validated."""
    before=sha(path)
    rows=list(trial.stream_rows(path))
    byid={x['id']:x for x in rows}
    need(len(rows)==len(byid)==32 and set(byid)==set(ids),'reference image IDs differ')
    result={}
    for i,r in byid.items():
        need(isinstance(r['objects'],list),'reference objects must be a list')
        counts={k:0 for k in trial.CLASSES}
        for obj in r['objects']:
            need(obj['label'] in counts,'unknown reference class')
            box=obj['bbox']
            need(isinstance(box,list) and len(box)==4 and all(type(n) in (int,float) for n in box) and
                 0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1,'invalid reference bbox')
            counts[obj['label']]+=1
        result[i]=dict(count=len(r['objects']),class_counts=counts)
    need(sha(path)==before,'reference changed during read')
    return result,before


def score(observations,truth):
    need(len(truth)==32 and len(observations)==128,'incomplete inputs')
    seen=set(); rows=[]
    for x in observations:
        i,c=x['id'],x['condition'];key=(i,c)
        need(i in truth and c in trial.CODES and key not in seen,'foreign or duplicate prediction')
        seen.add(key);ok=x['outcome']=='ok';value=x['count'];classes=x['class_counts']
        need((value is not None)==ok and (value is None or type(value) is int and value>=0),
             'invalid total count or status')
        need((classes is not None)==(ok and c.startswith('B-')),'invalid class-count status')
        metrics=[('total',truth[i]['count'],value)]
        if c.startswith('B-'):
            if classes is not None:
                classes=trial.categories(classes)
                need(sum(classes.values())==value,'class/total disagreement')
            metrics += [(k,truth[i]['class_counts'][k],None if classes is None else classes[k]) for k in trial.CLASSES]
        for metric,actual,pred in metrics:
            rows.append(dict(id=i,condition=c,metric=metric,outcome=x['outcome'],expected=actual,
                count=pred,returned=pred is not None,exact=pred==actual if pred is not None else False,
                absolute_error=abs(pred-actual) if pred is not None else None))
    need(seen=={(i,c) for i in truth for c in trial.CODES} and len(rows)==384,'missing score rows')
    return rows


def summarize(rows):
    summary={}
    scopes=[(c,'total') for c in trial.CODES]+[(c,k) for c in trial.CODES if c.startswith('B-') for k in trial.CLASSES]
    for c,metric in scopes:
        group=[r for r in rows if r['condition']==c and r['metric']==metric]
        need(len(group)==32 and len({r['id'] for r in group})==32,'missing score rows')
        returned=[r for r in group if r['returned']]
        summary[c+'/'+metric]=dict(images=32,returned=len(returned),failure=32-len(returned),
            outcomes=dict(Counter(r['outcome'] for r in group)),
            exact=sum(r['exact'] for r in group),
            mae=sum(r['absolute_error'] for r in returned)/len(returned) if returned else None)
    for c in (x for x in trial.CODES if x.startswith('B-')):
        group=[r for r in rows if r['condition']==c and r['metric'] in trial.CLASSES]
        perid={i:[r for r in group if r['id']==i] for i in {r['id'] for r in group}}
        need(len(perid)==32 and all(len(v)==4 for v in perid.values()),'missing category scores')
        summary[c+'/all_classes']=dict(images=32,returned=sum(all(r['returned'] for r in v) for v in perid.values()),
            exact=sum(all(r['returned'] and r['exact'] for r in v) for v in perid.values()))
    return summary


def paired(rows):
    table={(r['id'],r['condition'],r['metric']):r for r in rows}
    ids=sorted({r['id'] for r in rows});result={}
    for left,right in [('C-Q','B-Q'),('C-G','B-G'),('C-Q','C-G'),('B-Q','B-G')]:
        pairs=[(table[i,left,'total'],table[i,right,'total']) for i in ids]
        valid=[(a,b) for a,b in pairs if a['returned'] and b['returned']]
        result[left+' -> '+right]=dict(compared=len(valid),
            mae_change=sum(b['absolute_error']-a['absolute_error'] for a,b in valid)/len(valid) if valid else None,
            better=sum(b['absolute_error']<a['absolute_error'] for a,b in valid),
            worse=sum(b['absolute_error']>a['absolute_error'] for a,b in valid),
            exact_gained=sum(b['exact'] and not a['exact'] for a,b in valid),
            exact_lost=sum(a['exact'] and not b['exact'] for a,b in valid))
    return result


def main(save=False):
    cfg=trial.planning()
    observations,proof=validate_run(DEST,cfg)
    truth,ref_sha=references(REFERENCE,[s['id'] for s in cfg['sources']])
    need(ref_sha==cfg['reference_sha256'],'reference differs from frozen plan')
    scored=score(observations,truth)
    files={'observations.jsonl':b''.join(packed(x)+b'\n' for x in observations),
           'scores.jsonl':b''.join(packed(x)+b'\n' for x in scored)}
    result=dict(run=RUN,split='development',run_proof=proof,reference_sha256=ref_sha,
        hashes={k:digest(v) for k,v in files.items()},groups=summarize(scored),comparisons=paired(scored))
    files['summary.json']=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    if save:REPORT.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        path=REPORT/name
        if save and not path.exists():path.write_bytes(data)
        need(path.is_file() and path.read_bytes()==data,'missing or changed report: '+name)
    need({p.name for p in REPORT.iterdir()}==set(files),'unexpected report files')
    print('verified',RUN,len(observations),'direct responses',digest(files['summary.json']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--save',action='store_true')
    main(p.parse_args().save)
