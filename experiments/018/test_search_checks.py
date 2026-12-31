"""CPU-only regression checks for the compressed historical control and one-to-one matching."""
import gzip
import json
import random
import unittest
from itertools import permutations
from capture import ROOT,sha
from control import worker
from stability import cardinality,overlap

class Tests(unittest.TestCase):
    def test_three_way(self):
        import search_index
        rows=[dict(dataset="ego",clip="kitchen",association="features",arm=a,query_id="q",
                   at_ms=240,question="where",candidates=count,top_last_seen_ms=ts,top_issues="-",
                   state=state) for a,count,ts,state in
              [("R2-D",1,210,"unknown"),("R1-Q",0,"-","unknown"),("R1-G",2,211,"confirmed")]]
        result,=search_index.ego_direct(rows)
        self.assertEqual((result["returned_by"],result["confirmed_by"],result["DG_top_time_equal"]),
                         ("DG","G",0))
        with self.assertRaisesRegex(ValueError,"incomplete"):search_index.ego_direct(rows[1:])
        with self.assertRaisesRegex(ValueError,"duplicate"):search_index.ego_direct(rows+rows[:1])
        rows[0].update(candidates="0",top_last_seen_ms="-")
        self.assertEqual(search_index.ego_direct(rows)[0]["DG_top_time_equal"],"-")
        rows[0]["question"]="wrong"
        with self.assertRaisesRegex(ValueError,"mismatch"):search_index.ego_direct(rows)

    def test_availability(self):
        import search_index
        rows=[dict(dataset="sample",clip="desk",association="features",arm=a,query_id=str(i),
                   at_ms=90,question="location",candidates=int(i in hits))
              for a,hits in (("R2-D",{1,2,3}),("R1-Q",{2,3,4,5})) for i in range(10)]
        result,=search_index.overlap(rows)
        self.assertEqual([result[k] for k in ("both","dino_only","vlm_only","neither","either")],[2,1,2,5,5])
        self.assertFalse(list(search_index.overlap(rows[:10])))
        rows[-1]["at_ms"]=89
        with self.assertRaisesRegex(ValueError,"different questions"):list(search_index.overlap(rows))

    def test_just_compression(self):
        control=ROOT/"experiments/016/frame_mix/reports/control/D"
        original={p.name:p.read_bytes() for p in control.iterdir() if p.is_file()}
        check=worker()["compare_control"]
        def encode(addition):
            new=original.copy()
            name="answers.json.gz"
            new[name]=gzip.compress(gzip.decompress(new[name])+addition,compresslevel=9,mtime=5)
            proof=json.loads(new["proof.json"])
            proof["files"][name]=sha(new[name])
            new["proof.json"]=json.dumps(proof).encode()
            return new
        result=check(original,encode(b""))
        self.assertFalse(result["answers.json.gz"]["identical_bytes"])
        self.assertTrue(result["answers.json.gz"]["identical_payload"])
        with self.assertRaisesRegex(ValueError,"changed decompressed control"):
            check(original,encode(b" "))

    def test_bipartite(self):
        rng=random.Random(230)
        def boxes():
            result=[]
            for _ in range(rng.randrange(1,7)):
                left=rng.random()/2
                result.append(dict(label=rng.choice(("a","b")),bbox=(left,0,left+.5,1)))
            return result
        for _ in range(200):
            a,b=sorted([boxes(),boxes()],key=len)
            cutoff=rng.choice((.5,.9))
            brute=max(sum(x["label"]==y["label"] and overlap(x["bbox"],y["bbox"])>=cutoff
                          for x,y in zip(a,perm,strict=True)) for perm in permutations(b,len(a)))
            self.assertEqual(brute,cardinality(a,b,cutoff))
            self.assertEqual(brute,cardinality(b,a,cutoff))

if __name__=="__main__":unittest.main()
