"""Check the two planned rank jobs and guard against counting a future image as retrieved."""
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_rank as gpu_input
import local_rank_evidence as audit


class LocalRank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=gpu_input.script_jobs()
        base=gpu_input.K2/"reports/tum-v1"
        cls.cfg=gpu_input.read(base/"registry.json")
        with gzip.open(base/"ranks.jsonl.gz") as f:cls.rows=list(map(json.loads,f))

    def test_jobs(self):
        for n,ds,frames,questions in [(615,"tum",1185,60),(620,"ego",915,80)]:
            p=gpu_input.recipe(n,self.q)
            self.assertEqual((p["dataset"],p["frames"],p["questions"]),(ds,frames,questions))
            q=dict(self.q)
            q[n+1]=dict(q[n+1],command=q[n+1]["command"].removesuffix(" --original"))
            with self.assertRaisesRegex(ValueError,"changed rank job"):gpu_input.recipe(n,q)
            with tempfile.TemporaryDirectory() as d,patch.object(gpu_input,"RECORDS",Path(d)):
                target=Path(d)/"absent"
                with self.assertRaisesRegex(ValueError,"still open"):gpu_input.run(p,target)
                self.assertFalse(target.exists())

    def test_original_pilot(self):
        self.assertEqual(len(self.rows),2880)
        audit.check_ranks(self.cfg,self.rows)
        with self.assertRaisesRegex(ValueError,"coverage"):audit.check_ranks(self.cfg,self.rows[1:])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            audit.check_ranks(self.cfg,self.rows[:-1]+self.rows[:1])

    def test_preserve_scanned_rank_gzip(self):
        with tempfile.TemporaryDirectory() as root:
            dest=Path(root)/"ranks.jsonl.gz"
            raw=b'{"order":[2,0,1]}\n'
            blob=gzip.compress(raw,compresslevel=9,mtime=0)
            with self.assertRaisesRegex(ValueError,"review before exporting"):
                audit.put_ranks(dest,gzip.compress(b'{"ref":"x-amz-signature=example"}',mtime=0))
            with self.assertRaisesRegex(ValueError,"different rank gzip"):
                audit.put_ranks(dest,gzip.compress(raw,compresslevel=9,mtime=1))
            self.assertFalse(dest.exists())
            audit.put_ranks(dest,blob)
            audit.put_ranks(dest,blob)
            with self.assertRaisesRegex(ValueError,"immutable rank"):
                audit.put_ranks(dest,gzip.compress(raw*2,compresslevel=9,mtime=0))
            self.assertEqual(dest.read_bytes(),blob)

    def test_query_bound(self):
        first=next(r for r in self.rows if r["method"]["fusion"]["returned"])
        original=first["method"]["fusion"]
        changed=dict(first,method=dict(first["method"],fusion=dict(original,t_ms=first["at_ms"]+1)))
        with self.assertRaisesRegex(ValueError,"future result"):
            audit.check_ranks(self.cfg,[changed if r is first else r for r in self.rows])
        changed=dict(first,method=dict(first["method"],fusion=dict(original,top=None)))
        with self.assertRaisesRegex(ValueError,"wrong top"):
            audit.check_ranks(self.cfg,[changed if r is first else r for r in self.rows])


if __name__=="__main__":unittest.main()
