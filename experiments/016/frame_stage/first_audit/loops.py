"""Surface repetition in text fields, without accepting any partial graph."""
import json
import re

WORDS = re.compile("[a-zA-Z]+")
LABEL = re.compile(r'"label"\s*:\s*$')


def repeated_end(label, maximum=64):
    """Longest periodic suffix of alphabetic words; shortest period breaks ties."""
    matches = list(WORDS.finditer(label))
    terms = [m.group() for m in matches]
    best = None
    for size in range(1, min(maximum, len(terms) // 3) + 1):
        i = len(terms) - size
        while i > 0 and terms[i-1] == terms[i-1+size]:
            i -= 1
        if len(terms) - i >= 3 * size and (best is None or i < best[0]):
            best = i, size
    if not best:
        return dict(words=len(terms), word_start=None, period=0, cycles=0, extra=0, phrase="",
                    char_start=None, exact=False)
    i, size = best
    cycles, extra = divmod(len(terms) - i, size)
    start = matches[i].start()
    raw = label[start:]
    period = label[start:matches[i+size].start()]
    unit = " ".join(terms[i:i+size])
    return dict(words=len(terms), word_start=i, period=size, cycles=cycles, extra=extra,
                phrase=unit, char_start=start,
                exact=(period * (len(raw) // len(period) + 1))[:len(raw)] == raw)


def first_label(text):
    """Require a JSON string error on the first node's label. Never repair the truncated value."""
    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        i = error.pos
        if error.msg != "Unterminated string starting at" or not LABEL.search(text[:i]):
            raise ValueError("truncation is not in a label") from error
        # Validate only keys/values *before* the unmatched quote, not a completed node.
        prefix = text[:i]
        key = re.fullmatch(r'\s*\{\s*"more"\s*:\s*(true|false)\s*,\s*"nodes"\s*:\s*\[\s*\{'
                           r'\s*"bbox"\s*:\s*(\[[\d,\s]+\])\s*,\s*"color"\s*:\s*("[^"]*")\s*,'
                           r'\s*"kind"\s*:\s*("[^"]*")\s*,\s*"label"\s*:\s*', prefix)
        if not key:
            raise ValueError("first node prefix changed") from error
        details = dict(zip(("more", "bbox", "color", "kind"), map(json.loads, key.groups())))
        return i + 1, text[i+1:], details
    raise ValueError("not a truncated JSON string")
