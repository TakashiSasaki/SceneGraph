"""Synthetic unit tests only. No access to actual samples, annotations or models."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image, PngImagePlugin

import protocol as p
import rank
import score
import numpy as np


def question(text,alt):
    return dict(query_id="ip"+sha256(text.encode()).hexdigest()[:10],text=text,paraphrase=alt)


class ProtocolTests(unittest.TestCase):
    def test_prompts(self):
        q = question("質問","別の聞き方")
        en = dict(q,text="question",paraphrase="alternative")
        pair = p.prompts([q],[en])
        self.assertEqual(pair[0]["ja"], q["text"])
        self.assertEqual(pair[1]["en"], en["paraphrase"])
        for bad in ([], [en,en], [dict(en,answer="leak")], [dict(en,text="h03")]):
            with self.assertRaises(ValueError):
                p.prompts([q],bad)

    def test_rgb_without_names(self):
        with TemporaryDirectory(dir=p.HERE) as tmp:
            folder = Path(tmp)
            src = folder/"never_reveal_title.png"
            meta = PngImagePlugin.PngInfo()
            meta.add_text("title","invisible")
            Image.new("RGB",(5,3),"red").save(src,pnginfo=meta)
            key, = p.inventory(folder)
            img = p.pixels(src,key)
            self.assertFalse(img.info)
            self.assertFalse(getattr(img,"filename",None))
            self.assertEqual(img.getpixel((0,0)),(255,0,0))
            src = src.rename(folder/"different.png")
            self.assertEqual(list(p.inventory(folder)),[key])
            (folder/"copy.png").write_bytes(src.read_bytes())
            with self.assertRaises(ValueError):
                p.inventory(folder)
            with self.assertRaises(ValueError):
                p.pixels(src,"bad checksum")

    def test_ocr_and_ties(self):
        self.assertEqual(rank.doc(["ＡＢ c\n!!","ab   C","論文"]), "AB c\n論文")
        self.assertEqual(rank.literal("ABC","Ａ ｂ Ｃ"),1)
        self.assertEqual(rank.literal("A","A"),0)
        self.assertEqual(rank.ordered({"b":1,"a":1}),["a","b"])
        self.assertEqual(rank.fuse(["b","a"],["a"])["a"],1/62+1/61)
        self.assertEqual(rank.fuse([],[]),{})

    def test_matrix_shape_and_abstention(self):
        prompts = [dict(query_id="x",form=k,ja="空",en="one") for k in p.FORMS]
        keys = ["a","b","c"]
        q = {k:np.asarray([[1.,0.],[0.,1.]]) for k in p.LANGS}
        images = np.array([[0.,1.],[1.,0.],[0.,-1.]])
        for passages,docs in (({"a":"","b":"","c":""},np.empty((0,2))),
                              ({"a":"","b":"","c":"one"},np.array([[1.,0.]]))):
            results = list(rank.all_scores(keys,prompts,passages,images,q,docs,q))
            self.assertEqual(len(results),len(p.METHODS)*2)
            order = {(x["form"],x["method"]):x["order"] for x in results}
            self.assertEqual(order["text","siglip_ja"][0],"b")
            self.assertEqual(order["paraphrase","siglip_en"][0],"a")
            self.assertEqual(order["text","hash"],order["paraphrase","hash"])
            self.assertFalse(order["text","literal_ja"])
            self.assertEqual(order["text","literal_en"], ["c"] if len(docs) else [])
            self.assertEqual(order["text","e5_ja"], ["c"] if len(docs) else [])
            self.assertEqual(len(order["text","fusion_en"]),3)

    def test_groups_collapse_and_missing(self):
        frames={x:dict(frame_id=x,clip_id=clip,group_id=g,source_frame=i,t_ms=3*i)
                for i,(x,clip,g) in enumerate([("a","k","w"),("b","k","w"),("c","l","w"),("d","m","z")])}
        trial=dict(order=list(frames),query_id="q",form="text",method="m")
        answer=dict(key="d",kind="test")
        r=score.measure(trial,frames,answer)
        self.assertEqual([r["units"][u]["rank"] for u in score.UNITS],[4,3,2])
        blank=score.measure(dict(trial,order=[],query_id="q2"),frames,answer)
        counts=score.summarize([r,blank])
        self.assertEqual(counts["abstain"],1)
        self.assertEqual(counts["clip"]["top3"],1)
        self.assertEqual(counts["group"]["mrr"],.25)
        with self.assertRaises(ValueError):
            score.measure(dict(trial,order=["a","a"]),frames,answer)
        pair=score.paired([dict(blank,query_id="q")],[r])
        self.assertEqual(pair["clip_top3"]["delta"],1.)
        self.assertEqual(pair["frame_top3"]["delta"],0.)

    def test_incomplete_never_opens_answers(self):
        with TemporaryDirectory(dir=p.HERE) as tmp, patch.object(score,"references",side_effect=AssertionError) as trap:
            folder=Path(tmp)
            with self.assertRaises(FileNotFoundError):
                score.report(folder)
            p.create(folder/"complete.json",dict(files={}))
            with self.assertRaises(ValueError):
                score.report(folder)
            trap.assert_not_called()

    def test_digest_gate(self):
        with TemporaryDirectory(dir=p.HERE) as tmp:
            folder=Path(tmp)
            for file in score.FILES:
                p.create(folder/file,b"x")
            p.create(folder/"complete.json",dict(files={file:p.digest(folder/file) for file in score.FILES}))
            score.validate_end(folder)
            (folder/"tokens.json").write_bytes(b"y")
            with self.assertRaises(ValueError):
                score.validate_end(folder)
            with self.assertRaises(FileExistsError):
                p.create(folder/"complete.json",{})

    def test_synthetic_replay_then_scoring(self):
        # The synthetic scorer does not read the registered sample set or any real runs.
        import contextlib
        with TemporaryDirectory(dir=p.HERE) as tmp, contextlib.ExitStack() as stack:
            here=Path(tmp)
            folder=here/"trial"
            folder.mkdir()
            p.create(here/"plan.json",{})
            original=question("架空の質問","別表現")
            english=dict(original,text="test",paraphrase="another")
            p.create(here/"questions.jsonl",original)
            p.create(here/"english.jsonl",english)
            qs=p.prompts([original],[english])
            keys=["x","y"]
            p.create(folder/"manifest.json",dict(device="cpu",run="trial",image_order=keys,
                     plan_sha256=p.digest(here/"plan.json"),query_order=[[q["query_id"],q["form"]] for q in qs]))
            ocr=[dict(key=k,views=[dict(angle=a,text="") for a in p.ANGLES],passage="") for k in keys]
            p.create(folder/"ocr.jsonl",b"".join(p.packed(r) for r in ocr))
            p.create(folder/"tokens.json",{})
            p.create(folder/"document_order.json",[])
            vectors={k:np.eye(2) for k in p.LANGS}
            docs=np.empty((0,2))
            for name in score.FILES:
                if name.endswith(".npy"):
                    np.save(folder/name,docs if name=="documents.npy" else np.eye(2),allow_pickle=False)
            ranks=list(rank.all_scores(keys,qs,{k:"" for k in keys},np.eye(2),vectors,docs,vectors))
            p.create(folder/"rankings.jsonl",b"".join(p.packed(r) for r in ranks))
            p.create(folder/"complete.json",dict(files={f:p.digest(folder/f) for f in score.FILES},
                                               rankings=len(ranks)))
            frames={k:dict(frame_id=k,clip_id=k,group_id=k,source_frame=0,t_ms=0) for k in keys}
            answers={original["query_id"]:dict(key="x",kind="mock")}
            stack.enter_context(patch.object(score,"HERE",here))
            stack.enter_context(patch.object(score,"QUESTIONS",here/"questions.jsonl"))
            stack.enter_context(patch.object(score,"verified_plan",return_value={"configuration":{"image_sha256":keys}}))
            stack.enter_context(patch.object(score,"references",return_value=(frames,answers)))
            stack.enter_context(contextlib.redirect_stdout(None))
            score.report(folder)
            score.report(folder)
            obj=p.load(folder/"evaluation.json")
            self.assertEqual(len(obj["rows"]),18)
            self.assertEqual(obj["summary"]["text/siglip_ja"]["frame"]["top1"],1)
            self.assertEqual(obj["summary"]["paraphrase/e5_en"]["abstain"],1)


if __name__=="__main__":
    unittest.main()
