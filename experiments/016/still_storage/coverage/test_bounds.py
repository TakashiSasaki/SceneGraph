import itertools
import random
import unittest

import bounds as b


class UpperLimits(unittest.TestCase):
    def test_competing_candidates_do_not_duplicate(self):
        self.assertEqual(1,len(b.align(["a","b"],{"a":{"p":1.},"b":{"p":.6}})))
        self.assertEqual({"a":"q","b":"p"},b.align(["a","b"],{"a":{"p":1.,"q":.6},"b":{"p":.6}}))

    def test_invalid_repeated_target(self):
        with self.assertRaises(ValueError):
            b.align(["a","a"],{"a":{"p":1.}})

    def test_agrees_with_exhaustive_pairing(self):
        rng=random.Random(20261216)
        keys=list("abcd")
        for _ in range(60):
            matrix={k:{p:rng.random() for p in "1234" if rng.randrange(2)} for k in keys}
            best=max(sum(v in matrix[k] for k,v in zip(keys,order)) for order in itertools.permutations("1234"))
            pairing=b.align(keys,matrix)
            self.assertEqual(best,len(pairing))
            self.assertEqual(best,len(set(pairing.values())))
            self.assertTrue(all(v in matrix[k] for k,v in pairing.items()))

    def test_positions_not_classes(self):
        ref={"nodes":{"target":{"category":"bottle","bbox":[0,0,1,1]}}}
        pos,typed=b.chances(ref,[dict(id="01",label="box",bbox=[0,0,.5,1])],.50)
        self.assertEqual({"01":.5},pos["target"])
        self.assertEqual({},typed["target"])

    def test_room_can_only_be_removed_if_terminal_and_not_first(self):
        ref={"nodes":{k:dict(category=v) for k,v in zip("abcr",("book","box","room","room"))}}
        for path in (["a","r"],["a","b","r"],["a","c","b"]):
            q=dict(id="q1",kind="where",path=path,predicates=["on"]*(len(path)-1))
            a=dict(id="q1",found=True,guide=True,reported=["a","b"],expected=path,
                   relations=["on"],first=path[1]=="b",full=False)
            subsets=list(b.subgoals([q],ref,dict(answers=[a],objects=[])))
            short=next(r for r in subsets if r[1]=="without_room")
            self.assertEqual(short[3],path==["a","b","r"])
            self.assertEqual(short[2],path[:2] if path==["a","b","r"] else path)

    def test_any_requires_whole_result_for_each_method(self):
        r=dict(medium="real",scene="shelf",image="p00",iou=.5,kind="full",key="q1",typed_required=1,
               nodes=2,detector_outside="-",required="a|b",categories="book|shelf",condition="G",
               ok=1,position=1,eligible=0,fixed=0,actual=0)
        s=dict(r,condition="Q",eligible=1,fixed=1)
        self.assertEqual(0,next(b.any_method([r,s],{"G","Q"}))["actual"])
        with self.assertRaises(ValueError):
            list(b.any_method([r],{"G","Q"}))


if __name__=="__main__":
    unittest.main()
