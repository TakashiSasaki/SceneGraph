"""Unit checks and a read-only audit of the diagnostic tables."""
from collections import Counter
import csv
import io
import unittest

import diagnose as d


class Decisions(unittest.TestCase):
    def test_nested_gates(self):
        def flags(box_area=.4, ratio=1, hit=True, iou=.5):
            return list(d.levels(dict(box_area=box_area,ratio=ratio,hit=hit,iou=iou)).values())
        self.assertEqual(flags(hit=False), [False]*4)
        self.assertEqual(flags(box_area=.5), [True,False,False,False])
        self.assertEqual(flags(ratio=25), [True,False,False,False])
        self.assertEqual(flags(ratio=10), [True,True,False,False])
        self.assertEqual(flags(iou=.49), [True,True,True,False])
        self.assertEqual(flags(), [True]*4)
        boxes = [dict(id='a',bbox=[0,0,.3,.5]),dict(id='b',bbox=[0,0,.26,.5])]
        # Both reach IoU .5. Only a covers >=60% of the reference area.
        self.assertEqual(d.qualify(boxes,[0,0,.5,.5])['word'], ['a'])

    def test_ranking_and_missing_region(self):
        yes = dict(hit=True,ratio=9,box_area=.1,iou=.1)
        no = dict(hit=False,box_area=.01)
        wide = dict(yes,ratio=26)
        self.assertEqual(d.step('first',[], 'cover'),'no_region')
        self.assertEqual(d.step('tie_loss',[yes], 'cover'),'tie_loss')
        self.assertEqual(d.step('score_loss',[yes], 'cover'),'score_loss')
        self.assertEqual(d.step('first',[no,yes], 'cover'),'rank_loss')
        self.assertEqual(d.step('first',[no,wide], 'local10'),'miss')
        self.assertEqual(d.step('first',[wide,yes], 'local25'),'rank_loss')
        self.assertEqual(d.step('first',[wide], 'local25'),'large')
        self.assertEqual(d.step('first',[yes], 'word'),'iou')

    def test_photo_tie(self):
        def order(photos):
            ranked = [dict(image=im,score=[s,0]) for im,s in photos]
            return d.photo_stage(dict(returned=bool(ranked), **d.original.tie_bounds(ranked,"B")))
        self.assertEqual(order([]),'none')
        self.assertEqual(order([('A',1)]),'other_only')
        self.assertEqual(order([('A',1),('B',1)]),'tie_loss')
        self.assertEqual(order([('A',2),('B',1),('C',1)]),'score_loss')
        self.assertEqual(order([('B',1),('C',1)]),'first')

    def test_distinguish_status_from_geometry(self):
        ok = dict(outcome='ok',status='ok')
        self.assertEqual(d.link_stage(ok,None,[],[],[]),'no_output_box')
        self.assertEqual(d.link_stage(ok,[],[],[],['n2']),'not_offered')
        self.assertEqual(d.link_stage(ok,['n1'],[],[],[]),'omitted')
        self.assertEqual(d.link_stage(ok,['n1'],['n1'],[],['n2']),'other_node')
        self.assertEqual(d.link_stage(ok,None,['n1'],[],[]),'no_link')
        self.assertEqual(d.link_stage(ok,None,['n1'],['n1'],[]),'linked')
        invalid = dict(outcome='invalid',status='invalid')
        self.assertEqual(d.link_stage(invalid,['n1'],[],[],[]),'invalid')

    def test_peer_not_just_a_number(self):
        ref = dict(image='A', kind='volume', text='1')
        refs = {'x':ref,'y':dict(ref,text='2'),'z':dict(ref,text='2',kind='media_case')}
        region = dict(image='A',other_queries=['z'],other_numbers={'id':'2'},hit=False)
        self.assertEqual(d.volume_evidence('x',ref,region,refs),'neither')
        region['other_queries'] = ['y']
        self.assertEqual(d.volume_evidence('x',ref,region,refs),'peer')
        self.assertEqual(d.volume_evidence('x',ref,dict(region,hit=True),refs),'both')
        self.assertIsNone(d.volume_evidence('x',ref,dict(region,image='B'),refs))

    def test_renumbered_parent_and_collision(self):
        # The old n1 became n3. The new n1 is supplied by another detector.
        cases = [dict(method="R1-G",id="q",target="img",term="title",top_node="n1",origin="R1-G")]
        origins = [dict(method="R4-G",image="img",parent="R1-G",parent_node="n1",node="n3"),
                   dict(method="R4-G",image="img",parent="R2-D",parent_node="n1",node="n1")]
        a = dict(id="n1",text="title",bbox=[.1,.1,.3,.3])
        b = dict(id="n1",text="title",bbox=[.4,.4,.6,.6])
        c = dict(a,id="n3",text="")
        records = {("R1-G","img"):dict(nodes=[a]),
                   ("R4-G","img"):dict(nodes=[b,c],status="ok",outcome="ok")}
        changes = [dict(before="R1-G",after="R4-G",level="cover",gain_from={},loss_to={"q":"miss"})]
        (traced,) = d.trace_hits(cases,origins,records,changes)
        self.assertEqual((traced["node"],traced["state"]),("n3","empty_text"))
        c["bbox"] = b["bbox"]
        with self.assertRaisesRegex(ValueError,"parent box changed"):
            list(d.trace_hits(cases,origins,records,changes))


class FrozenAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = d.build()
        d.original.store(d.REPORT,data,False)
        cls.data = {name:list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'))
                    for name,raw in data.items()}

    def test_all_questions_and_cuts(self):
        self.assertEqual(len(self.data['cases.tsv']),600)
        self.assertEqual(len(self.data['paths.tsv']),1920)
        g = {}
        for r in self.data['counts.tsv']:
            self.assertEqual(sum(int(r[k]) for k in d.PHOTO),24)
            if r['level'] != 'photo':
                self.assertEqual(sum(int(r[k]) for k in d.STEPS),24)
                g.setdefault(r['method'],[]).append(int(r['pass']))
        for values in g.values():
            self.assertEqual(len(values),4)
            self.assertEqual(values,sorted(values,reverse=True))
        for r in self.data['differences.tsv']:
            self.assertEqual(sum(int(r[k]) for k in ('kept','gained','lost','neither')),24)

    def test_specific_pairs(self):
        rows = self.data['matched.tsv']
        self.assertEqual(len(rows),34)
        losses = [r for r in rows if r['after']=='R4-G']
        self.assertEqual(Counter(r['state'] for r in losses),
                         {'other_text':4,'empty_text':2,'still_matches':1})
        gains = [r for r in rows if r['after']=='R6-withD-Q']
        self.assertEqual([r['id'] for r in gains],['q11','q12','q13'])
        self.assertEqual({(r['image'],r['parent'],r['state']) for r in gains},
                         {('bb611039797','R1-G','omitted')})
        nums = self.data['numbers.tsv']
        self.assertFalse(any(r['volume']=='peer' for r in nums))
        self.assertTrue(any(r['method']=='R1-G' and r['id']=='q04' and
                            r['volume']=='both' and r['top']=='True' for r in nums))

    def test_geometry_and_ties(self):
        counts = {(r['method'],r['level']):r for r in self.data['counts.tsv']}
        self.assertEqual([counts['R3-Q',k]['in_boxes'] for k in d.LEVELS],['23','12','6','0'])
        self.assertTrue(all(r['out_boxes'] in ('-','0') for r in counts.values() if r['level']=='word'))
        cases = {(r['method'],r['id']):r for r in self.data['cases.tsv']}
        self.assertEqual(cases['R1-G','q05']['cover'],'miss')
        self.assertEqual(cases['R1-G','q19']['cover'],'tie_loss')
        self.assertEqual(cases['R1-G+OCR','q19']['cover'],'score_loss')
        self.assertEqual(counts['R1-Q+OCR','cover']['no_region'],'5')


if __name__ == "__main__":
    unittest.main()
