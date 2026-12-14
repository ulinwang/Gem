"""Conservative five-year disruption and local structural variation metrics."""

from collections import Counter, defaultdict
from datetime import date
from itertools import chain, combinations

import igraph as ig
import numpy as np

from .common import panel, rank, ratio, title, year
from .graphs import community


def disruption(c):
    incoming = defaultdict(lambda: defaultdict(set))
    for w, refs in zip(c.works, c.data["refs"]):
        for key in refs:
            if c.ref_freq[key] > 1 or key in c.by_id:
                incoming[key][year(w)].add(w["id"])
    rows = []
    last_year = date.today().year - 1
    for w, refs in zip(c.works, c.data["refs"]):
        start = year(w) + 1
        if start < 2012 or start + 4 > last_year or not refs or len(refs) >= 5000:
            continue
        citing = {}
        for target in (w["id"], *refs):
            work = c.lookup(target)
            if work.get("counts_by_year") is None:
                break
            counts = {r["year"]: r["cited_by_count"] for r in work["counts_by_year"]}
            obs = incoming.get(target, {})
            if any(len(obs.get(t, ())) != counts.get(t, 0) for t in range(start, start + 5)):
                break
            citing[target] = set(chain.from_iterable(obs.get(t, ()) for t in range(start, start + 5)))
        else:
            focal = citing.pop(w["id"])
            others = set().union(*citing.values())
            f, b, r = len(focal - others), len(focal & others), len(others - focal)
            if f + b + r:
                rows.append(
                    dict(
                        label=title(w),
                        value=ratio(f - b, f + b + r),
                        nf=f,
                        nb=b,
                        nr=r,
                        start=start,
                        end=start + 4,
                        ids=[w["id"]],
                    )
                )
    return panel(
        "disruption",
        "颠覆性指数 · 完整五年窗",
        "Disruption · verified five-year window",
        "table",
        "仅当发表后五个完整年份内焦点论文及全部已匹配参考文献的逐年被引数与样本逐一相符时计算。空表表示不可计算，可在突破专题扩展施引集。",
        "Requires a full five-year window with every annual count matching observed inbound links for the focal work and each reference. Empty means unavailable. Expand in the breakthrough study.",
        sorted(rows, key=lambda row: -row["value"])[:100],
        ratio(len(rows), c.n),
    )


def _distribution(graph):
    scores = np.array(graph.betweenness()) + 1e-12
    return scores / scores.sum()


def sva(c):
    """Fixed historical partition, adding each paper to the same baseline."""
    rows = []
    periods = sorted(t for t in c.periods if t)
    for t in periods[-20:]:
        previous = [i for s in periods if t - 5 * c.width <= s < t for i in c.periods[s]]
        if not previous:
            continue
        counts = Counter(chain.from_iterable(c.data["refs"][i] for i in previous))
        ids = {k: i for i, k in enumerate(rank(counts, 80))}
        if len(ids) < 4:
            continue

        def induced(i):
            return sorted(ids[k] for k in c.data["refs"][i] if k in ids)

        edges = set(pair for i in previous for pair in combinations(induced(i), 2))
        if not edges:
            continue
        baseline = ig.Graph(n=len(ids), edges=sorted(edges))
        partition = community(baseline, [1] * len(edges), c.seed)
        q0 = baseline.modularity(partition)
        d0 = _distribution(baseline)
        candidates = [(i, induced(i)) for i in c.periods[t]]
        for i, linked in sorted(candidates, key=lambda v: -len(v[1]))[:20]:
            if len(linked) < 2:
                continue
            added = sorted(set(combinations(linked, 2)) - edges)
            trial = baseline.copy()
            trial.add_edges(added)
            q1 = trial.modularity(partition)
            dist = _distribution(trial)
            cross = sum(partition[a] != partition[b] for a, b in added)
            w = c.works[i]
            rows.append(
                dict(
                    label=title(w),
                    value=cross,
                    added_links=len(added),
                    year=year(w),
                    baseline_q=round(q0, 6),
                    trial_q=round(q1, 6),
                    delta_q_pct=ratio(q0 - q1, q0, 100) if abs(q0) > 1e-10 else None,
                    betweenness_kl=round(float(d0 @ np.log(d0 / dist)), 6),
                    ids=[w["id"]],
                )
            )
    return panel(
        "sva",
        "结构变异 · 新增跨簇联系",
        "Structural variation · new cross-cluster links",
        "table",
        "局部 SVA。前五期高频前 80 参考文献的共被引图固定 Leiden 分区，逐篇试算新增跨簇边、模块度降幅及中介分布 KL。最近 20 期每期最多 20 篇，按入图引用数选文。",
        "Local SVA on the preceding five slices' 80 most cited references. Fixed Leiden communities, per-work new bridging links, modularity loss and betweenness KL. Up to 20 works by overlap per slice over the last 20 slices.",
        sorted(rows, key=lambda row: (-row["value"], -row["betweenness_kl"])),
        ratio(len(rows), c.n),
    )
