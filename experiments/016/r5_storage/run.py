"""Run only the registered stage_v2 D with within-run crop hard links. No server or model on import."""
from contextlib import ExitStack,contextmanager
from datetime import datetime,timezone
import argparse
import json
import sys
import uuid
from unittest.mock import patch

sys.dont_write_bytecode = True
import policy
from crops import encoded,publish,require
sys.path.insert(0,str(policy.EXP))
import stage_v2
from stage_v2 import staged
import run_detector


class StorageAbort(BaseException):
    """Bypass Journal.execute's exception-to-model-outcome conversion on storage integrity failures."""


class Writer:
    def __init__(self,index):
        self.index = index
        self.original = run_detector.sg_log

    def __getattr__(self,key):
        return getattr(self.original,key)

    def write(self,path,data):
        if path.name!="crop.jpg":
            return self.original.write(path,data)
        try:
            self.index.write(path,data)
        except Exception as exc:
            raise StorageAbort(f"crop storage failed: {path}") from exc


@contextmanager
def redirect(j,index):
    """Patch only the run_detector module reference for the inner single-request call."""
    original = staged._query
    require(original is run_detector._query and j.folder==index.root,"wrong query or storage target")
    writer = Writer(index)

    def submit(journal,get_model,tid,data,query,*,crop=False):
        require(journal is j and tid.startswith("dino/") and j.tasks[tid]["stage"]=="grounding",
                "not a D-stage request")
        with patch.object(run_detector,"sg_log",writer):
            return original(journal,get_model,tid,data,query,crop=crop)

    with patch.object(staged,"_query",submit):
        yield


def run_d(name):
    folder,cfg,marker = policy.settings(name)
    side = policy.HERE/".local"/name
    original = staged.Journal
    # staged.execute constructs Journal only under both the normal GPU and per-run writer locks.
    # All the storage-specific initialization below occurs inside those locks.
    with stage_v2.inventory_mode():
        with ExitStack() as scope:
            active = []

            def bind(root,fp):
                require(not active and root==folder and fp==marker["original"]["config"],
                        "unexpected run configuration")
                require(policy.settings(name)==(root,cfg,marker),"storage policy drift")
                policy.marker_check(root,side,marker)
                for key in ("attempts","artifacts","tasks"):
                    # The normal journal can repair a torn final row. This wrapper must not do so.
                    path = root/(key+".jsonl")
                    if path.is_file() and path.stat().st_size:
                        with path.open("rb") as stream:
                            stream.seek(-1,2)
                            require(stream.read(1)==b"\n","partial journal: "+key)
                journal = original(root,fp)
                staged.pending(journal,cfg,"D")
                index,_ = policy.audit(root,marker)
                policy.marker_check(root,side,marker,activate=True)
                scope.enter_context(redirect(journal,index))
                active.append(index)
                return journal

            scope.enter_context(patch.object(staged,"Journal",bind))
            staged.execute(name,"D")
            require(len(active)==1,"missing journal binding")
            receipt = dict(**marker,utc=datetime.now(timezone.utc).isoformat(),
                           summary=active[0].summary(policy.pre_d.cluster_size()))
            publish(side/(uuid.uuid4().hex+".json"),encoded(receipt)+b"\n")
            print(json.dumps(receipt,sort_keys=True),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("D",))
    parser.add_argument("run",choices=tuple(policy.PINS))
    args = parser.parse_args()
    run_d(args.run)


if __name__=="__main__":
    main()
