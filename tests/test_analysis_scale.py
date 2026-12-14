"""Opt-in, synthetic scale check. No network requests or model billing."""

import json
import os
import random
import sys
from time import monotonic

import numpy as np
import pytest

from gem.analysis import analyze


def generate(n):
    rng = random.Random(42)
    groups = 20
    labels = [" ".join(f"term{k}" for k in rng.sample(range(2000), 25)) for _ in range(groups)]
    works = []
    for i in range(n):
        group = i % groups
        authors = [(i * 7 + j) % 12000 for j in range(4)]
        sources = [f"W{v}" for v in rng.sample(range(i + 25000), 25)]
        works.append(
            dict(
                id=f"W{i}",
                title=f"Study of {labels[group]} {i}",
                abstract=" ".join(rng.choices(labels, k=5)),
                publication_year=2010 + i % 15,
                cited_by_count=i % 101,
                primary_topic={
                    "id": f"T{group}",
                    "display_name": labels[group][:16],
                    "field": {"display_name": f"Field {group % 5}"},
                },
                primary_location={"source": {"id": f"S{i % 800}", "type": "journal"}},
                keywords=[
                    {"id": f"K{v}", "display_name": f"Keyword {v}"} for v in rng.sample(range(800), 6)
                ],
                authorships=[
                    dict(
                        author={"id": f"A{a}", "display_name": f"Author {a}"},
                        institutions=[
                            dict(id=f"I{a % 700}", type="education", country_code=f"C{a % 90}")
                        ],
                    )
                    for a in authors
                ],
                referenced_works=sources,
            )
        )
    return works


@pytest.mark.skipif("GEM_SCALE" not in os.environ, reason="Set GEM_SCALE=10000 for the local scale test")
def test_scale():
    n = int(os.environ.get("GEM_SCALE", "10000"))
    sample = generate(n)
    vectors = None
    if "GEM_VECTORS" in os.environ:
        vectors = (
            np.random.default_rng(42).normal(size=(n, int(os.environ["GEM_VECTORS"]))).astype(np.float32)
        )
    start = monotonic()
    result = analyze(
        sample, {}, vectors, {}, lambda msg: print(msg, round(monotonic() - start, 2), flush=True)
    )
    assert result["metrics"]["total"] == n
    assert len(result["assignments"]) == n
    print("Analysis seconds", round(monotonic() - start, 2))
    print("Result JSON bytes", len(json.dumps(result, allow_nan=False).encode()))
    if sys.platform in ("darwin", "linux"):
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print("Peak RSS MiB", round(peak / (1024**2 if sys.platform == "darwin" else 1024)))
