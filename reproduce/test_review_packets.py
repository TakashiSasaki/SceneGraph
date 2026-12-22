"""Check public review packets. Test entries are synthetic, isolated, and never saved as human votes."""
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import review_packets as rp


def packet(name):
    return json.loads(gzip.decompress((rp.DATA / (name + ".json.gz")).read_bytes()))


class PacketTests(unittest.TestCase):
    def test_index(self):
        for group in rp.TRIALS:
            with self.subTest(group=group):
                records = packet(group)
                index = rp.read(rp.DATA / "files.json")[group]
                self.assertEqual(rp.digest((rp.DATA / (group + ".json.gz")).read_bytes()), index["snapshot"])
                for key in rp.JSON_FILES:
                    self.assertEqual(rp.digest(rp.encode(records[key]) + b"\n"), index["files"][key])
                self.assertEqual(rp.digest(rp.render(records["blind/cases.json"])), index["files"]["blind/index.html"])

    def test_development_subset(self):
        small, full, test = [packet(group)["sources"] for group in rp.TRIALS]
        self.assertLess(small.items(), full.items())
        self.assertFalse(set(full.values()) & set(test.values()))

    def test_wrong_group_or_predicate(self):
        data = packet("dev8")
        with self.assertRaisesRegex(ValueError, "experiment"):
            rp.assemble("test", data)
        data["blind/cases.json"][0]["predicate"] = "changed"
        with self.assertRaisesRegex(ValueError, "review data"):
            rp.assemble("dev8", data)

    def test_wrong_number_of_edges(self):
        data = packet("dev8")
        data["audit/rows.json"][0]["edges"] += 1
        with self.assertRaisesRegex(ValueError, "graph counts"):
            rp.assemble("dev8", data)

    def test_existing_files_and_missing_photos(self):
        with tempfile.TemporaryDirectory(dir=rp.READY / ".local") as tmp:
            folder = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing photo"):
                rp.assemble("dev8", packet("dev8"), folder)
            target = folder / "blind/index.html"
            rp.put(target, b"user file", True)
            with self.assertRaisesRegex(ValueError, "changed file"):
                rp.verify("dev8", True, target=folder)
            self.assertEqual(target.read_bytes(), b"user file")

    def test_synthetic_history(self):
        sys.path.insert(0, str(rp.READY))
        import review_edges
        group = "public-dev8"
        rp.verify("dev8")
        items = packet("dev8")["blind/cases.json"]
        row = dict(case_id=items[0]["case_id"], protocol=rp.PROTOCOL, reviewer="unit-test",
                   subject="正しい", object="正しい", relation="不明", note="synthetic", time="2026-01-01T00:00:00Z")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.jsonl"
            lines = [row, dict(row, reviewer="second-test"), dict(row, relation="誤り", time="2026-01-01T00:01:00Z")]
            path.write_bytes(b"".join(rp.encode(r) + b"\n" for r in lines))
            result = review_edges.tabulate(group, [path])
            self.assertEqual(result["reviewers"]["unit-test"]["completed"], 1)
            self.assertEqual(result["reviewers"]["unit-test"]["unreviewed"], len(items)-1)
            self.assertEqual(result["agreement"][0]["counts"], {"誤り / 不明": 1})
            for detail in result["reviewers"]["unit-test"]["conditions"].values():
                self.assertNotIn("precision", detail)
            path.write_bytes(rp.encode(dict(row, case_id="foreign")) + b"\n")
            with self.assertRaisesRegex(ValueError, "invalid"):
                review_edges.tabulate(group, [path])


SCRIPT = r"""
window.addEventListener("load",async()=>{
  const h=document.documentElement;h.dataset.step="initial";
  const check=(v,why)=>{if(!v)throw Error(why)};
  try {
    check(ready&&el("orig").width>300&&el("detail").width>300,"canvases");
    check(!historyRows.length&&!el("reviewer").value&&!el("warn").textContent,"non-blank packet");
    check(el("a").textContent.includes(cases[0].a.label)&&el("predicate").textContent.includes(cases[0].predicate),"first entry");
    check(!cases.some(c=>Object.keys(c).sort().join(",")!=="a,b,case_id,image,predicate"),"blinding");
    el("record").click();
    check(!historyRows.length&&el("warn").textContent,"anonymous entry");
    el("reviewer").value="unit-test";
    for(const k of ids)el(k).value="不明";
    el("record").click();
    check(!historyRows.length,"unknown without reason");
    el("note").value="synthetic";
    el("record").click();
    check(historyRows.length===1&&historyRows[0].case_id===cases[0].case_id&&pos===1,"next");
    el("prev").click();
    check(pos===0&&el("note").value==="synthetic"&&el("relation").value==="不明","previous");
    let blob;
    const objectUrl=URL.createObjectURL;
    URL.createObjectURL=b=>{blob=b;return objectUrl.call(URL,b)};
    HTMLAnchorElement.prototype.click=function(){ URL.revokeObjectURL(this.href) };
    el("save").click();
    h.dataset.step="history";
    const raw=await blob.text();
    check(!dirty&&JSON.parse(raw).reviewer==="unit-test","export");
    historyRows=[];
    await el("resume").onchange({target:{files:[blob]}});
    check(historyRows.length===1&&historyRows[0].note==="synthetic","resume");
    const files=new Set(cases.map(c=>c.image));
    h.dataset.step="images";
    await Promise.all([...files].map(src=>new Promise((resolve,reject)=>{
        const image=new Image();
        image.onload=()=>image.naturalWidth>0?resolve():reject(Error(src));
        image.onerror=()=>reject(Error(src));image.src=src;
    })));
    delete h.dataset.step;
    h.dataset.verification="passed";h.dataset.images=String(files.size);h.dataset.cases=String(cases.length);
  }catch(e){h.dataset.failure=String(e)}
});
"""


def check_browser(browser, group):
    rp.verify(group)
    folder = rp.READY / ".local" / ("public-" + group) / "blind"
    page = (folder / "index.html").read_text("utf8")
    for width in (390, 1280):
        with tempfile.TemporaryDirectory() as tmp, tempfile.NamedTemporaryFile(
                dir=folder, suffix=".html", delete_on_close=False) as test:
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
            print(group, width, header)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--browser", type=Path)
    cli.add_argument("--group", choices=[*rp.TRIALS, "all"], default="dev8")
    args = cli.parse_args()
    if not unittest.main(argv=[sys.argv[0]], exit=False).result.wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        for group in rp.TRIALS if args.group == "all" else [args.group]:
            check_browser(args.browser, group)
