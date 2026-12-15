"""Read-only structural tests. They never download data or start a browser."""
from collections import Counter
from contextlib import redirect_stdout
from html.parser import HTMLParser
import io
import json
import unittest

import build


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.assets = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.links.append(a)
        if tag == "link":
            self.assets.append(a["href"])
        if "src" in a:
            self.assets.append(a["src"])


class TestView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with redirect_stdout(io.StringIO()):
            cls.scenes = build.dataset()
        cls.html = build.INDEX.read_bytes()
        cls.page = Page()
        cls.page.feed(cls.html.decode())
        cls.page.close()

    def test_frozen_page(self):
        self.assertEqual(self.html,build.generate(self.scenes))
        self.assertEqual(len(self.page.ids),len(set(self.page.ids)))
        self.assertEqual(len(self.scenes),32)
        self.assertEqual(sum(s["visible"] for s in self.scenes),695)

    def test_local_links_and_credits(self):
        self.assertEqual(Counter(self.page.assets),Counter(["inspect.js","screen.css",*(s["href"] for s in self.scenes)]))
        for asset in self.page.assets:
            self.assertTrue((build.HERE/asset).is_file(),asset)
        external = set()
        originals = []
        for a in self.page.links:
            link = a["href"]
            if link.startswith("https://"):
                external.add(link)
            elif not link.startswith("#"):
                self.assertTrue((build.HERE/link).is_file(),link)
                if a.get("class") == "original":
                    originals.append(link)
        self.assertCountEqual(originals,[s["href"] for s in self.scenes])
        self.assertEqual(external,{build.SITE,"https://creativecommons.org/licenses/by/4.0/"})

    def test_exception_shortcuts(self):
        links = [a["href"] for a in self.page.links if "issue" in a.get("class","")]
        cases = build.cases(self.scenes)
        self.assertEqual(links,[build.anchor(s,o) for s,o in cases])
        self.assertEqual([(s["scene"],o["index"]) for s,o in cases],[
            (700,7),(700,13),(868,21),(1191,15),(1515,15),(1897,11),(1897,30),(877,7)])
        self.assertEqual(cases[0][1]["delta"],[-3,0,0,11])
        self.assertTrue(all(o["type"]=="bottle" and s["band"]=="30-33" for s,o in cases[:-1]))
        self.assertEqual(cases[-1][1]["type"],"pouch")
        self.assertIsNone(cases[-1][1]["mask_edges"])

    def test_visible_last_pixel(self):
        for s in self.scenes:
            for o in s["items"]:
                if o["pixels"]:
                    x,y,w,h = o["bop"]
                    self.assertEqual(o["mask_edges"], [x,y,x+w+1,y+h+1])
                    self.assertEqual(o["state"]=="different", o["bop"]!=o["coco"])

    def test_do_not_blend_hidden(self):
        raw = [json.loads(line) for line in (build.MEDIA/"reference.jsonl").read_bytes().splitlines()]
        hidden, = [o for r in raw for o in r["hidden"]]
        with self.assertRaises(ValueError):
            build.detail(dict(hidden,pixels=1),True)
        with self.assertRaises(ValueError):
            build.detail(dict(hidden,bbox=[0,0,1,1]),True)
        with self.assertRaises(ValueError):
            build.detail(dict(raw[0]["objects"][0],bbox=[0,0,1,1]),False)


if __name__ == "__main__":
    unittest.main()
