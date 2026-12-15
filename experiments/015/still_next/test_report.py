import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import report as r


class CheckHandoff(unittest.TestCase):
    def test_save_and_check_without_pause(self):
        from unittest.mock import call
        report = dict(run_id=r.RUN,planned_images=40)
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,"HERE",Path(tmp)), \
             patch.object(r,"MARKER",Path(tmp)/"pause"),patch.object(r,"read",return_value=report), \
             patch.object(r,"summary",return_value=dict(run=r.RUN,images=40,report="test")), \
             patch.object(r,"render",return_value=b"ok"),patch.object(r,"boundary",wraps=r.boundary) as control:
            for flags in (["--save"],[],["--save"]):
                with patch.object(r.sys,"argv",["report.py"]+flags):
                    r.main()
            self.assertEqual(control.call_args_list,[call(dict(run=r.RUN,images=40,report="test"),False,False)]*3)
            self.assertFalse(r.MARKER.exists())
            (r.HERE/"NEXT.md").write_bytes(b"changed")
            with patch.object(r.sys,"argv",["report.py","--save"]),self.assertRaises(ValueError):
                r.main()

    def test_groups(self):
        for name in ("smoke-v1","dev8-v1"):
            raw,tables = [r.read(r.EXP/"measurements"/(name+s)) for s in (".json","-tables.json")]
            result = r.summary(raw,tables)
            self.assertEqual({k:len(v) for k,v in result["groups"].items()},
                             {"Q-solo":7,"G-solo":7,"QG":6,"D+":16})
            self.assertEqual(len(result["paired"]),4)
            self.assertTrue(r.render(result).decode().startswith("#"))
            raw["complete"] = False
            with self.assertRaises(ValueError):
                r.summary(raw,tables)

    def test_pause(self):
        with tempfile.TemporaryDirectory() as root,patch.object(r,"MARKER",Path(root)/"pause"):
            a,b = dict(report="mock1"),dict(report="mock2")
            r.boundary(a,hold=True)
            r.boundary(a,hold=True)
            with self.assertRaises(ValueError):
                r.boundary(b,release=True)
            self.assertTrue(r.MARKER.is_file())
            r.boundary(a,release=True)
            self.assertFalse(r.MARKER.exists())


if __name__=="__main__":
    unittest.main()
