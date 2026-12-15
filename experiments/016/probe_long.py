"""Matched 512-token translation arm; retain the original 128-token code and data."""
import argparse
from pathlib import Path
import re
import probe_translate as t

BASE_SPEC=t.spec
BASE_CFG=t.config


def long_spec(model,item):
    request=BASE_SPEC(model,item)
    request["settings"]["max_tokens"]=512
    return request


def long_config(weights):
    cfg=BASE_CFG(weights)
    cfg["code"][Path(__file__).name]=t.sha(Path(__file__))
    cfg["answer_limit"]=512
    return cfg


def configure():
    t.spec=long_spec
    t.config=long_config


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("stages",nargs="+",choices=["Q","G"])
    args=parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.run):
        raise ValueError("name")
    configure()
    base=t.HERE/"runs"/args.run
    base.mkdir(parents=True,exist_ok=True)
    t.execute(base,args.stages)
