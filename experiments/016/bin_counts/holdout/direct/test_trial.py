"""CPU-only tests with existing photos and simulated model responses."""
import tempfile
import unittest
from pathlib import Path
import trial as t

class Fake:
    def __init__(self,model,value):
        self.m,self.value,self.calls=model,value,0
    def call(self,folder,req,raw,stage):
        self.calls+=1
        return {'data':self.value}

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=t.planning()

    def test_all_inputs_and_original_direct_requests(self):
        rows=t.schedule(self.cfg['sources'])
        self.assertEqual(len(rows),80)
        self.assertEqual({r['condition_id'] for r in rows},set(t.CODES))
        self.assertEqual(len({r['unit_id'] for r in rows}),40)
        self.assertEqual(t.digest(t.lines(rows)),self.cfg['requests'])
        self.assertEqual(self.cfg['direct_prompt'],t.GRAPH.COUNT)

    def test_strict_count_schema(self):
        self.assertEqual(t.GRAPH.number({'count':0}),0)
        for value in (-1,True,1.5,'1',None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                t.GRAPH.number({'count':value})
        with self.assertRaises(ValueError):t.GRAPH.number({'count':1,'extra':0})

    def test_journal_resume_and_invalid(self):
        tmp=t.HERE/'.local';tmp.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp) as folder:
            dest=Path(folder)/'run';cfg={'sources':self.cfg['sources'][:2]}
            log=t.Journal(dest,t.digest(cfg));t.reserve(log,cfg)
            q=Fake('Q',{'count':3});g=Fake('G',{'count':True})
            t.process(log,cfg,t.todo(log,'Q')[:1],q)
            reopened=t.Journal(dest,t.digest(cfg));t.reserve(reopened,cfg)
            self.assertEqual(len(t.todo(reopened,'Q')),1)
            t.process(reopened,cfg,t.todo(reopened,'Q'),q)
            t.process(reopened,cfg,t.todo(reopened,'G'),g)
            self.assertEqual((q.calls,g.calls),(2,2))
            self.assertEqual(len(t.todo(reopened,'Q')),0)
            t.export(reopened,cfg)
            rows=list(t.stream_rows(dest/'predictions.jsonl'))
            self.assertEqual(len(rows),4)
            self.assertEqual([r['outcome'] for r in rows].count('invalid'),2)
            self.assertTrue(all(r['direct_count']==3 for r in rows if r['outcome']=='ok'))
            self.assertTrue(all(r['direct_count'] is None for r in rows if r['outcome']=='invalid'))

if __name__=='__main__':unittest.main()
