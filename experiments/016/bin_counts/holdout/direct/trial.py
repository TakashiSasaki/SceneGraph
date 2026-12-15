"""Image-only direct counting on the frozen 40-image follow-up; no detector."""
import argparse
import importlib.util
import os
import sys
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
HOLDOUT=HERE.parent
EXP=HERE.parents[2]
ROOT=HERE.parents[4]
GRAPH_DIR=EXP/'bin_media/graph_compare'
sys.path.insert(0,str(GRAPH_DIR))
spec=importlib.util.spec_from_file_location('graph_count_trial',GRAPH_DIR/'trial.py')
GRAPH=importlib.util.module_from_spec(spec)
with patch.dict(os.environ,{}):
    spec.loader.exec_module(GRAPH)
sys.path.insert(0,str(HOLDOUT))
import transfer
from sg_log import stream_rows

RUN='bin-wisdom-direct-v1'
DEST=HERE/'.local/runs'/RUN
CODES=['C-Q','C-G']
PLAN=HERE/'plan.json'
TASKS=HERE/'tasks.jsonl'
need,sha,digest,read,write,packed,lines=(GRAPH.need,GRAPH.sha,GRAPH.digest,GRAPH.read,
                                           GRAPH.write,GRAPH.packed,GRAPH.lines)
Journal,lock,utc=GRAPH.Journal,GRAPH.lock,GRAPH.utc

def fixed(path,data,save):
    need(path.resolve().is_relative_to(HERE.resolve()),'output outside direct')
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(data)
    need(path.is_file() and path.read_bytes()==data,'missing or changed '+path.name)

def make(condition,raw):
    need(condition in CODES,'unknown direct condition')
    return GRAPH.direct(condition[-1],raw)

def schedule(rows):
    tasks=[]
    for src in rows:
        raw=(ROOT/src['path']).read_bytes()
        need(digest(raw)==src['sha256'],'image hash changed')
        for c in CODES:
            req=make(c,raw)
            tasks.append(dict(task_id=c+'/'+src['id'],condition_id=c,unit_id=src['id'],
                stage='record',parent_task_ids=[],input_artifact_ids=[src['sha256']],
                meta=dict(phase=c[-1],model=c[-1]),request=digest(req),
                canonical=GRAPH.payload_sha(req,raw)))
    return tasks

def planning(save=False):
    parent=transfer.planning()
    rows=parent['sources']
    need(len(rows)==40 and len({r['id'] for r in rows})==len({r['sha256'] for r in rows})==40,
         'unexpected image cohort')
    previous=read(GRAPH_DIR/'plan.json')
    need(previous['direct_prompt']==GRAPH.COUNT and set(CODES)<=set(previous['conditions']),
         'original direct-count prompt changed')
    tasks=schedule(rows)
    need(len(tasks)==80 and len({x['task_id'] for x in tasks})==80,'incorrect tasks')
    # Compare actual request and full canonical wire payload against original C-Q/G definitions.
    original=list(stream_rows(GRAPH_DIR/'tasks.jsonl'))
    for c in CODES:
        same=next(x for x in original if x['condition_id']==c)
        src=next(x for x in previous['sources'] if x['id']==same['unit_id'])
        raw=(ROOT/src['path']).read_bytes()
        req=make(c,raw)
        need(same['request']==digest(req) and same['canonical']==GRAPH.payload_sha(req,raw),
             'original schema, settings or wire request changed')
    files=[HERE/'trial.py',GRAPH_DIR/'trial.py',EXP/'recognition.py',
           EXP.parent/'015/vision.py',EXP.parent/'015/sg_log.py',
           EXP.parent/'015/isolation/replay.py',HOLDOUT/'transfer.py']
    cfg=dict(run=RUN,dataset='bin-wisdom-direct',split='development',sources=rows,
             direct_prompt=GRAPH.COUNT,conditions=CODES,expected=80,cache=False,
             parent_plan=sha(GRAPH_DIR/'plan.json'),source_plan=sha(HOLDOUT/'plan-v2.json'),
             assets_digest=transfer.ASSETS,requests=digest(lines(tasks)),
             code={p.relative_to(ROOT).as_posix():sha(p) for p in files})
    fixed(PLAN,packed(cfg)+b'\n',save)
    fixed(TASKS,lines(tasks),save)
    print('verified',RUN,len(rows),'images',len(tasks),'requests',digest(cfg),flush=True)
    return cfg

def reserve(log,cfg):
    expected=set()
    for src in cfg['sources']:
        for c in CODES:
            tid=c+'/'+src['id']
            log.plan(tid,c,'record',src['id'],parents=[],inputs=[src['sha256']],
                     meta=dict(phase=c[-1],model=c[-1]))
            expected.add(tid)
    need(set(log.tasks)==expected,'wrong task set')

def todo(log,phase):
    return [tid for tid,t in log.tasks.items()
            if t['meta']['phase']==phase and t['state'] in ('planned','running')]

def process(log,cfg,pending,server):
    srcs={s['id']:s for s in cfg['sources']}
    for i,tid in enumerate(pending,1):
        task=log.tasks[tid];c=task['condition_id'];src=srcs[task['unit_id']]
        need(server.m==c[-1],'wrong model server')
        raw=(ROOT/src['path']).read_bytes()
        need(digest(raw)==src['sha256']==task['input_artifact_ids'][0],'input changed')
        req=make(c,raw)
        log.execute(tid,req,lambda folder:GRAPH.request(server,folder,c,req,raw,None),cacheable=False)
        if i%5==0 or i==len(pending):print(tid,i,len(pending),flush=True)

def export(log,cfg):
    rows=[]
    for src in cfg['sources']:
        for c in CODES:
            tid=c+'/'+src['id']; t=log.tasks[tid]
            if t['state'] in ('planned','running'):continue
            response=log.result(tid) or {}
            ref=log.artifacts[t['response_artifact_id']]['path'] if 'response_artifact_id' in t else None
            rows.append(dict(log.base,**{k:v for k,v in src.items() if k!='path'},
                condition=c,task_id=tid,source_ref=ref,outcome=t.get('outcome',t['state']),
                text='',nodes=[],edges=[],direct_count=response.get('count'),imported=False))
    write(log.folder/'predictions.jsonl',lines(rows))
    return log.snapshot()

def launch(cfg,phases):
    need(DEST.resolve()==DEST,'wrong destination')
    with lock(ROOT/'.local/scenegraph.gpu.lock'),lock(DEST/'writer.lock'):
        assets=GRAPH.r.check_model_files()
        need(digest(assets)==cfg['assets_digest'],'changed model or runtime assets')
        config=dict(cfg,assets=assets)
        info=dict(schema_version=1,run_id=RUN,experiment='016',split='development',
                  config_sha256=digest(config),config=config)
        f=DEST/'manifest.json'
        if f.exists():
            old=read(f);need(all(old[k]==v for k,v in info.items()),'run config changed')
        else:
            write(DEST/'sources.jsonl',lines(cfg['sources']))
            write(DEST/'conditions.jsonl',lines([dict(condition=c) for c in CODES]))
            write(f,dict(info,created=utc()))
        log=Journal(DEST,digest(config))
        reserve(log,cfg);print(export(log,cfg),flush=True)
        for phase in phases:
            log.append('checks',stage=phase,event='start',pid=os.getpid(),argv=sys.argv)
            try:
                pending=todo(log,phase)
                if pending:
                    with GRAPH.r.monitor(log,phase),GRAPH.r.v.Server(phase,DEST).running() as server:
                        process(log,cfg,pending,server)
            except BaseException as ex:
                log.append('checks',stage=phase,event='error',message=str(ex));raise
            finally:
                print(phase,export(log,cfg),flush=True)
            log.append('checks',stage=phase,event='end')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('plan','check','all','Q','G'))
    a=p.parse_args();cfg=planning(a.stage=='plan')
    if a.stage not in ('plan','check'):launch(cfg,('Q','G') if a.stage=='all' else (a.stage,))
