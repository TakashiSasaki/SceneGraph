"""Verbatim row extraction for the GitHub Markdown tables in our reports.

Do not infer whether rows are measurements, plans or legends. Keep repeated
headers and column order. Refuse unrecognized changes to the table layout.
"""
import hashlib
import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote


def numbered_names(header):
    counts, seen = Counter(header), Counter()
    names = []
    for s in header:
        seen[s] += 1
        names.append(f"{s} [{seen[s]}]" if counts[s] > 1 else s)
    if len(set(names)) != len(names):
        raise ValueError(f"Column aliases overlap: {header}")
    return names


def cells(s):
    line = s.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [s.strip() for s in re.split(r"(?<!\\)\|", line)]


def packed(values):
    return json.dumps(values, ensure_ascii=False, separators=(",", ":"))


def clean_title(s):
    return re.sub(r"\[([^\]]*)\]\([^)]+\)", r"\1", s).replace("\t", " ").strip()


def collect(blobs, docs, rev, github):
    result, raw = [], []
    ids = set()
    for doc in docs:
        path = doc["path"]
        source = blobs[path].decode("utf-8-sig").splitlines()
        heading = doc["title"]
        fence = ""
        for n, s in enumerate(source):
            marker = re.match(r"^\s*(~{3,}|\x60{3,})", s)
            if marker:
                if not fence:
                    fence = marker[1]
                elif s.strip() == fence:
                    fence = ""
                continue
            if fence:
                continue
            if re.match(r"^#{1,6}\s+", s):
                heading = clean_title(s.lstrip("# "))
                continue
            if (n == 0 or "|" not in s or "-" not in s or "|" not in source[n - 1]
                    or not re.fullmatch(r"[ |:\t-]+", s)):
                continue
            header = cells(source[n - 1])
            sep = cells(s)
            if (not all(header) or not all(re.fullmatch(r":?-+:?", c) for c in sep)
                    or len(header) != len(sep)):
                raise ValueError(f"Review table header: {path} L{n}")
            numbered_names(header)
            stem = doc["study"]
            if doc["role"] != "主資料":
                stem += "-" + hashlib.sha256(path.encode()).hexdigest()[:8]
            key = f"{stem}-L{n}"
            if key in ids:
                raise ValueError(f"Repeated table ID: {key}")
            ids.add(key)
            end = n + 1
            while end < len(source) and source[end].strip().startswith("|"):
                values = cells(source[end])
                if len(values) != len(header):
                    raise ValueError(f"Check {path} L{end + 1} ({len(values)} fields)")
                raw.append(dict(report=key, study=doc["study"], line=end + 1, cells=packed(values)))
                end += 1
            if end == n + 1 or (end < len(source) and "|" in source[end]):
                raise ValueError(f"Check table end: {path} L{end + 1}")
            checksum = hashlib.sha256("\n".join(source[n - 1:end]).encode()).hexdigest()
            url = f"{github}/blob/{rev}/{quote(path, safe='/._-')}?plain=1#L{n}-L{end}"
            result.append(dict(id=key, **doc, heading=heading or doc["title"], first=n, last=end,
                               rows=end - n - 1, columns=len(header), fields=packed(header),
                               sha256=checksum, url=url))
    return result, raw


def by_table(rows):
    out = defaultdict(list)
    for r in rows:
        out[r["report"]].append(json.loads(r["cells"]))
    return dict(out)
