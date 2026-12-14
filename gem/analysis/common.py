"""Shared presentation and incidence helpers for a frozen OpenAlex corpus."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import chain
from math import ceil, isfinite
from statistics import fmean

# The API can be given millions of references. This is an explicit limit on
# graph *inference*; indicators for the whole sample do not use this selection.
GRAPH_LIMIT = 240
EDGE_LIMIT = 1200
EVIDENCE_LIMIT = 50
UNKNOWN = "—"


def number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value)


def mean(values):
    known = [v for v in values if number(v)]
    return round(fmean(known), 5) if known else None


def ratio(n, total, scale=1):
    return round(n * scale / total, 6) if total else None


def evidence(works):
    """Keep deterministic, compact, unique IDs without exhausting generators."""
    found = {}
    for item in works:
        wid = item if isinstance(item, str) else item["id"]
        found[wid] = None
        if len(found) == EVIDENCE_LIMIT:
            break
    return list(found)


def panel(name, title, title_en, kind, method, method_en, rows=None, coverage=None, **other):
    item = dict(id=name, title=title, title_en=title_en, kind=kind, method=method, method_en=method_en)
    if rows is not None:
        item["rows"] = rows
    if coverage is not None:
        item["coverage"] = round(coverage, 6)
    return {**item, **other}


def year(work):
    value = work.get("publication_year")
    return value if isinstance(value, int) and 1 <= value <= 9999 else 0


def title(work, fallback=None):
    return work.get("title") or work.get("display_name") or work.get("id") or fallback or UNKNOWN


def source(work):
    return (work.get("primary_location") or {}).get("source") or {}


def byline(work):
    return work.get("authorships") or []


def who(work):
    return [s["author"] for s in byline(work) if (s.get("author") or {}).get("id")]


def where(work):
    return [i for s in byline(work) for i in s.get("institutions") or [] if i.get("id")]


def field(work, level="field"):
    topic = work.get("primary_topic") or {}
    return (topic.get(level) or {}).get("display_name")


def citation(work):
    count = work.get("cited_by_count")
    return int(count) if number(count) else None


def rank(counter, n=None):
    return sorted(counter, key=lambda key: (-counter[key], key))[:n]


def select(scores, options):
    """Per-slice top N, ceil(N × %) or scaled g-index, with stable tie breaks."""
    mode = options.get("selection", "top_n")
    k = max(1, int(options.get("threshold", 50)))
    keys = rank(scores)
    if mode == "top_percent":
        return keys[: ceil(len(keys) * k / 100)]
    if mode == "g_index":
        total = 0
        for i, node in enumerate(keys, 1):
            total += scores[node]
            if k * total < i * i:
                return keys[: i - 1]
        return keys
    return keys[:k]


def selected_by_slice(groups, options):
    chosen = set()
    for counts in groups.values():
        chosen.update(select(counts, options))
    scores = Counter()
    for counts in groups.values():
        scores.update({k: v for k, v in counts.items() if k in chosen})
    return rank(scores, GRAPH_LIMIT)


class Corpus:
    """One observation per work. References never enlarge the seed corpus."""

    def __init__(self, works, refs, options):
        self.works = works
        self.options = options
        self.n = len(works)
        self.by_id = {w["id"]: w for w in works}
        self.refs = refs
        self.fractional = options.get("counting") == "fractional"
        self.width = max(1, int(options.get("slice_years", 1)))
        self.zh = options.get("language", "zh") != "en"
        self.seed = int(options.get("seed", 42)) % (1 << 32)
        self.years = sorted({year(w) for w in works if year(w)})
        self.periods = defaultdict(list)
        self.identities = defaultdict(dict)
        self.data = defaultdict(list)
        self.geo = dict(options.get("institution_geo") or {})
        for i, work in enumerate(works):
            self.periods[self.period(year(work))].append(i)
            self._collect(work)
        self.local = Counter(v for row in self.data["refs"] for v in row if v in self.by_id)
        self.ref_freq = Counter(chain.from_iterable(self.data["refs"]))

    def lookup(self, key):
        return self.by_id.get(key) or self.refs.get(key) or {}

    def period(self, value):
        if not value or not self.years:
            return 0
        return value - (value - self.years[0]) % self.width

    def _collect(self, work):
        insts = where(work)
        for inst in insts:
            if inst.get("geo"):
                self.geo[inst["id"]] = inst["geo"]
        for kind, items in [
            ("authors", who(work)),
            ("institutions", insts),
            ("sources", [source(work)]),
            ("topics", [work.get("primary_topic") or {}]),
            ("keywords", work.get("keywords") or []),
        ]:
            vals = {}
            for item in items:
                label = item.get("display_name")
                key = item.get("id") or (label if kind == "keywords" else None)
                if key:
                    vals[key] = label or key
            self.identities[kind].update(vals)
            self.data[kind].append(tuple(vals))
        locs = {v for a in byline(work) for v in a.get("countries") or [] if v}
        locs.update(i["country_code"] for i in insts if i.get("country_code"))
        sectors = {i["type"] for i in insts if i.get("type")}
        for kind, members in (("countries", locs), ("sectors", sectors)):
            self.identities[kind].update({k: k for k in members})
            self.data[kind].append(tuple(sorted(members)))
        self.data["refs"].append(
            tuple(dict.fromkeys(v for v in work.get("referenced_works") or [] if v and v != work["id"]))
        )

    def docs(self, indices):
        return [self.works[i] for i in indices]

    def grouped(self, attr):
        groups = defaultdict(list)
        for w in self.works:
            val = attr(w)
            if val:
                groups[val].append(w)
        return groups

    def coverage(self, seq):
        return ratio(sum(bool(v) for v in seq), self.n) or 0.0

    def word(self, zh, en):
        return zh if self.zh else en
