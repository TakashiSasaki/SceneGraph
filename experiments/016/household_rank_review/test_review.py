import json
import unittest

import build
import replay


class Rules(unittest.TestCase):
    def test_unique_winner(self):
        self.assertEqual(replay.pick([-.5,-.2,-.3]),2)
        self.assertIsNone(replay.pick([.1,.4,.4]))

    def test_same_frame_stable(self):
        pool=[2,1,0]
        regs=[{"t":30},{"t":20},{"t":30}]
        winners=[(1,1),(None,1),(2,1)]
        self.assertEqual(replay.filtered(pool,winners,1,"photo","recent",regs),[2,0,1])
        self.assertEqual(replay.filtered(pool,winners,1,"both","recent",regs),[0])
        self.assertEqual(replay.filtered(pool,winners,2,"photo","score",regs),[])
        self.assertEqual(pool,[2,1,0])

    def test_phrase(self):
        n=dict(name="Extra Large Clamp",printed="")
        self.assertEqual(replay.word_score(n,19),1)
        self.assertEqual(replay.word_score(n,20),2)
        self.assertEqual(replay.word_score(dict(name="marker",printed=""),3),0)

    def test_visibility_and_threshold(self):
        a,b=[0,0,1,1],[0,0,.5,1]
        rows=[dict(fid="old",bbox=b),dict(fid="late",bbox=b)]
        data,vals=build.assess([0,1],rows,{"old":a,"late":a})
        self.assertEqual(vals,[.5,.5])
        self.assertEqual((data["top1"],data["latest"],data["latest3"]),(1,0,1))
        self.assertEqual(build.assess([0],rows,{})[0],dict(unknown=1,unknown_offers=1))
        self.assertEqual(build.assess([],rows,{"old":a})[0]["held"],1)

    def test_rank_ties(self):
        nodes=[dict(name="mug",printed="",score=.4)]*3
        orders,_=replay.rankings([2,1,0],nodes,14,[1.,1.,1.],[.1,.1,.1])
        self.assertEqual(list(orders.values()),[[0,1,2]]*4)

    def test_report_integrity(self):
        report=json.loads((build.HERE/"review.json").read_bytes())
        self.assertEqual((report["regions"],report["checked"],report["metrics"]),(1971,5292,84))
        for file,value in report["files"].items():
            self.assertEqual(replay.sha(build.HERE/file),value)


if __name__=="__main__":
    unittest.main()
