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
