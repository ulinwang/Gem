"""Network-independent contract tests. Process workers use an isolated catalog."""

import csv
import io
import os
import tempfile
import time

import httpx
import pytest
from fastapi.testclient import TestClient

_workspace = tempfile.TemporaryDirectory()
os.environ["GEM_HOME"] = _workspace.name
os.environ["PYTHON_KEYRING_BACKEND"] = "keyring.backends.fail.Keyring"
from gem.api import app  # noqa: E402
from gem import api, storage, worker  # noqa: E402
from gem.openalex import Query, OpenAlex, clean, dedupe, quotas  # noqa: E402
from gem.models import Settings, persist, merge, config, public  # noqa: E402

H = {"X-Gem": "1"}
BASE = "/api/v1"


def wait(client, rid):
    for _ in range(600):
        r = client.get(f"{BASE}/runs/{rid}").json()
        if r["state"] not in {"queued", "running", "stopping", "cancelling"}:
            return r
        time.sleep(0.1)
    raise AssertionError("Worker timeout")


def test_projects_and_formats():
    with TestClient(app, headers=H) as client:
        assert client.get("/health").status_code == 200
        assert (
            client.post(BASE + "/runs", headers={"Origin": "https://example.org"}, json={}).status_code
            == 403
        )
        assert (
            client.post(BASE + "/runs", json={"question": "a", "start": 2023, "end": 2021}).status_code
            == 422
        )
        r = client.post(
            BASE + "/runs", json={"question": "数字化转型", "example": "digital", "similarity": 0.2}
        ).json()
        rid = r["id"]
        status = wait(client, rid)
        assert status["state"] == "complete", status
        assert "data: " in client.get(f"{BASE}/runs/{rid}/events").text
        works = client.get(BASE + "/works/" + rid).json()
        assert len(works) == 72
        charts = client.get(BASE + "/analyses/" + rid).json()
        assert len(charts["sections"]) >= 7 and charts["metrics"]["total"] == 72
        assert client.get(BASE + "/quality/" + rid).json()
        url = f"{BASE}/reports/{rid}"
        text = client.get(url).json()[0]["markdown"]
        assert "## " in text
        assert client.post(url, json={"markdown": "[W123]", "lang": "zh"}).status_code == 422
        assert client.post(url, json={"markdown": text + "\nNotes", "lang": "zh"}).status_code == 200
        for fmt, magic in [
            ("pdf", b"%PDF"),
            ("docx", b"PK"),
            ("bib", b"@"),
            ("ris", b"TY"),
            ("md", b"#"),
            ("csv", b"\xef\xbb\xbf"),
            ("parquet", b"PAR1"),
            ("json", b"{"),
        ]:
            data = client.get(url + "/export/" + fmt)
            assert data.status_code == 200 and data.content.startswith(magic), fmt
        client.post(f"{BASE}/runs/{rid}/review", json={"lang": "zh", "chapter": "摘要"})
        assert wait(client, rid)["state"] == "complete"
        versions = client.get(url).json()
        assert len(versions) == 3 and versions[0]["markdown"].count("## 摘要") == 1
        client.post(f"{BASE}/runs/{rid}/teams", json={})
        assert wait(client, rid)["state"] == "complete"
        assert client.get(BASE + "/analyses/" + rid).json()["sections"]["teams"]
        child = client.post(
            BASE + "/runs?previous=" + rid, json={**r["query"], "exclude": [works[0]["id"]]}
        ).json()
        assert child["project"] == rid and wait(client, child["id"])["count"] == 71
        for key in [rid, child["id"]]:
            assert client.delete(BASE + "/runs/" + key).status_code == 200


def test_names_and_sampling():
    a = clean(
        {
            "id": "https://openalex.org/W1",
            "abstract_inverted_index": {"a": [0, 2], "b": [1]},
            "referenced_works": ["W1", "W2", "W2"],
            "locations": [{"doi": "https://doi.org/10.xx/abc"}],
        }
    )
    assert a["abstract"] == "a b a" and a["referenced_works"] == ["W2"]
    assert list(dedupe([a, {"id": "W2", "doi": "10.xx/ABC"}, {"id": "W3", "is_pulled": True}])) == [a]
    assert quotas({2018: 5, 2019: 5}, 5) == {2018: 3, 2019: 2}
    assert (
        OpenAlex()
        .params(Query(question="x", seed_id="W1", expansion="cited"))["filter"]
        .endswith("cited_by:W1")
    )


def test_mock_models_and_recovery(monkeypatch):
    cfg = Settings(
        chat={"url": "http://localhost:8800/v1", "model": "test-chat", "key": "private-dummy-value"},
        embed={"url": "http://localhost:8800/v1", "model": "test-embed", "key": "private-dummy-value"},
    )
    persist(cfg)
    assert config().chat.key == cfg.chat.key
    assert cfg.chat.key not in (storage.HOME / "settings.json").read_text() + str(public(config()))
    other = Settings(chat={"url": "https://example.invalid/v1", "model": "test"})
    assert not merge(other, cfg).chat.key
    calls = []

    def send(url, json=None, **kwargs):
        import json as codec

        calls.append(url)
        if url.endswith("/embeddings"):
            body = {
                "data": [
                    {"index": i, "embedding": [1.0, i + 0.2, 1 / (1 + i)]}
                    for i in reversed(range(len(json["input"])))
                ]
            }
        else:
            data = codec.loads(json["messages"][1]["content"])
            value = {"topics": []}
            if "papers" in data:
                wid = data["papers"][0]["id"]
                value = {
                    "paragraphs": [
                        {
                            "text": "Researchers observed a change in information behaviour.",
                            "sources": [{"id": wid, "quote": "observed a change"}],
                        }
                    ]
                }
            body = {"choices": [{"message": {"content": codec.dumps(value)}}]}
        return httpx.Response(200, json={**body, "usage": {"total_tokens": 12}})

    monkeypatch.setattr(httpx, "post", send)
    try:
        rid = storage.create(Query(question="TEST", language="en", limit=12, max_fulltext=0))
        items = [
            dict(
                id="W" + str(i),
                title="Information retrieval " + str(i),
                publication_year=2018 + i % 3,
                abstract="Researchers observed a change in information behaviour.",
                referenced_works=[],
                authorships=[],
            )
            for i in range(12)
        ]
        storage.save(
            rid,
            "snapshot",
            dict(works=items, refs={}, geo={}, info=dict(population=12, retrieved=12, removed=0)),
        )
        storage.update(rid, state="stopping")
        worker.run_job(rid)
        assert storage.read(rid)["state"] == "paused"
        storage.update(rid, state="queued")
        worker.run_job(rid)
        assert storage.read(rid)["state"] == "complete", storage.read(rid)
        assert "observed a change" in storage.versions(rid)[0]["markdown"]
        assert sum(c.endswith("embeddings") for c in calls) == 2
        assert storage.read(rid)["tokens"] == 12 * len(calls)
        count = len(calls)
        storage.update(rid, state="queued")
        worker.run_job(rid)
        assert len(calls) == count
    finally:
        persist(Settings())


def test_missing_pages_and_limits(monkeypatch):
    c = OpenAlex()

    def get(endpoint, p):
        if "group_by" in p:
            return {"group_by": [{"key": "2020", "count": 4}]}
        return {"results": []}

    monkeypatch.setattr(c, "get", get)
    q = Query(question="topic")
    rid = storage.create(q)

    def checkpoint(key, fn):
        return storage.cached(rid, key, fn)

    with pytest.raises(RuntimeError, match="Incomplete"):
        c.acquire(q, lambda *_: None, checkpoint)
    monkeypatch.setattr(c, "get", lambda *args: {"results": [{"id": f"W{i}"} for i in range(4)]})
    rows, _ = c.acquire(q, lambda *_: None, checkpoint)
    assert len(rows) == 4
    c.close()


def test_offline_examples(monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("An offline example attempted to use credentials or the network")

    monkeypatch.setattr(worker, "config", offline)
    monkeypatch.setattr(OpenAlex, "get", offline)
    rid = storage.create(Query(question="Information retrieval", example="retrieval"))
    for job in ("analysis", "breakthrough", "review"):
        storage.update(rid, state="queued", job=job)
        worker.run_job(rid)
        assert storage.read(rid)["state"] == "complete", storage.read(rid)


def test_tabular_exports_have_full_metadata():
    import polars as pl

    rid = storage.create(Query(question="Metadata"))
    work = {
        "title": "=1+1",
        "abstract": "Full abstract. " * 100,
        "id": "W7",
        "evidence": [{"text": "not for redistribution"}],
        "referenced_works": ["W2", "W3"],
        "authorships": [
            {"author": {"display_name": str(i)}, "institutions": [{"display_name": "I" + str(i)}]}
            for i in range(20)
        ],
    }
    storage.save(rid, "works", [work])
    csv_row = next(csv.DictReader(io.StringIO(api.download(rid, "csv").body.decode("utf-8-sig"))))
    parquet_row = pl.read_parquet(io.BytesIO(api.download(rid, "parquet").body)).row(0, named=True)
    assert csv_row["title"] == "'=1+1" and parquet_row["title"] == "=1+1"
    for row in (csv_row, parquet_row):
        assert row["authors"].endswith("19") and row["institutions"].endswith("I19")
        assert row["abstract"] == work["abstract"] and row["references"] == "W2 | W3"
        assert str(row["evidence"]).lower() == "true"


def test_snapshot_reuse(monkeypatch):
    monkeypatch.setattr(api, "enqueue", storage.read)
    for params, change, reuse in [
        (dict(search="library", semantic=True), dict(question="other"), False),
        (dict(search=""), dict(refine=True), False),
        (dict(search="library"), dict(threshold=12), True),
    ]:
        q = Query(question="Library", **params)
        parent = storage.create(q)
        storage.save(parent, "snapshot", {})
        storage.update(parent, ready=1)
        child = api.start(q.model_copy(update=change), parent)
        assert (storage.folder(child["id"]) / "snapshot.json.gz").exists() is reuse


def test_broken_pool_can_retry(monkeypatch):
    class Broken:
        def submit(self, *args):
            raise api.BrokenProcessPool()

        def shutdown(self, **kwargs):
            pass

    rid = storage.create(Query(question="Worker"))
    monkeypatch.setitem(app.state._state, "pool", Broken())
    monkeypatch.setattr(api, "new_pool", Broken)
    assert api.enqueue(rid)["state"] == "failed"


def test_book_chapter_relationships_and_precision():
    from gem.openalex import summary, work_view
    from gem.research import study

    works = [
        clean(
            dict(
                id="W17",
                title="Chapter",
                type="book-chapter",
                publication_date_precision="year",
                alternate_titles=["章节"],
                parent_works=[
                    dict(id="https://openalex.org/W55", display_name="Book", link_type="subwork")
                ],
                child_works_count=0,
                referenced_works=["W1"],
            )
        )
    ]
    item = work_view(works[0], True)
    assert item["parents"] == ["Book (W55, subwork)"]
    assert item["references"] == ["W1"]
    assert item["alternate_titles"] == ["章节"]
    panels = summary(works, dict(population=1, retrieved=1, removed=0), {})
    assert next(p for p in panels if p["id"] == "date_precision")["rows"][0]["label"] == "year"
    results = study("publishing", works, {}, {}, {}, None, None, lambda *_: None)
    row = next(p for p in results if p["id"] == "parent_works")["rows"][0]
    assert row["parent"] == "W55" and row["relation"] == "subwork" and row["ids"] == ["W17"]
