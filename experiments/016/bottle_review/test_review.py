"""Read-only checks of the archive and blank packet, plus an isolated browser smoke test."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from prepare import HERE, PACKET, ROOT, CHOICES, digest, frames, geometry, inspect_csv, packet, registered
from bottle_check import PARENTS, MARGINS, v


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = registered()
        cls.cards, _ = frames(cls.items)
        cls.slots = [c["slot"] for c in cls.cards]

    def test_selection_from_predictions(self):
        independent = {}
        for name in PARENTS:
            path = HERE.parent / "runs" / name / "predictions.jsonl"
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    r = json.loads(line)
                    if r["condition"] != "R2-low":
                        continue
                    for n in r["nodes"]:
                        if n["label"] == "bottle":
                            s = digest([r["run_id"],r["frame_id"],n["id"],n["bbox"]])[:16]
                            self.assertNotIn(s, independent)
                            independent[s] = (r["sha256"], n["bbox"])
        self.assertEqual(set(self.slots), set(independent))
        self.assertEqual(len(self.cards), 41)
        for c in self.cards:
            h, box = independent[c["slot"]]
            img = (PACKET / c["src"]).read_bytes()
            self.assertEqual(digest(img), h)
            _, crop, _ = v.crop(img, [{"bbox":box}], MARGINS["context"])
            self.assertEqual(c["zoom"], crop)
            self.assertEqual(c["rect"], [v*s for v,s in zip(box, (c["width"],c["height"])*2)])

    def test_clipped(self):
        self.assertEqual(geometry([0,.01,.99,1], 200,100)[1], [0,0,200,100])
        for bad in [[.1,.2,0,.8],[-.1,0,.9,.2],[0,.2,.3,1.1],[0,0,0,.3],[0,0,1,float("nan")]]:
            with self.assertRaises(ValueError):
                geometry(bad, 320, 240)

    def test_blank_and_privacy(self):
        info = packet()
        self.assertEqual(info["template"], {"rows":41, "judged":0, "unanswered":41})
        html = (PACKET / "review.html").read_text("utf-8")
        self.assertNotIn("localStorage", html)
        self.assertIn("connect-src 'none'", html)
        self.assertEqual(html.count("bottle"), 1)  # one equal-weight answer choice
        self.assertFalse(any(x[key] in html for x in self.items
                             for key in ["run_id", "frame_id", "path", "original", "proof", "image"]))
        for card in self.cards:
            self.assertEqual(set(card), {"src","width","height","rect","zoom","slot"})
            self.assertRegex(card["src"], r"^media/[0-9]{2}\.png$")

    def test_csv(self):
        src = "slot,label,note\r\n0a,,\r\n0b,,\r\n"
        keys = ["0a","0b"]
        for name in CHOICES:
            edited = src.replace("0b,,", '0b,'+name+',"テスト, ""確認"""').encode()
            self.assertEqual(inspect_csv(edited,keys)["judged"], 1)
            with self.assertRaises(ValueError):
                inspect_csv(edited,keys,blank=True)
        for bad in [src.replace("0b","0a"),src.replace("0b","ff"),src.replace("0b,,","0b,yes,"),
                    src.replace("0b,,","0b,"),src.replace("label","class"),src.split("0b")[0]]:
            with self.assertRaises(ValueError):
                inspect_csv(bad.encode(),keys)


# No predictions are modified. The only non-empty answer test uses a detached string in memory.
SMOKE = r'''
<script>
(async()=>{
  try {
    const fail=why=>{throw Error(why);};
    const wait=async()=>{
      for(let t=0;t<400 && !current;t++) await new Promise(done=>setTimeout(done,20));
      if(!current || el("answer").disabled) fail("unavailable");
    };
    const initial=exportCSV();
    if([...parseCSV(initial).values()].some(a=>a[0]||a[1])) fail("initial");
    const trial=initial.replace(slots[0]+',,""',slots[0]+',other,"a, ""b"""');
    if(parseCSV(trial).get(slots[0])[1]!=='a, "b"') fail("resume");
    let blocked=false;
    try {parseCSV(initial.replace(slots[0],slots[1]));} catch {blocked=true;}
    if(!blocked) fail("duplicate");
    for(let i=0;i<cards.length;i++) {
      if(i) el("next").click();
      await wait();
      if(el("slot").textContent!==slots[i] || document.querySelector("#choices input:checked")) fail("binding");
      if(!current.src.endsWith(cards[i].src) || el("scene").width<100 || el("detail").width<10) fail("display");
      if(!el("outline").checked) fail("outline");
      el("outline").click();
    }
    el("open").click();
    await wait();
    if(cursor!==0 || exportCSV()!==initial || unsaved) fail("dirty");
    document.documentElement.dataset.checked=String(cards.length);
  } catch(e) {
    document.documentElement.dataset.error=String(e);
  }
})();
</script>
'''


def check_browser(binary):
    # Use a separate folder with a local copy of the page, never edit the reviewed packet.
    import shutil
    with tempfile.TemporaryDirectory(dir=PACKET.parent) as tmp:
        temp = Path(tmp)
        page = temp / "check.html"
        shutil.copytree(PACKET / "media", temp / "media")
        page.write_text((PACKET / "review.html").read_text("utf-8").replace("</body>", SMOKE + "</body>"),
                        encoding="utf-8")
        cmd = [str(binary), "--headless=new", "--no-first-run", "--disable-gpu", "--disable-extensions",
               "--disable-background-networking", "--no-default-browser-check", "--disable-sync",
               "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND",
               "--user-data-dir="+str(temp / "profile"), "--virtual-time-budget=60000",
               "--dump-dom", page.as_uri()]
        result = subprocess.run(cmd, capture_output=True, timeout=60, check=True)
        head = re.search("<html[^>]*>", result.stdout.decode("utf-8", "replace")).group()
        if 'data-checked="41"' not in head:
            raise RuntimeError(head)
        print("Browser rendered 41 blank cards and verified CSV serialization, parsing and duplicate rejection.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", type=Path, help="optional path to a local Chromium binary")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ReviewTests))
    if not result.wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
