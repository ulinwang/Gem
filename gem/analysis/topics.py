"""Corpus-level semantic clusters and independently clustered time slices."""

from __future__ import annotations

from collections import Counter, defaultdict
from inspect import signature
from math import sqrt
import re

import numpy as np
from scipy.special import xlogy
from sklearn.cluster import HDBSCAN, MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, ENGLISH_STOP_WORDS, TfidfTransformer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize

from .common import evidence, panel, ratio, title, year
from .graphs import projection

_NOISE = -1
_WORD = re.compile(r"[\u3400-\u9fff]+|[a-zA-Z\u00c0-\u02af][\w-]{1,39}")


def text_features(c):
    standard = ENGLISH_STOP_WORDS | {
        "results",
        "research",
        "based",
        "study",
        "paper",
        "method",
        "using",
        "proposed",
        "studies",
        "data",
        "论文",
        "研究",
        "本文",
        "基于",
        "提出",
        "方法",
    }
    stop = set(t.casefold().strip() for t in c.options.get("stopwords") or []) | standard
    synonyms = {
        k.casefold().strip(): v.casefold().strip() for k, v in (c.options.get("synonyms") or {}).items()
    }

    def terms(w):
        doc = " ".join((w.get("title") or "", w.get("abstract") or ""))[:12000].casefold()
        for token in _WORD.findall(doc):
            if "\u3400" <= token[0] <= "\u9fff":
                for j in range(len(token) - 1):
                    yield token[j : j + 2]
            else:
                yield token

    def extract(w):
        for t in terms(w):
            token = synonyms.get(t, t)
            if token and token not in stop:
                yield token

    # Avoid learning a vocabulary from arbitrary full-text content. Index terms
    # are analyzed separately from machine-supplied OpenAlex keywords.
    corpus = [" ".join(extract(w)) for w in c.works]
    if not any(corpus):
        return None, None
    vectorizer = CountVectorizer(max_features=12000, token_pattern=r"(?u)\b[\w-]+\b")
    matrix = vectorizer.fit_transform(corpus)
    return matrix, vectorizer.get_feature_names_out()


def _compress(matrix, dim, seed):
    n, p = matrix.shape
    if p <= dim:
        return matrix.toarray() if hasattr(matrix, "toarray") else matrix
    if n < 2:
        return np.ones((n, 1))
    svd = TruncatedSVD(n_components=min(n - 1, dim), random_state=seed, n_iter=4)
    return svd.fit_transform(matrix)


def vector_space(c, vectors, counts):
    """Return common space for cosine comparisons and space for clustering."""
    if vectors is not None:
        original = np.asarray(vectors, dtype=np.float32)
        if (
            original.ndim != 2
            or original.shape[0] != c.n
            or not original.shape[1]
            or not np.isfinite(original).all()
        ):
            raise ValueError(
                "An embedding is required for each work, with finite components of equal size"
            )
        if np.any(np.linalg.norm(original, axis=1) == 0):
            raise ValueError("Empty embedding")
        original = normalize(original)
    elif counts is not None:
        features = TfidfTransformer(sublinear_tf=True).fit_transform(counts)
        original = normalize(_compress(features, 48, c.seed))
    else:
        original = np.zeros((c.n, 1))
    # Structural context: encode shared cited works with tf-idf weights.
    latent = normalize(_compress(original, 48, c.seed))
    if len(c.ref_freq) and c.n > 2:
        columns = {
            k: i
            for i, k in enumerate([k for k, _ in c.ref_freq.most_common(4000)])
            if c.ref_freq[k] >= 2
        }
        if columns:
            from scipy.sparse import csr_matrix

            pairs = [
                (i, columns[k]) for i, row in enumerate(c.data["refs"]) for k in row if k in columns
            ]
            rr, cc = zip(*pairs)
            struct = csr_matrix((np.ones(len(pairs)), (rr, cc)), shape=(c.n, len(columns)))
            struct = TfidfTransformer().fit_transform(struct)
            latent = normalize(
                np.column_stack([latent, 0.35 * normalize(_compress(struct, 16, c.seed))])
            )
    if vectors is not None and c.n >= 50 and len(np.unique(latent, axis=0)) >= 6:
        from umap import UMAP

        options = (
            {"compatibility_layout": True}
            if "compatibility_layout" in signature(UMAP).parameters
            else {}
        )
        layout = UMAP(
            n_neighbors=min(20, c.n - 1),
            n_components=5,
            min_dist=0.03,
            random_state=c.seed,
            n_jobs=1,
            metric="cosine",
            init="random",
            n_epochs=150,
            force_approximation_algorithm=c.n > 1500,
            **options,
        ).fit_transform(latent)
        name = "Embeddings · UMAP"
    else:
        layout = latent
        name = "Embeddings · SVD" if vectors is not None else "TF-IDF · SVD"
    return original, latent, layout, name


def cluster(x, seed):
    """Keep HDBSCAN noise, or fall back to partitioning if no partition exists."""
    n = len(x)
    if n < 4 or np.allclose(x, x[0]):
        return np.zeros(n, dtype=int), "single"
    if n >= 10:
        labels = HDBSCAN(
            min_cluster_size=max(3, round(sqrt(n) / 2)),
            min_samples=3,
            algorithm="kd_tree",
            n_jobs=1,
            copy=True,
        ).fit_predict(x)
        if len(set(labels) - {_NOISE}) >= 2 and len(set(labels)) <= 65:
            return labels, "HDBSCAN"
    k = min(32, max(2, round(sqrt(n / 2))), len(np.unique(x, axis=0)))
    labels = MiniBatchKMeans(n_clusters=k, n_init=3, random_state=seed, batch_size=512).fit_predict(x)
    return labels, "MiniBatchKMeans"


def scoring(counts, terms, n_clusters):
    """Return a class label function. c-TF-IDF on counts, LLR/MI on documents."""
    if counts is None:
        return lambda idx: ("", "", "")
    total = np.asarray(counts.sum(axis=0)).ravel()
    n = counts.shape[0]
    all_hits = np.asarray((counts > 0).sum(axis=0)).ravel()
    avg = float(total.sum()) / max(1, n_clusters)

    def keywords(idx):
        part = counts[idx]
        freq = np.asarray(part.sum(axis=0)).ravel()
        if not freq.any():
            return "", "", ""
        weight = freq * np.log1p(avg / total) / freq.sum()
        hits = np.asarray((part > 0).sum(axis=0)).ravel()
        # Mutual information and the likelihood-ratio statistic use the
        # four cells of term presence × cluster membership. Keep enrichments.
        mi = np.zeros_like(freq, dtype=float)
        for observed, group, population in [
            (hits, len(idx), all_hits),
            (len(idx) - hits, len(idx), n - all_hits),
            (all_hits - hits, n - len(idx), all_hits),
            (n - len(idx) - all_hits + hits, n - len(idx), n - all_hits),
        ]:
            expected = group * population / n
            mi += (
                xlogy(observed, np.divide(observed, expected, out=np.ones_like(mi), where=expected > 0))
                / n
            )
        llr = np.where(hits * n > all_hits * len(idx), 2 * n * mi, 0)
        pmi = np.log2(np.maximum(1, hits * n / np.maximum(1, all_hits * len(idx))))

        def top(v):
            return " · ".join(terms[k] for k in np.argsort(-v, kind="stable")[:3] if v[k] > 1e-10)

        return top(weight), top(llr), top(pmi)

    return keywords


def _center(original, indices):
    centroid = np.asarray(original[indices].mean(axis=0))
    return centroid / max(np.linalg.norm(centroid), 1e-12)


def _group(labels, ids=None):
    indices = defaultdict(list)
    if ids is None:
        ids = range(len(labels))
    for i, lab in zip(ids, labels):
        indices[int(lab)].append(i)
    return dict(sorted(indices.items(), key=lambda it: (it[0] == _NOISE, -len(it[1]), it[0])))


def _name(c, words, indices):
    if words:
        return words
    known = Counter((c.works[i].get("primary_topic") or {}).get("display_name") for i in indices)
    known.pop(None, None)
    return known.most_common(1)[0][0] if known else title(c.works[indices[0]])[:48]


def conceptual_tree(c):
    nodes = {"root": dict(id="root", label=c.word("学科", "Domains"), value=c.n)}
    parent = {}
    for w in c.works:
        t = w.get("primary_topic") or {}
        prev = "root"
        for level, item in enumerate((t.get("domain"), t.get("field"), t.get("subfield"), t)):
            if not item or not item.get("display_name"):
                continue
            key = f"{level}/{item.get('id') or item['display_name']}"
            node = nodes.setdefault(key, dict(id=key, label=item["display_name"], value=0, ids=[]))
            node["value"] += 1
            if len(node["ids"]) < 50:
                node["ids"].append(w["id"])
            parent[key] = prev
            prev = key
    keep = set()
    for key in sorted((k for k in parent if k.startswith("3/")), key=lambda k: -nodes[k]["value"])[:24]:
        while key != "root":
            keep.add(key)
            key = parent[key]
    return panel(
        "tree",
        "学科概念树",
        "Subject hierarchy",
        "tree",
        "发文量前 24 个主主题及其上级分类，节点值含该分类的全部样本。",
        "Top 24 OpenAlex primary topics and ancestors. Parent counts include all their sample works.",
        nodes=[nodes[k] for k in nodes if k in keep or k == "root"],
        edges=[dict(source=parent[k], target=k, value=nodes[k]["value"]) for k in sorted(keep)],
    )


def _strategy(c, assignments):
    sizes = Counter(assignments.values())
    internal, external = Counter(), Counter()
    for w, refs in zip(c.works, c.data["refs"]):
        a = assignments.get(w["id"])
        if not a:
            continue
        for key in refs:
            b = assignments.get(key)
            if b and a == b:
                internal[a] += 1
            elif b:
                external[a] += 1
                external[b] += 1
    return [
        dict(
            label=a,
            value=n,
            x=ratio(external[a], n),
            y=ratio(internal[a], n * (n - 1)),
            ids=evidence(w for w, g in assignments.items() if g == a),
        )
        for a, n in sizes.items()
        if n >= 2 and external[a] + internal[a]
    ]


def _density(points):
    """Histogram in the displayed 2D layout. Empty cells stay on both axes."""
    bins = min(15, max(2, round(sqrt(len(points) / 2))))
    xy = np.array([[p["x"], p["y"]] for p in points])
    if len(points) < 2 or not np.any(np.ptp(xy, axis=0)):
        return []
    scaled = (xy - xy.min(axis=0)) / np.maximum(np.ptp(xy, axis=0), 1e-12)
    cells = defaultdict(list)
    for point, cell in zip(points, np.minimum((scaled * bins).astype(int), bins - 1)):
        cells[tuple(cell)].append(point["ids"][0])
    return [
        dict(label=str(x + 1), group=str(y + 1), value=len(cells[x, y]), ids=evidence(cells[x, y]))
        for y in range(bins)
        for x in range(bins)
    ]


def topics(c, vectors):
    counts, words = text_features(c)
    original, latent, layout, name = vector_space(c, vectors, counts)
    labels, method = cluster(layout, c.seed)
    if vectors is None and counts is None and not c.ref_freq:
        labels[:] = _NOISE
        method = "—"
    groups = _group(labels)
    score = scoring(counts, words, len(groups))
    valid = labels != _NOISE
    silhouette = None
    if 1 < len(set(labels[valid])) < int(valid.sum()):
        # Never let a uniform diagnostic subsample drop every minority class.
        base = np.flatnonzero(valid)
        if len(base) > 1500:
            anchors = [indices[0] for k, indices in groups.items() if k != _NOISE]
            rest = np.random.default_rng(c.seed).choice(
                np.setdiff1d(base, anchors), size=1500 - len(anchors), replace=False
            )
            base = np.concatenate([anchors, rest])
        silhouette = round(
            float(
                silhouette_score(
                    layout[base],
                    labels[base],
                    random_state=c.seed,
                )
            ),
            4,
        )
    assigned, profile = {}, []
    for idx, (k, indices) in enumerate(groups.items(), 1):
        tfidf, llr, mi = score(indices)
        topic = f"#{idx} " + _name(c, tfidf, indices)
        if k == _NOISE:
            topic = c.word("未归类", "Unassigned")
        center = _center(original, indices)
        order = np.argsort(-(original[indices] @ center), kind="stable")
        representatives = [c.works[indices[i]] for i in order[:50]]
        for i in indices:
            assigned[c.works[i]["id"]] = topic
        profile.append(
            dict(
                label=topic,
                value=len(indices),
                llr=llr,
                pmi=mi,
                ids=evidence(representatives),
                representative=title(representatives[0]),
                noise=k == _NOISE,
            )
        )
    if layout.shape[1] > 2 and "UMAP" not in name and c.n > 2:
        xy = _compress(layout, 2, c.seed)
    else:
        xy = layout[:, :2]
    if xy.shape[1] < 2:
        xy = np.column_stack([xy, np.zeros(c.n)])
    points = [
        dict(
            label=title(w),
            value=1,
            x=round(float(xy[i, 0]), 5),
            y=round(float(xy[i, 1]), 5),
            group=assigned[w["id"]],
            ids=[w["id"]],
            year=year(w) or None,
        )
        for i, w in enumerate(c.works)
    ]
    by_period = defaultdict(list)
    for w in c.works:
        if year(w):
            by_period[assigned[w["id"]], year(w)].append(w["id"])
    history = [
        dict(label=g, group=g, x=t, start=t, end=t, value=len(ids), ids=evidence(ids))
        for (g, t), ids in sorted(by_period.items())
    ]
    strategy = _strategy(
        c, {wid: g for wid, g in assigned.items() if g != c.word("未归类", "Unassigned")}
    )
    token_rows = []
    if counts is not None:
        doc_freq = np.asarray((counts > 0).sum(axis=0)).ravel()
        active_terms = np.argsort(-doc_freq, kind="stable")[:500]
        subset = counts[:, active_terms]
        vocabulary = [str(words[j]) for j in active_terms]
        c.data["terms"] = [
            tuple(vocabulary[j] for j in subset.indices[a:b])
            for a, b in zip(subset.indptr, subset.indptr[1:])
        ]
        c.identities["terms"] = {word: word for word in vocabulary}
        counts_csc = counts.tocsc()
        for j in active_terms[:100]:
            token_rows.append(
                dict(
                    label=str(words[j]),
                    value=int(doc_freq[j]),
                    ids=evidence(c.works[i] for i in counts_csc[:, j].nonzero()[0]),
                )
            )
    note = f" {name} · {method} · S {silhouette if silhouette is not None else '—'}"
    panels = [
        panel(
            "embedding",
            "语义主题空间",
            "Semantic atlas",
            "scatter",
            "每点一篇文献。坐标用于探索，颜色为聚类。共同引用提供辅助结构特征。" + note,
            "Each point is one work. Projected positions are exploratory. Clustering uses semantic and shared-reference features."
            + note,
            points,
            ratio(int(valid.sum()), c.n),
        ),
        panel(
            "clusters",
            "主题画像与代表文献",
            "Themes and representatives",
            "bar",
            "标题与摘要高权重词标注主题。代表论文按原始语义空间中与质心的余弦相似度排序。" + note,
            "Labels use distinctive title and abstract terms. Works nearest each semantic centroid appear first."
            + note,
            profile,
        ),
        panel(
            "density",
            "语义空间密度",
            "Semantic map density",
            "heatmap",
            "按二维投影的坐标范围等宽分箱，显示每格论文数。投影会改变原始密度。",
            "Equal-width grid counts in the displayed map. Projection can distort density.",
            _density(points),
        ),
        panel(
            "labels",
            "主题标签对照",
            "Cluster term comparison",
            "table",
            "并列类 TF-IDF、对数似然比及点互信息，后两项选取在该簇中过度出现的词。",
            "Class TF-IDF, likelihood ratio and pointwise mutual information for enriched terms.",
            profile,
        ),
        projection(c, "keywords", "标引关键词共现", "Indexed keyword network"),
        panel(
            "extracted",
            "题摘词 · 文献频率",
            "Title and abstract terms",
            "bar",
            "题名摘要自主抽词，每篇每词计一次。与 OpenAlex 模型标引词分列。",
            "Document frequency from titles and abstracts, separate from OpenAlex machine-assigned terms.",
            token_rows,
        ),
        panel(
            "strategy",
            "主题战略坐标",
            "Strategic theme map",
            "scatter",
            "X 为每篇跨主题入出引文数，Y 为簇内有向引文密度。只计有样本内引用且至少含两篇的语义簇。",
            "X is cross-group citation degree per work. Y is internal directed density. Linked clusters of ≥2 works only.",
            strategy,
        ),
        panel(
            "ridge",
            "主题发文脉络",
            "Thematic publication history",
            "ridge",
            "按全样本语义簇追踪逐年发文，不跨年重分配论文。",
            "Yearly counts within globally fitted semantic clusters.",
            history,
        ),
        conceptual_tree(c),
    ]
    return panels, assigned, len(set(labels) - {_NOISE}), lineage(c, original, latent, score)


def lineage(c, original, latent, score):
    """Compare independently fitted groups in the same original embedding space."""
    similarity = c.options.get("similarity", 0.8)
    levels = defaultdict(list)
    nodes, edges, centroids, labels = {}, [], {}, {}
    for t, indices in sorted(c.periods.items()):
        if not t:
            continue
        local, method = cluster(latent[indices], c.seed)
        for j, (k, group) in enumerate(_group(local, indices).items(), 1):
            if k == _NOISE:
                continue
            key = f"{t}.{j}"
            levels[t].append(key)
            # A sparse naming pass keeps per-period terms tied to this corpus.
            name = _name(c, score(group)[0], group)
            docs = c.docs(group)
            labels[key] = name
            nodes[key] = dict(
                id=key,
                year=t,
                label=f"{key} · {name}",
                value=len(group),
                ids=evidence(docs),
                group=str(t),
                algorithm=method,
            )
            centroids[key] = _center(original, group)
    predecessors, successors = defaultdict(list), defaultdict(list)
    for t in sorted(levels):
        for src in levels[t]:
            for dst in levels.get(t + c.width, []):
                sim = round(float(np.clip(centroids[src] @ centroids[dst], -1, 1)), 6)
                if sim > 0 and sim >= similarity:
                    predecessors[dst].append(sim)
                    successors[src].append(sim)
                    edges.append(
                        dict(
                            source=src,
                            target=dst,
                            value=sim,
                            ids=evidence(nodes[src]["ids"][:25] + nodes[dst]["ids"][:25]),
                        )
                    )
    rows = []
    for key, node in nodes.items():
        t = node["year"]
        prev, nxt = len(levels.get(t - c.width, [])), len(levels.get(t + c.width, []))
        incoming, outgoing = predecessors[key], successors[key]
        status = []
        if prev and not incoming:
            status.append(c.word("新生", "Emergence"))
        if nxt and not outgoing:
            status.append(c.word("消退", "End"))
        if len(incoming) > 1:
            status.append(c.word("合并", "Merge"))
        if len(outgoing) > 1:
            status.append(c.word("分裂", "Split"))
        rows.append(
            dict(
                label=labels[key],
                start=t,
                end=t + c.width - 1,
                x=t,
                group=str(t),
                value=node["value"],
                status=" / ".join(status)
                or ("—" if not (incoming or outgoing) else c.word("延续", "Continues")),
                absorption=ratio(len(incoming), prev),
                contribution=ratio(len(outgoing), nxt),
                sensitivity=round(1 - sum(incoming) / len(incoming), 6) if incoming else None,
                outgoing_distance=round(1 - sum(outgoing) / len(outgoing), 6) if outgoing else None,
                ids=node["ids"],
            )
        )
    # The alluvial view must only connect consecutive time slices. Keep
    # isolated topics in the timeline and table even when there are no links.
    linked = {k for e in edges for k in (e["source"], e["target"])}
    coverage = ratio(sum(n["value"] for n in nodes.values()), c.n)
    return [
        panel(
            "evolution_flow",
            "主题演化与前序溯源",
            "Thematic lineages",
            "sankey",
            f"每 {c.width} 年独立聚类。只连接相邻期同空间质心余弦 ≥ {similarity} 的主题，带宽为相似度。孤立主题见分期表。",
            f"Independent {c.width}-year clusters. Bands show adjacent centroid cosine ≥ {similarity}, not counts. See table for isolates.",
            nodes=[n for k, n in nodes.items() if k in linked],
            edges=edges,
            directed=True,
            coverage=coverage,
        ),
        panel(
            "lineage",
            "分化合并与吸收贡献",
            "Splits, mergers and absorption",
            "table",
            "吸收率和贡献率分别为已连接的前期和后期主题占同期主题的比率。敏感性与后向差异为对应平均余弦距离。边界无值。",
            "Shares of all previous and following clusters connected to each theme. Sensitivity and outgoing distance are mean cosine distances. Undefined at boundaries.",
            rows,
            coverage,
        ),
        panel(
            "periods",
            "分期主题时间轴",
            "Time-sliced topics",
            "timezone",
            "含未通过相似性阈值的独立主题，点大小为当期文献量。",
            "All time-slice clusters, including isolates. Sizes are paper counts.",
            rows,
            coverage,
        ),
    ]
