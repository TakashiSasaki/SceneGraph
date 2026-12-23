"""Recognize a verified llama.cpp context rejection, never a generated empty graph."""
from hashlib import sha256
import json
from pathlib import Path


def reason(body):
    info = json.loads(body)["error"]
    prompt, limit = info["n_prompt_tokens"], info["n_ctx"]
    if not (info["type"] == "exceed_context_size_error" and info["code"] == 400
            and type(prompt) is int and type(limit) is int and prompt > limit > 0):
        raise ValueError("unrecognized context error")
    return dict(kind=info["type"], http=400, prompt=prompt, limit=limit, excess=prompt-limit)


def validate(event, output, body):
    if not (event["outcome"] == output["_outcome"] == "http_error"
            and event["stage"] in ("relationships", "review") and event["tokens"] is None
            and not event["hit_limit"] and output["http_status"] == 400
            and sha256(body).hexdigest() == output["response_sha256"] == event["files"]["response.bin"]
            and not ({"usage","text","data","finish_reason","nodes","edges"} & output.keys())):
        raise ValueError("unexpected generation or HTTP response")
    return reason(body)


def rejection(trial, event):
    """Anchor the refusal to its original request and measurement before using it."""
    aid = event["attempt"]
    file = Path("raw") / aid[:2] / aid / "output.json"
    if (len(aid) != 32 or any(x not in "0123456789abcdef" for x in aid)
            or event["source_ref"] != file.as_posix() or event["run"] != trial.name):
        raise ValueError("wrong rejection origin")
    folder = trial.folder / file.parent
    raw = (folder / "output.json").read_bytes()
    doc = json.loads(raw)
    if not (sha256(raw).hexdigest() == event["files"]["output.json"]
            and doc["request_sha256"] == event["request"] and doc["duration_s"] == event["seconds"]
            and doc["outcome"] == event["outcome"] and doc["retryable"] is False):
        raise ValueError("rejection metadata changed")
    return validate(event, doc["result"], (folder/"response.bin").read_bytes())
