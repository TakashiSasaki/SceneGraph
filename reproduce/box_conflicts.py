"""Reconstruct parent conflicts separately from any association between frames."""
import argparse
from collections import Counter,defaultdict

import box_history as box
from tum_lookup import check,read_rows,tsv,unique,write_or_verify,single_line
from pilot_replay import compare
import compare_k4


def records():
    parts=unique(read_rows(box.LEX,"indexes"),"sample","condition")
    earlier=unique(read_rows(box.LEX.with_name("box-d-v1"),"indexes"),"sample","condition")
    check(len(earlier)==8 and all(parts[k]==v for k,v in earlier.items()),"previous DINO index changed")
    before=read_rows(box.LEX.with_name("box-d-v1"),"questions")
    now=[r for r in read_rows(box.LEX,"questions")if r["condition"]in box.DINO]
    check(len(before)==320 and before==now,"detector answers changed")
    ref,frames,sources,_=box.inputs()
    current=box.validate(read_rows(box.DEST,"predictions"),sources,box.SOURCE,box.ALL)
    known=defaultdict(dict)
    for (fid,c),row in current.items():
        known[fid][c]=row
    summary,detail=[],[]
    for c in compare.ALL:
        part=parts["K4",c]
        rebuilt=compare_k4.partition(box.CLIP,frames,known,c,"K4")
        check(compare.packed(rebuilt)==compare.packed(part),"changed independent index")
        flat=part["index"]["entities"]
        counts=Counter()
        for a in part["associations"]:
            fid=a["frame_id"]
            key="track."+fid+"."+a["local_id"]
            event,=flat[key]
            raw=known[fid][c]
            links={(e["predicate"],"track."+fid+"."+e["object_id"])for e in raw["edges"]
                   if e["subject_id"]==a["local_id"] and e["predicate"]in compare.bridge.PARENTS}
            check(len(links)>1 and sorted(links)==[tuple(x)for x in a["conflicts"]] and
                  not event.get("parent_id")and event["status"]=="unknown","parent ambiguity lost")
            choices={b for r,b in links}
            reason="same_target"if len(choices)==1 else "same_predicate"if len({r for r,b in links})==1 else "mixed"
            counts[reason]+=1
            detail.append(dict(condition=c,frame=fid,ms=event["t_ms"],local_id=a["local_id"],
                        name=single_line(event["features"]["name"]),alternatives=len(links),targets=len(choices),
                        reason=reason,state=event["status"],task=raw["task_id"],
                        edges=" | ".join(r+" "+b[len("track."+fid+"."):]+" "+single_line(flat[b][0]["features"]["name"])
                                         for r,b in sorted(links))))
        complete=parts["K2",c]
        prior=sum("conflicts" in a for a in complete["associations"])
        check(prior==len(part["associations"])==part["problems"].get("multiple_parents",0),
              "different conflict count with tracking")
        summary.append(dict(condition=c,frames=60,independent_events=len(flat),linked_events=len(complete["index"]["entities"]),
                            accepted=sum(bool(z.get("accepted"))for z in complete["associations"]),
                            conflicts=prior,same_target=counts["same_target"],same_predicate=counts["same_predicate"],
                            mixed=counts["mixed"]))
    check(len(summary)==14 and len(detail)==136,"conflict count")
    return {"parent-conflicts.tsv":tsv(summary),"conflict-cases.tsv.gz":tsv(detail)}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    write_or_verify(box.DEST,records(),cli.parse_args().save)
