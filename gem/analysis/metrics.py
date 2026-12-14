"""Descriptive counts, normalized impact and finite-corpus bibliometric laws."""

from collections import Counter, defaultdict
from datetime import date
from math import ceil, sqrt
import re

from .common import citation, evidence, mean, number, panel, rank, ratio, source, title, year


def hg(counts):
    counts = sorted((v for v in counts if number(v)), reverse=True)
    h = g = cumulative = 0
    for i, count in enumerate(counts, 1):
        cumulative += count
        if count >= i:
            h = i
        if cumulative >= i * i:
            g = i
    return (h, g) if counts else (None, None)


def impact(works):
    pct = [w.get("citation_normalized_percentile") or {} for w in works]

    def pp(key):
        valid = [p[key] for p in pct if isinstance(p.get(key), bool)]
        return ratio(sum(valid), len(valid), 100)

    return dict(
        fwci=mean(w.get("fwci") for w in works),
        fwci_n=sum(number(w.get("fwci")) for w in works),
        top_1_n=sum(isinstance(p.get("is_in_top_1_percent"), bool) for p in pct),
        top_10_n=sum(isinstance(p.get("is_in_top_10_percent"), bool) for p in pct),
        top_1_pct=pp("is_in_top_1_percent"),
        top_10_pct=pp("is_in_top_10_percent"),
    )


def indicators(c):
    counts = [citation(w) for w in c.works]
    observed = [v for v in counts if v is not None]
    h, g = hg(counts)
    return dict(
        total=c.n,
        citations=sum(observed) if observed else None,
        citation_n=len(observed),
        mean_citations=mean(observed),
        authors=len(c.identities["authors"]),
        institutions=len(c.identities["institutions"]),
        sources=len(c.identities["sources"]),
        countries=len(c.identities["countries"]),
        keywords=len(c.identities["keywords"]),
        local_citations=sum(c.local.values()),
        **impact(c.works),
        h_index=h,
        g_index=g,
    )


def rankings(c, name):
    membership = defaultdict(list)
    counts = Counter()
    for work, values in zip(c.works, c.data[name]):
        for key in values:
            membership[key].append(work)
            counts[key] += 1 / len(values) if c.fractional else 1
    rows = []
    for key in rank(counts, 100):
        works = membership[key]
        cites = [citation(w) for w in works if citation(w) is not None]
        h, g = hg(cites)
        rows.append(
            dict(
                label=c.identities[name][key],
                value=round(counts[key], 5),
                entity=key,
                papers=len(works),
                h=h,
                g=g,
                citations=sum(cites) if cites else None,
                **impact(works),
                ids=evidence(works),
            )
        )
    return rows


def distribution(c, func, name, title, title_en):
    groups = c.grouped(func)
    counts = {k: len(v) for k, v in groups.items()}
    rows = [dict(label=k, value=counts[k], ids=evidence(groups[k])) for k in rank(counts, 50)]
    return panel(
        name,
        title,
        title_en,
        "bar",
        "每篇按一个主分类计数，缺失项不参与排名。",
        "One category per work. Missing values excluded from the ranking.",
        rows,
        ratio(sum(counts.values()), c.n) or 0,
    )


def tokens(work):
    """Unicode-aware title tokenization with overlapping CJK bigrams."""
    for token in re.findall(r"[\u3400-\u9fff]+|[^\W\d_]+", (work.get("title") or "").casefold()):
        if "\u3400" <= token[0] <= "\u9fff":
            for j in range(len(token) - 1):
                yield token[j : j + 2]
        else:
            yield token


def laws(c, indices):
    authors = defaultdict(list)
    journals = defaultdict(list)
    words = Counter()
    for i in indices:
        w = c.works[i]
        for author in c.data["authors"][i]:
            authors[author].append(w)
        src = source(w)
        if src.get("id") and src.get("type") in (None, "journal"):
            journals[src["id"]].append(w)
        words.update(tokens(w))
    author_rank = sorted(authors, key=lambda key: (-len(authors[key]), key))
    journal_rank = sorted(journals, key=lambda key: (-len(journals[key]), key))
    price = author_rank[: ceil(sqrt(len(authors)))]
    core_docs = {w["id"] for key in price for w in authors[key]}
    total = sum(map(len, journals.values()))
    zones = {}
    cumulative = 0
    for key in journal_rank:
        zones[key] = 1 + (3 * cumulative // total)
        cumulative += len(journals[key])
    observed = Counter(map(len, authors.values()))
    word_counts = sorted(words.values(), reverse=True)
    summary = dict(
        core_journals=sum(v == 1 for v in zones.values()) if total else None,
        price_authors=len(price) if authors else None,
        price_papers_pct=ratio(len(core_docs), sum(bool(c.data["authors"][i]) for i in indices), 100),
        single_author_pct=ratio(observed[1], len(authors), 100),
        zipf_top_share_pct=ratio(word_counts[0], sum(word_counts), 100) if words else None,
    )
    return summary, journals, zones, authors, price, observed, words


def law_panels(c):
    _, journals, zones, authors, price, observed, words = laws(c, range(c.n))
    bradford = [
        dict(
            label=c.identities["sources"][k],
            value=len(journals[k]),
            rank=j + 1,
            group=c.word(f"第 {zones[k]} 区", f"Zone {zones[k]}"),
            ids=evidence(journals[k]),
        )
        for j, k in enumerate(list(zones)[:100])
    ]
    core = [
        dict(label=c.identities["authors"][k], value=len(authors[k]), entity=k, ids=evidence(authors[k]))
        for k in price[:100]
    ]
    lotka_docs = defaultdict(list)
    for documents in authors.values():
        if len(lotka_docs[len(documents)]) < 50:
            lotka_docs[len(documents)].extend(documents[:50])
    lotka = [
        dict(
            label=str(x),
            x=x,
            value=observed[x],
            ids=evidence(lotka_docs[x]),
            expected=round(observed[1] / x**2, 3) if observed[1] else None,
        )
        for x in sorted(observed)
    ]
    head = max(words.values(), default=0)
    top_terms = rank(words, 100)
    word_ids = {k: [] for k in top_terms}
    for w in c.works:
        for t in set(tokens(w)):
            if t in word_ids and len(word_ids[t]) < 50:
                word_ids[t].append(w["id"])
    zipf = [
        dict(label=k, value=words[k], x=i, expected=round(head / i, 2), ids=word_ids[k])
        for i, k in enumerate(top_terms, 1)
    ]
    slices = [
        dict(label=str(t), value=len(indices), ids=evidence(c.docs(indices)), **laws(c, indices)[0])
        for t, indices in sorted(c.periods.items())
        if t
    ]
    return [
        panel(
            "bradford",
            "Bradford · 核心期刊",
            "Bradford zones",
            "table",
            "按期刊发文量降序，以累计论文数三等分划区。跨界期刊归入起始区，展示前 100 本。",
            "Rank journals by volume. Assign each to the third in which its first paper falls. Top 100 shown.",
            bradford,
            ratio(sum(map(len, journals.values())), c.n),
        ),
        panel(
            "price",
            "Price · 核心作者",
            "Price core",
            "bar",
            "取有 ID 作者总数平方根向上取整名次的高产作者，按署名全计数，展示前 100 名。",
            "First ceil(√N) authors by full publication count, up to 100 shown.",
            core,
            c.coverage(c.data["authors"]),
        ),
        panel(
            "lotka",
            "Lotka · 作者生产率",
            "Lotka productivity",
            "table",
            "横轴为发文数，观测值为作者人数。理论对照为仅发一篇的作者数除以发文数平方。",
            "Authors per publication count x. Classical reference is n(1)/x².",
            lotka,
            c.coverage(c.data["authors"]),
        ),
        panel(
            "zipf",
            "Zipf · 标题词频",
            "Zipf title frequencies",
            "table",
            "标题小写词与汉字双字组的频次前 100，参考值为首词频次除以排名。",
            "Top 100 title tokens including CJK bigrams. Reference frequency is f(1)/rank.",
            zipf,
            c.coverage(w.get("title") for w in c.works),
        ),
        panel(
            "laws_by_period",
            "计量定律 · 分期对照",
            "Laws over time",
            "table",
            "每期重算核心期刊数、核心作者及其去重发文覆盖率、仅发表一篇的作者占比与第一高频词占比。",
            "Recalculate core journals, core authors and their unique paper share, single-paper authors and top token share in each period.",
            slices,
            c.coverage(year(w) for w in c.works),
        ),
    ]


def delayed_recognition(c):
    """Ke et al. (2015), DOI 10.1073/pnas.1424329112. No partial current year."""
    current = date.today().year
    rows = []
    for w in c.works:
        born = year(w)
        if not 2012 <= born < current - 1 or not w.get("counts_by_year"):
            continue
        yearly = {v["year"]: v["cited_by_count"] for v in w["counts_by_year"]}
        series = [yearly.get(y, 0) for y in range(born, current)]
        peak = max(series)
        if not peak:
            continue
        delay = series.index(peak)
        beauty = 0.0
        if delay:
            slope = (peak - series[0]) / delay
            beauty = sum(
                (series[0] + slope * t - series[t]) / max(1, series[t]) for t in range(delay + 1)
            )
        rows.append(
            dict(
                label=title(w),
                value=round(beauty, 4),
                start=born,
                end=born + delay,
                peak=peak,
                years_to_peak=delay,
                ids=[w["id"]],
            )
        )
    rows.sort(key=lambda r: -r["value"])
    return panel(
        "delayed_recognition",
        "延迟认可 · 睡美人系数",
        "Delayed recognition",
        "table",
        "Ke 等（2015）的 B 系数。限 2012 年后（含）发表且有被引的完整年度，从发表到年度被引首次达峰。观察窗越长越有机会出现高值。",
        "Ke et al. (2015) beauty coefficient. Cited works since 2012, completed years through first peak. Longer windows can yield higher scores.",
        rows[:100],
        ratio(len(rows), c.n),
    )


def panels(c):
    annual = []
    prev = 0
    for t, works in sorted(c.grouped(year).items()):
        cites = [citation(w) for w in works if citation(w) is not None]
        annual.append(
            dict(
                label=str(t),
                value=len(works),
                x=t,
                ids=evidence(works),
                growth_pct=ratio(len(works) - prev, prev, 100),
                citations=sum(cites) if cites else None,
            )
        )
        prev = len(works) if t + 1 in c.years else 0
    by_year = defaultdict(list)
    for work in c.works:
        for row in work.get("counts_by_year") or []:
            if row.get("year") and number(row.get("cited_by_count")):
                by_year[row["year"]].append((row["cited_by_count"], work["id"]))
    trend = [
        dict(
            label=str(y), value=sum(n for n, _ in entries), x=y, ids=evidence(wid for _, wid in entries)
        )
        for y, entries in sorted(by_year.items())
    ]
    normalized = [
        dict(label=str(y), value=i["fwci"], total=len(works), ids=evidence(works), **i)
        for y, works in sorted(c.grouped(year).items())
        if (i := impact(works))["fwci_n"]
    ]
    panels = [
        panel(
            "annual",
            "年度发文量",
            "Publications per year",
            "line",
            "按发表年统计文献数及连续年度增长率，附各年发表文献至今的总被引。",
            "Works by publication year with consecutive year growth and lifetime citations of the cohort.",
            annual,
            c.coverage(year(w) for w in c.works),
        ),
        panel(
            "citation_trend",
            "年度被引轨迹",
            "Citations received by year",
            "line",
            "按施引年汇总 OpenAlex 全库被引，2012 年起记录。仅列有记录的年份。",
            "Sum annual citations from across OpenAlex by citing year. Reported years only, from 2012.",
            trend,
            c.coverage(w.get("counts_by_year") is not None for w in c.works),
        ),
        panel(
            "normalized",
            "领域标准化影响力",
            "Field-normalized impact",
            "table",
            "同年、类型、子学科的 FWCI 均值及 Top 1% / 10% 占比，按各自非缺失分母。发文年及后三年为窗口，近期尚未成熟。",
            "Mean FWCI and top 1% / 10% shares among valid values by cohort. Publication year plus 3 years, recent windows incomplete.",
            normalized,
            c.coverage(number(w.get("fwci")) for w in c.works),
        ),
        delayed_recognition(c),
        distribution(c, lambda w: w.get("type"), "types", "文献类型", "Work types"),
        distribution(c, lambda w: w.get("language"), "languages", "元数据语言", "Metadata languages"),
        distribution(
            c,
            lambda w: (w.get("open_access") or {}).get("oa_status"),
            "access",
            "开放获取模式",
            "Open access routes",
        ),
    ]
    for key, cn, en in [
        ("sources", "出版来源", "Sources"),
        ("authors", "作者", "Authors"),
        ("institutions", "机构", "Institutions"),
        ("countries", "国家与地区", "Countries and regions"),
    ]:
        panels.append(
            panel(
                f"{key}_rank",
                f"{cn} · 产出与影响",
                f"{en} · output and impact",
                "table",
                "按所选计数方法排名前 100。H/G 基于样本内署名论文的全库被引，FWCI 和 Top 占比只计有值论文。",
                "Top 100 by selected counting mode. H and G use lifetime citations of sample papers. FWCI and percentile shares exclude missing values.",
                rankings(c, key),
                c.coverage(c.data[key]),
            )
        )
    return panels + law_panels(c)
