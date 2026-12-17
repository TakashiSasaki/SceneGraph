"""Recheck the evidence and optionally open an isolated copy in a local headless browser."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import build as b


class DataTests(unittest.TestCase):
    def test_rebuild(self):
        for mode in b.MODES:
            if mode != "current" and not (b.HERE/(mode+".js")).exists():
                continue
            for key, value in b.assemble(mode).items():
                self.assertEqual(b.sha(b.HERE/key), b.digest(value))

    def test_graph_alignment_and_tampering(self):
        src = b.HERE.parent/"reports/current"
        records = b.rows(src/"evidence.jsonl.gz")
        x = next(r for r in records if r["image"] == "p11" and r["condition"] == "fixed-30-relations")
        photo = b.photos()[x["image"]]
        cases = b.rows(src/"cases.tsv.gz")
        index = {(r["family"],r["condition"],r["image"],r["policy"]):r for r in cases}
        self.assertTrue(b.recompute(x,photo,index)["cards"][0]["score"]["full"])
        x["cards"][0]["boxes"][0] = [0,0,1,1]
        self.assertRaises(ValueError, b.recompute,x,photo,index)

    def test_scene_unions(self):
        rows = b.rows(b.HERE/"current.tsv")
        self.assertEqual(len(rows),256)
        for medium,n,hits,matched in (("real",16,11,3),("synthetic",8,0,0)):
            group = [r for r in rows if (r["family"],r["policy"],r["medium"]) == ("any","top3",medium)]
            self.assertEqual([sum(int(r[k]) for r in group) for k in ("images","target","full")],
                             [n,hits,matched])


SMOKE = r"""
window.addEventListener("load",function(){
  document.documentElement.dataset.verification="started"
  const check=(x,k)=>{if(!x)throw Error(k)}
  const $=selectId
  try{
    let count=0,images=0
    for(const [id,photo] of Object.entries(data.photos)){
      $("question").value=id
      update()
      const image=$("test-"+id)
      check(image.src===$("source").src&&image.naturalWidth===photo.size[0]&&image.naturalHeight===photo.size[1],id)
      check($("title").textContent===photo.query.ja,"question")
      images++
      for(const [key,records] of Object.entries(data.methods)){
        const r=records[id]
        for(const [policy,ranks] of Object.entries(r.ranks)){
          const a=summary(r,policy)
          check(a.cards.length===ranks.length,"number of cards")
          count++
        }
      }
    }
    $("method").value="vocabulary/fixed-30-relations"
    $("question").value="p11";$("policy").value="top3";update()
    check($("compare").rows.length===$("method").length,"comparison")
    check($("overlay").querySelectorAll("circle").length===3,"path")
    $("truth").click()
    check($("overlay").querySelectorAll("rect[stroke-dasharray]").length===4,"references")
    $("only").click()
    check($("compare").rows.length>0&&$("compare").rows.length<$("method").length,"filter")
    $("compare").querySelector("button").click()
    $("next").click();check($("question").value==="p12","next")
    $("prev").click();check($("question").value==="p11","back")
    $("method").value="vocabulary/fixed-30-relations";$("question").value="p13";update()
    check($("ranks").children.length>1,"ranks")
    $("ranks").children[1].click();check(active===1,"select")
    $("policy").value="hint";update()
    check(!$("ranks").children.length&&imageOkay(),"abstain")
    $("question").value="p03";$("method").value="transfer/Q+D/plain";$("policy").value="top1";update()
    check($("evidence").textContent.includes("異なる経路"),"wrong route")
    if(Object.hasOwn(data.methods,"subject/Q+G+D/plain")){
      for(const [q,key] of [["p05","指定区間が一致"],["p11","指定区間が一致"],["p10","判定には確認が必要"],["p15","異なる経路"]]){
        $("method").value="subject/Q+G+D/plain";$("question").value=q;update()
        check($("evidence").textContent.includes(key),"subject-order "+q)
      }
    }
    $("method").value="all/R1-G";$("question").value="p01";update()
    check($("summary").textContent.includes("打ち切り"),"failure")
    check(document.documentElement.scrollWidth<=window.innerWidth,"scroll")
    document.documentElement.dataset.verification=images+"-"+count
  }catch(e){document.documentElement.dataset.verification="failed "+e}
  function imageOkay(){return $("error").hidden}
})
"""


def check_browser(binary):
    with tempfile.TemporaryDirectory(dir=b.ROOT/".local",ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        html = (b.HERE/"index.html").read_text("utf8")
        (root/"check.js").write_text(SMOKE,encoding="utf8")
        html = html.replace("<head>", '<head><base href="'+b.HERE.as_uri()+'/">')
        markup = "".join('<img hidden id="test-'+key+'" src="'+row["file"]+'">' for key,row in b.photos().items())
        html = html.replace("</body>",markup+"</body>")
        html = html.replace("</body>", '<script src="'+(root/"check.js").as_uri()+'"></script></body>')
        path = root/"check.html"
        path.write_text(html,encoding="utf8")
        total = sum(b.read(b.HERE/(m+"-proof.json"))["cases"] for m in b.MODES
                    if (b.HERE/(m+".js")).exists())
        for width in (1260,510):
            cmd = [str(binary),"--headless=new","--no-first-run","--disable-extensions","--disable-gpu",
                   "--disable-background-networking","--no-default-browser-check","--disable-sync",
                   "--disable-component-update","--host-resolver-rules=MAP * ~NOTFOUND",
                   "--user-data-dir="+str(root/"chrome"),"--window-size="+str(width)+",930",
                   "--virtual-time-budget=60000","--dump-dom",path.as_uri()]
            result = subprocess.run(cmd, capture_output=True, timeout=60, check=True,
                                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            head = re.search("<html[^>]*>",result.stdout.decode("utf8","replace")).group()
            if f'data-verification="24-{total}"' not in head:
                raise ValueError(head)
            print(width,head)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser",type=Path)
    args = parser.parse_args()
    if not unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(DataTests)).wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
