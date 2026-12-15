"""Direct counts and category counts on 32 dense synthetic box images."""
import argparse
import importlib.util
import io
import os
import sys
from pathlib import Path
from unittest.mock import patch
from PIL import Image

HERE=Path(__file__).resolve().parent
EXP=HERE.parents[1]
ROOT=HERE.parents[3]
INPUTS=EXP/'dense_media/inputs.jsonl'
REFERENCE=EXP/'dense_media/reference.jsonl'
GRAPH_DIR=EXP/'bin_media/graph_compare'
sys.path.insert(0,str(GRAPH_DIR))
spec=importlib.util.spec_from_file_location('graph_count_trial',GRAPH_DIR/'trial.py')
GRAPH=importlib.util.module_from_spec(spec)
with patch.dict(os.environ,{}):spec.loader.exec_module(GRAPH)
from sg_log import stream_rows

RUN='dense-direct-v1'
DEST=HERE/'.local/runs'/RUN
PLAN=HERE/'plan.json'
TASKS=HERE/'tasks.jsonl'
CLASSES=('bottle','box','can','pouch')
CODES=['C-Q','C-G','B-Q','B-G']
COUNT_CLASSES=("Count the visible individual bottles, boxes, cans, and pouches in the main bin or storage compartment. "
               "Count distinct copies separately even when they look identical. Include partially visible objects. "
               "Exclude the storage compartment itself, objects outside it, and surrounding equipment. "
               "Do not infer hidden contents. Return a JSON object with nonnegative integer counts for "
               "bottle, box, can, and pouch. Use zero when none of a type are visible.")
need,sha,digest,read,write,packed,lines=(GRAPH.need,GRAPH.sha,GRAPH.digest,GRAPH.read,
                                           GRAPH.write,GRAPH.packed,GRAPH.lines)
Journal,lock,utc=GRAPH.Journal,GRAPH.lock,GRAPH.utc

def fixed(path,data,save):
    need(path.resolve().is_relative_to(HERE.resolve()),'output outside direct')
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(data)
    need(path.is_file() and path.read_bytes()==data,'missing or changed '+path.name)

def number(data):
    return GRAPH.number(data)

def categories(data):
    need(isinstance(data,dict) and set(data)==set(CLASSES),'wrong category keys')
    need(all(type(data[k]) is int and data[k]>=0 for k in CLASSES),'invalid category counts')
    return {k:data[k] for k in CLASSES}

def make(condition,raw):
    need(condition in CODES,'unknown condition')
    if condition.startswith('C-'):return GRAPH.direct(condition[-1],raw)
    schema=GRAPH.r.v.obj(**{k:dict(type='integer',minimum=0) for k in CLASSES})
    return GRAPH.r.v.request(condition[-1],COUNT_CLASSES,raw,schema)

def sources(path=INPUTS):
    rows=list(stream_rows(path))
    need(len(rows)==32 and len({r['id'] for r in rows})==len({r['sha256'] for r in rows})==32,
         'need 32 unique image records')
    result=[]
    for r in rows:
        need(set(r)=={'id','path','sha256','width','height'} and r['id']=='z'+r['sha256'][:16],
             'unexpected image metadata')
        relative=Path(r['path']);file=(ROOT/relative).resolve()
        need(not relative.is_absolute() and relative.as_posix()==r['path'] and file.is_relative_to(ROOT),
             'unsafe input path')
        raw=file.read_bytes();need(digest(raw)==r['sha256'],'input hash mismatch')
        with Image.open(io.BytesIO(raw)) as im:
            need(im.format=='PNG' and im.size==(r['width'],r['height'])==(1280,720),'input image mismatch')
            im.verify()
        result.append(dict(r,clip_id=r['id'],frame_id=r['id']+':00000000',t_ms=0,time_s=0.0))
    return result

def schedule(rows):
    tasks=[]
    for src in rows:
        raw=(ROOT/src['path']).read_bytes()
        need(digest(raw)==src['sha256'],'changed input')
        for c in CODES:
            req=make(c,raw)
            tasks.append(dict(task_id=c+'/'+src['id'],condition_id=c,unit_id=src['id'],
                stage='record',parent_task_ids=[],input_artifact_ids=[src['sha256']],
                meta=dict(phase=c[-1],model=c[-1]),request=digest(req),
                canonical=GRAPH.payload_sha(req,raw)))
    return tasks

def planning(save=False):
    rows=sources()
    previous=read(GRAPH_DIR/'plan.json')
    need(previous['direct_prompt']==GRAPH.COUNT and {'C-Q','C-G'}<=set(previous['conditions']),
         'original direct prompt changed')
    original=list(stream_rows(GRAPH_DIR/'tasks.jsonl'))
    for c in ('C-Q','C-G'):
        old=next(x for x in original if x['condition_id']==c)
        s=next(x for x in previous['sources'] if x['id']==old['unit_id'])
        raw=(ROOT/s['path']).read_bytes();req=make(c,raw)
        need(old['request']==digest(req) and old['canonical']==GRAPH.payload_sha(req,raw),
             'original direct schema or wire request changed')
    tasks=schedule(rows)
    need(len(tasks)==128 and len({x['task_id'] for x in tasks})==128,'wrong task count')
    files=[HERE/'trial.py',GRAPH_DIR/'trial.py',EXP/'recognition.py',
           EXP.parent/'015/vision.py',EXP.parent/'015/sg_log.py',EXP.parent/'015/isolation/replay.py']
    cfg=dict(run=RUN,dataset='dense-synthetic-direct',split='development',sources=rows,conditions=CODES,
             expected=128,cache=False,direct_prompt=GRAPH.COUNT,category_prompt=COUNT_CLASSES,
             classes=list(CLASSES),inputs_sha256=sha(INPUTS),reference_sha256=sha(REFERENCE),
             parent_plan=sha(GRAPH_DIR/'plan.json'),
             assets_digest=previous['parents']['wisdom']['assets'],requests=digest(lines(tasks)),
             code={p.relative_to(ROOT).as_posix():sha(p) for p in files})
    fixed(PLAN,packed(cfg)+b'\n',save);fixed(TASKS,lines(tasks),save)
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

def request(server,folder,condition,req,raw):
    result=server.call(folder,req,raw,'count')
    if '_outcome' not in result:
        try:
            if condition.startswith('C-'):result['count']=number(result['data'])
            else:
                result['class_counts']=categories(result['data'])
                result['count']=sum(result['class_counts'].values())
        except (ValueError,KeyError,TypeError) as e:
            result.update(_outcome='invalid',error=str(e))
    return result

def process(log,cfg,pending,server):
    source={s['id']:s for s in cfg['sources']}
    for i,tid in enumerate(pending,1):
        t=log.tasks[tid];c=t['condition_id'];s=source[t['unit_id']]
        need(server.m==c[-1],'wrong model server')
        raw=(ROOT/s['path']).read_bytes()
        need(digest(raw)==s['sha256']==t['input_artifact_ids'][0],'input changed')
        req=make(c,raw)
        log.execute(tid,req,lambda folder:request(server,folder,c,req,raw),cacheable=False)
        if i%5==0 or i==len(pending):print(tid,i,len(pending),flush=True)

def export(log,cfg):
    rows=[]
    for src in cfg['sources']:
        for c in CODES:
            tid=c+'/'+src['id'];t=log.tasks[tid]
            if t['state'] in ('planned','running'):continue
            response=log.result(tid) or {}
            ref=log.artifacts[t['response_artifact_id']]['path'] if 'response_artifact_id' in t else None
            rows.append(dict(log.base,**{k:v for k,v in src.items() if k!='path'},
                condition=c,task_id=tid,source_ref=ref,outcome=t.get('outcome',t['state']),
                text='',nodes=[],edges=[],direct_count=response.get('count'),
                class_counts=response.get('class_counts'),imported=False))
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
        log=Journal(DEST,digest(config));reserve(log,cfg);print(export(log,cfg),flush=True)
        for phase in phases:
            log.append('checks',stage=phase,event='start',pid=os.getpid(),argv=sys.argv)
            try:
                pending=todo(log,phase)
                if pending:
                    with GRAPH.r.monitor(log,phase),GRAPH.r.v.Server(phase,DEST).running() as server:
                        process(log,cfg,pending,server)
            except BaseException as ex:
                log.append('checks',stage=phase,event='error',message=str(ex));raise
            finally:print(phase,export(log,cfg),flush=True)
            log.append('checks',stage=phase,event='end')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=('plan','check','all','Q','G'))
    a=p.parse_args();cfg=planning(a.stage=='plan')
    if a.stage not in ('plan','check'):launch(cfg,('Q','G') if a.stage=='all' else (a.stage,))
