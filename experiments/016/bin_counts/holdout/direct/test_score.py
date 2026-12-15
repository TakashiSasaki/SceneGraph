import csv
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests
import score


def fixture():
    docs={}; observations=[]; baseline={}
    for scene in range(20):
        for view in ('low-res','high-res'):
            ident=f'{scene}-{view}'; truth=1+scene%3
            docs[ident]={'id':ident,'scene':scene,'view':view,'quantity':truth}
            baseline[ident,'original']=truth+2
            baseline[ident,'full']=truth
            for c in score.trial.CODES:
                failed=(scene==0 and view=='low-res' and c=='C-Q')
                count=None if failed else truth+(1 if c=='C-G' and scene==1 else 0)
                observations.append({'id':ident,'condition':c,'count':count,'outcome':'failed' if failed else 'ok'})
    return observations,docs,baseline


class Scoring(unittest.TestCase):
    def test_scores_and_paired_denominators(self):
        obs,docs,base=fixture()
        rows=score.score(obs,docs,base)
        s=score.summarize(rows);p=score.paired(rows)
        self.assertEqual(len(rows),160)
        self.assertEqual((s['C-Q']['returned'],s['C-Q']['exact'],s['C-Q']['both_returned'],s['C-Q']['both_exact']),
                         (39,39,19,19))
        self.assertEqual((s['C-G']['returned'],s['C-G']['exact'],s['C-G']['mae']), (40,38,.05))
        self.assertEqual((s['R2-D/full']['both_exact'],s['R2-D/original']['mae']),(20,2))
        self.assertEqual(p['R2-D/full -> C-Q']['compared'],39)
        self.assertEqual(p['R2-D/full -> C-G']['exact_lost'],2)

    def test_missing_duplicate_and_invalid_never_counted(self):
        obs,docs,base=fixture()
        with self.assertRaises(ValueError):score.score(obs[:-1],docs,base)
        with self.assertRaises(ValueError):score.score(obs[:-1]+[obs[0]],docs,base)
        obs[0]['count']=False;obs[0]['outcome']='ok'
        with self.assertRaises(ValueError):score.score(obs,docs,base)

    def test_baseline_requires_same_image_truth_and_camera(self):
        _,docs,base=fixture()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'frames.tsv'
            fields=['image','parent','policy','scene','view','expected','count','absolute_error','count_exact']
            rows=[]
            for (i,policy),n in base.items():
                d=docs[i];rows.append({'image':i,'parent':'R2-D','policy':policy,'scene':d['scene'],
                    'view':d['view'],'expected':d['quantity'],'count':n,
                    'absolute_error':abs(n-d['quantity']),'count_exact':int(n==d['quantity'])})
            def write():
                with path.open('w',encoding='utf8',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=fields,delimiter='\t');w.writeheader();w.writerows(rows)
            write();self.assertEqual(score.read_baseline(path,docs),base)
            rows[0]['view']='unexpected';write()
            with self.assertRaises(ValueError):score.read_baseline(path,docs)
            rows[0]['view']=docs[rows[0]['image']]['view'];rows.pop();write()
            with self.assertRaises(ValueError):score.read_baseline(path,docs)


class Replay(unittest.TestCase):
    def test_real_journal_wire_replay_with_simulated_servers(self):
        cfg=score.trial.planning()
        cfg=dict(cfg,assets_digest=score.digest({'fake':'fixture'}))
        parent=score.HERE/'.local';parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            folder=Path(tmp)/score.RUN
            full=dict(cfg,assets={'fake':'fixture'})
            score.trial.write(folder/'manifest.json',dict(run_id=score.RUN,split='development',
                              config=full,config_sha256=score.digest(full)))
            log=score.trial.Journal(folder,score.digest(full))
            score.trial.reserve(log,cfg)
            class Stub:
                def __init__(self,model):
                    self.m=model;self.calls=0
                    self.folder=folder/'servers'/(model+'-abcdef012345')
                    self.url='http://localhost.invalid'
                    self.client=SimpleNamespace(post=self.post)
                    i=0 if model=='Q' else 2
                    self.model,proj=[w['path'] for w in score.trial.GRAPH.r.v.WEIGHTS[i:i+2]]
                    score.trial.write(self.folder/'start.json',dict(cmd=[str(score.trial.GRAPH.r.v.BINARY),
                                      '-m',self.model,'--mmproj',proj]))
                    score.trial.write(self.folder/'props.json',dict(model_path=self.model))
                def call(self,*args):return score.trial.GRAPH.r.v.Server.call(self,*args)
                def post(self,url,**opts):
                    self.calls+=1
                    response=requests.Response();response.status_code=200
                    response._content=score.trial.packed(dict(model=self.model,choices=[
                        dict(finish_reason='stop',message=dict(content=json.dumps({'count':2})))]))
                    return response
            for phase in 'QG':
                s=Stub(phase);score.trial.process(log,cfg,score.trial.todo(log,phase),s)
                self.assertEqual(s.calls,40)
            score.trial.export(log,cfg)
            observed,_=score.validate_run(folder,cfg)
            self.assertEqual(len(observed),80)
            self.assertTrue(all(x['count']==2 for x in observed))
            response=next(folder.rglob('response.bin'))
            response.write_bytes(b'changed')
            with self.assertRaises(ValueError):score.validate_run(folder,cfg)

    def test_replay_requires_all_80_and_detects_changed_count(self):
        sources=[{'id':str(i),'sha256':score.digest(b'image')} for i in range(40)]
        cfg={'sources':sources,'assets_digest':score.digest({'weights':'fixed'})}
        class Fake:
            def __init__(self,_):
                self.name=score.RUN;self.cfg=dict(cfg,assets={'weights':'fixed'})
                self.fp='fingerprint';self.pin={'manifest':'digest'};self.tasks={};self.pred={}
                for src in sources:
                    for code in score.trial.CODES:
                        tid=code+'/'+src['id']
                        self.tasks[tid]={'state':'finished','parent_task_ids':[]}
                        self.pred[tid]={'task_id':tid,'condition':code,'id':src['id'],
                                        'outcome':'ok','nodes':[],'edges':[],'direct_count':2}
            def raw(self,_):return b'image'
            def row(self,tid):return self.pred[tid]
            def evidence(self,tid):return score.trial.make(tid.split('/')[0],b'image'),{'data':{'count':2},'count':2},'raw/response',0
            def check_pin(self):pass
        with patch.object(score,'Archive',Fake),patch.object(score.trace,'validate_call',return_value={'call_status':'ok'}), \
             patch.object(score.trace,'selected',return_value={'state':'finished'}):
            rows,_=score.validate_run(Path('ignored'),cfg)
            self.assertEqual(len(rows),80)
            old=Fake.row
            def broken(self,tid):
                r=dict(old(self,tid));r['direct_count']=999;return r
            with patch.object(Fake,'row',broken):
                with self.assertRaises(ValueError):score.validate_run(Path('ignored'),cfg)
            oldinit=Fake.__init__
            def missing(self,path):
                oldinit(self,path);self.pred.pop(next(iter(self.pred)))
            with patch.object(Fake,'__init__',missing):
                with self.assertRaises(ValueError):score.validate_run(Path('ignored'),cfg)


if __name__=='__main__':unittest.main()
