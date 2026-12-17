"""Replay all ranked cards, then optionally verify controls in a temporary local browser profile."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import export_view as v

SMOKE = r"""
window.addEventListener("load", () => {
  const page=document.documentElement;
  function check(condition, label){ if(!condition) throw new Error(label) }
  try {
    check($("query").length===20 && $("method").length===54, "selectors");
    check(document.querySelectorAll("#cards article").length===3, "first search");
    check(document.querySelectorAll("#cards img")[1].naturalWidth>0, "evidence");
    check(Array.from(document.querySelectorAll(".trial")).every(x=>x.naturalWidth>0) &&
      document.querySelectorAll(".trial").length===24, "source images");
    check($("evidence").hidden && $("warning").hidden, "warnings");
    $("truth").click();
    check($("evidence").textContent.includes("2位") &&
      document.querySelectorAll("#cards .good").length===1, "ranked answer");
    check(document.querySelectorAll("#cards svg").length===3, "boxes");
    check(document.querySelectorAll("#cards svg")[1].querySelectorAll("rect").length===4, "path");
    document.querySelector("[data-order=plain]").click();
    check($("evidence").textContent.includes("31位") && !document.querySelector("#cards .good"), "loss");
    document.querySelector("[data-order=spread]").click();
    check($("evidence").textContent.includes("5位"), "spread");
    $("boxes").click();
    check(!document.querySelector("#cards svg"), "toggle");
    $("count").value="10"; $("count").dispatchEvent(new Event("change"));
    check(document.querySelectorAll("#cards article").length===10, "limit");
    $("cue").value="strict"; $("cue").dispatchEvent(new Event("change"));
    check($("evidence").textContent.includes("指定個体の一致なし"), "code");
    $("query").value="q000"; $("query").dispatchEvent(new Event("change"));
    check($("evidence").querySelectorAll("a").length===5, "shared prompt");
    $("method").value="all/R1-Q"; $("method").dispatchEvent(new Event("change"));
    check(document.querySelector("#cards .empty"), "empty");
    for(const q of $("query").options) {
      $("query").value=q.value; update();
      check(page.scrollWidth<=page.clientWidth+2, "layout "+q.value);
    }
    page.dataset.verification="passed";
  } catch(e) {page.dataset.failure=String(e)}
});
"""


class ViewerTest(unittest.TestCase):
    def test_export(self):
        for file, data in v.assemble().items():
            self.assertEqual(v.sha(v.HERE/file), v.digest(data))


def check_browser(binary):
    with tempfile.TemporaryDirectory(dir=v.build.ROOT / ".local", ignore_cleanup_errors=True) as path:
        root = Path(path)
        script = root / "smoke.js"
        script.write_text(SMOKE, "utf8")
        photos = "".join('<img hidden class="trial" src="' + x["file"] + '">' for x in v.build.photos().values())
        html = (v.HERE / "index.html").read_text("utf8")
        html = html.replace("<head>", '<head><base href="' + v.HERE.as_uri() + '/">')
        html = html.replace("</body>", photos + '<script src="' + script.as_uri() + '"></script></body>')
        test = root / "test.html"
        test.write_text(html, "utf8")
        for width in (1360, 480):
            cmd = [str(binary), "--headless=new", "--disable-background-networking", "--disable-gpu",
                   "--no-first-run", "--disable-extensions", "--disable-sync", "--no-default-browser-check",
                   "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND",
                   "--user-data-dir=" + str(root / "chrome"), "--window-size=" + str(width) + ",960",
                   "--virtual-time-budget=60000", "--dump-dom", test.as_uri()]
            output = subprocess.run(cmd, capture_output=True, timeout=60, check=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            header = re.search("<html[^>]*>", output.stdout.decode("utf8", "replace")).group()
            if 'data-verification="passed"' not in header:
                raise ValueError(header)
            print(width, header)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", type=Path)
    args = parser.parse_args()
    if not unittest.main(argv=["test_view"], exit=False).result.wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
