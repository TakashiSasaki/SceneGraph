"""When would a prefix have been enough to raise a flag? No outcome input."""
from collections import Counter
import json
import re

LENGTHS = (128, 256, 512)
WORDS = re.compile(r"[A-Za-z]+")
QUOTED = re.compile(r'"((?:[^"\\]|\\(?:.|\Z))*)(?:"|\Z)', re.S)
TRIPLES = re.compile(r'^\s*\{\s*"edges"\s*:\s*\[\s*')
DELIM = re.compile(r"\s*,\s*")
KEYS = ("subject_id", "predicate", "object_id")
RULES = (
    "len128", "len256", "len512", "exact128", "exact256", "exact512",
    "words10", "words20", "edge4", "edge8", "edge16",
    "early", "main", "strict", "words_or_edge",
)


def sooner(hits, rule, end):
    hits[rule] = min(hits.get(rule, end), end)


def periodic(raw, start, hits):
    """Each run of adjacent matching offsets implies a period, including partial cycles."""
    for step in range(1, min(len(raw) // 4, 128) + 1):
        run = step
        bounds = [(max(4 * step, lim), "exact" + str(lim)) for lim in LENGTHS
                  if start + max(4 * step, lim) < hits.get("exact" + str(lim), start + len(raw) + 1)]
        if not bounds:
            break
        limit = min(len(raw), hits.get("exact512", start + len(raw) + 1) - start - 1)
        for j in range(step, limit):
            run = run + 1 if raw[j] == raw[j-step] else step
            if run >= bounds[0][0]:
                while bounds and run >= bounds[0][0]:
                    sooner(hits, bounds.pop(0)[1], start + j + 1)
                if not bounds:
                    break


def strings(text, hits):
    for match in QUOTED.finditer(text):
        start, raw = match.start(1), match[1]
        for lim in LENGTHS:
            if len(raw) >= lim:
                sooner(hits, "len" + str(lim), start + lim)
        if len(raw) >= LENGTHS[0]:
            periodic(raw, start, hits)
        if len(raw) < 25:  # at least 13 single letters and their intervening separators
            continue
        counts, window = Counter(), ()
        for term in WORDS.finditer(raw):
            end = start + term.end()
            if end == len(text):  # no observed separator yet
                break
            window = (*window[-3:], term[0].lower())
            if len(window) == 4:
                counts[window] += 1
                if counts[window] in (10, 20):
                    sooner(hits, "words" + str(counts[window]), end + 1)
                if counts[window] == 20:
                    break


def edges(text, hits):
    head = TRIPLES.match(text)
    if not head:
        return
    pos, dec, counts = head.end(), json.JSONDecoder(), Counter()
    while text[pos:pos+1] == "{":
        try:
            row, end = dec.raw_decode(text, pos)
        except json.JSONDecodeError:
            break
        if set(row) != set(KEYS) or any(not isinstance(row[k], str) for k in KEYS):
            break
        key = tuple(row[k] for k in KEYS)
        counts[key] += 1
        if counts[key] in (4, 8, 16):
            sooner(hits, "edge" + str(counts[key]), end)
        sep = DELIM.match(text, end)
        if not sep or counts[key] == 16:
            break
        pos = sep.end()


def detect(text):
    hits = {}
    strings(text, hits)
    edges(text, hits)
    for combined, first, second in (("early", "exact128", "edge4"), ("main", "exact256", "edge8"),
                                    ("strict", "exact512", "edge16"), ("words_or_edge", "words10", "edge8")):
        for rule in (first, second):
            if rule in hits:
                sooner(hits, combined, hits[rule])
    return hits
