"""Offline receipt and result tampering checks, operating on disposable copies."""
import json
import shutil
from pathlib import Path
import tempfile
import unittest

import audit


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref=audit.read(audit.CPU/'result.json')

    def copy(self, tag="l4"):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p=Path(d.name)/("sg020-"+tag+"-20261231-a1")
        shutil.copytree(audit.ROOT/p.name,p)
        return p

    def test_input_bytes(self):
        for f in ['source.py','result.json','worker.log']:
            with self.subTest(file=f):
                p=self.copy()
                path=p/f
                path.write_bytes(path.read_bytes()[:-1])
                with self.assertRaises(ValueError):
                    audit.validate(p,self.ref)

    def test_rewritten_receipt(self):
        for field,value in [('read_back',False),('returncode',1),('unassigned',False),('accelerator','T4')]:
            with self.subTest(field=field):
                p=self.copy()
                a=p/'allocation.json'
                a.write_text(json.dumps(dict(audit.read(a),**{field:value})))
                with self.assertRaises(ValueError):
                    audit.validate(p,self.ref)

    def test_timeout_is_not_execution(self):
        p=self.copy('v5e1')
        self.assertIsNone(audit.validate(p,self.ref))
        (p/'result.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            audit.validate(p,self.ref)

    def test_actual_outputs(self):
        _,gold=audit.check()
        r=audit.validate(self.copy(),self.ref)
        rows=audit.summarize(r,self.ref,gold)
        self.assertEqual(len(rows),10)
        self.assertEqual(sum(x['same_ids'] for x in rows),10)
        self.assertEqual(sum(x['same_text'] for x in rows),10)
        self.assertEqual(sum(x['grade']=='correct' for x in rows),6)
        self.assertEqual(sum(x['grade']=='incorrect' for x in rows),2)
        self.assertEqual(sum(x['syntax']=='valid_syntax' for x in rows),2)


if __name__=='__main__':
    unittest.main()
