"""Seal a retrieval design without opening any reference answers or running a model."""
import argparse
from datetime import datetime, timezone, timedelta
from hashlib import sha256, file_digest
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
ROOT = EXP.parents[1]
SAMPLES = ROOT/".local/data/independent016/samples"
QUESTIONS = HERE.parent/"probes/queries.jsonl"
ASSETS = EXP/"encoder_assets.json"
OCR = EXP/"ocr_assets.json"
LANGS = ("ja", "en")
FORMS = ("text", "paraphrase")
METHODS = ["hash"] + [f"{family}_{lang}" for family in ("siglip","literal","e5","fusion") for lang in LANGS]
SEED = 20261215
N = 36
BATCH = 6
ANGLES = (0, 90, 270)
SIGLIP = "google/siglip-base-patch16-224"
E5 = "intfloat/multilingual-e5-small"
PROBE_SEAL = "cc7006a5abb619e65fdc1a6457cd7295a6d909f2c2383c286e359323a1cf64c5"


def require(value, what):
    if not value:
        raise ValueError(what)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def packed(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()+b"\n"


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def create(path, data):
    with path.open("xb") as f:
        f.write(data if isinstance(data, bytes) else packed(data))


def run_folder(name):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+",name), "invalid run ID")
    out = HERE/"runs"/name
    require(out.resolve().parent == HERE/"runs", "unexpected run directory")
    return out


def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")


def prompts(japanese, english):
    def index(source):
        records = {}
        for row in source:
            require(set(row) == {"query_id", *FORMS}, "unexpected query field")
            key = row["query_id"]
            require(key not in records and re.fullmatch("ip[0-9a-f]{10}",key), "invalid question ID")
            require(all(row[k].strip() and not re.search(r"\b[gh]\d\d\b|\.png|\.mp4|\.avi|\.webm",row[k])
                        for k in FORMS), "empty prompt or source metadata")
            records[key] = row
        return records
    ja, en = index(japanese), index(english)
    require(set(ja) == set(en), "unpaired translation")
    result = []
    for q in sorted(ja):
        require("ip"+sha256(ja[q]["text"].encode()).hexdigest()[:10] == q,"question changed")
        for form in FORMS:
            require(en[q][form].isascii(), "expected fixed English translation")
            result.append(dict(query_id=q, form=form, ja=ja[q][form], en=en[q][form]))
    return result


def inventory(folder):
    """File names serve only to open the bytes, never as keys or tie breaks."""
    table = {}
    for path in folder.glob("*.png"):
        require(path.resolve().parent == folder.resolve(), "unexpected media path")
        key = digest(path)
        require(key not in table, "duplicate input bytes")
        table[key] = path
    return dict(sorted(table.items()))


def pixels(path, expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, "input changed")
    with Image.open(BytesIO(raw)) as src:
        require(src.format == "PNG" and getattr(src, "n_frames", 1) == 1, "expected one PNG")
        # Image.frombytes removes the file name, source path, profiles and text chunks.
        return Image.frombytes("RGB", src.size, src.convert("RGB").tobytes())


def configuration():
    inputs = inventory(SAMPLES)
    pairs = prompts(rows(QUESTIONS),rows(HERE/"english.jsonl"))
    require(len(inputs) == N and len(pairs) == 2*N, "unexpected sample or query count")
    # Only a commitment to the sealed answers. Never open the probe registration here.
    return dict(schema=1, seed=SEED, prior_registration_sha256=PROBE_SEAL,
                kind="AI screen-positive auxiliary retrieval", split="independent_candidates",
                files={name:digest(HERE/name) for name in
                       ("protocol.py","rank.py","score.py","english.jsonl","README.md","test_protocol.py")},
                encoder_manifest=digest(ASSETS), ocr_manifest=digest(OCR),
                questions=digest(QUESTIONS), image_sha256=list(inputs),
                samples=N, primary=N, paraphrases=N, methods=METHODS, forms=list(FORMS),
                ocr=dict(languages="jpn+eng", psm="SPARSE_TEXT", angles=list(ANGLES), native_resolution=True),
                batch=BATCH, threads=2, top_k=[1,3], units=["frame","clip","group"],
                ties="ascending input SHA-256", localization=False, device="CPU", rrf_offset=60)


def verified_plan():
    plan = load(HERE/"plan.json")
    require(plan["configuration"] == configuration(), "registration changed")
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.seal:
        create(HERE/"plan.json", dict(registered_jst=now(),configuration=configuration()))
    verified_plan()
    print("Plan SHA-256",digest(HERE/"plan.json"))
