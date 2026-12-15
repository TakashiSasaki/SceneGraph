"""Small, CPU, reference-free tests. Does not run any encoder."""
from pathlib import Path
import tempfile
import unittest
from order import HERE,np,p,LANGS,METHODS,prompt_orders,confirm_or_write,literal_score
from encode_docs import validate
from assess import evidence


class Tests(unittest.TestCase):
    def build(self,empty=False):
        keys = ["c","a","b"]
        q = dict(query_id="q",form="text",ja="棚の本",en="Book")
        words = {"a":"Book 1","c":"棚の本","b":""} if not empty else {k:"" for k in keys}
        keep = [k for k in keys if words[k]]
        units = {k:p.lexical_units(words[k]) for k in keep}
        docs = np.array([[0.,1.],[1.,0.]],np.float32)[:len(keep)]
        image = np.array([[1.,0.],[1.,0.],[0.,1.]],np.float64)
        query = {model+"_"+lang:np.array([1.,0.],np.float32) for model in ("siglip","e5") for lang in LANGS}
        return list(prompt_orders(keys,keep,image,docs,units,q,query))

    def test_modalities_and_ties(self):
        rows = self.build()
        self.assertEqual([x["method"] for x in rows],METHODS)
        ranks = {r["method"]:r["order"] for r in rows}
        self.assertEqual(ranks["siglip_ja"],[1,0,2])
        self.assertEqual(ranks["e5_ja"],[1,0])
        self.assertEqual(ranks["literal_ja"],[0])
        self.assertEqual(ranks["literal_en"],[1])
        self.assertEqual(ranks["image_literal_ja"],[0,1,2])
        self.assertEqual(ranks["ocr_both_en"],[1,0])

    def test_empty_text_has_no_ocr_rank(self):
        ranks = {r["method"]:r["order"] for r in self.build(empty=True)}
        for lang in LANGS:
            for method in ("literal","e5","ocr_both"):
                self.assertEqual(ranks[method+"_"+lang],[])
            self.assertEqual(ranks["all_three_"+lang],ranks["siglip_"+lang])

    def test_literal_parity(self):
        for q in ["Book","blue box","棚","ＡＦ４２","ｱﾀﾞﾌﾟﾀ",""]:
            for s in ["BOOK 1","AF-42","棚","box",""]:
                self.assertEqual(literal_score(p.lexical_units(q),p.lexical_units(s)),p.literal(q,s))

    def test_references_and_boundaries(self):
        rows = self.build()
        frames = [dict(key=str(i),clip_id="A" if i!=1 else "B",t_ms=t)
                  for i,t in enumerate((1000,2000,3001))]
        group = {"A":"g","B":"h"}
        target = {"k":dict(clip_id="A",group_id="g",t_ms=2000)}
        answers = {"q":{"key":"k"}}
        result = {item["method"]:item for item in evidence(rows,frames,target,answers,group)}
        item = result["siglip_ja"]
        self.assertEqual(item["rank"],2)
        self.assertFalse(item["flags"]["thin0/within1000@1"])
        self.assertTrue(item["flags"]["thin0/within1000@3"])
        self.assertEqual(item["top"]["3000"],[1,0])
        self.assertEqual(item["frame_evidence"][0]["by_method"]["literal_ja"][0],1)
        self.assertIsNone(result["literal_en"]["rank"])

    def test_no_duplicate_or_unverified_batches(self):
        x = np.zeros((1,384),np.float32)
        info = [dict(length=220,unknown=0,truncated=False)]
        with self.assertRaises(ValueError):
            validate(x,info,1)
        x[0,0] = 1
        validate(x,info,1)
        with self.assertRaises(ValueError):
            validate(x,info,2)
        with self.assertRaises(ValueError):
            validate(x,[dict(info[0],truncated=True)],1)
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            path = Path(directory)/"example.json"
            value = confirm_or_write(path,b"{}",False)
            self.assertEqual(confirm_or_write(path,b"{}",True),value)
            with self.assertRaises(ValueError):
                confirm_or_write(path,b"[]",False)
            self.assertEqual(path.read_bytes(),b"{}")


if __name__=="__main__":
    unittest.main()
