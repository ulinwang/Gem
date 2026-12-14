"""Acquisition keeps source records, external nodes and seed expansions separate."""

from __future__ import annotations

import math
import re
import time
from collections import Counter
from datetime import date

import httpx
from pydantic import BaseModel, Field, model_validator
from typing import Literal

FIELDS = (
    "id,doi,title,biblio,publication_year,publication_date,type,language,authorships,is_authors_truncated,"
    "primary_location,referenced_works,referenced_works_count,cited_by_count,counts_by_year,"
    "primary_topic,topics,keywords,abstract_inverted_index,open_access,locations,best_oa_location,has_content,"
    "content_urls,has_fulltext,fwci,citation_normalized_percentile,cited_by_percentile_year,"
    "funders,awards,study_designs,sustainable_development_goals,is_retracted,is_pulled,"
    "has_ai_disclosure,ai_disclosure,indexed_in,apc_paid,apc_list,reviewed_by_count,"
    "pull_notice_works,related_works,alternate_titles,publication_date_precision,is_traditional,"
    "parent_works,child_works_count,lineage"
)
BASE = "https://api.openalex.org/"
EXAMPLES = {
    "digital": "digital transformation",
    "retrieval": "information retrieval",
    "mirna": "microRNA",
}


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=1600)
    search: str = Field(default="", max_length=2200)
    start: int = Field(2015, ge=1500, le=2100)
    end: int = Field(default_factory=lambda: date.today().year, ge=1500, le=2100)
    limit: int = Field(1000, ge=1, le=10000)
    field: Literal["title_and_abstract", "title", "title_abstract_keywords", "all"] = (
        "title_and_abstract"
    )
    corpus: Literal["core", "all", "expansion"] = "core"
    types: list[
        Literal[
            "article",
            "review",
            "conference-paper",
            "preprint",
            "book",
            "dataset",
            "software",
            "book-chapter",
            "data-paper",
            "dissertation",
        ]
    ] = ["article", "review", "conference-paper"]
    # The UI exposes the native filter syntax for specialist filters.
    filters: str = Field("", max_length=2000)
    sample: Literal["stratified", "cited", "recent"] = "stratified"
    example: Literal["", "digital", "retrieval", "mirna"] = ""
    seed_id: str = Field("", pattern=r"^(W[0-9]{1,15})?$")
    expansion: Literal["citing", "cited", "related"] = "citing"
    semantic: bool = False
    refine: bool = False
    language: Literal["zh", "en"] = "zh"
    max_fulltext: int = Field(20, ge=0, le=100)
    budget: int = Field(2500000, ge=1000, le=50000000)
    reference_limit: int = Field(600, ge=0, le=10000)
    slice_years: int = Field(1, ge=1, le=100)
    selection: Literal["top_n", "top_percent", "g_index"] = "top_n"
    threshold: int = Field(50, ge=1, le=1000)
    pruning: Literal["none", "pathfinder", "mst"] = "none"
    counting: Literal["full", "fractional"] = "full"
    normalization: Literal["raw", "cosine"] = "raw"
    similarity: float = Field(0.8, ge=0, le=1)
    seed: int = 42
    exclude: list[str] = Field(default_factory=list, max_length=10000)
    synonyms: dict[str, str] = Field(default_factory=dict, max_length=500)
    stopwords: list[str] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def check_bounds(self):
        if self.start > self.end:
            raise ValueError("Invalid year range")
        if self.semantic and len(self.question) > 1500:
            raise ValueError("Semantic queries must fit in 1,500 characters")
        if not self.question.strip():
            raise ValueError("Question required")
        if self.selection == "top_percent" and self.threshold > 100:
            raise ValueError("Percentage exceeds 100")
        if re.search(
            r"(api_key|include_pulled|is_retracted|is_pulled|pull_notice_works|https?://[^ ]*\?)",
            self.filters,
            re.I,
        ):
            raise ValueError("Use the integrity study for withdrawn works")
        return self


def short(x):
    return x.removeprefix("https://openalex.org/") if isinstance(x, str) else x


def compact(x):
    if isinstance(x, list):
        return [compact(v) for v in x]
    if isinstance(x, dict):
        return {k: compact(v) for k, v in x.items()}
    return short(x)


def clean(raw):
    index = raw.get("abstract_inverted_index") or {}
    w = compact({k: v for k, v in raw.items() if k != "abstract_inverted_index"})
    w["abstract"] = " ".join(
        t for _, t in sorted((i, t) for t, positions in index.items() for i in positions)
    ) or w.get("abstract", "")
    w["title"] = w.get("title") or w.get("display_name") or w["id"]
    w["referenced_works"] = list(
        dict.fromkeys(r for r in w.get("referenced_works") or [] if r and r != w["id"])
    )
    return w


def doi_key(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (value or "").lower().strip())


def dedupe(records):
    ids = set()
    dois = set()
    for w in records:
        aliases = {doi_key(x.get("doi")) for x in [w] + (w.get("locations") or [])} - {""}
        if w.get("is_retracted") or w.get("is_pulled") or w["id"] in ids or aliases & dois:
            continue
        ids.add(w["id"])
        dois.update(aliases)
        yield w


def quotas(counts, limit):
    """Largest remainders, with deterministic year tie-breaks."""
    if not counts or not sum(counts.values()):
        return {}
    values = {year: n * limit / sum(counts.values()) for year, n in counts.items()}
    slots = {year: math.floor(v) for year, v in values.items()}
    for year in sorted(values, key=lambda y: (slots[y] - values[y], y))[: limit - sum(slots.values())]:
        slots[year] += 1
    return {y: n for y, n in sorted(slots.items()) if n}


class OpenAlex:
    def __init__(self, key="", ceiling=600):
        self.client = httpx.Client(
            base_url=BASE, timeout=30, follow_redirects=False, headers={"User-Agent": "GemResearch/1.0"}
        )
        self.key = key
        self.left = ceiling
        self.last = 0
        self.spent = 0.0

    def close(self):
        self.client.close()

    def get(self, endpoint, params):
        endpoint = endpoint.strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_/-]+", endpoint):
            raise ValueError("Invalid OpenAlex endpoint")
        for attempt in range(4):
            if self.left <= 0:
                raise RuntimeError("OpenAlex request limit reached")
            self.left -= 1
            time.sleep(max(0, self.last + (0.06 if self.key else 0.13) - time.monotonic()))
            self.last = time.monotonic()
            try:
                res = self.client.get(
                    endpoint, params={**params, **({"api_key": self.key} if self.key else {})}
                )
            except httpx.HTTPError:
                if attempt == 3:
                    raise RuntimeError("OpenAlex connection failed") from None
                time.sleep(2**attempt)
                continue
            if res.status_code == 200:
                data = res.json()
                cost = (data.get("meta") or {}).get("cost_usd")
                if isinstance(cost, (float, int)):
                    self.spent += cost
                else:
                    self.spent += float(res.headers.get("x-ratelimit-credits-used", "0") or 0) * 0.0001
                # Do not persist echoed URLs or metadata such as credential hints.
                if isinstance(data, dict) and isinstance(data.get("meta"), dict):
                    data["meta"] = {
                        k: data["meta"][k]
                        for k in ("count", "next_cursor", "per_page", "page")
                        if k in data["meta"]
                    }
                return data
            if res.status_code == 429 or res.status_code >= 500:
                retry = res.headers.get("retry-after", "")
                delay = int(retry) if retry.isdigit() else 2**attempt
                if delay <= 15 and attempt < 3:
                    time.sleep(delay)
                    continue
            hint = {
                400: "Check your search syntax and filters",
                401: "API key required",
                403: "Check API key activation",
                429: "Quota reached. Resume later or add a key",
            }.get(res.status_code, "Try again later")
            raise RuntimeError(f"OpenAlex HTTP {res.status_code} · {hint}")
        raise RuntimeError("OpenAlex unavailable")

    def params(self, q):
        filters = [f"publication_year:{q.start}-{q.end}"]
        if q.types:
            filters.append("type:" + "|".join(q.types))
        if q.filters.strip():
            filters.append(q.filters.strip())
        p = {"corpus": q.corpus}
        if q.seed_id:
            if q.expansion == "citing":
                filters.append("cites:" + q.seed_id)
            elif q.expansion == "cited":
                filters.append("cited_by:" + q.seed_id)
            else:
                ids = self.get("works/" + q.seed_id, {"select": "related_works"}).get(
                    "related_works", []
                )
                if not ids:
                    raise RuntimeError("Seed has no matching links")
                filters.append("openalex:" + "|".join(short(i) for i in ids))
        else:
            p["search" if q.field == "all" else "search." + q.field] = (
                q.search.strip() or q.question.strip()
            )
        p["filter"] = ",".join(filters)
        return p

    def preview(self, q):
        p = self.params(q)
        d = self.get(
            "works", {**p, "per_page": 5, "select": "id,title,publication_year,doi,cited_by_count"}
        )
        return {"total": d["meta"]["count"], "sample": [compact(r) for r in d["results"]], "params": p}

    def acquire(self, q, progress, checkpoint):
        params = self.params(q)

        def load(name, ep, p):
            return checkpoint(name, lambda: self.get(ep, p))

        def validated_page(p, expected):
            rows = self.get("works", p)["results"][:expected]
            if len(rows) < expected:
                raise RuntimeError("Incomplete OpenAlex page · resume to retry")
            return rows

        years = {}
        for lo in range(q.start, q.end + 1, 100):
            span = f"publication_year:{lo}-{min(q.end, lo + 99)}"
            filters = params["filter"].replace(f"publication_year:{q.start}-{q.end}", span, 1)
            counts = load(
                f"population-{lo}",
                "works",
                {**params, "filter": filters, "group_by": "publication_year", "per_page": 100},
            )
            years.update(
                {
                    int(row["key"]): row["count"]
                    for row in counts["group_by"]
                    if str(row["key"]).isdigit()
                }
            )
        total = sum(years.values())
        if not total:
            raise RuntimeError("No matching works · 没有符合条件的文献")
        stratified = total > q.limit and q.sample == "stratified"
        groups = quotas(years, q.limit) if stratified else {0: min(q.limit, total)}
        raw = []
        for year, n in groups.items():
            p = {**params, "per_page": min(n, 100), "select": FIELDS}
            if year:
                p["filter"] = p["filter"].replace(
                    f"publication_year:{q.start}-{q.end}", f"publication_year:{year}", 1
                )
                p.update(sample=n, seed=q.seed)
            else:
                p["sort"] = "cited_by_count:desc" if q.sample == "cited" else "publication_date:desc"
            for page in range(1, math.ceil(n / 100) + 1):
                progress(f"OpenAlex · {len(raw)}/{min(total, q.limit)}")
                expected = min(100, n - (page - 1) * 100)
                rows = checkpoint(
                    f"batch-{year}-{page}",
                    lambda: validated_page({**p, "page": page}, expected),
                )
                for item in rows:
                    w = clean(item)
                    if item.get("is_authors_truncated"):
                        full = load(w["id"], "works/" + w["id"], {"select": "authorships"})
                        w["authorships"] = compact(full["authorships"])
                        w["is_authors_truncated"] = len(w["authorships"]) >= 5000
                    raw.append(w)
        if q.semantic and not q.seed_id:
            progress("Semantic search")
            extra = load(
                "semantic",
                "works",
                {
                    "search.semantic": q.question,
                    "per_page": 50,
                    "filter": params["filter"],
                    "select": FIELDS,
                    "corpus": q.corpus,
                },
            )
            seen = {w["id"] for w in raw}
            for item in extra.get("results", []):
                if short(item["id"]) not in seen and len(raw) < 10000:
                    raw.append({**clean(item), "supplement": "semantic"})
        works = list(dedupe(raw))
        return works, {
            "population": total,
            "year_counts": years,
            "retrieved": len(raw),
            "removed": len(raw) - len(works),
            "params": params,
            "timestamp": date.today().isoformat(),
        }

    def enrich_refs(self, works, limit, progress, checkpoint):
        local = {w["id"] for w in works}
        ids = Counter(r for w in works for r in w.get("referenced_works", []) if r not in local)
        ranked = sorted(ids, key=lambda k: (-ids[k], k))[:limit]
        inst = Counter(
            i["id"]
            for w in works
            for a in w.get("authorships", [])
            for i in a.get("institutions", [])
            if i.get("id")
        )
        refs, geo = {}, {}
        for endpoint, keys, fields in [
            (
                "works",
                ranked,
                "id,title,doi,publication_year,primary_topic,primary_location,authorships,cited_by_count,counts_by_year,is_retracted,is_pulled",
            ),
            ("institutions", [k for k, _ in inst.most_common(100)], "id,geo"),
        ]:
            for start in range(0, len(keys), 100):
                progress(f"{endpoint} · {start + 1}–{min(len(keys), start + 100)}")
                p = {
                    "filter": "openalex:" + "|".join(keys[start : start + 100]),
                    "per_page": 100,
                    "select": fields,
                }
                data = checkpoint(f"{endpoint}-{start}", lambda: self.get(endpoint, p))
                for r in data["results"]:
                    if endpoint == "works":
                        refs[short(r["id"])] = clean(r)
                    else:
                        geo[short(r["id"])] = r.get("geo") or {}
        return refs, geo, len(ids)


def work_view(w, detail=False):
    primary = (w.get("primary_location") or {}).get("source") or {}
    people = w.get("authorships") or []
    item = {
        k: w.get(k)
        for k in (
            "id",
            "publication_year",
            "title",
            "doi",
            "cited_by_count",
            "fwci",
            "type",
            "language",
            "supplement",
        )
    }
    item.update(
        alternate_titles=w.get("alternate_titles") or [],
        authors=[
            (a.get("author") or {}).get("display_name") or a.get("raw_author_name") or "—"
            for a in people[: (5000 if detail else 8)]
        ],
        source=primary.get("display_name") or "",
        abstract=w.get("abstract", "") if detail else w.get("abstract", "")[:320],
        oa=bool((w.get("open_access") or {}).get("is_oa")),
        evidence=w.get("evidence") if detail else bool(w.get("evidence")),
        institutions=list(
            dict.fromkeys(
                i["display_name"]
                for a in people
                for i in a.get("institutions", [])
                if i.get("display_name")
            )
        )[: (5000 if detail else 8)],
        topic=(w.get("primary_topic") or {}).get("display_name") or "",
    )
    if detail:
        item.update(
            publication_date=w.get("publication_date"),
            publication_date_precision=w.get("publication_date_precision"),
            is_traditional=w.get("is_traditional"),
            child_works_count=w.get("child_works_count"),
            parents=[
                f"{p.get('display_name') or ''} ({p.get('id')}, {p.get('link_type')})"
                for p in w.get("parent_works") or []
                if p.get("id")
            ],
            references=w.get("referenced_works", []),
            keywords=[k.get("display_name", "") for k in w.get("keywords") or []],
        )
    return item


def summary(works, info, refs):
    n = len(works)
    tests = [
        ("摘要", "Abstract", lambda w: w.get("abstract")),
        ("作者", "Authors", lambda w: w.get("authorships")),
        ("机构", "Institutions", lambda w: any(a.get("institutions") for a in w.get("authorships", []))),
        ("参考文献", "Linked references", lambda w: w.get("referenced_works")),
        ("DOI", "DOI", lambda w: w.get("doi")),
        ("学科主题", "Topic", lambda w: w.get("primary_topic")),
        ("标准化影响力", "FWCI", lambda w: w.get("fwci") is not None),
        ("开放获取", "Open access", lambda w: (w.get("open_access") or {}).get("is_oa")),
        ("全文证据", "Read full text", lambda w: w.get("evidence")),
        ("资助记录", "Funder", lambda w: w.get("funders")),
        ("资助项目", "Award", lambda w: w.get("awards")),
        ("研究设计", "Study designs", lambda w: w.get("study_designs")),
        (
            "贡献声明",
            "Contributor roles",
            lambda w: any(a.get("contributor_roles") for a in w.get("authorships", [])),
        ),
    ]
    rows = []
    for zh, en, fn in tests:
        ids = [w["id"] for w in works if fn(w)]
        rows.append(
            dict(label=zh, label_en=en, value=len(ids), coverage=f"{len(ids) / n:.1%}", ids=ids[:50])
        )

    def panel(key, zh, en, method, m_en, rows, kind="bar"):
        return dict(id=key, title=zh, title_en=en, method=method, method_en=m_en, rows=rows, kind=kind)

    pop = info.get("year_counts") or {}
    sample = Counter(str(w.get("publication_year")) for w in works)
    meta = [
        ("检索命中", "Search matches", info["population"]),
        ("采集", "Retrieved", info["retrieved"]),
        ("去重及撤回剔除", "Removed", info["removed"]),
        ("实际纳入", "Included", n),
        ("外部被引节点", "External nodes", info.get("external", 0)),
        ("已补取元数据", "Hydrated nodes", len(refs)),
        ("署名仍截断", "Truncated bylines", sum(bool(w.get("is_authors_truncated")) for w in works)),
    ]
    out = [
        panel(
            "availability",
            "数据覆盖率",
            "Data coverage",
            f"分母为纳入的 {n} 篇文献。缺失记录不表示事实不存在。",
            f"Denominator: {n} included works. Missing records are unknown.",
            rows,
        ),
        panel(
            "sampling",
            "样本与参考文献",
            "Sample and references",
            "已匹配的引文 ID 构成网络，仅对高频外部节点补取元数据。",
            "Matched reference IDs define the network. Top external nodes are hydrated.",
            [dict(label=z, label_en=e, value=v) for z, e, v in meta],
            "table",
        ),
    ]
    if pop:
        out.append(
            panel(
                "representativity",
                "年度分布对照",
                "Population vs sample",
                "按年比较在检索总体和样本中的占比（%）。",
                "Yearly percentages in the search population and included sample.",
                [
                    dict(label=str(y), value=round(100 * v / d, 2), group=g)
                    for y, num in sorted(pop.items())
                    for v, d, g in [
                        (num, max(1, info["population"]), "Population"),
                        (sample[str(y)], n, "Sample"),
                    ]
                ],
                "line",
            )
        )
    if info.get("audit"):
        out.append(
            panel(
                "audit",
                "原始参考列表核验",
                "Reference matching",
                "对最多 5 篇有参考记录的论文抽检。该比例是 OpenAlex 参考行的 ID 匹配率，无法代表 PDF 完整性。",
                "Sample of up to five works. Matched OpenAlex rows do not establish PDF completeness.",
                info["audit"],
                "table",
            )
        )
    if any("publication_date_precision" in w for w in works):
        precision = {}
        for w in works:
            precision.setdefault(w.get("publication_date_precision") or "unknown", []).append(w["id"])
        out.append(
            panel(
                "date_precision",
                "出版日期精度",
                "Publication date precision",
                "按来源提供的日期精度计数。只有年份的文献不能用于判断月份或日期。",
                "Count by reported precision. Year-only dates cannot establish publication month or day.",
                [dict(label=k, value=len(v), ids=v[:50]) for k, v in sorted(precision.items())],
            )
        )
    if any("alternate_titles" in w for w in works):
        choices = [
            ("其他题名", "Alternate titles", lambda w: w.get("alternate_titles")),
            ("非传统成果", "Non-traditional outputs", lambda w: w.get("is_traditional") is False),
            ("有上级作品", "Part of a larger work", lambda w: w.get("parent_works")),
            ("有下级作品", "Has child works", lambda w: w.get("child_works_count")),
        ]
        structural = []
        for zh, en, check in choices:
            ids = [w["id"] for w in works if check(w)]
            structural.append(dict(label=zh, label_en=en, value=len(ids), ids=ids[:50]))
        out.append(
            panel(
                "structure",
                "题名与作品层级",
                "Titles and work hierarchy",
                "各类可以重叠。其他题名可能为译名。章节、附属材料与上级作品之间是隶属关系，未计入引用。",
                "Categories may overlap. Additional titles may be translations. Part-of links are distinct from citations.",
                structural,
            )
        )
    return out
