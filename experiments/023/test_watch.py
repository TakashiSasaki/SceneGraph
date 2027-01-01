"""Tests require no network, GPU, dataset or model."""
import json
import random
import unittest
from watch import period, Watch, LIMITS, replay
from label_watch import LabelWatch, observe


def naive(s,m):
    for p in range(1,min(256,len(s)//4)+1):
        n=max(m,4*p)
        if n<=len(s) and s[-n:-p]==s[-n+p:]:return p
    return 0


class TestWatch(unittest.TestCase):
    def test_period(self):
        rng=random.Random(12)
        for p in [1,2,12,15,16,17,42,90,128,149,220,256,257]:
            word="".join(rng.choice("多段の収納0123abc") for _ in range(p))
            for size in (32,128,512,1024):
                for k in (3,4,5,20):
                    s="prefix"+word*k
                    for text in (s,s[:-1],s+"!",s[:-9]+"?"+s[-8:]):
                        self.assertEqual(period(text,size),naive(text,size))

    def test_incremental(self):
        for cls in (Watch,LabelWatch):
            text='{"label":"'+("領域_Ⅳ/"*850)+'"}'
            baseline=cls().feed(text)
            self.assertTrue(baseline)
            for n in (1,7,16,33,200,len(text)):
                tracker=cls()
                self.assertEqual([a for i in range(0,len(text),n) for a in tracker.feed(text[i:i+n])],
                                 baseline)
                self.assertLessEqual(len(tracker.tail),tracker.bound)
                self.assertEqual(tracker.seen,len(text))
            for a in baseline:
                self.assertNotIn(a,cls().feed(text[:a.at-1]))
                self.assertIn(a,cls().feed(text[:a.at]))
                self.assertEqual(a.at%16,0)
        self.assertEqual(set(replay(text)),set(LIMITS))

    def test_json_boundaries_and_escapes(self):
        text=json.dumps({"nodes":[{"label":"箱"}]*500},ensure_ascii=False)
        self.assertTrue(Watch().feed(text))
        self.assertFalse(LabelWatch().feed(text))
        self.assertFalse(LabelWatch().feed(json.dumps({"notlabel":'"label":"'+("abc"*1000)})))
        self.assertFalse(LabelWatch().feed('{"label":"'+("a"*300)+'","label":"'+("a"*300)+'"}'))
        self.assertTrue(LabelWatch().feed(json.dumps({"label":'a"\\'*300})))
        for key in ("value","labels","label_","labellabel",""):
            self.assertFalse(LabelWatch().feed(json.dumps({key:"a"*4000})))

    def test_observer_keeps_finish_and_usage(self):
        chunks=[{"choices":[{"delta":{"role":"assistant"}}]},
                {"choices":[{"delta":{"content":'{"label":"'}}]},
                {"choices":[{"delta":{"content":"abcd"*800}}]},
                {"choices":[{"delta":{"content":'"}'},"finish_reason":"stop"}]},
                {"choices":[],"usage":{"completion_tokens":2001}}]
        out=[]
        self.assertEqual(list(observe(iter(chunks),out.append)),chunks)
        self.assertEqual([r["minimum"] for r in out],[512,2048,3072])
        self.assertEqual([r["period"] for r in out],[4,4,4])
        with self.assertRaises(ValueError):list(observe([{"choices":[{"index":1}]}],out.append))

    def test_no_final_lookahead(self):
        self.assertEqual(Watch().feed("x"*511),[])
        a,=Watch().feed("x"*512)
        self.assertEqual((a.at,a.period),(512,1))
        self.assertEqual(Watch().feed("prefix"+"X"*512),[])
        self.assertEqual(Watch().feed("prefix"+"X"*522)[0].at,528)
        with self.assertRaises(TypeError):Watch().feed(b"raw")
        with self.assertRaises(ValueError):Watch([0])


if __name__=="__main__":unittest.main()
