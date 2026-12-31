"""Examples with known elapsed times to check the throughput calculations."""
from datetime import datetime,timedelta,timezone
import unittest
from unittest.mock import patch
import parallel as p

def t(s):return datetime(2026,12,30,tzinfo=timezone.utc)+timedelta(seconds=s)
def run(a,b,n=1):return dict(begin=t(a),end=t(b),calls=n,pc_eq_s=12,alt_pc_eq_s=10)

class Check(unittest.TestCase):
    def test_two_pc_runs(self):
        earlier=[(t(0),t(10),9)]
        later=[(t(12),t(18),6)]
        with patch.object(p,"pc_intervals",side_effect=[earlier,later]):
            self.assertEqual(p.exposure(p.pc(),t(0),t(18)),(2,15,True))
        with patch.object(p,"pc_intervals",side_effect=[earlier,earlier]):
            with self.assertRaisesRegex(ValueError,"overlap"):
                p.pc()

    def test_boundaries(self):
        intervals=[(t(0),t(10),8),(t(15),t(25),10)]
        self.assertEqual(p.exposure(intervals,t(5),t(21)),(1,10,True))
        self.assertEqual(p.exposure(intervals,t(10),t(25)),(1,10,True))
        self.assertEqual(p.exposure(intervals,t(0),t(30)),(2,18,False))

    def test_two_scripts(self):
        group=[run(0,10),run(3,12),run(16,20)]
        r=p.stats("test",group,[(t(0),t(20),20)])
        self.assertEqual([r[k] for k in ("wall_s","one_script_s","two_scripts_s","gap_s")],[20,9,7,4])
        self.assertEqual(r["combined_equivalent"],2.8)
        self.assertEqual(r["alternative_equivalent"],2.5)
        self.assertEqual(p.stats("test",group,[])["combined_equivalent"],"-")
        with self.assertRaises(ValueError):p.service(group+[run(5,7)])

    def test_model_rates(self):
        rates=p.rates()
        self.assertAlmostEqual(1/rates["G"][0],58.29,places=2)
        self.assertAlmostEqual(1/rates["Q"][0],73.27,places=2)

if __name__=="__main__":unittest.main()
