"""Test the compact catalog and frame page. Optionally exercise a local Chromium browser."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import finder_replay as finder
import finder_movies as movies


class FinderTests(unittest.TestCase):
    def test_git_data(self):
        data = json.loads(finder.catalog(finder.receipt()))
        files = finder.inventory()
        self.assertEqual({r["path"] for row in data for r in (row, row.get("lead")) if r},
                         {n for n, *_ in files["images"]})
        markup = finder.markup(finder.catalog(finder.receipt()), finder.receipt())
        self.assertNotIn(b"#t=", markup)
        self.assertIn(b'href="credits.json"', markup)

    def test_anchors(self):
        a = dict(frame="a", video="movie", t=3, play_ms=2, sha256="image", video_sha256="digest", path="f", rgb="p")
        row = dict(a, lead=a.copy())
        proof = dict(anchors=1, sources=1, direct=1, parent=1, links=2)
        anchor = dict(a, direct=1, parent=1)
        finder.check_anchors([row], [anchor], proof, lambda _: "p")
        for bad in ("t", "video_sha256", "sha256", "play_ms", "frame", "path"):
            drift = deepcopy(row)
            drift["lead"][bad] = "changed"
            with self.assertRaisesRegex(ValueError, "anchor mismatch"):
                finder.check_anchors([drift], [anchor], proof, lambda _: "p")
        with self.assertRaisesRegex(ValueError, "pixels"):
            finder.check_anchors([row], [anchor], proof, lambda _: "X")

    def test_sources(self):
        groups = [*movies.sources("ego"), *movies.sources("storage")]
        self.assertEqual(len(groups), 13)
        self.assertEqual(sum(size for key, name, size, expected, views in groups), 7_262_288_689)
        targets = set()
        for key, name, size, expected, views in groups:
            for clip in views:
                folder = finder.EXP if "original" in clip else movies.STORAGE
                targets.update(p for p, *_ in movies.targets(folder, clip))
        self.assertEqual(len(targets), 46)
        self.assertEqual(len(finder.clips("tum_sources.json")), 6)

    def test_nonoverwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve() / "page"
            finder.save_or_check(p, b"original", True)
            finder.save_or_check(p, b"original", False)
            with self.assertRaisesRegex(ValueError, "changed output"):
                finder.save_or_check(p, b"changed", True)
            self.assertEqual(p.read_bytes(), b"original")

    def test_preserve_provenance(self):
        row = dict(video="a", path="first", lead=dict(video="b", path="second"))
        copy = finder.frame_copy(row)
        self.assertEqual(copy, dict(path="first", lead=dict(path="second")))
        self.assertEqual(row["lead"]["video"], "b")


SCRIPT = r"""
window.addEventListener("load", async () => {
  const page=document.documentElement;
  const check=(test,label)=>{if(!test)throw Error(label)};
  try {
    check(rows.length===3349,"catalog");
    for(const button of get("examples").children){
      button.click();
      check(matches.length && get("cards").firstChild,button.textContent);
      check(page.scrollWidth<=page.clientWidth+2,"overflow "+button.textContent);
      check(!document.querySelector('a[href*="#t="]'),"movie link without media");
    }
    setExample("箱を最後に見た場所","室内・手元","ego_7115c084e3af",true);
    check(matches[0].t===18967 && !get("time").disabled,"box");
    get("time").value="13";get("time").dispatchEvent(new Event("change"));
    check(matches.length===2 && matches.every(r=>r.t===12267),"cutoff");
    check(get("cards").textContent.includes("12.267 秒"),"display");
    setExample("小瓶候補B","仮の収納履歴","u05");
    check(matches[0].lead.place==="低い棚の下段" && get("cards").textContent.includes("中身は未確認"),"parent");
    get("time").value="17";get("go").click();
    check(!matches[0].lead && !get("cards").textContent.includes("親を見た画像"),"future");
    get("time").value="10";get("go").click();
    check(!matches.length && !get("cards").children.length,"empty");
    const paths=new Set(rows.flatMap(r=>r.lead?[r.path,r.lead.path]:[r.path]));
    check(paths.size===181,"number of images");
    await Promise.all([...paths].map(path=>new Promise((resolve,reject)=>{
      const pic=new Image();
      pic.onload=()=>pic.naturalWidth>0?resolve():reject(Error(path));
      pic.onerror=()=>reject(Error(path));pic.src=source(path);
    })));
    page.dataset.verification="passed";
  } catch(error){page.dataset.failure=String(error)}
});
"""


def check_browser(browser):
    page = (finder.OUT / "frames.html").read_text(encoding="utf8")
    expected = finder.markup(finder.catalog(finder.receipt()), finder.receipt()).decode()
    if page != expected:
        raise ValueError("different page")
    for width in (390, 1280):
        with tempfile.TemporaryDirectory() as tmp, tempfile.NamedTemporaryFile(
                dir=finder.OUT, suffix=".html", delete_on_close=False) as test:
            test.write(page.replace("</html>", "<script>" + SCRIPT + "</script></html>").encode())
            test.close()
            args = [str(browser), "--headless", "--disable-background-networking", "--disable-gpu",
                    "--no-first-run", "--disable-extensions", "--disable-sync", "--no-default-browser-check",
                    "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND",
                    "--user-data-dir=" + str(Path(tmp) / "profile"), "--window-size=" + str(width) + ",960",
                    "--virtual-time-budget=60000", "--dump-dom", Path(test.name).as_uri()]
            output = subprocess.run(args, capture_output=True, timeout=90, check=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            header = re.search("<html[^>]*>", output.stdout.decode("utf8", "replace")).group()
            if 'data-verification="passed"' not in header:
                raise ValueError(header)
            print(width, header)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--browser", type=Path)
    args = cli.parse_args()
    if not unittest.main(argv=[sys.argv[0]], exit=False).result.wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
