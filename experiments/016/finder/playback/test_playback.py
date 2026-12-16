"""Verify the local finder buttons plus actual browser media decoding and seek positions."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import rebuild as m


class Tests(unittest.TestCase):
    def test_clock_and_boundaries(self):
        f = m.Fraction
        r = m.timing(16233, f(487000,30), f(488000,30))
        self.assertTrue(r["original_early"])
        self.assertEqual(r["seek_ms"],16250)
        self.assertFalse(m.timing(0,0,34)["original_early"])
        with self.assertRaises(ValueError):
            m.timing(1,0,34)
        with self.assertRaises(ValueError):
            m.timing(0,0,0)

    def test_distinct_cameras(self):
        src = [r for r in m.catalog() if r["clip"]=="u04"]
        cameras,_ = m.collect(src)
        self.assertEqual(len({r["video"] for r in src}),3)
        self.assertTrue(len(cameras)>=3)
        src.append(dict(src[-1],video="different.mp4"))
        with self.assertRaises(ValueError):
            m.collect(src)

    def test_identical_frame_reference(self):
        r = next(r for r in m.catalog() if r.get("video"))
        groups,c = m.collect([r,r])
        self.assertEqual((len(groups),sum(c.values())), (1,2))
        with self.assertRaises(ValueError):
            m.collect([r,dict(r,play_ms=0)])

    def test_all_saved_anchors(self):
        checked()


def checked():
    proof = json.loads((m.HERE/"proof.json").read_bytes())
    records = m.HERE/"anchors.jsonl"
    assert proof["files"]["anchors.jsonl"] == m.sha(records)
    anchors = [json.loads(l) for l in records.read_bytes().splitlines()]
    rows = m.catalog()
    assert m.page(anchors) == (m.OUT/"play.html").read_bytes()
    assert proof["files"]["play.html"] == m.sha(m.OUT/"play.html")
    expected, counts = m.collect(rows)
    assert len(anchors) == len({r["frame"] for r in anchors}) == 109
    for r in anchors:
        assert all(r[k] == v for k,v in expected[r["video"]][r["number"]].items())
        assert r["start_ms"] < r["seek_ms"] < r["end_ms"]
        assert all(counts[key,r["frame"]] == r[key] for key in ("direct","parent"))
        if "preview" in r:
            assert m.sha(m.OUT/r["preview"]) == r["preview_sha256"]
    return anchors


TEST = """
window.addEventListener("load",()=>{
  const report=x=>document.documentElement.dataset.out=JSON.stringify(x)
  const check=(x,k)=>{if(!x)throw Error(k)}
  try{
    const buttons=[...get("examples").querySelectorAll("button")]
    check(buttons.length===7,"examples")
    for(const b of buttons){
      b.click()
      check(get("cards").children.length>0,b.textContent)
    }
    setExample("箱を最後に見た場所","室内・手元","ego_7115c084e3af",true)
    check(matches[0].t===18967,"last")
    get("time").value="13";render()
    check(matches[0].t===12267,"cutoff")
    setExample("小瓶候補B","仮の収納履歴","u05")
    check(matches[0].lead.t===22199.988&&get("cards").textContent.includes("親を見た映像"),"lead")
    get("time").value="17";render()
    check(!matches[0].lead&&!get("cards").textContent.includes("親を見た映像"),"lead after cutoff")
    setExample("小瓶候補B")
    check(matches.length===0,"draft leak")
    setExample("第２巻","本棚")
    check(matches.length===31,"book")
    setExample("配置371 高解像度","箱の個数")
    check(matches.length===2,"count")
    let n=0
    const links={}
    for(const row of rows)for(const r of [row,row.lead]){
      if(!r?.video)continue
      const parent=document.createElement("div")
      movieLink(parent,r,r!==row)
      const urls=Array.from(parent.querySelectorAll("a"),a=>a.href)
      const id=r.frame
      check(!links[id]||JSON.stringify(links[id])===JSON.stringify(urls),"link mismatch")
      links[id]=urls
      n++
    }
    check(n===1338,"missing link")
    report({links,n})
  }catch(e){report({error:String(e)})}
})
"""

MEDIA = """
const items=PROBES
const status={}
function record(i,code){
  status[i]=code
  document.documentElement.dataset.out=JSON.stringify(status)
}
items.forEach(({url,kind},i)=>{
  if(kind==="image"){
    let p=new Image()
    p.onload=()=>record(i,p.naturalWidth&&p.naturalHeight?"ok":"empty")
    p.onerror=()=>record(i,"bad")
    p.src=url
    document.body.append(p)
  }else{
    let v=document.createElement("video")
    v.muted=true
    v.preload="auto"
    v.onerror=()=>record(i,"error"+v.error.code)
    v.onloadeddata=v.oncanplay=v.onseeked=()=>{
      if(v.videoWidth>0&&v.readyState>=2&&!v.seeking)record(i,v.currentTime)
    }
    v.src=url
    document.body.append(v)
  }
})
"""

def execute(binary,profile,markup):
    from html import unescape
    with tempfile.NamedTemporaryFile(dir=m.OUT, suffix=".html", delete_on_close=False) as tmp:
        tmp.write(markup.encode("utf8"))
        tmp.close()
        cmd=[str(binary),"--headless=new","--disable-gpu","--no-first-run","--disable-extensions",
             "--disable-background-networking","--disable-sync","--no-default-browser-check",
             "--disable-component-update","--host-resolver-rules=MAP * ~NOTFOUND",
             "--user-data-dir="+profile,"--virtual-time-budget=60000","--dump-dom",Path(tmp.name).as_uri()]
        result = subprocess.run(cmd,capture_output=True,timeout=90,check=True,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        text = result.stdout.decode("utf8","replace")
        out = re.search(r'<html[^>]*data-out="([^"]+)"', text)
        if not out:
            raise ValueError(text[:180])
        return json.loads(unescape(out[1]))


def check_browser(binary):
    anchors = checked()
    vrows = m.catalog()
    images = sorted({(m.ROOT/t["path"]).as_uri() for r in vrows for t in (r,r.get("lead")) if t})
    cases = [dict(url=k,kind="image") for k in images]
    with tempfile.TemporaryDirectory(dir=m.OUT,ignore_cleanup_errors=True) as td:
        body = (m.OUT/"play.html").read_text("utf8").replace("</html>", "<script>"+TEST+"</script></html>")
        ui = execute(binary,td,body)
        if "error" in ui:
            raise ValueError(ui["error"])
        for r in anchors:
            links = ui["links"][r["frame"]]
            url = (m.ROOT/r["video"]).as_uri()+"#t="+format(r["seek_ms"]/1000,".6f")
            assert links[-1] == url, (r["frame"],links[-1],url)
            if "preview" in r:
                url = (m.OUT/r["preview"]).as_uri()+"#t="+format(r["preview_seek_ms"]/1000,".6f")
                assert links[0] == url and len(links)==2
            cases.append(dict(kind="video",url=url))
        print("buttons and cutoffs ok",len(images),"images",len(anchors),"seek targets", ui["n"],"video references")
        for i in range(0,len(cases),12):
            group = cases[i:i+12]
            js = MEDIA.replace("PROBES",json.dumps(group))
            statuses = execute(binary,td,"<!doctype html><html><body><script>"+js+"</script></body></html>")
            for z, entry in enumerate(group):
                observed = statuses.get(str(z))
                if entry["kind"]=="image":
                    assert observed=="ok",(entry["url"],observed)
                else:
                    target = float(entry["url"].split("#t=")[1])
                    assert type(observed) in (float,int) and abs(observed-target)<.00001,(entry["url"],observed)
        print("All image and video anchors loaded, decoded, and checked")


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--browser",type=Path)
    args = cli.parse_args()
    if not unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
