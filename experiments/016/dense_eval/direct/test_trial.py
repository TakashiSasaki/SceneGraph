"""CPU-only validation with synthetic temporary PNGs and mock replies."""
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import trial as t

class Fake:
    def __init__(self,model,value):self.m,self.value,self.calls=model,value,0
    def call(self,folder,req,raw,stage):
        self.calls+=1
        return {'data':self.value}

class Tests(unittest.TestCase):
    def setUp(self):
        home=t.HERE/'.local';home.mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=home)
        self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name)
        self.rows=[]
        for n in range(32):
            b=io.BytesIO();Image.new('RGB',(1280,720),(n,n*3,n*5)).save(b,format='PNG')
            raw=b.getvalue();sha=t.digest(raw);p=self.dir/(sha[:16]+'.png');p.write_bytes(raw)
            self.rows.append(dict(id='z'+sha[:16],path=p.relative_to(t.ROOT).as_posix(),sha256=sha,width=1280,height=720))
        self.input=self.dir/'inputs.jsonl';self.input.write_bytes(t.lines(self.rows))
    def test_input_integrity_and_128_fixed_requests(self):
        rows=t.sources(self.input);tasks=t.schedule(rows)
        self.assertEqual(len(tasks),128)
        self.assertEqual({x['condition_id'] for x in tasks},set(t.CODES))
        raw=(t.ROOT/rows[0]['path']).read_bytes()
        self.assertEqual(t.make('C-Q',raw),t.GRAPH.direct('Q',raw))
        b=t.make('B-G',raw)
        self.assertEqual(set(b['schema']['properties']),set(t.CLASSES))
        (t.ROOT/rows[0]['path']).write_bytes(b'damaged')
        with self.assertRaises(ValueError):t.sources(self.input)
    def test_input_duplicates_and_path(self):
        rows=self.rows.copy();rows[-1]=rows[0]
        self.input.write_bytes(t.lines(rows))
        with self.assertRaises(ValueError):t.sources(self.input)
        rows=self.rows.copy();rows[0]=dict(rows[0],path='../outside.png')
        self.input.write_bytes(t.lines(rows))
        with self.assertRaises(ValueError):t.sources(self.input)
    def test_strict_integer_and_category_parsing(self):
        self.assertEqual(t.number({'count':3}),3)
        self.assertEqual(t.categories(dict(bottle=1,box=0,can=2,pouch=0))['can'],2)
        for bad in (-1,True,1.5,'1',None):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                t.categories(dict(bottle=bad,box=0,can=0,pouch=0))
        with self.assertRaises(ValueError):t.categories(dict(bottle=1,box=0,can=0))
        with self.assertRaises(ValueError):t.categories(dict(bottle=1,box=0,can=0,pouch=0,other=1))
    def test_journal_resume_and_invalid(self):
        cfg={'sources':t.sources(self.input)[:1]}
        dest=self.dir/'run';log=t.Journal(dest,t.digest(cfg));t.reserve(log,cfg)
        c=Fake('Q',{'count':3})
        t.process(log,cfg,[next(x for x in t.todo(log,'Q') if x.startswith('C-'))],c)
        log=t.Journal(dest,t.digest(cfg));t.reserve(log,cfg)
        b=Fake('Q',dict(bottle=1,box=1,can=0,pouch=0))
        t.process(log,cfg,t.todo(log,'Q'),b)
        invalid=Fake('G',{'count':True})
        t.process(log,cfg,t.todo(log,'G'),invalid)
        t.export(log,cfg);rows=list(t.stream_rows(dest/'predictions.jsonl'))
        self.assertEqual(len(rows),4)
        self.assertEqual([r['outcome'] for r in rows].count('invalid'),2)
        r=next(r for r in rows if r['condition']=='B-Q')
        self.assertEqual(r['direct_count'],2);self.assertEqual(r['class_counts']['bottle'],1)
        self.assertEqual(len(t.todo(log,'Q')),0)

if __name__=='__main__':unittest.main()
