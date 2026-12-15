"""CPU-only replay and count scoring for the separate direct holdout run."""
import argparse
import csv
import importlib.util
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

import trial

HERE, ROOT, DEST, RUN = trial.HERE, trial.ROOT, trial.DEST, trial.RUN
HOLDOUT=HERE.parent
EXP=ROOT/'experiments/016'
GRAPH=EXP/'bin_media/graph_compare'
REPORT=HERE/'reports'/RUN
sys.path.insert(0,str(HOLDOUT))
sys.path.insert(0,str(GRAPH))
# trace_graph's absolute 'trial' means its own graph trial, not this folder's trial.
saved=sys.modules.get('trial')
try:
    sys.modules['trial']=trial.GRAPH
    with patch.dict(os.environ,{}):
        spec=importlib.util.spec_from_file_location('_bin_direct_trace',GRAPH/'trace_graph.py')
        trace=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trace)
finally:
    sys.modules['trial']=saved
with patch.dict(os.environ,{}):
    import transfer
    import transfer_score
    from archive import Archive
    from sg_log import digest, sha, packed


def need(value, message):
    if not value: raise ValueError(message)


def validate_run(folder,cfg):
    arc=Archive(folder)
    need(arc.name==RUN and {k:v for k,v in arc.cfg.items() if k!='assets'}==cfg, 'different run or config')
    need(digest(arc.cfg['assets'])==cfg['assets_digest'],'different assets')
    ids=[s['id'] for s in cfg['sources']]
    expected={c+'/'+i for i in ids for c in trial.CODES}
    need(len(ids)==len(set(ids))==40 and len(expected)==80 and set(arc.tasks)==set(arc.pred)==expected,
         'requires all 80 tasks and exported predictions')
    observations=[]
    for item in cfg['sources']:
        raw=arc.raw(item['id'])
        for code in trial.CODES:
            tid=code+'/'+item['id']; t=arc.tasks[tid]; row=arc.row(tid)
            need(t['state']=='finished' and not t.get('reused_from') and not t.get('cacheable') and
                 t['parent_task_ids']==[], 'nonterminal, reused, or unexpected parent: '+tid)
            req,out,ref,_=arc.evidence(tid)
            need(req==trial.make(code,raw) and not row['nodes'] and not row['edges'],'request or export differs: '+tid)
            proof=trace.validate_call(arc,row,raw,req,out,ref,code[-1])
            if row['outcome']=='ok':
                count=trial.GRAPH.number(out['data'])
                need(row['direct_count']==out['count']==count,'count changed: '+tid)
            else:
                need(row['direct_count'] is None,'failed result used as count: '+tid)
                count=None
            observations.append({'id':item['id'],'condition':code,'task_id':tid,'source_sha256':item['sha256'],
                                 'outcome':row['outcome'],'count':count,'evidence':proof})
    arc.check_pin()
    return observations,{'files':arc.pin,'config':arc.fp,'selected_tasks_sha256':digest(
        [trace.selected(arc,k) for k in sorted(expected)]),'predictions_sha256':digest(observations)}


def read_baseline(path,docs):
    with Path(path).open(encoding='utf8',newline='') as f:
        records=[r for r in csv.DictReader(f,delimiter='\t') if r['parent']=='R2-D' and r['policy'] in ('original','full')]
    need(len(records)==80,'baseline needs 40 rows per policy')
    out={}
    for r in records:
        ident=r['image']; policy=r['policy']; key=(ident,policy)
        need(ident in docs and key not in out,'bad or duplicate baseline id')
        doc=docs[ident]
        need(int(r['scene'])==doc['scene'] and r['view']==doc['view'] and int(r['expected'])==doc['quantity'],
             'baseline truth or view mismatch')
        n=int(r['count'])
        need(n>=0 and int(r['absolute_error'])==abs(n-doc['quantity']) and
             int(r['count_exact'])==int(n==doc['quantity']),'baseline count mismatch')
        out[key]=n
    need(set(out)=={(i,p) for i in docs for p in ('original','full')},'missing baseline')
    return out


def score(observations,docs,baseline):
    need(len(docs)==40 and len(observations)==80,'missing image or direct result')
    rows=[]; seen=set()
    for x in observations:
        i=x['id']; c=x['condition']; key=(i,c)
        need(i in docs and c in trial.CODES and key not in seen,'duplicate/foreign direct result')
        seen.add(key); doc=docs[i]; n=x['count']; actual=doc['quantity']
        need((n is not None)==(x['outcome']=='ok'),'invalid outcome/count')
        need(n is None or type(n) is int and n>=0,'invalid direct count')
        for condition,value,status in ((c,n,x['outcome']),('R2-D/original',baseline[i,'original'],'ok'),
                                       ('R2-D/full',baseline[i,'full'],'ok')):
            # Baselines are shared between C-Q and C-G; emit them once.
            if condition.startswith('R2-D/') and c!='C-Q': continue
            rows.append({'id':i,'scene':doc['scene'],'view':doc['view'],'condition':condition,'outcome':status,
                         'expected':actual,'count':value,'returned':value is not None,
                         'exact':value==actual if value is not None else False,
                         'absolute_error':abs(value-actual) if value is not None else None})
    need(len(rows)==160 and seen=={(i,c) for i in docs for c in trial.CODES},'incomplete scoring matrix')
    return rows


def summarize(rows):
    groups=defaultdict(list)
    for r in rows: groups[r['condition']].append(r)
    result={}
    for cond,group in groups.items():
        need(len(group)==40 and len({r['id'] for r in group})==40,'missing result images')
        returned=[r for r in group if r['returned']]
        layouts=defaultdict(list)
        for row in group: layouts[row['scene']].append(row)
        need(len(layouts)==20 and all(len(v)==2 and len({r['view'] for r in v})==2 for v in layouts.values()),
             'invalid paired views')
        paired_available=sum(all(x['returned'] for x in pair) for pair in layouts.values())
        result[cond]={'images':40,'returned':len(returned),'failure':40-len(returned),
                      'outcomes':dict(Counter(x['outcome'] for x in group)),
                      'exact':sum(x['exact'] for x in group),
                      'mae':sum(x['absolute_error'] for x in returned)/len(returned) if returned else None,
                      'layouts':20,'both_returned':paired_available,
                      'both_exact':sum(all(x['returned'] and x['exact'] for x in pair) for pair in layouts.values())}
    need(set(groups)=={'C-Q','C-G','R2-D/original','R2-D/full'},'unexpected scoring condition')
    return result


def paired(rows):
    table={(r['id'],r['condition']):r for r in rows};out={}
    ids=sorted({r['id'] for r in rows})
    for model in trial.CODES:
        for base in ('R2-D/original','R2-D/full'):
            pair=[(table[i,base],table[i,model]) for i in ids]
            common=[(a,b) for a,b in pair if a['returned'] and b['returned']]
            out[base+' -> '+model]={'compared':len(common),
                'mae_change':sum(b['absolute_error']-a['absolute_error'] for a,b in common)/len(common) if common else None,
                'better':sum(b['absolute_error']<a['absolute_error'] for a,b in common),
                'worse':sum(b['absolute_error']>a['absolute_error'] for a,b in common),
                'exact_gained':sum(b['exact'] and not a['exact'] for a,b in common),
                'exact_lost':sum(a['exact'] and not b['exact'] for a,b in common)}
    return out


def main(save=False):
    cfg=trial.planning()
    observations,proof=validate_run(DEST,cfg)
    # Only after all 80 predictions and their raw sources are sealed do we open the truth.
    holdcfg=transfer.planning()
    docs=transfer_score.references(holdcfg)
    need({x['id'] for x in cfg['sources']}==set(docs),'different holdout images')
    source=HOLDOUT/'reports-v1/frames.tsv'
    baseline=read_baseline(source,docs)
    scored=score(observations,docs,baseline)
    summary=summarize(scored)
    need(summary['R2-D/original']['exact']==2 and summary['R2-D/original']['mae']==4.2 and
         summary['R2-D/full']['exact']==10 and summary['R2-D/full']['mae']==1.6 and
         summary['R2-D/full']['both_exact']==2,'baseline differs from original report')
    def jsonl(rows): return b''.join(packed(r)+b'\n' for r in rows)
    files={'observations.jsonl':jsonl(observations),'scores.jsonl':jsonl(scored)}
    result={'run':RUN,'split':'development','run_proof':proof,'baseline_frames_sha256':sha(source),
            'truth_mapping_sha256':sha(HOLDOUT/'mapping.jsonl'),
            'hashes':{k:digest(v) for k,v in files.items()},'groups':summary,'comparisons':paired(scored)}
    files['summary.json']=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    if save: REPORT.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        p=REPORT/name
        if save and not p.exists(): p.write_bytes(data)
        need(p.is_file() and p.read_bytes()==data,'missing or changed report: '+name)
    need({p.name for p in REPORT.iterdir()}==set(files),'unexpected report files')
    print('verified',RUN,len(observations),'direct outputs',digest(files['summary.json']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--save',action='store_true')
    main(parser.parse_args().save)
