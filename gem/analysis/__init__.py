"""Deterministic bibliometrics for one immutable sample."""

from threadpoolctl import threadpool_limits

from . import metrics
from .bursts import bursts
from .citations import citations, disciplines
from .common import Corpus
from .graphs import collaboration
from .innovation import disruption, sva
from .topics import topics


def analyze(works, refs=None, vectors=None, options=None, progress=lambda message: None):
    """Compute chart-ready panels. Never contacts remote services."""
    if not works:
        raise ValueError("At least one work is required")
    with threadpool_limits(limits=1):
        c = Corpus(works, refs or {}, options or {})
        if len(c.by_id) != c.n:
            raise ValueError("Duplicate work IDs in sample")
        summary = metrics.indicators(c)
        sections = {"metrics": metrics.panels(c)}
        progress("Co-authorship · 合作网络")
        sections["collaboration"] = collaboration(c)
        progress("Citation structure · 引文结构")
        sections["citations"] = citations(c)
        sections["disciplines"] = disciplines(c)
        progress("Semantic clustering · 语义聚类")
        thematic, assigned, n, evolution = topics(c, vectors)
        sections["topics"] = thematic
        summary["topics"] = n
        progress("Evolution & bursts · 演化与突现")
        sections["evolution"] = [*evolution, *bursts(c), sva(c), disruption(c)]
        return dict(sections=sections, metrics=summary, assignments=assigned)
