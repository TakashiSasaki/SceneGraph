"""Shared helpers for the book sample. No recognition or reference reads on import."""
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / ".local/data/books016"


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(file):
    with Path(file).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def rows(file):
    return [json.loads(line) for line in file.read_bytes().splitlines()]


def encode(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n").encode()


def save(path, b, create):
    if create and not path.exists():
        with path.open("xb") as f:
            f.write(b)
    need(path.read_bytes() == b, "changed " + str(path))


def normalize(s):
    return re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", unicodedata.normalize("NFKC", s).casefold())


def questions():
    with (HERE / "questions.tsv").open(encoding="utf8", newline="") as f:
        items = list(csv.DictReader(f, delimiter="\t"))
    terms = {}
    for row in items:
        matches = re.findall("「([a-zA-Z0-9]+)」", row["question"])
        need(len(matches) == 1 and row["id"] not in terms, "invalid question")
        terms[row["id"]] = normalize(matches[0])
    need(len(terms) == 24, "missing questions")
    return terms
