import json
from copy import deepcopy
from datetime import date

import numpy as np
import pytest

from gem.analysis import analyze
from gem.analysis.bursts import intervals
from gem.analysis.common import Corpus, select
from gem.analysis.graphs import projection, prune
from gem.analysis.innovation import disruption, sva
from gem.analysis.metrics import hg, laws
from gem.analysis.topics import lineage


def work(key, year, refs=(), authors=(), count=None):
    return dict(
        id=key,
        title="Evidence from " + key,
        publication_year=year,
        cited_by_count=count,
        primary_location={"source": {"id": "S" + key, "type": "journal"}},
        authorships=[
            dict(
                author={"id": a, "display_name": "Smith"},
                institutions=[{"id": "I" + a}, {"id": "I0"}, {"id": "I0"}],
                countries=["FR", "FR"],
            )
            for a in authors
        ],
        referenced_works=refs,
    )


@pytest.fixture
def sample():
    first = work("W1", 2018, ["WX", "WY", "WX", "W1"], ["A1", "A2", "A2"], 10)
    first.update(fwci=1.5, citation_normalized_percentile=dict(is_in_top_10_percent=True))
    second = work("W2", 2019, ["W1", "WX", "WY"], ["A2", "A3"], 1)
    second.update(fwci=0.0, citation_normalized_percentile=dict(is_in_top_10_percent=False))
    third = work("W3", 2020, ["W1", "W2"], ["A1", "A2", "A3"])
    return [first, second, third]


def get(result, key):
    return next(p for panels in result["sections"].values() for p in panels if p["id"] == key)


def test_corpus_relationships_and_evidence(sample):
    original = deepcopy(sample)
    result = analyze(sample)
    assert sample == original
    json.dumps(result, allow_nan=False)
    metrics = result["metrics"]
    assert (metrics["total"], metrics["authors"], metrics["institutions"]) == (3, 3, 4)
    assert metrics["citations"] == 11 and metrics["local_citations"] == 3
    assert metrics["fwci"] == 0.75 and metrics["top_10_pct"] == 50
    assert metrics["top_1_pct"] is None
    authors = get(result, "authors")
    assert len(authors["nodes"]) == 3
    assert sum(e["value"] for e in authors["edges"]) == 5
    assert all(e["source"] != e["target"] for e in authors["edges"])
    assert get(result, "countries")["edges"] == []
    refs = get(result, "refs")
    pair = next(e for e in refs["edges"] if {e["source"], e["target"]} == {"WX", "WY"})
    assert pair["value"] == 2 and pair["ids"] == ["W1", "W2"]
    coupling = get(result, "coupling")
    assert {tuple(sorted(e["ids"])): e["count"] for e in coupling["edges"]} == {
        ("W1", "W2"): 2,
        ("W2", "W3"): 1,
    }
    assert len(get(result, "main_path")["edges"]) == 2
    assert [e["ids"] for e in get(result, "direct")["edges"]] == [
        ["W2", "W1"],
        ["W3", "W1"],
        ["W3", "W2"],
    ]
    assert all(row["author_pct"] == 100 for row in get(result, "self_citations")["rows"])
    for panels in result["sections"].values():
        for p in panels:
            assert 0 <= p.get("coverage", 0) <= 1
            nodes = {n["id"] for n in p.get("nodes", [])}
            for edge in p.get("edges", []):
                assert edge["source"] in nodes and edge["target"] in nodes
            for obj in p.get("nodes", []) + p.get("edges", []) + p.get("rows", []):
                assert set(obj.get("ids", [])) <= {"W1", "W2", "W3"}


def test_fractional_weights_and_pruning(sample):
    links = projection(Corpus(sample, {}, dict(counting="fractional")), "authors", "作者", "Authors")
    assert sum(e["value"] for e in links["edges"]) == pytest.approx(3)
    graph = [
        dict(source="a", target="b", value=1),
        dict(source="b", target="c", value=1),
        dict(source="a", target="c", value=1),
    ]
    assert len(prune(graph, "pathfinder")) == 3
    assert len(prune(graph, "mst")) == 2
    graph[-1]["value"] = 0.5
    assert len(prune(graph, "pathfinder")) == 2
    assert len(prune(graph, "none")) == 3


def test_selection_and_classics(sample):
    scores = {"a": 3, "b": 1, "c": 1}
    assert select(scores, dict(selection="top_percent", threshold=25)) == ["a"]
    assert select(scores, dict(selection="g_index", threshold=1)) == ["a", "b"]
    assert select(scores, dict(selection="top_n", threshold=2)) == ["a", "b"]
    assert hg([9, 0, 0]) == (1, 3)
    assert hg([]) == (None, None)
    assert hg([0, 0]) == (0, 0)
    summary, _, zones, _, price, _, _ = laws(Corpus(sample, {}, {}), range(3))
    assert set(zones.values()) == {1, 2, 3}
    assert price[0] == "A2" and summary["price_authors"] == 2


def test_bursts_without_pseudocounts():
    assert intervals([0, 0], [1, 2]) == []
    assert intervals([2, 2, 2], [10, 10, 10]) == []
    bursts = intervals([0, 0, 70, 70, 0, 0], [100] * 6)
    assert len(bursts) == 1 and bursts[0][:2] == (2, 3) and bursts[0][2] > 0


def test_temporal_edges_no_crossing_gaps():
    works = [work("W" + str(i), t) for i, t in enumerate([2016, 2017, 2019, 2020])]
    c = Corpus(works, {}, dict(similarity=0.9))
    m = np.array([[1.0, 0.0], [1.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    flow, summary, _ = lineage(c, m, m, lambda _: ("x", "", ""))
    assert [(e["source"], e["target"]) for e in flow["edges"]] == [("2016.1", "2017.1")]
    assert summary["rows"][0]["absorption"] is None
    assert summary["rows"][1]["contribution"] is None
    assert summary["rows"][2]["contribution"] == 0
    assert summary["rows"][-1]["contribution"] is None


def test_sva_and_disruption_windows():
    old = [work("W1", 2014, ["WR", "WT"]), work("W2", 2014, ["WX", "WY"])]
    bridge = work("W3", 2015, ["WT", "WX"])
    result = sva(Corpus([*old, bridge], {}, {}))["rows"][0]
    assert result["value"] == 1 and result["delta_q_pct"] > 0 and result["betweenness_kl"] > 0
    focus = work("W1", 2013, ["WR"])
    focus["counts_by_year"] = [dict(year=2014, cited_by_count=3)]
    citing = [
        work("W2", 2014, ["W1"]),
        work("W3", 2014, ["WR", "W1"]),
        work("W4", 2014, ["WR"]),
        work("W5", 2014, ["W1"]),
    ]
    refs = {"WR": {"id": "WR", "counts_by_year": [dict(year=2014, cited_by_count=2)]}}
    assert disruption(Corpus([focus, *citing], refs, {}))["rows"][0]["value"] == 0.25
    assert disruption(Corpus([focus, *citing[:-1]], refs, {}))["rows"] == []
    assert disruption(Corpus([focus, *citing], {}, {}))["rows"] == []
    focus["publication_year"] = date.today().year - 1
    assert disruption(Corpus([focus, *citing], refs, {}))["rows"] == []


def test_missing_empty_and_invalid():
    r = analyze([{"id": "W1"}])
    assert r["metrics"]["citations"] is None and r["metrics"]["fwci"] is None
    assert get(r, "refs")["coverage"] == 0
    json.dumps(r, allow_nan=False)
    with pytest.raises(ValueError, match="least one"):
        analyze([])
    with pytest.raises(ValueError, match="Duplicate"):
        analyze([{"id": "X"}, {"id": "X"}])
    with pytest.raises(ValueError, match="finite"):
        analyze([{"id": "X"}], vectors=[[1, float("nan")]])


def test_model_vectors_deterministic_noise_and_coverage():
    rng = np.random.default_rng(40)
    sample = [work(f"W{i}", 2020 + i % 2) for i in range(30)]
    x = np.repeat([[1.0, 0.0], [0.0, 1.0]], 15, axis=0) + rng.normal(0, 0.01, (30, 2))
    result = analyze(sample, vectors=x)
    assert result["metrics"]["topics"] >= 2
    assert sum(row["value"] for row in get(result, "clusters")["rows"]) == len(sample)
    assert result == analyze(sample, vectors=x)


def test_delayed_recognition_published_window():
    from gem.analysis.metrics import delayed_recognition

    paper = work("W0", 2018)
    paper["counts_by_year"] = [{"year": 2021, "cited_by_count": 6}]
    old = {**paper, "id": "Wold", "publication_year": 2010}
    panel = delayed_recognition(Corpus([paper, old], {}, {}))
    assert panel["coverage"] == 0.5
    assert panel["rows"][0]["value"] == 6
    assert panel["rows"][0]["years_to_peak"] == 3


def test_title_terms_distinct_from_model_keywords():
    sample = [
        {
            "id": "W1",
            "title": "图书情报 文献计量",
            "keywords": [{"id": "K7", "display_name": "Biology"}],
        },
        {"id": "W2", "title": "Graph embeddings", "keywords": [{"id": "K7", "display_name": "Biology"}]},
    ]
    r = analyze(sample, options={"stopwords": ["情报"], "synonyms": {"graph": "network"}})
    words = {row["label"] for row in get(r, "extracted")["rows"]}
    assert "图书" in words and "情报" not in words and "network" in words and "Biology" not in words
    assert get(r, "keywords")["nodes"][0]["value"] == 2
    assert sum(row["value"] for row in get(r, "density")["rows"]) == 2
