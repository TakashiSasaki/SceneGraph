"""CPU-only comparison after primary 016 scoring. The only 015 data source is the ID comparison table."""
import argparse
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCORE = HERE.parent/"score"
TABLE = HERE.parents[2]/"015/source_overlap/reports/author_matches.jsonl"
PLAN = "3c66b594ab3071e70efa90c77d4611e7f0e2d3c5775c995da20275e8c1d2f042"
MATCHES = "85754c90a65932185cb4073f077e8d265b4db2c38642655d82619a82fd3ab07f"
SCRIPT = "5dfa9fc54e4ee27617c995f1933ac8d611386cecba984bf0083ed93d02e2aaae"
REFERENCE = "0e33f0611c9c7c5cc1168ae8eeb2da3d2007f9cb8613e27ffc37c08aaf97c7fc"
OMIT = "2a3ab4239291c1f8"

# Keep the standard-library profiler discoverable when loading the existing scoring modules.
sys.path[:] = [str(SCORE)] + [p for p in sys.path if Path(p).resolve() != HERE]
import score_replica as s
from score_replica import a, m, check, digest, sha, packed, read, store


def exclusion(rows, ids):
    hits = [r["comparison_id"] for r in rows
            if r["comparison_group"] == "replica60" and r["same_author_profile"] is True]
    check(set(hits) == {OMIT} and OMIT in ids, "expected one specific replica image")
    return dict(excluded=OMIT, matched_rows=len(hits), unique_images=len(set(hits)))


def preflight():
    check(s.HERE == SCORE and sha(SCORE/"score_replica.py") == SCRIPT
          and sha(HERE/"PLAN.md") == PLAN, "scoring program or plan changed")
    for file, pin in s.PIN.items():
        if file.suffix == ".py" or file.parent == SCORE:
            check(sha(file) == pin, "changed scoring dependency "+file.name)
    manifest = read(SCORE/"media_lock.json")
    images = s.unique(s.locked_rows("images.jsonl", manifest), "image")
    check(len(images) == len({r["sha256"] for r in images.values()}) == 60, "replica input mismatch")
    data = TABLE.read_bytes()
    check(digest(data) == MATCHES, "author ID table changed")
    selected = exclusion(map(json.loads, data.splitlines()), images)
    print("profile sensitivity", selected, "images", len(images), flush=True)
    return images, selected, manifest


def load_primary(images, manifest):
    """Use only the completed 016 records, their saved prediction seal, and the 016 replica annotations."""
    folder = s.RECORD/"reports"
    receipt = read(folder/"receipt.json")
    check(receipt["source"] == manifest["images.jsonl"] and receipt["cfg"] == s.CFG,
          "foreign detector registration")
    path = folder/"records.jsonl.gz"
    data = path.read_bytes()
    check(digest(data) == receipt["files"][path.name], "detector archive changed")
    archive = {}
    for r in map(json.loads, gzip.decompress(data).splitlines()):
        i, name = r.pop("id"), r.pop("method")
        check(name not in archive.setdefault(i, {}), "duplicate upstream record")
        archive[i][name] = r
    control = s.OUT/"reference/receipt.json"
    check(sha(control) == REFERENCE, "wrong prior control")
    # save=False verifies both original prediction files without creating or writing any.
    frozen, seal = s.freeze(images, archive, receipt, read(control), False)
    primary = s.OUT/"scores"
    original = read(primary/"receipt.json")
    check(original["lock"] == digest(seal) and original["media"] == manifest, "wrong score inputs")
    refs = s.locked_rows("evaluation.jsonl", manifest)
    check([r["id"] for r in refs] == list(images), "reference order changed")
    full = s.evaluate(frozen, refs)
    check(s.sealed_files(full) == original["hashes"], "full result did not reproduce")
    store(primary, {**full, "receipt.json": packed(original)+b"\n"}, False)
    return frozen, refs, full, digest(original)


def subset(frozen, refs, full, excluded):
    check(excluded in frozen and len(frozen) > 1, "invalid exclusion")
    out = {}
    for group, removed in (("retained", False), ("omitted", True)):
        pred = {i: x for i, x in frozen.items() if (i == excluded) == removed}
        gold = [r for r in refs if (r["id"] == excluded) == removed]
        part = s.evaluate(pred, gold)
        for name in ("matches.tsv.gz", "absent.tsv.gz", "images.tsv.gz", "paired_images.tsv.gz",
                     "changes.tsv", "guard_vs_plus.tsv"):
            expected = [r for r in a.parsed(full[name]) if (r["id"] == excluded) == removed]
            check(a.parsed(part[name]) == expected, "different individual evidence "+group+" "+name)
        out[group] = part
    return out


def method_rows(files):
    rows = a.parsed(files["main.tsv"])
    check([r["method"] for r in rows] == list(s.USED), "incorrect eight methods")
    return {r["method"]: {k: int(v) for k, v in r.items() if k != "method"} for r in rows}


def sign(n):
    return (n > 0) - (n < 0)


def compare(groups):
    by_group = {k: method_rows(v) for k, v in groups.items()}
    decisions = {k: json.loads(groups[k]["criteria.json"]) for k in ("full", "retained")}
    changes = {k: decisions["full"][k] != decisions["retained"][k] for k in decisions["full"]}
    directions = []
    for method in s.USED:
        x, y, z = (by_group[key][method] for key in ("full", "retained", "omitted"))
        for key in x:
            if key == "requests_per_image":
                check(x[key] == y[key] == z[key], "request count drift")
            else:
                check(x[key] == y[key]+z[key], "nonadditive metric "+method+" "+key)
        d = dict(method=method)
        drift = []
        for field in ("matched", "absent_emitted", "complete"):
            for key in ("full", "retained"):
                arm = by_group[key]
                d[key+"_"+field] = arm[method][field]-arm["S"][field]
            if sign(d["full_"+field]) != sign(d["retained_"+field]):
                drift.append(field)
        d["direction_changes"] = "|".join(drift) or "-"
        directions.append(d)
    return dict(**decisions, changed=changes, directions=directions)


def report(groups, verdict, omitted):
    lines = ["# 作者プロフィールが共通する写真を除いた感度分析", "",
             "元の判定は全件で維持する。対象写真は追試の画像ID `"+omitted+"` の1枚。"
             "プロフィールの共通性だけでは同一の写真や同一の撮影場所を意味しない。", ""]
    wording = {True: "満たす", False: "満たさない", None: "判定不能"}
    for k, name in (("S_plus_T", "S+T の事前条件"), ("guard_plus_T", "guard+T の事前条件"),
                    ("guard_keeps_every_S_match", "guard+T が S の全一致を保持する条件")):
        left, right = [wording[verdict[group][k]] for group in ("full", "retained")]
        status = "変化あり" if verdict["changed"][k] else "変化なし"
        lines.append(f"- {name}は全件で「{left}」、除外後に「{right}」となり、判定に{status}。")
    lines.extend(["", "次の表で増・減は同じ写真群の S との差。不在は明示不在の画像×種類で出力した組数。"
                  "未確認への出力は正誤に含めない。最終列は S に対する増減の向きが除外で変わった指標。"
                  "一致は同種で IoU 0.50 以上の一対一対応。", "",
                  "|方式|枚数|一致／個別枠|個体の増・減|不在出力／不在組|不在の新規・解消|全件一致／対象画像|向きの変化|",
                  "|---|---:|---:|---:|---:|---:|---:|---|"])
    by_group = {k: method_rows(v) for k, v in groups.items()}
    names = {"matched": "一致", "absent_emitted": "不在出力", "complete": "全件一致", "-": "なし"}
    for d in verdict["directions"]:
        method = d["method"]
        for key in ("full", "retained"):
            r = by_group[key][method]
            changed = "、".join(names[k] for k in d["direction_changes"].split("|")) if key == "retained" else "—"
            lines.append(f"|{method}|{r['images']}|{r['matched']}/{r['boxes']}|{r['gain']}・{r['loss']}|"
                         f"{r['absent_emitted']}/{r['absent_pairs']}|{r['new_absent']}・{r['cleared_absent']}|"
                         f"{r['complete']}/{r['positive_images']}|{changed}|")
    lines.extend(["", "### S+T から guard+T に切り替えた差", ""])
    for key, title in (("full", "全件"), ("retained", "除外後")):
        p, = (r for r in a.parsed(groups[key]["pairs.tsv.gz"])
              if r["base"] == "S+T" and r["test"] == "guard+T" and r["iou"] == "0.50" and r["scope"] == "all")
        lines.append(f"- {title}では個別枠を{p['gain']}件追加、{p['loss']}件損失。"
                     f"不在への出力は新たに{p['new_absent']}組、解消が{p['cleared_absent']}組。")
    return ("\n".join(lines)+"\n").encode()


def execute(save=False):
    images, selected, manifest = preflight()
    frozen, refs, full, original = load_primary(images, manifest)
    groups = dict(full=full, **subset(frozen, refs, full, selected["excluded"]))
    verdict = compare(groups)
    files = {"comparison.json": packed(verdict)+b"\n", "directions.tsv": m.encode(verdict["directions"]),
             "RESULTS.md": report(groups, verdict, selected["excluded"])}
    for group, tables in groups.items():
        files[group+"_main.tsv"] = tables["main.tsv"]
        if group != "full":
            files.update({group+"_"+name: raw for name, raw in tables.items()})
    record = dict(author_table=MATCHES, selection=selected, plan=PLAN, program=sha(Path(__file__)),
                  scoring_script=SCRIPT, primary=original, hashes=s.sealed_files(files))
    files["receipt.json"] = packed(record)+b"\n"
    store(HERE/"reports", files, save)
    print(files["RESULTS.md"].decode(), "verified", digest(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="write new reports here only; never overwrite")
    mode.add_argument("--check", action="store_true", help="validate selection only without predictions or labels")
    arg = parser.parse_args()
    if arg.check:
        preflight()
    else:
        execute(arg.save)
