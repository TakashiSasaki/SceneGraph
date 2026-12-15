"""Look up a last direct observation and lexical corroboration at a specific cutoff."""
import argparse
import json

from replay import flatten, load, lookup
from repeat import RULES, repeat


def find(clip, ms, name, rule):
    result = lookup(clip, ms, name, "direct")
    result.update(rule=rule, corroboration=None, status="期限内に品名の候補なし")
    target = result["last_direct_name"]
    if not target:
        return result
    frames, _, _ = load()
    nodes = flatten(frames[clip])
    support = repeat(nodes, target["key"], ms, *RULES[rule])
    if not support:
        result.update(status="再確認が必要。単独の候補を参考表示", last_candidate=None)
        return result
    donor = nodes[support]
    result["status"] = "同名の候補あり。個体と現物の所在は未確認"
    result["corroboration"] = dict(key=support, ms=donor["t"], later=donor["t"] > ms)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("clip")
    p.add_argument("ms", type=int)
    p.add_argument("product")
    p.add_argument("--rule", choices=RULES, default="review-gap")
    a = p.parse_args()
    print(json.dumps(find(a.clip, a.ms, a.product, a.rule), ensure_ascii=False, indent=2))
