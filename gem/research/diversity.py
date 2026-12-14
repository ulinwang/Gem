"""Sample-level interdisciplinary diversity and five-year disruption."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
from statistics import fmean

from gem.analysis.common import field, panel, where, year


def _references(work, catalog):
    return [
        catalog[wid]
        for wid in set(work.get("referenced_works") or [])
        if wid in catalog and field(catalog[wid])
    ]


def _diversity(fields, domains):
    n = fields.total()
    p = {k: v / n for k, v in fields.items()}
    shannon = -sum(v * math.log(v) for v in p.values())
    simpson = 1 - sum(v * v for v in p.values())
    rao = 0
    for a, b in combinations(p, 2):
        distance = 0.5 if domains.get(a) and domains.get(a) == domains.get(b) else 1.0
        rao += 2 * p[a] * p[b] * distance
    return round(shannon, 5), round(simpson, 5), round(rao, 5)


def diversity(works, refs):
    catalog = {**refs, **{w["id"]: w for w in works}}
    fields = Counter()
    org_fields = defaultdict(Counter)
    org_ids = defaultdict(list)
    org_names = {}
    rows = []
    flow = defaultdict(Counter)
    covered = 0
    for w in works:
        subject = field(w)
        if subject:
            fields[subject] += 1
            for oid, name in {org["id"]: org.get("display_name") for org in where(w)}.items():
                org_names[oid] = name or oid
                org_fields[oid][subject] += 1
                org_ids[oid, subject].append(w["id"])
        mapped = _references(w, catalog)
        if subject:
            flow[subject].update(field(ref) for ref in mapped)
        mapped = [r for r in mapped if field(r, "domain")]
        if len(mapped) < 2:
            continue
        covered += 1
        counts = Counter(field(r) for r in mapped)
        domains = {field(r): field(r, "domain") for r in mapped}
        h, s, r = _diversity(counts, domains)
        rows.append(
            dict(
                label=w.get("title") or w["id"],
                value=r,
                x=h,
                y=r,
                Simpson=s,
                Shannon=h,
                Rao=r,
                matched=len(mapped),
                references=len(w.get("referenced_works") or []),
                ids=[w["id"]],
            )
        )
    rta = []
    for oid in sorted(org_fields, key=lambda o: -org_fields[o].total())[:40]:
        counts = org_fields[oid]
        for name, n in counts.most_common(12):
            ratio = (n / counts.total()) / (fields[name] / fields.total())
            rta.append(
                dict(
                    label=name,
                    group=org_names[oid],
                    value=round(ratio, 4),
                    n=n,
                    total=counts.total(),
                    ids=org_ids[oid, name][:50],
                )
            )
    diffuse = []
    for name, refs_by_field in flow.items():
        n = refs_by_field.total()
        if n:
            diffuse.append(
                dict(label=name, value=round(100 * (n - refs_by_field[name]) / n, 2), mapped=n)
            )
    return [
        panel(
            "diversity",
            "参考文献的跨学科程度",
            "Reference diversity",
            "scatter",
            "横轴 Shannon 熵，纵轴 Rao–Stirling。不同学科同领域距离 0.5，跨领域为 1。至少需要两条已知分类的参考文献，按 Rao 展示前 150 篇。",
            "Shannon entropy vs Rao–Stirling. Distance is 0.5 across fields within a domain, 1 across domains. Top 150 by Rao with at least two classified references.",
            sorted(rows, key=lambda r: -r["value"])[:150],
            covered / max(len(works), 1),
        ),
        panel(
            "specialization",
            "机构相对专业化指数",
            "Revealed specialization",
            "heatmap",
            "机构内该学科论文占比除以其在已知分类样本中的占比。大于 1 表示相对专长。以样本为参照。",
            "Institutional field share divided by the field share in the classified sample. Values above one signal relative specialization.",
            rta,
            fields.total() / max(len(works), 1),
        ),
        panel(
            "external_share",
            "跨学科引用比例 (%)",
            "Cross-field citation share (%)",
            "bar",
            "按施引主学科分组，以已补齐主学科的引文边为分母。",
            "Share of outgoing links crossing fields, restricted to classified pairs.",
            sorted(diffuse, key=lambda r: -r["value"]),
            fields.total() / max(len(works), 1),
        ),
    ]


def _disruption(w, fetch):
    """Return only if every result page is available in this OpenAlex view."""
    from .studies import _id

    wid = w["id"]
    refs = set(w.get("referenced_works") or []) - {wid}
    published = year(w)
    if (
        not fetch
        or not refs
        or len(refs) > 99
        or not published
        or published + 5 >= date.today().year
        or (w.get("referenced_works_count") or 0) > len(refs)
    ):
        return None
    params = {
        "filter": "cites:"
        + "|".join([wid, *sorted(refs)])
        + f",publication_year:{published + 1}-{published + 5}",
        "select": "id,referenced_works,referenced_works_count",
        "per_page": 100,
        "sort": "publication_date:asc",
        "corpus": "all",
        "include_pulled": "true",
    }
    observed = {}
    for page in range(1, 6):
        try:
            data = fetch("works", {**params, "page": page})
        except RuntimeError:
            return None
        count = (data.get("meta") or {}).get("count")
        if not count or count > 500:
            return None
        for paper in data.get("results") or []:
            cited = {_id(k) for k in paper.get("referenced_works") or []}
            if not cited or (paper.get("referenced_works_count") or 0) > len(cited):
                return None
            focus = wid in cited
            precursor = bool(cited & refs)
            if not focus and not precursor:
                return None
            observed[_id(paper["id"])] = (focus, precursor)
        if len(observed) == count:
            break
    if len(observed) != count:
        return None
    nf = sum(v == (True, False) for v in observed.values())
    nb = sum(v == (True, True) for v in observed.values())
    nr = count - nf - nb
    return dict(
        label=w.get("title") or wid,
        value=round((nf - nb) / count, 5),
        NF=nf,
        NB=nb,
        NR=nr,
        from_year=published + 1,
        to_year=published + 5,
        ids=[wid],
    )


def breakthrough(works, refs, analysis, fetch, progress):
    from .fulltext import representatives

    catalog = {**refs, **{w["id"]: w for w in works}}
    combos = Counter()
    pairs_by_work = {}
    for w in works:
        areas = sorted({field(r) for r in _references(w, catalog)})
        if len(areas) < 2:
            continue
        pairs = list(combinations(areas, 2))
        pairs_by_work[w["id"]] = pairs
        combos.update(pairs)
    n = len(pairs_by_work)
    novelty = []
    for w in works:
        pairs = pairs_by_work.get(w["id"])
        if pairs and n > 1:
            rare = min(pairs, key=combos.get)
            novelty.append(
                dict(
                    label=w.get("title") or w["id"],
                    value=round(fmean(-math.log2(combos[p] / n) for p in pairs), 5),
                    rare_pair=" × ".join(rare),
                    support=combos[rare],
                    pairs=len(pairs),
                    ids=[w["id"]],
                )
            )
    candidates = representatives(
        [
            w
            for w in works
            if year(w)
            and year(w) + 5 < date.today().year
            and 0 < len(w.get("referenced_works") or []) <= 99
        ],
        5,
        analysis.get("assignments"),
    )
    di = []
    if fetch:
        for w in candidates:
            progress("DI · " + w["id"])
            item = _disruption(w, fetch)
            if item:
                di.append(item)
    default = [
        p
        for p in (analysis.get("sections") or {}).get("evolution", [])
        if p.get("id") in ("sva", "disruption")
    ]
    return [
        panel(
            "combinations",
            "非常规知识组合",
            "Uncommon knowledge combinations",
            "bar",
            "以至少引用两个已识别学科的样本为参照，取各学科对出现比例的负二进制对数均值。稀有组合只是探索线索。",
            "Mean negative log₂ frequency of referenced field pairs across works with at least two mapped fields. Rarity is exploratory.",
            sorted(novelty, key=lambda r: -r["value"])[:80],
            n / max(len(works), 1),
        ),
        panel(
            "di5",
            "五年颠覆性指数 · 扩展施引集",
            "Five-year disruption · expanded citing set",
            "table",
            f"对最多 5 篇观察窗完整且有 1–99 条已匹配参考文献的代表作补检。仅在完整取回随后五年内最多 500 条施引记录时计算 (NF−NB)/(NF+NB+NR)。本次候选 {len(candidates)} 篇。结果受参考文献匹配率限制。",
            f"Up to five mature papers with 1–99 matched references. Compute (NF−NB)/(NF+NB+NR) only with a complete retrieval of up to 500 citing records in the next five years. Candidates: {len(candidates)}. Reference matching limits coverage.",
            di,
            len(di) / max(len(candidates), 1),
        ),
        *default,
    ]
