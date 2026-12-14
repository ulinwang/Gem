"""No API credentials or paid model calls are used in these tests."""

from copy import deepcopy
import json

import pytest

from gem.analysis.labels import annotate


def fixture(count=2):
    works, rows, assignments = [], [], {}
    for i in range(count):
        wid = f"W{i}"
        label = f"#{i + 1} · field"
        works.append(dict(id=wid, title=f"Sample article {i}", abstract="A" * 3000, other="PRIVATE"))
        rows.append(dict(label=label, value=1, ids=[wid], noise=False))
        assignments[wid] = label
    return dict(
        metrics={"topics": count},
        sections={"topics": [dict(id="clusters", rows=rows)]},
        assignments=assignments,
    ), works


def label(key):
    return dict(
        id=key,
        name_zh="文献计量",
        name_en="Bibliometrics",
        definition_zh="衡量学术文献的统计特征。",
        definition_en="Examines statistical characteristics of publications.",
    )


def test_bilingual_labels_are_bounded_evidence_linked_and_idempotent():
    analysis, works = fixture(24)
    analysis["sections"]["topics"][0]["rows"][0]["noise"] = True
    original = deepcopy(analysis)
    calls = []

    def chat(system, user):
        calls.append((system, user))
        clusters = json.loads(user)["clusters"]
        assert len(clusters) == 20
        assert clusters[0]["papers"][0]["title"] == "Sample article 1"
        assert len(clusters[0]["papers"][0]["abstract_excerpt"]) <= 220
        assert "PRIVATE" not in user
        return "```json\n" + json.dumps({"topics": [label("C2"), label("C1")]}) + "\n```"

    annotate(analysis, works, chat, lambda _: None)
    annotate(analysis, works, chat, lambda _: None)
    assert len(calls) == 1
    panel = analysis["sections"]["topics"].pop()
    assert panel["id"] == "ai_labels"
    assert panel["coverage"] == pytest.approx(2 / 24, abs=1e-6)
    assert panel["rows"][0]["label"] == "#2 · field"
    assert panel["rows"][0]["name_zh"] == "文献计量"
    assert panel["rows"][0]["ids"] == ["W1"]
    assert analysis == original


@pytest.mark.parametrize(
    "topics",
    [
        [label("C999")],
        [label("C1"), label("C1")],
        [dict(label("C1"), ids=["W9999"])],
        [dict(label("C1"), definition_en="https://example.org")],
        [dict(label("C1"), name_zh="English")],
        [dict(label("C1"), name_en=42)],
        [dict(label("C1"), definition_en="<script>bad</script>")],
        [{"id": "C1"}],
        None,
        [],
    ],
)
def test_malformed_or_empty_annotation_is_ignored(topics):
    analysis, works = fixture()
    original = deepcopy(analysis)
    annotate(analysis, works, lambda *_: json.dumps({"topics": topics}), lambda _: None)
    assert analysis == original


def test_failure_and_cancellation():
    analysis, works = fixture()
    original = deepcopy(analysis)
    progress = []

    def failed(*_):
        raise RuntimeError("PRIVATE provider body")

    def cancelled(*_):
        raise InterruptedError

    annotate(analysis, works, failed, progress.append)
    assert analysis == original
    assert "PRIVATE" not in str(progress)
    with pytest.raises(InterruptedError):
        annotate(analysis, works, cancelled, progress.append)
