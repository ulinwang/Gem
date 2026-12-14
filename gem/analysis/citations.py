"""Citations within the sample and projections onto external cited works."""

from collections import Counter, defaultdict
from itertools import combinations
from math import log, sqrt

import networkx as nx

from .common import (
    EDGE_LIMIT,
    citation,
    evidence,
    field,
    panel,
    rank,
    ratio,
    selected_by_slice,
    source,
    title,
    where,
    who,
    year,
)
from .graphs import diagnostics, projection, prune
from .metrics import distribution


def _paper_node(c, key):
    w = c.by_id[key]
    return dict(
        id=key,
        label=title(w),
        value=c.local[key],
        citations=citation(w),
        year=year(w) or None,
        ids=[key],
    )


def _main_path(c, arcs):
    """Global SPC main path on the whole local graph after cycle contraction."""
    graph = nx.DiGraph()
    graph.add_edges_from(arcs)
    dag = nx.condensation(graph)
    order = list(nx.topological_sort(dag))
    incoming, outgoing = {}, {}
    for v in order:
        incoming[v] = sum(incoming[u] for u in dag.predecessors(v)) or 1
    for v in reversed(order):
        outgoing[v] = sum(outgoing[u] for u in dag.successors(v)) or 1
    for u, v in dag.edges:
        dag[u][v]["weight"] = incoming[u] * outgoing[v]
    path = nx.dag_longest_path(dag, weight="weight", topo_order=order) if order else []
    nodes, edges = [], []
    for j, v in enumerate(path):
        members = sorted(dag.nodes[v]["members"])
        w = c.by_id[members[0]]
        label = title(w) + (f" (+{len(members) - 1})" if len(members) > 1 else "")
        nodes.append(
            dict(
                id=str(v),
                label=label,
                value=sum(c.local[k] for k in members),
                year=year(w) or None,
                ids=evidence(members),
            )
        )
        if j:
            u = path[j - 1]
            val = dag[u][v]["weight"]
            edges.append(
                dict(
                    source=str(u),
                    target=str(v),
                    value=round(log(1 + val), 6),
                    paths=str(val),
                    ids=evidence(nodes[j - 1]["ids"] + members),
                )
            )
    return panel(
        "main_path",
        "引文主路径",
        "Citation main path",
        "graph",
        "样本内引文环缩为一个节点，按施引→被引计算源到汇路径数 SPC，取总 SPC 最大路径。边宽为 ln(1+SPC)。",
        "Global maximum-SPC path after contracting cycles, citing to cited. Thickness is ln(1+SPC).",
        nodes=nodes,
        edges=edges,
        directed=True,
        coverage=ratio(len(graph), c.n) or 0,
    )


def direct_and_coupling(c):
    counts = defaultdict(Counter)
    arcs = []
    degrees = Counter()
    for w, refs in zip(c.works, c.data["refs"]):
        wid = w["id"]
        for target in refs:
            if target in c.by_id:
                arcs.append((wid, target))
                degrees[wid] += 1
                degrees[target] += 1
    for w in c.works:
        wid = w["id"]
        if degrees[wid]:
            counts[c.period(year(w))][wid] = degrees[wid]
    selected = selected_by_slice(counts, c.options)
    keys = set(selected)
    visible = [
        dict(source=a, target=b, value=1, ids=[a, b]) for a, b in arcs if a in keys and b in keys
    ][:EDGE_LIMIT]
    direct = panel(
        "direct",
        "直接引文网络",
        "Direct citations",
        "graph",
        "施引论文指向被引论文。按分期样本内总度选点，节点值为样本内被引，最多 240 点、1,200 条边。",
        "Citing to cited. Slice selection by local total degree. Node size uses local incoming citations. Up to 240 nodes, 1,200 edges.",
        nodes=[_paper_node(c, k) for k in selected],
        edges=visible,
        directed=True,
        coverage=ratio(len(degrees), c.n) or 0,
    )
    candidates = defaultdict(Counter)
    ref_sets = {}
    for work, refs in zip(c.works, c.data["refs"]):
        if refs:
            candidates[c.period(year(work))][work["id"]] = len(refs)
            ref_sets[work["id"]] = refs
    chosen = selected_by_slice(candidates, c.options)
    selected_refs = {k: set(ref_sets[k]) for k in chosen}
    usage = Counter()
    if c.fractional:
        for refs in selected_refs.values():
            usage.update(refs)
    edges = []
    for a, b in combinations(chosen, 2):
        common = selected_refs[a] & selected_refs[b]
        if not common:
            continue
        value = len(common)
        if c.fractional:
            value = sum(2 / (usage[k] * (usage[k] - 1)) for k in sorted(common))
        if c.options.get("normalization") == "cosine":
            value /= sqrt(len(selected_refs[a]) * len(selected_refs[b]))
        edges.append(dict(source=a, target=b, value=round(value, 10), count=len(common), ids=[a, b]))
    edges = sorted(prune(edges, c.options.get("pruning")), key=lambda e: -e["value"])[:EDGE_LIMIT]
    nodes = [dict(_paper_node(c, k), value=len(selected_refs[k])) for k in chosen]
    stats = diagnostics(nodes, edges, c.seed)
    coupling = panel(
        "coupling",
        "文献耦合",
        "Bibliographic coupling",
        "graph",
        "按参考文献数分期选文，共享参考文献数为边权。分数计数按同引论文对均分，余弦模式再除以两篇参考数几何均值。",
        "Select by bibliography length. Edges count shared references or split their mass across pairs. Optional cosine scaling by reference lengths.",
        nodes=nodes,
        edges=edges,
        directed=False,
        coverage=c.coverage(c.data["refs"]),
        **stats,
    )
    return direct, _main_path(c, arcs), coupling


def self_citations(c):
    author = {k: set(a["id"] for a in who(w)) for k, w in c.by_id.items()}
    inst = {k: set(i["id"] for i in where(w)) for k, w in c.by_id.items()}
    result = defaultdict(Counter)
    studies = defaultdict(list)
    for idx, w in enumerate(c.works):
        key = w["id"]
        row = result[year(w)]
        for ref in c.data["refs"][idx]:
            row["all"] += 1
            for kind, actors, extract in (("authors", author, who), ("institutions", inst, where)):
                if not actors[key]:
                    continue
                other = c.lookup(ref)
                if not other:
                    continue
                participants = actors.get(ref)
                if participants is None:
                    participants = {a["id"] for a in extract(other)}
                if participants:
                    row[kind] += 1
                    if actors[key] & participants:
                        row["self_" + kind] += 1
                        studies[year(w)].append(key)
    rows = []
    for t, r in sorted(result.items()):
        if r["authors"] or r["institutions"]:
            rows.append(
                dict(
                    label=str(t or "—"),
                    value=r["self_authors"] if r["authors"] else None,
                    author_eligible=r["authors"],
                    author_pct=ratio(r["self_authors"], r["authors"], 100),
                    institution_self=r["self_institutions"] if r["institutions"] else None,
                    institution_eligible=r["institutions"],
                    institution_pct=ratio(r["self_institutions"], r["institutions"], 100),
                    independent_author_links=r["authors"] - r["self_authors"] if r["authors"] else None,
                    ids=evidence(studies[t]),
                )
            )
    return panel(
        "self_citations",
        "作者与机构自引",
        "Author and institution self-citation",
        "table",
        "施引与被引论文共享至少一个作者或机构 ID 的边。分母分别采用两端都有作者或机构信息的引文。",
        "Directed links sharing at least one identity, using corresponding links with metadata at both ends.",
        rows,
        ratio(sum(r["authors"] for r in result.values()), sum(r["all"] for r in result.values())) or 0,
    )


def cited_entities(c, kind, cn, en):
    labels, rows = {}, []
    covered = 0
    for refs in c.data["refs"]:
        row = {}
        for key in refs:
            w = c.lookup(key)
            if not w:
                continue
            actors = who(w) if kind == "author_cocitation" else [source(w)]
            covered += int(any(a.get("id") for a in actors))
            for a in actors:
                if a.get("id"):
                    row[a["id"]] = a.get("display_name") or a["id"]
        labels.update(row)
        rows.append(tuple(row))
    p = projection(
        c,
        kind,
        cn,
        en,
        rows,
        labels,
        description=(
            "同一施引论文的参考列表中共同出现的已解析被引实体，覆盖率按引文边计。",
            "Resolved cited entities in the same work's references. Coverage uses reference links.",
        ),
    )
    p["coverage"] = ratio(covered, sum(c.ref_freq.values())) or 0
    return p


def hybrids(c, cocitation):
    """Cited-reference × citing-term graph and dependencies between clusters."""
    partition = {node["id"]: node.get("group") for node in cocitation["nodes"]}
    terms = Counter()
    for row in c.data["keywords"]:
        terms.update(row)
    top_terms = set(rank(terms, 40))
    pairs, deps = Counter(), Counter()
    pair_ids, dep_ids = defaultdict(list), defaultdict(list)
    for i, work in enumerate(c.works):
        selected = {r for r in c.data["refs"][i] if r in partition}
        for ref in sorted(selected):
            for term in c.data["keywords"][i]:
                if term in top_terms:
                    pair = ref, term
                    pairs[pair] += 1
                    if len(pair_ids[pair]) < 50:
                        pair_ids[pair].append(work["id"])
        origin = partition.get(work["id"])
        if origin:
            for group in sorted(
                {partition[v] for v in selected if partition[v] and partition[v] != origin}
            ):
                deps[origin, group] += 1
                dep_ids[origin, group].append(work["id"])
    links = [
        dict(source=a, target=b, value=pairs[a, b], ids=pair_ids[a, b]) for a, b in rank(pairs, 500)
    ]
    ids = Counter()
    for edge in links:
        ids[edge["source"]] += edge["value"]
        ids[edge["target"]] += edge["value"]
    names = c.identities["keywords"]
    nodes = [
        dict(
            id=k,
            label=names.get(k) or title(c.lookup(k), k),
            value=ids[k],
            group=c.word("术语", "Term") if k in names else c.word("文献", "Work"),
            ids=evidence(
                w for edge in links if k in (edge["source"], edge["target"]) for w in edge["ids"]
            ),
        )
        for k in rank(ids)
    ]
    mixed = panel(
        "hybrid",
        "被引文献 × 施引词",
        "Cited works × citing terms",
        "graph",
        "入选被引文献与施引文献前 40 个高频标引词的二部图，边权为共现篇数，展示前 500 条边。",
        "Cited works and 40 frequent index terms on citing papers. Up to 500 links by joint occurrence.",
        nodes=nodes,
        edges=links,
    )
    nodes = [
        dict(id=k, label=f"#{k}", value=n)
        for k, n in Counter(v for v in partition.values() if v).items()
    ]
    links = [
        dict(source=a, target=b, value=deps[a, b], ids=evidence(dep_ids[a, b])) for a, b in rank(deps)
    ]
    inter = panel(
        "dependencies",
        "共被引聚类依赖",
        "Co-citation cluster dependence",
        "graph",
        "共被引图中的样本文献直接引用另一簇文献，按施引论文去重。仅当施引作品本身也属于入选网络时计算。",
        "Distinct sample papers in a co-citation group that cite another group. Both ends must belong to the graph.",
        nodes=nodes if links else [],
        edges=links,
        directed=True,
    )
    return mixed, inter


def cluster_timeline(c, cocite):
    """Use citing terms to explain clusters and count one paper per group/year."""
    partition = {n["id"]: n["group"] for n in cocite["nodes"] if n.get("group")}
    counts = Counter(partition.values())
    active = set(rank(counts, 20))
    seen = defaultdict(list)
    terms = defaultdict(Counter)
    all_terms = Counter()
    for i, refs in enumerate(c.data["refs"]):
        all_terms.update(c.data["keywords"][i])
        t = year(c.works[i])
        for k in sorted({partition[r] for r in refs if r in partition and partition[r] in active}):
            if t:
                seen[k, t].append(c.works[i]["id"])
            terms[k].update(c.data["keywords"][i])
    rows = []
    for k in rank(counts, 20):
        scores = {word: n * log(1 + c.n / all_terms[word]) for word, n in terms[k].items()}
        label = " · ".join(c.identities["keywords"][word] for word in rank(scores, 2))
        for t in c.years:
            if not seen[k, t]:
                continue
            rows.append(
                dict(
                    label=f"#{k} {label}".strip(),
                    group=k,
                    start=t,
                    end=t,
                    x=t,
                    value=len(seen[k, t]),
                    ids=evidence(seen[k, t]),
                )
            )
    return panel(
        "citation_timeline",
        "共被引簇时间线",
        "Co-citation timelines",
        "timeline",
        "按聚类规模取前 20 簇，以施引文献的高权重标引词命名。点大小为各年引用簇内文献的去重样本量。",
        "Top 20 co-citation groups labeled with TF-IDF on citing keywords. Count distinct citing works per group and year.",
        rows,
        ratio(len({wid for ids in seen.values() for wid in ids}), c.n),
    )


def citations(c):
    direct, path, coupling = direct_and_coupling(c)
    cocite = projection(
        c,
        "refs",
        "文献共被引",
        "Document co-citation",
        style="ring",
        description=(
            "同一论文引过的两篇参考文献按篇共现。年轮为样本内施引年份。",
            "Co-cited references by citing year.",
        ),
    )
    groups = [
        direct,
        cocite,
        cluster_timeline(c, cocite),
        coupling,
        cited_entities(c, "author_cocitation", "作者共被引", "Author co-citation"),
        cited_entities(c, "source_cocitation", "来源共被引", "Source co-citation"),
        path,
        *hybrids(c, cocite),
        self_citations(c),
    ]
    ranked = sorted((w for w in c.works if citation(w) is not None), key=lambda w: -citation(w))
    rows = [
        dict(
            label=title(w),
            value=citation(w),
            year=year(w) or None,
            local=c.local[w["id"]],
            fwci=w.get("fwci"),
            ids=[w["id"]],
        )
        for w in ranked[:100]
    ]
    groups.insert(
        1,
        panel(
            "highly_cited",
            "高被引论文",
            "Most cited works",
            "bar",
            "全库累计被引前 100，local 为样本内被引次数。",
            "Lifetime citations across OpenAlex. Local counts only citing papers within the sample. Top 100.",
            rows,
            ratio(len(ranked), c.n),
        ),
    )
    ages = Counter()
    holders = defaultdict(list)
    for w, refs in zip(c.works, c.data["refs"]):
        for key in refs:
            y = year(c.lookup(key))
            if y and y <= year(w):
                age = year(w) - y
                ages[age] += 1
                holders[age].append(w["id"])
    n = sum(ages.values())
    if n:
        mid = next(x for x in sorted(ages) if sum(v for a, v in ages.items() if a <= x) * 2 >= n)
        groups.append(
            panel(
                "age",
                "引文年龄分布",
                "Age of references",
                "line",
                f"可解析的施引年减去被引年，剔除负值。引用半衰期（下中位）为 {mid} 年。",
                f"Citing year minus cited year, nonnegative only. Citing half-life (lower median) {mid} years.",
                [dict(label=str(a), value=ages[a], ids=evidence(holders[a])) for a in sorted(ages)],
                ratio(n, sum(c.ref_freq.values())),
            )
        )
    return groups


def disciplines(c):
    labels = c.grouped(field)
    on, pairs, ids = Counter(), Counter(), defaultdict(list)
    journals, journal_groups = {}, {}
    jcount, jids = Counter(), defaultdict(list)
    for w, refs in zip(c.works, c.data["refs"]):
        f = field(w)
        if not f:
            continue
        for key in refs:
            other = c.lookup(key)
            g = field(other)
            if not g:
                continue
            on[f] += 1
            pairs[f, g] += 1
            if len(ids[f, g]) < 50:
                ids[f, g].append(w["id"])
            s, t = source(w), source(other)
            if not s.get("id") or not t.get("id"):
                continue
            a, b = "from_" + s["id"], "to_" + t["id"]
            for k, v, subject in [(a, s, f), (b, t, g)]:
                journals[k] = v.get("display_name") or v["id"]
                journal_groups.setdefault(k, Counter())[subject] += 1
            jcount[a, b] += 1
            if len(jids[a, b]) < 50:
                jids[a, b].append(w["id"])
    top = rank(jcount, 100)
    links = [dict(source=a, target=b, value=jcount[a, b], ids=jids[a, b]) for a, b in top]
    masses = Counter()
    for a, b in top:
        masses[a] += jcount[a, b]
        masses[b] += jcount[a, b]
    nodes = [
        dict(
            id=k,
            label=journals[k],
            value=masses[k],
            group=rank(journal_groups[k], 1)[0],
            ids=evidence(w for pair in top if k in pair for w in jids[pair]),
        )
        for k in rank(masses)
    ]
    matrix = [dict(label=b, group=a, value=pairs[a, b], ids=ids[a, b]) for a, b in rank(pairs)]
    total = sum(c.ref_freq.values())
    cross = [
        dict(label=k, value=ratio(on[k] - pairs[k, k], on[k], 100), links=on[k], ids=evidence(labels[k]))
        for k in rank(on)
    ]
    return [
        panel(
            "fields",
            "学科知识流矩阵",
            "Disciplinary flows",
            "heatmap",
            "行是施引学科，列是被引学科，依据主主题的学科统计可匹配的引文。覆盖率按引文边计算。",
            "Rows cite columns. Count resolved references by primary topic field. Coverage denominator is all references.",
            matrix,
            ratio(sum(pairs.values()), total) or 0,
        ),
        distribution(c, field, "field_counts", "学科分布", "Field composition"),
        distribution(c, lambda w: field(w, "subfield"), "subfields", "子学科分布", "Subfields"),
        panel(
            "cross",
            "跨学科引用率 (%)",
            "Cross-field citations (%)",
            "bar",
            "引用其他学科文献占本学科已匹配参考链接比例。",
            "Share of mapped references to a different field.",
            cross,
            ratio(sum(pairs.values()), total) or 0,
        ),
        panel(
            "dual",
            "期刊双图叠加",
            "Dual-map overlay",
            "dual",
            "OpenAlex 样本自建来源底图，左侧施引、右侧被引，来源按样本主导学科分组，显示前 100 条流。",
            "Sample-based source maps. Citing on left and cited on right, grouped by modal field. Top 100 flows.",
            nodes=nodes,
            edges=links,
            directed=True,
            coverage=ratio(sum(jcount.values()), total) or 0,
        ),
    ]
