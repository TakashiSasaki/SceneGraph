"""CPU tests for the scorer plus a complete isolated mock journal with 32 real input photos."""
from contextlib import nullcontext,redirect_stdout
import io
import os
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_dense as worker
import score_dense as score
import dense_metrics as m
from test_run_dense import Simulated


def node(i,label="box",x=.1,w=.3):
    return dict(index=i,id=f"n{i}",model=13 if label=="box" else 1,bbox=[x,0.,x+w,.3],label=label)


def row(gt,nodes,status="ok"):
    return m.evaluate(dict(id="image",condition="mock",nodes=nodes,status=status),
                      dict(id="image",band="test",hidden=[{}],objects=gt))


class Metrics(unittest.TestCase):
    def test_types_and_duplicate(self):
        trial = row([node(0),node(1,x=.6)],[node(1),node(2),node(3,"bottle",x=.6)])
        self.assertEqual((trial["geometry"],trial["typed"]),(2,1))
        self.assertEqual((trial["geo_duplicates"],trial["same_label_duplicates"],trial["other_label"]),(1,1,1))
        self.assertEqual((trial["hidden"],trial["expected"]),(1,2))
        self.assertEqual(m.class_rows([trial],"box")["repeated"],2)
        self.assertEqual(m.class_rows([trial],"box")["repeated_matched"],1)

    def test_count_without_positions(self):
        trial = row([node(0),node(1,x=.6)],[node(1),node(2)])
        self.assertTrue(trial["count_exact"] and trial["type_counts_exact"])
        self.assertFalse(trial["count_and_geo"])
        self.assertFalse(trial["count_and_typed"])
        self.assertEqual(trial["typed"],1)

    def test_threshold_and_competing_instances(self):
        self.assertEqual(row([node(0,x=0,w=.5)],[node(1,x=0,w=.25)])["typed"],1)
        # GT0 overlaps both detections and GT1 overlaps only the first.
        # Greedy choice for GT0 would leave GT1 unassigned.
        gt = [node(0,x=.2,w=.4),node(1,x=.4,w=.4)]
        pred = [node(1,x=.3,w=.4),node(2,x=.1,w=.4)]
        trial = row(gt,pred)
        self.assertEqual(trial["typed"],2)
        self.assertTrue(trial["count_and_typed"])

    def test_empty_and_invalid(self):
        rows = [row([node(0)],[],status=s) for s in ("ok","invalid","upstream_failed")]
        total = m.summarize_rows(rows)
        self.assertEqual((total["n"],total["ok"],total["empty"],total["expected"]),(3,1,1,3))
        self.assertEqual(total["mae"],1.)
        self.assertIsNone(rows[1]["error"])
        self.assertEqual(m.contrast(rows[:1],rows[1:2])["lost"],1)
        self.assertEqual(m.contrast(rows[1:2],rows[:1])["recovered"],1)
        with self.assertRaises(ValueError):
            row([node(0)],[node(1)],status="invalid")

    def test_mock_end_to_end(self):
        class Mock(Simulated):
            environment = dict(simulated=True,asset=worker.read(worker.d.ASSETS),load_seconds=0.)
            def predict(self,raw,query,path):
                value = super().predict(raw,query,path)
                return dict(value,raw_bytes=path.stat().st_size,peak_allocated_bytes=0,
                            **{k:0. for k in score.TIMES})
        work = worker.HERE/".local"
        work.mkdir(exist_ok=True)
        model = Mock()
        with tempfile.TemporaryDirectory(dir=work) as temp:
            root = Path(temp)
            folder = root/"mock"/worker.FOLDER.name
            with (patch.object(worker,"FOLDER",folder),
                  patch.multiple(score,FOLDER=folder,RANK=root/"records",SCORE=root/"results"),
                  patch.object(worker.record,"lock",return_value=nullcontext()),
                  patch.object(worker.record.r,"monitor",return_value=nullcontext()),
                  patch.object(worker.d,"Detector",return_value=model),redirect_stdout(io.StringIO())):
                worker.launch(worker.manifest())
                self.assertEqual(model.calls,161)
                with self.assertRaises(FileNotFoundError):
                    score.score(False)
                _,proof = score.rank(True)
                self.assertEqual((proof["records"],proof["attempts"]),(2304,161))
                score.score(True)
                score.score(False)
                size = {"summary.tsv":72,"by_type.tsv":288,"by_band.tsv":288,"pairs.tsv":252}
                for key,n in size.items():
                    self.assertEqual(len((score.SCORE/key).read_bytes().splitlines()),n+1)
                self.assertFalse((worker.FOLDER/"gpu.jsonl").exists())


if __name__=="__main__":
    unittest.main()
