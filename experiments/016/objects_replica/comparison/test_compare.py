"""CPU-only controls for pair accounting, absence transitions and overlays."""
import csv
import tempfile
import unittest
from pathlib import Path
import compare as c

class Checks(unittest.TestCase):
    def test_gain_loss_and_denominators(self):
        group={name:dict(images='2',boxes='3',absent_pairs='2',matched='1',gain='0',loss='0',
                         absent_emitted='1',new_absent='0',cleared_absent='0') for name in c.METHODS}
        group['S+T'].update(matched='2',gain='1',absent_emitted='2',new_absent='1')
        c.validate_main(group,2,3,2)
        group['S+T']['loss']='1'
        with self.assertRaises(ValueError):c.validate_main(group,2,3,2)
        with self.assertRaises(ValueError):c.validate_main(group,3,3,2)
    def test_rect_validates_geometry(self):
        self.assertIn('class="gt"',c.rect('[0.1,0.2,0.3,0.4]','gt'))
        self.assertEqual(c.rect('-','gt'),'')
        with self.assertRaises(ValueError):c.rect('[0.2,0.2,0.1,0.4]','gt')
    def test_extraction_keeps_gain_loss_and_absence_directions(self):
        home=c.HERE/'.local';home.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            p=Path(tmp)/'changes.tsv'
            fields=['method','id','gt','label','change','uid','gold','bbox','iou','request','raw_index']
            values=[dict(method='S+T',id='x',gt='1',label='box',change='new',uid='n1',
                         gold='[0,0,1,1]',bbox='[0,0,1,1]',iou='0.9',request='r',raw_index='0'),
                    dict(method='guard+T',id='x',gt='2',label='chair',change='lost',uid='n2',
                         gold='[0,0,1,1]',bbox='[0,0,1,1]',iou='0.8',request='r',raw_index='1')]
            with p.open('w',encoding='utf8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields,delimiter='\t');w.writeheader();w.writerows(values)
            main={'S+T':{'gain':'1','loss':'0','new_absent':'0','cleared_absent':'0'},
                  'guard+T':{'gain':'0','loss':'1','new_absent':'0','cleared_absent':'1'}}
            cases=c.case_data(p,'fixture',main)
            self.assertEqual({x['case'] for x in cases},{'individual_gain','individual_loss'})
            a=Path(tmp)/'absent.tsv'
            fields=['condition','iou','id','label','emitted','coordinates']
            values=[dict(condition=k,iou='0.50',id='x',label='box',emitted=v,coordinates='[0,0,1,1]' if v=='1' else '-')
                    for k,v in [('S','1'),('S+T','1'),('guard+T','0')]]
            with a.open('w',encoding='utf8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields,delimiter='\t');w.writeheader();w.writerows(values)
            cases=c.absent_cases(a,'fixture',main)
            self.assertEqual([(x['method'],x['case']) for x in cases],[('guard+T','absent_cleared')])
if __name__=='__main__':unittest.main()
