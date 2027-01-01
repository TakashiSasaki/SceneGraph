"""Regression fixtures here are serial records from 017, never Colab observations."""
import copy
import gzip
import json
import unittest

import compare as c


class CompareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc=json.loads(gzip.decompress(c.PC.read_bytes()))
        folder=c.PREV/"records"/c.BASELINE
        raw=json.loads(gzip.decompress((folder/"trace.json.gz").read_bytes()))
        lines=gzip.decompress((folder/"responses.b64.gz").read_bytes()).splitlines()
        serial=[(r,b) for r,b in zip(raw["rows"],lines,strict=True) if r["mode"]!="parallel"]
        cls.fixture=dict(rows=[r for r,b in serial],blocks=[r for r in raw["blocks"] if r["mode"]!="parallel"])
        cls.payload=gzip.compress(b"\n".join(b for r,b in serial)+b"\n",mtime=0)

    def test_measurement(self):
        c.compare_pc(self.pc)
        data=c.join(self.pc,self.fixture,self.payload)
        result={(r["model"],r["subset"]):r for r in c.metrics(data)}
        row=result["QG","all"]
        self.assertEqual((row["n"],row["pc_prompt"],row["pc_generated"]),(128,61103,2423))
        self.assertEqual(result["QG","same_counts_and_text"]["n"],124)
        self.assertAlmostEqual(row["pc_total_s"],77.647)
        self.assertAlmostEqual(row["pc_total_s"],sum(result[m,"all"]["pc_total_s"] for m in "QG"))
        self.assertAlmostEqual(row["pc_tokens_per_s"],2423/41.785606)
        self.assertAlmostEqual(row["pc_speed_ratio"],row["colab_total_s"]/row["pc_total_s"])
        self.assertAlmostEqual(sum(row["difference_"+k] for k in ("prompt_s","decode_s","residual_s")),
                               row["colab_total_s"]-row["pc_total_s"])
        for item in data[:2]:
            item["pc"]=dict(item["pc"],http_s=999)
        self.assertEqual(c.metrics(data)[4],row)

    def test_reject_changed_pc(self):
        pc=copy.deepcopy(self.pc)
        pc["rows"][2]["pc"]["prompt_s"]+=.125
        with self.assertRaises(ValueError):
            c.compare_pc(pc)

    def test_reject_bad_traces(self):
        for key,value in (("payload","0"*64),("attempt","different"),("finish","length"),
                          ("response","0"*64),("mode","parallel"),("http_s",0)):
            with self.subTest(key=key):
                trace=copy.deepcopy(self.fixture)
                trace["rows"][5][key]=value
                with self.assertRaises(ValueError):
                    c.join(self.pc,trace,self.payload)
        for key,value in (("order","GQ"),("overlap_s",.1)):
            trace=copy.deepcopy(self.fixture)
            trace["blocks"][1][key]=value
            with self.assertRaises(ValueError):
                c.join(self.pc,trace,self.payload)
        trace=copy.deepcopy(self.fixture)
        trace["rows"].pop()
        with self.assertRaises(ValueError):
            c.join(self.pc,trace,self.payload)

    def test_reject_cache_and_changed_usage(self):
        trace=copy.deepcopy(self.fixture)
        trace["rows"][3]["usage"]["completion_tokens"]+=1
        with self.assertRaises(ValueError):
            c.join(self.pc,trace,self.payload)
        line=gzip.decompress(self.payload).splitlines()[2]
        reply=json.loads(c.base64.b64decode(line))
        reply["timings"]["cache_n"]=3
        with self.assertRaises(ValueError):
            c.counters(reply,1.0)


    def test_direct_pairing_and_per_image_totals(self):
        rows=c.direct_pc()
        # Duplicate only the PC observations to test the math. No Colab data enter this fixture.
        direct=[dict(r,colab=r["pc"],same_counts=True,same_text=True,mode="direct") for r in rows]
        results=c.metrics(direct,"direct")
        self.assertEqual([r["n"] for r in results],[8,8,8,8,16,16])
        self.assertAlmostEqual(results[4]["pc_total_s"],79.439)
        self.assertEqual(results[0]["pc_generated"],3103)
        self.assertEqual(results[2]["pc_generated"],2076)
        paired=c.join(self.pc,self.fixture,self.payload)
        images=c.per_image(paired+direct)
        self.assertEqual(len(images),48)
        self.assertEqual(sum(x["n"] for x in images if x["model"]=="QG"),144)
        self.assertTrue(all(x["pc_speed_ratio_without_this_image"]==1 for x in images if x["task"]=="direct"))
        with self.assertRaises(ValueError):
            c.per_image(paired+direct[:-1])
        with self.assertRaises(ValueError):
            c.join_direct([dict(rows[0],attempt="wrong")],20)
        with self.assertRaises(ValueError):
            c.join_direct([],20)

    def test_worker(self):
        code,plan=c.build("sg022-fixed-fixture")
        self.assertEqual(c.sha(code),plan["sha256"])
        self.assertEqual(plan["machine_shape"],"T4")
        self.assertIn(b'modes=["serial"]',code)
        self.assertIn(b'full_measure(root.parent,target,servers,direct,out)',code)
        self.assertNotIn(b'/kaggle/input',code)


    def test_recorded_files_and_user_replay(self):
        import outputs
        folders=sorted((c.HERE/"records").glob("sg022-*/receipt.json"))
        self.assertTrue(folders)
        for p in folders:
            rid,links,direct=c.replay(p.parent,self.pc)
            self.assertEqual((links,direct),c.audit(rid,self.pc))
            self.assertEqual((links[0]["n"],direct[0]["n"]),(64,8))
            data={k:(p.parent/k).read_bytes() for k in c.FILES}
            _,plan=c.build(rid)
            for key in c.FILES:
                altered=dict(data)
                altered[key]=b"{}" if key!="worker.log" else b"NO RESULT\n"
                if key=="result.json":altered[key]=data[key]+b" "
                with self.subTest(key=key), self.assertRaises(ValueError):
                    c.measurements(rid,plan,self.pc,altered)
            rows=c.read(p.parent/"direct.json")
            changed=copy.deepcopy(rows)
            changed[0]["raw"]=rows[1]["raw"]
            with self.assertRaises(ValueError):
                c.join_direct(changed,9999)
            report=outputs.fields(outputs.originals(None),rows)
            self.assertEqual(sum(x["difference"]=="identical" for x in report),
                             next(x["same_text"] for x in direct if x["model"]=="QG" and x["subset"]=="all"))


if __name__=="__main__":
    unittest.main()
