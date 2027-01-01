"""Join direct and candidate-guided results by frame. Compare usable edges, not correctness."""
import argparse
from collections import Counter
import csv
import gzip
import json

from box_direct import CLIP
from capture import HERE,require
from pc_archive import EGO,GAP
from edge_repetition import output
from refine_pairs import KINDS,observe


def read_table(path):
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def read_refinements(source):
    """Read only the sealed attempts. The live ledger may be ahead of these rows."""
    parents={}
    predictions={}
    if not (source.refinement/"inputs.tsv").is_file():
        require(source==GAP and not list(source.refinement.glob("verify?-*.jsonl.gz")),"missing input table")
        return parents,predictions
    for row in read_table(source.refinement/"inputs.tsv"):
        if row["clip"]!=CLIP:continue
        require(row["id"] not in parents,"duplicate input")
        parents[row["id"]]=row
    require(len(parents)==(60 if source==EGO else 510),"unexpected box coverage")
    for path in sorted(source.refinement.glob("verify?-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            header=json.loads(next(f))
            model=header["model"]
            require(header["config"]==source.config and model in ("Q","G"),"wrong manifest")
            for row in map(json.loads,f):
                arm,unit=row["task"]["task_id"].split("/")
                if not unit.startswith(CLIP+"_"):continue
                key=unit,arm
                require(unit in parents and arm in {k+"-"+model for k in KINDS}
                        and key not in predictions,"wrong or repeated verification")
                a=observe(row)
                status=a["status"]
                call="pool" in a
                require(parents[unit][arm]==("eligible" if call else status),"eligibility differs")
                predictions[key]=(status,len(a["nodes"]) if status=="ok" else "-",
                                  len(a["edges"]) if status=="ok" else "-",path.name)
    return parents,predictions


def paired_counts(rows,kind):
    """Partition all sealed frames by presence of a surviving edge on either path."""
    c=Counter()
    for r in rows:
        planned=r[kind+"_input"]
        require(planned in ("eligible","upstream_failed","no_candidates","-"),"unknown input")
        c["planned_"+planned]+=1
        state=r[kind+"_outcome"]
        if state=="pending":continue
        require(state in ("ok","invalid","truncated","upstream_failed","no_candidates")
                and r["direct_outcome"] in ("ok","invalid","truncated"),"unknown status")
        direct_ok=r["direct_outcome"]=="ok"
        guided_ok=state=="ok"
        require((r["direct_edges"]!="-")==direct_ok and (r[kind+"_edges"]!="-")==guided_ok,
                "unknown count treated as zero")
        a=direct_ok and int(r["direct_edges"])>0
        b=guided_ok and int(r[kind+"_edges"])>0
        c[state]+=1
        c["sealed"]+=1
        c["both_ok"]+=int(direct_ok and guided_ok)
        c["direct_linked"]+=int(a)
        c["guided_linked"]+=int(b)
        c["both_linked"]+=int(a and b)
        c["direct_only"]+=int(a and not b)
        c["guided_only"]+=int(b and not a)
        c["neither"]+=int(not a and not b)
        if b and not a:
            c["after_"+r["direct_outcome"]]+=1
    require(c["sealed"]==c["direct_only"]+c["guided_only"]+c["both_linked"]+c["neither"]
            and c["guided_only"]==c["after_ok"]+c["after_invalid"]+c["after_truncated"],
            "incomplete edge accounting")
    keys=("sealed ok invalid truncated upstream_failed no_candidates both_ok direct_linked guided_linked "
          "both_linked direct_only guided_only neither after_ok after_invalid after_truncated").split()
    return dict(frames=len(rows),planned_eligible=c["planned_eligible"],
                planned_upstream_failed=c["planned_upstream_failed"],
                planned_no_candidates=c["planned_no_candidates"],unplanned=c["planned_-"],
                pending=len(rows)-c["sealed"],**{k:c[k] for k in keys})


def matched_r6(rows):
    """Compare edges only on frames where both requests produced a valid graph."""
    c=Counter()
    for r in rows:
        a,b="R6-noD","R6-withD"
        if r[b+"_outcome"]=="pending":
            c["pending"]+=1
            continue
        if r[b+"_input"]!="eligible":
            require(r[a+"_input"]!="eligible","lost all candidates by adding DINO")
            c["neither_called"]+=1
            continue
        if r[a+"_input"]!="eligible":
            c["withD_only_called"]+=1
            c["withD_only_called_linked"]+=int(r[b+"_edges"] not in ("-","0",0))
            continue
        c["paired"]+=1
        if r[a+"_outcome"]!="ok" or r[b+"_outcome"]!="ok":continue
        l,h=int(r[a+"_edges"]),int(r[b+"_edges"])
        c["both_ok"]+=1
        c["edges_noD"]+=l
        c["edges_withD"]+=h
        c["linked_noD"]+=int(l>0)
        c["linked_withD"]+=int(h>0)
        c["both_linked"]+=int(l>0 and h>0)
        c["noD_only_linked"]+=int(l>0 and h==0)
        c["withD_only_linked"]+=int(l==0 and h>0)
        c["neither_linked"]+=int(l==h==0)
    require(sum(c[k] for k in ("pending","neither_called","withD_only_called","paired"))==len(rows)
            and c["linked_noD"]==c["both_linked"]+c["noD_only_linked"]
            and c["linked_withD"]==c["both_linked"]+c["withD_only_linked"],"R6 totals")
    fields="pending neither_called withD_only_called withD_only_called_linked paired both_ok".split()
    metrics="linked_noD linked_withD both_linked noD_only_linked withD_only_linked neither_linked edges_noD edges_withD"
    return dict(frames=len(rows),**{k:c[k] for k in fields},
                **{k:c[k] if c["both_ok"] else "-" for k in metrics.split()})


def table(write=False):
    direct=read_table(HERE/"paired/box-direct.tsv")
    require([int(r["frame"]) for r in direct]==list(range(570)),"missing box frame")
    data={str(s.number):read_refinements(s) for s in (EGO,GAP)}
    rows=[]
    for r in direct:
        sources,items=data[r["job"]]
        unit=r["frame_id"].replace(":","_")
        parent=sources.pop(unit,None)
        for m in "QG":
            row={k:r[k] for k in ("frame","t_ms","frame_id","selection","job")}
            row.update(model=m,direct_outcome=r[m+"_outcome"],direct_edges=r[m+"_kept"],
                       dino_nodes=parent["R2-D_nodes"] if parent else "-")
            if parent:
                require(parent["R1-"+m+"_outcome"]==row["direct_outcome"]
                        and parent["R1-"+m+"_nodes"]==r[m+"_nodes"],"wrong direct graph")
            saved=0
            for k in KINDS:
                arm=k+"-"+m
                status,nodes,edges,part=items.pop((unit,arm),("pending","-","-","-"))
                saved+=status!="pending"
                row.update({k+"_"+key:value for key,value in zip(
                    ("input","outcome","nodes","edges","checkpoint"),
                    (parent[arm] if parent else "-",status,nodes,edges,part))})
            require(saved in (0,len(KINDS)),"not all arms captured")
            rows.append(row)
    require(not any(parents or saved for parents,saved in data.values()),"unmatched evidence")
    counts=[]
    matched=[]
    for m in "QG":
        for select in ("K2","complement","all"):
            sub=[r for r in rows if r["model"]==m and (select=="all" or select==r["selection"])]
            matched.append(dict(model=m,selection=select,**matched_r6(sub)))
            for k in KINDS:
                counts.append(dict(model=m,selection=select,arm=k,**paired_counts(sub,k)))
    output("box-refinement.tsv",rows,write)
    output("box-refinement-counts.tsv",counts,write)
    output("box-r6.tsv",matched,write)
    return counts


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    for row in table(cli.parse_args().write):
        if row["selection"]=="all" and row["arm"]=="R3":print(row)
