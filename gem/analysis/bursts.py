"""Two-state Kleinberg automaton for a batched document stream."""

from collections import Counter, defaultdict
from math import log

from .common import evidence, panel, ratio, title, year


def intervals(hits, totals, scale=2, gamma=1):
    """Maximum-likelihood low/high paths, penalizing upward transitions.

    Binomial coefficients cancel when comparing states. Return unpenalized
    log-likelihood gains over the background for the selected intervals.
    """
    n = len(totals)
    if n < 2 or not 0 < sum(hits) < sum(totals):
        return []
    p = sum(hits) / sum(totals)
    q = min(1 - 1e-12, scale * p)
    gains = [r * log(q / p) + (d - r) * log((1 - q) / (1 - p)) for r, d in zip(hits, totals)]
    penalty = gamma * log(n)
    low, high = 0, -float("inf")
    back = []
    for gain in gains:
        back.append((int(high > low), int(high > low - penalty)))
        low, high = max(low, high), max(low - penalty, high) + gain
    state = int(high > low)
    states = [0] * (n + 1)
    for i in reversed(range(n)):
        states[i] = state
        state = back[i][state]
    start = 0
    events = []
    for i, active in enumerate(states):
        if active and not states[i - 1]:
            start = i
        elif not active and states[i - 1]:
            events.append((start, i - 1, round(sum(gains[start:i]), 5)))
    return events


def bursts(c):
    result = []
    periods = sorted(t for t in c.periods if t)
    totals = [len(c.periods[t]) for t in periods]
    for kind, cn, en in [
        ("keywords", "关键词突现", "Keyword bursts"),
        ("terms", "题摘词突现", "Title and abstract term bursts"),
        ("refs", "被引文献突现", "Citation bursts"),
        ("authors", "作者突现", "Author bursts"),
        ("institutions", "机构突现", "Institution bursts"),
    ]:
        if not c.data[kind]:
            continue
        freq = c.ref_freq if kind == "refs" else Counter(k for row in c.data[kind] for k in row)
        chosen = {key for key, n in freq.most_common(500) if n >= 2}
        obs = defaultdict(Counter)
        papers = defaultdict(list)
        for i, row in enumerate(c.data[kind]):
            work = c.works[i]
            t = c.period(year(work))
            if t:
                for key in row:
                    if key in chosen:
                        obs[key][t] += 1
                        papers[key].append(work)
        rows = []
        for key, bins in obs.items():
            count = [bins[t] for t in periods]
            for begin, end, strength in intervals(count, totals):
                first, last = periods[begin], periods[end] + c.width - 1
                label = c.identities[kind].get(key) or title(c.lookup(key), key)
                rows.append(
                    dict(
                        label=label,
                        value=strength,
                        start=first,
                        end=last,
                        entity=key,
                        hits=sum(count[begin : end + 1]),
                        ids=evidence(w for w in papers[key] if first <= year(w) <= last),
                    )
                )
        rows.sort(key=lambda row: (-row["value"], row["start"], row["entity"]))
        eligible = sum(bool(row) and bool(year(w)) for w, row in zip(c.works, c.data[kind]))
        result.append(
            panel(
                f"{kind}_bursts",
                cn,
                en,
                "burst",
                "Kleinberg 二状态二项模型（s=2，γ=1），按各期发文量校正。前 500 个高频实体中出现至少两次者，取强度前 50 段。",
                "Kleinberg two-state binomial model (s=2, γ=1). Exposure is works per slice. Top 50 bursts among 500 frequent entities occurring at least twice.",
                rows[:50],
                ratio(eligible, c.n),
            )
        )
    return result
