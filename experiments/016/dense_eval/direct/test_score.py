"""CPU-only synthetic checks for dense direct-count scoring."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import requests
import score


def fixture():
    docs={};observations=[]
    for n in range(32):
        ident=f'fixture{n:02d}'
        actual={'bottle':n%3,'box':1,'can':0,'pouch':2}
        docs[ident]={'count':sum(actual.values()),'class_counts':actual}
        for code in score.trial.CODES:
            failed=(n==0 and code=='B-Q')
            classes=dict(actual) if code.startswith('B-') and not failed else None
            count=None if failed else sum(actual.values())+(1 if code=='C-G' else 0)
            observations.append(dict(id=ident,condition=code,count=count,class_counts=classes,
                                     outcome='failed' if failed else 'ok'))
    return observations,docs


class Scoring(unittest.TestCase):
    def test_scoring_rejects_reference_hash_drift_before_writing(self):
        obs,truth=fixture()
        cfg={'sources':[{'id':i} for i in truth],'reference_sha256':'frozen'}
        with patch.object(score.trial,'planning',return_value=cfg), \
             patch.object(score,'validate_run',return_value=(obs,{})), \
             patch.object(score,'references',return_value=(truth,'different')):
            with self.assertRaisesRegex(ValueError,'reference differs'):
                score.main(save=True)

    def test_total_classes_and_missing_denominators(self):
        obs,truth=fixture();rows=score.score(obs,truth)
        self.assertEqual(len(rows),384)
        groups=score.summarize(rows);pairs=score.paired(rows)
        self.assertEqual((groups['C-Q/total']['returned'],groups['C-Q/total']['exact']), (32,32))
        self.assertEqual((groups['C-G/total']['exact'],groups['C-G/total']['mae']),(0,1))
        self.assertEqual((groups['B-Q/total']['returned'],groups['B-Q/all_classes']['exact']),(31,31))
        self.assertEqual(groups['B-G/can']['exact'],32)
        self.assertEqual(pairs['C-Q -> B-Q']['compared'],31)

    def test_missing_duplicate_boolean_and_wrong_sum(self):
        obs,truth=fixture()
        with self.assertRaises(ValueError):score.score(obs[:-1],truth)
        with self.assertRaises(ValueError):score.score(obs[:-1]+[obs[0]],truth)
        obs[0].update(count=False,outcome='ok')
        with self.assertRaises(ValueError):score.score(obs,truth)
        obs,truth=fixture();item=next(x for x in obs if x['condition']=='B-G')
        item['count']+=1
        with self.assertRaises(ValueError):score.score(obs,truth)

    def test_truth_is_exactly_frozen_images_and_valid_boxes(self):
        ids=[f'fixture{n:02d}' for n in range(32)]
        data=[dict(id=i,objects=[dict(label='box',bbox=[.1,.2,.5,.9])]) for i in ids]
        temp=score.HERE/'.local';temp.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temp) as folder:
            path=Path(folder)/'truth.jsonl'
            def put():path.write_text(''.join(json.dumps(x)+'\n' for x in data),encoding='utf8')
            put();docs,_=score.references(path,ids)
            self.assertEqual(docs[ids[0]],dict(count=1,class_counts={'bottle':0,'box':1,'can':0,'pouch':0}))
            data[0]['objects'][0]['bbox']=[0,0,1.1,1];put()
            with self.assertRaises(ValueError):score.references(path,ids)
            data[0]['objects'][0]['bbox']=[0,0,.5,.5];data[-1]['id']=data[0]['id'];put()
            with self.assertRaises(ValueError):score.references(path,ids)


class Replay(unittest.TestCase):
    def test_real_journal_wire_replay_with_simulated_servers(self):
        cfg=score.trial.planning()
        cfg=dict(cfg,assets_digest=score.digest({'fake':'fixture'}))
        tmp=score.HERE/'.local';tmp.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp) as folder:
            dest=Path(folder)/score.RUN
            full=dict(cfg,assets={'fake':'fixture'})
            score.trial.write(dest/'manifest.json',dict(run_id=score.RUN,split='development',
                              config=full,config_sha256=score.digest(full)))
            log=score.trial.Journal(dest,score.digest(full))
            score.trial.reserve(log,cfg)
            class Stub:
                def __init__(self,model):
                    self.m=model;self.calls=0
                    self.folder=dest/'servers'/(model+'-abcdef012345')
                    self.url='http://localhost.invalid';self.client=SimpleNamespace(post=self.post)
                    index=0 if model=='Q' else 2
                    self.model,proj=[x['path'] for x in score.trial.GRAPH.r.v.WEIGHTS[index:index+2]]
                    score.trial.write(self.folder/'start.json',dict(cmd=[str(score.trial.GRAPH.r.v.BINARY),
                                      '-m',self.model,'--mmproj',proj]))
                    score.trial.write(self.folder/'props.json',dict(model_path=self.model))
                def call(self,*args):return score.trial.GRAPH.r.v.Server.call(self,*args)
                def post(self,url,**opts):
                    self.calls+=1
                    body=json.loads(opts['data'])
                    prompt=body['messages'][0]['content'][1]['text']
                    value=({'count':3} if prompt==score.trial.GRAPH.COUNT
                           else {'bottle':1,'box':2,'can':0,'pouch':0})
                    response=requests.Response();response.status_code=200
                    response._content=score.trial.packed(dict(model=self.model,choices=[
                        dict(finish_reason='stop',message=dict(content=json.dumps(value)))]))
                    return response
            for phase in 'QG':
                server=Stub(phase)
                score.trial.process(log,cfg,score.trial.todo(log,phase),server)
                self.assertEqual(server.calls,64)
            score.trial.export(log,cfg)
            observations,_=score.validate_run(dest,cfg)
            self.assertEqual(len(observations),128)
            self.assertTrue(all(x['count']==3 for x in observations))
            self.assertTrue(all(type(x['evidence']['duration_s']) in (int,float) and
                                x['evidence']['duration_s']>=0 for x in observations))
            response=next(dest.rglob('response.bin'));response.write_bytes(b'tampered')
            with self.assertRaises(ValueError):score.validate_run(dest,cfg)

    def test_replay_requires_128_and_matches_json_and_wire(self):
        image=b'fixture image'
        sources=[dict(id=f'fixture{i:02d}',sha256=score.digest(image)) for i in range(32)]
        cfg={'sources':sources,'assets_digest':score.digest({'weights':'fixed'})}
        planned=[]
        for src in sources:
            for c in score.trial.CODES:
                req=score.trial.make(c,image)
                planned.append(dict(task_id=c+'/'+src['id'],request=score.digest(req),
                                    canonical=score.trace.payload_sha(req,image)))
        class Fake:
            def __init__(self,_):
                self.name=score.RUN;self.cfg=dict(cfg,assets={'weights':'fixed'})
                self.fp='fingerprint';self.pin={'manifest':'hash'};self.tasks={};self.pred={}
                for src in sources:
                    for code in score.trial.CODES:
                        tid=code+'/'+src['id'];classes={'bottle':1,'box':2,'can':0,'pouch':0} if code.startswith('B-') else None
                        self.tasks[tid]=dict(state='finished',parent_task_ids=[],input_artifact_ids=[src['sha256']])
                        self.pred[tid]=dict(task_id=tid,condition=code,id=src['id'],outcome='ok',nodes=[],edges=[],
                                            direct_count=3,class_counts=classes)
            def raw(self,_):return image
            def row(self,tid):return self.pred[tid]
            def evidence(self,tid):
                c=tid.split('/')[0]; classes={'bottle':1,'box':2,'can':0,'pouch':0}
                data=classes if c.startswith('B-') else {'count':3}
                result={'data':data,'count':3}
                if c.startswith('B-'):result['class_counts']=classes
                return score.trial.make(c,image),result,'raw/output.json',0
            def check_pin(self):pass
        with patch.object(score,'Archive',Fake),patch.object(score.trial,'stream_rows',return_value=planned), \
             patch.object(score.trace,'validate_call',return_value={'call_status':'ok'}), \
             patch.object(score.trace,'selected',return_value={'state':'finished'}):
            rows,_=score.validate_run(Path('unused'),cfg);self.assertEqual(len(rows),128)
            self.assertTrue(all(x['evidence']['duration_s']==0 for x in rows))
            old=Fake.row
            def changed(self,tid):
                row=dict(old(self,tid));row['direct_count']=999;return row
            with patch.object(Fake,'row',changed):
                with self.assertRaises(ValueError):score.validate_run(Path('unused'),cfg)
            oldinit=Fake.__init__
            def missing(self,p):
                oldinit(self,p);self.pred.pop(next(iter(self.pred)))
            with patch.object(Fake,'__init__',missing):
                with self.assertRaises(ValueError):score.validate_run(Path('unused'),cfg)

if __name__=='__main__':unittest.main()
