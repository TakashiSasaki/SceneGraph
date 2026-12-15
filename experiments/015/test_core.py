import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from sg_log import Journal,lock
from vision import normalize


class Recovery(unittest.TestCase):
    def test_crash_then_resume_and_reuse(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            result=subprocess.run([sys.executable,"-B","-c",
                "import os,sys;from sg_log import Journal; j=Journal(sys.argv[1],'test');"
                "j.plan('a','C','stage','i'); j.execute('a',{'args':1},lambda f:os._exit(71))",name],
                cwd=Path(__file__).parent)
            self.assertEqual(result.returncode,71)
            j=Journal(root,"test")
            self.assertEqual(j.tasks["a"]["state"],"running")
            with (root/"tasks.jsonl").open("ab") as f:
                f.write(b'{"half":')
            j=Journal(root,"test")
            result=j.execute("a",{"args":1},lambda f:{"answer":"ok"})
            self.assertEqual(result,{"answer":"ok"})
            self.assertEqual([r["outcome"] for r in j.done.values()],["interrupted","ok"])
            j=Journal(root,"test")
            j.plan("b","other","stage","i")
            self.assertEqual(j.execute("b",{"args":1},lambda f:self.fail()),result)
            self.assertEqual(j.tasks["b"]["state"],"reused")
            self.assertEqual(j.execute("a",{"args":1},lambda f:self.fail()),result)
            with self.assertRaises(ValueError):
                j.execute("a",{"args":2},lambda f:self.fail())
            with self.assertRaises(ValueError):
                Journal(root,"drift")
            key=j.tasks["a"]["response_artifact_id"]
            (root/j.artifacts[key]["path"]).write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                Journal(root,"test")

    def test_lock(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)/"test.lock"
            with lock(path):
                with self.assertRaises(OSError):
                    with lock(path):
                        self.fail()

    def test_model_coordinates(self):
        data={"nodes":[{"label":"cup","bbox":[25,200,300,975]}]}
        self.assertEqual(normalize("Q",data,False)[0]["bbox"],[.025,.2,.3,.975])
        self.assertEqual(normalize("G",data,False)[0]["bbox"],[.2,.025,.975,.3])
        with self.assertRaises(ValueError):
            normalize("G",{"nodes":[{"label":"cup","bbox":[1,0,0,900]}]},False)


if __name__=="__main__":
    unittest.main()
