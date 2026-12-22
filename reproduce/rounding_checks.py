"""Confirm the same-input controls and separate shared responses from agreement after rounding."""
from collections import Counter
import json
import re

from restore import ROOT, require, sha

RUNS = ROOT / ".local/cpu-still"
THIS = RUNS / "cpu-round-first"
PREVIOUS = {"gpu": RUNS / "cpu-locate-first", "cpu": RUNS / "cpu-linked-first"}


def read(path):
    return json.loads(path.read_bytes())


def calls(data):
    table = {c["task"]: c for c in data["calls"]}
    require(len(table) == len(data["calls"]), "duplicate call")
    return table


def answer(folder, c):
    attempt = c["attempt"]
    require(re.fullmatch("[0-9a-f]{32}", attempt), "wrong attempt")
    path = folder / "raw" / attempt[:2] / attempt
    row = read(path / "output.json")
    out = row["result"]
    require(row["outcome"] == c["outcome"] == "ok" and out["payload_sha256"] == c["payload"]
            and out["response_sha256"] == c["response"] == sha(path / "response.bin")
            and out["choice"] == c["choice"], "different saved call")
    return out["text"]


def main():
    data = read(THIS / "comparison.json")
    design = read(THIS / "design.json")
    new = calls(data)
    old = {side: calls(read(p / "comparison.json")) for side,p in PREVIOUS.items()}
    same = Counter()
    for item in design["cells"]:
        if item["digits"] != 5 or not item["task"]:
            continue
        side = item["side"]
        a, b = old[side][item["prior"]], new[item["task"]]
        require(a["payload"] == b["payload"] and a["attempt"] != b["attempt"]
                and answer(PREVIOUS[side],a) == answer(THIS,b), "changed input or generated text")
        same[item["model"],side] += 1
    require(len(new) == 190 and len(same) == 4 and set(same.values()) == {19}, "control count")
    print("Repeated 5-digit payloads with identical model text", sum(same.values()))
    by_key = {(r["model"], r["photo"], r["digits"], r["side"]):r for r in data["rows"]}
    require(len(by_key) == len(data["rows"]) == 288, "duplicate cell")
    for digits in (5,3,2):
        stats = Counter()
        for (model,photo,d,side), a in by_key.items():
            if (d,side) != (digits,"cpu"):
                continue
            b = by_key[model,photo,d,"gpu"]
            require(bool(a["task"]) == bool(b["task"]), "missing on only one side")
            if not a["task"]:
                stats["missing"] += 1
                continue
            shared = a["task"] == b["task"]
            agree = a["paired"] == "unchanged"
            prior = by_key[model,photo,5,"cpu"]["paired"] == "unchanged"
            require(shared == a["same_input"] and (not shared or agree), "invalid response sharing")
            stats.update(pairs=1, shared=int(shared), agree=int(agree),
                         both_hits=int(agree and a["hit"] and b["hit"]),
                         neither_hit=int(agree and not a["hit"] and not b["hit"]),
                         distinct=int(not shared), distinct_agree=int(not shared and agree),
                         distinct_agree_at_five=int(not shared and prior),
                         distinct_new=int(not shared and agree and not prior),
                         distinct_lost=int(not shared and prior and not agree))
        require(stats["pairs"] == 38 and stats["missing"] == 10, "pair count")
        print(digits, dict(stats))


if __name__ == "__main__":
    main()
