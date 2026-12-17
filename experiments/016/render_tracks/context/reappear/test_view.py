"""Check all 119 keys and original frames using an isolated, offline browser."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path
import export_moves as v

SCRIPT = r"""
window.addEventListener("load",()=>{
  const root=document.documentElement;
  function check(ok,label){if(!ok)throw new Error(label)}
  try{
    check(root.scrollWidth<=window.innerWidth,"horizontal overflow");
    check(document.querySelectorAll(".source").length===75 &&
      [...document.querySelectorAll(".source")].every(x=>x.naturalWidth===960),"photos");
    check($("item").length===119 && $("methods").children.length===4,"cases");
    const counts=[119,18,1,63];
    for(let i=0;i<6;i++){
      $("filter").selectedIndex=i;
      $("filter").onchange();
      const n=$("item").length;
      check(i<4?n===counts[i]:n>0,"filter "+i);
      check($("photos").querySelectorAll("img").length===2,"panels");
      $("prev").click();
      check($("item").selectedIndex===n-1,"wrap");
      $("next").click();
      check($("item").selectedIndex===0,"next");
    }
    $("filter").value="loss"; $("filter").onchange();
    check(active.instance==="r19/p0-0" && $("status").textContent.includes("同点"),"ties");
    $("candidates").children[2].click();
    check($("status").textContent.includes("同じ個体"),"third");
    $("methods").children[0].click();
    check($("status").textContent.includes("同じ個体"),"control");
    $("truth").click();
    check(document.querySelectorAll("rect").length===4,"hide marks");
    $("filter").value="all";$("filter").onchange();
    for(let i=0;i<119;i++){
      $("item").selectedIndex=i; $("item").onchange();
      check($("title").textContent.includes(active.instance),"choice");
      check(root.scrollWidth<=window.innerWidth,"overflow "+i);
    }
    root.dataset.verification="passed";
  }catch(e){root.dataset.failure=String(e)}
});
"""


def verify(binary):
    with tempfile.TemporaryDirectory(dir=v.pd.ROOT/".local",ignore_cleanup_errors=True) as temp:
        directory=Path(temp)
        script=directory/"verify.js"
        script.write_text(SCRIPT,"utf8")
        prefetch = """<script>for(const x of Object.values(moves.photos)){
          let el=new Image();el.hidden=true;el.className="source";el.src=x.file;document.body.append(el)
        }</script>"""
        page=(v.HERE/"index.html").read_text("utf8")
        page=page.replace("<head>",'<head><base href="'+v.HERE.as_uri()+'/">')
        page=page.replace("</body>",prefetch+'<script src="'+script.as_uri()+'"></script></body>')
        check=directory/"check.html"
        check.write_text(page,"utf8")
        for width in [1320,420]:
            args=[str(binary),"--headless=new","--no-first-run","--no-default-browser-check",
                  "--disable-gpu","--disable-sync","--disable-extensions","--disable-background-networking",
                  "--disable-component-update","--host-resolver-rules=MAP * ~NOTFOUND",
                  "--user-data-dir="+str(directory/"profile"),"--window-size="+str(width)+",1000",
                  "--virtual-time-budget=45000","--dump-dom",check.as_uri()]
            data=subprocess.run(args,check=True,capture_output=True,timeout=70,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            header=re.search("<html[^>]*>",data.stdout.decode("utf-8","replace")).group()
            v.require('data-verification="passed"' in header,header)
            print(width,header)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",type=Path)
    args=parser.parse_args()
    for name, blob in v.assemble().items():
        v.stable(v.HERE/name,blob,False)
    print("119 transitions, 4 policies, 75 frames")
    if args.browser:
        verify(args.browser)
