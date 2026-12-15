"""Post hoc crop-shape controls on already saved OCR. The box position and extent are still known."""
import argparse
import json
from collections import defaultdict

from design import HERE, MEDIA, need, rows, save, sha
from score import load, match, strict


def select_by_shape(box, ratio):
    return 90 if box[3] > box[2] * ratio else 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    create=p.parse_args().save
    results,locs=load()
    # No transcription, digit prior or polygon direction in these decisions.
    decisions = {str(ratio):{r["ann_id"]:select_by_shape(r["box"],ratio) for r in locs} for ratio in (1,2)}
    refs={a["id"]:a for a in rows(MEDIA/"words.jsonl") if a["utf8_string"]!="."}
    subset={q["ann_id"]:q["kind"] for q in rows(MEDIA/"truth.jsonl")}
    output = {}
    for ratio,angles in decisions.items():
        counts=defaultdict(lambda:dict(total=0,rotated=0,angle_matches=0,word_matches=0,strict=0))
        for record in locs:
            key=record["ann_id"]
            a=angles[key]
            pred=results[key]["center"+str(a)]
            expected=refs[key]["utf8_string"]
            for group in ["all"] + (["selected",subset[key]] if key in subset else []):
                s=counts[group]
                s["total"]+=1
                s["rotated"]+=int(a==90)
                s["angle_matches"]+=int(a==record["angle"])
                s["word_matches"]+=int(match(expected,pred))
                s["strict"]+=int(strict(expected,pred))
        need(counts["all"]["total"]==567 and counts["selected"]["total"]==24,"wrong denominator")
        print(ratio,counts["all"],counts["selected"],counts["volume"])
        output[ratio]=dict(counts=counts,angles=angles)
    output["sources"]={f.name:sha(f) for f in (HERE/"axis.py",HERE/"complete.json",HERE/"score.py", MEDIA/"truth.jsonl")}
    save(HERE/"axis.json",(json.dumps(output,sort_keys=True,indent=2)+"\n").encode(),create)


if __name__=="__main__":
    main()
