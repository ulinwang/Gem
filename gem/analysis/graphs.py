"""Evidence-preserving one-mode projections, graph pruning and diagnostics."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import chain, groupby
from math import isfinite, sqrt
from random import Random
from threading import Lock

import igraph as ig
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.metrics import silhouette_score

from .common import EDGE_LIMIT, GRAPH_LIMIT, evidence, panel, ratio, selected_by_slice, title, year

_IGRAPH_LOCK = Lock()


def prune(edges, mode):
    """Maximum-strength spanning forest, or PFNet (r=∞, q=n−1).

    PFNet retains ties: a link is redundant only if *every* step on an
    alternative path is strictly stronger. An MST resolves ties sequentially.
    """
    if mode not in ("mst", "pathfinder"):
        return edges
    uf = nx.utils.UnionFind()
    kept = []
    for _, tier in groupby(sorted(edges, key=lambda e: -e["value"]), key=lambda e: e["value"]):
        chosen = []
        for edge in tier:
            a, b = edge["source"], edge["target"]
            if uf[a] != uf[b]:
                chosen.append(edge)
                if mode == "mst":
                    uf.union(a, b)
        for edge in chosen:
            uf.union(edge["source"], edge["target"])
        kept.extend(chosen)
    return kept


def community(graph, weights, seed):
    if not weights:
        return list(range(graph.vcount()))
    # igraph's RNG is process-wide. Avoid mixing two simultaneous analyses.
    with _IGRAPH_LOCK:
        ig.set_random_number_generator(Random(seed))
        try:
            return graph.community_leiden(
                objective_function="modularity", weights=weights, n_iterations=4
            ).membership
        finally:
            ig.set_random_number_generator(None)


def diagnostics(nodes, edges, seed):
    """All topology metrics here refer to the graph actually shown."""
    if not nodes or not edges:
        return dict(vertices=len(nodes), links=0, density=0, modularity=None, silhouette=None)
    ids = {n["id"]: i for i, n in enumerate(nodes)}
    pairs = [(ids[e["source"]], ids[e["target"]]) for e in edges]
    weights = [e["value"] for e in edges]
    graph = ig.Graph(n=len(nodes), edges=pairs)
    membership = community(graph, weights, seed)
    # Unit shortest paths for topology, relation strengths for PageRank / constraint.
    n = len(nodes)
    bet = graph.betweenness()
    closeness = graph.closeness()
    pagerank = graph.pagerank(weights=weights)
    constraint = graph.constraint(weights=weights)
    clustering = graph.transitivity_local_undirected(mode="zero")
    for i, node in enumerate(nodes):
        node.update(
            group=str(membership[i] + 1),
            degree=graph.degree(i),
            pagerank=round(pagerank[i], 7),
            degree_centrality=ratio(graph.degree(i), n - 1),
            betweenness=ratio(2 * bet[i], (n - 1) * (n - 2)),
            closeness=round(closeness[i], 5) if isfinite(closeness[i]) else None,
            clustering=round(clustering[i], 5),
            constraint=round(constraint[i], 5) if isfinite(constraint[i]) else None,
        )
    score = None
    if 1 < len(set(membership)) < n:
        mat = np.zeros((n, n))
        for (i, j), v in zip(pairs, weights):
            mat[i, j] = mat[j, i] = v
        score = round(float(silhouette_score(mat, membership, metric="cosine")), 5)
    return dict(
        vertices=n,
        links=len(edges),
        density=round(graph.density(), 5),
        modularity=round(graph.modularity(membership, weights=weights), 5),
        silhouette=score,
    )


def projection(c, kind, cn, en, rows=None, labels=None, style="graph", description=None):
    rows = rows if rows is not None else c.data[kind]
    labels = labels if labels is not None else c.identities[kind]
    counts = {}
    for t, indices in c.periods.items():
        counts[t] = Counter(chain.from_iterable(rows[i] for i in indices))
    selected = selected_by_slice(counts, c.options)
    del counts
    columns = {k: j for j, k in enumerate(selected)}
    support = defaultdict(list)
    years = defaultdict(Counter)
    volumes = Counter()
    indices, samples, factors = [], [], []
    for i, members in enumerate(rows):
        n = len(members)
        if n == 0:
            continue
        factor = sqrt(2 / (n * (n - 1))) if c.fractional and n > 1 else 1.0
        for key in members:
            if key not in columns:
                continue
            indices.append(columns[key])
            samples.append(i)
            factors.append(factor)
            support[key].append(i)
            y = year(c.works[i])
            if y:
                years[key][y] += 1
            volumes[key] += 1 / n if c.fractional else 1
    matrix = csr_matrix((factors, (samples, indices)), shape=(c.n, len(selected)), dtype=float)
    gram = (matrix.T @ matrix).toarray()
    weights = gram.diagonal().copy()
    edges = []
    for i, j in zip(*np.triu_indices(len(selected), 1)):
        weight = float(gram[i, j])
        if weight <= 0:
            continue
        if c.options.get("normalization") == "cosine":
            weight /= sqrt(weights[i] * weights[j])
        edges.append(dict(source=selected[i], target=selected[j], value=float(f"{weight:.9g}")))
    n_raw_edges = len(edges)
    edges = sorted(prune(edges, c.options.get("pruning")), key=lambda e: -e["value"])[:EDGE_LIMIT]
    memberships = {k: set(v) for k, v in support.items()}
    for edge in edges:
        both = memberships[edge["source"]] & memberships[edge["target"]]
        edge.update(count=len(both), ids=evidence(c.works[i] for i in sorted(both)[:50]))
    nodes = [
        dict(
            id=k,
            label=labels.get(k) or title(c.lookup(k), k),
            value=round(volumes[k], 6),
            year=min(years[k], default=None),
            years=dict(sorted(years[k].items())),
            papers=len(support[k]),
            ids=evidence(c.works[i] for i in support[k]),
        )
        for k in selected
    ]
    stats = diagnostics(nodes, edges, c.seed)
    crossed = c.options.get("pruning", "none")
    norm = c.options.get("normalization", "raw")
    sel = c.options.get("selection", "top_n")
    threshold = c.options.get("threshold", 50)
    zh, eng = description or ("一篇论文中的两实体共现一次。", "Co-occurrence within a work.")
    zh += " 每篇总边权为 1。" if c.fractional else " 每对全计数。"
    eng += " Unit total edge mass per work." if c.fractional else " Full pair counts."
    q = stats["modularity"] if stats["modularity"] is not None else "—"
    s = stats["silhouette"] if stats["silhouette"] is not None else "—"
    settings = f" {c.width}y · {sel} {threshold} · {norm} · {crossed} · Q {q} · S {s}"
    return panel(
        kind,
        cn,
        en,
        style,
        zh
        + f"按期选点后合并，最多 {GRAPH_LIMIT} 点。剪枝前 {n_raw_edges} 边，展示 {len(edges)} 边。"
        + settings,
        eng
        + f" Slice union ≤ {GRAPH_LIMIT} nodes. {n_raw_edges} edges before pruning, {len(edges)} displayed."
        + settings,
        nodes=nodes,
        edges=edges,
        coverage=c.coverage(rows),
        directed=False,
        **stats,
    )


def collaboration(c):
    authors = projection(c, "authors", "作者合作网络", "Co-authorship network")
    institutions = projection(c, "institutions", "机构合作网络", "Institutional collaboration")
    countries = projection(c, "countries", "跨国合作网络", "International collaboration", style="chord")
    sectors = projection(c, "sectors", "产学研协同", "Sector collaboration", style="chord")
    result = [authors, institutions, countries, sectors]
    for p in (authors, institutions):
        rows = sorted(p["nodes"], key=lambda n: -(n.get("betweenness") or 0))
        result.append(
            panel(
                p["id"] + "_centrality",
                "中心性与结构洞 · " + p["title"],
                "Brokerage · " + p["title_en"],
                "table",
                "在展示网络上计算无权最短路中介、接近、度中心性与加权 PageRank、Burt 限制度。群组由 Leiden 划分。",
                "On displayed graph. Unweighted shortest paths, weighted PageRank and Burt constraint. Leiden groups.",
                [{k: v for k, v in row.items() if k != "years"} for row in rows],
                p["coverage"],
            )
        )
    mapped = []
    for node in institutions["nodes"]:
        geo = c.geo.get(node["id"]) or {}
        if geo.get("latitude") is not None and geo.get("longitude") is not None:
            mapped.append(dict(node, x=geo["longitude"], y=geo["latitude"]))
    keys = {node["id"] for node in mapped}
    arcs = [edge for edge in institutions["edges"] if edge["source"] in keys and edge["target"] in keys]
    result.append(
        panel(
            "map",
            "机构合作地理分布",
            "Collaboration geography",
            "map",
            "仅含已解析经纬度的入选机构。经纬度来自机构所在地。",
            "Selected institutions with resolved coordinates.",
            mapped,
            ratio(len(mapped), len(institutions["nodes"])) or 0,
            nodes=mapped,
            edges=arcs,
        )
    )
    return result
