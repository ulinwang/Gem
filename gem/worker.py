"""One writer per run. CPU-bound work is isolated from the HTTP process."""

from __future__ import annotations

import hashlib
import io
import json
import re
import traceback
from pathlib import Path
from urllib.parse import urlencode

import httpx

from . import storage as store
from .models import ModelClient, Settings, config
from .openalex import OpenAlex, Query, summary, work_view

STUDIES = {
    "funding",
    "teams",
    "diversity",
    "open",
    "publishing",
    "integrity",
    "ai",
    "sdg",
    "methods",
    "breakthrough",
}


def check_ox(params):
    try:
        response = httpx.post(
            "https://api.openalex.org/query", json={"oxurl": "works?" + urlencode(params)}, timeout=10
        )
        if response.status_code != 200:
            return {"valid": None}
        result = response.json()
        return {"valid": result.get("validation", {}).get("valid"), "oql": result.get("oql_oneline")}
    except (ValueError, httpx.HTTPError):
        return {"valid": None}


def normalize_terms(works, q):
    synonyms = {k.casefold(): v for k, v in q.synonyms.items()}
    stop = {s.casefold() for s in q.stopwords}
    if not stop and not synonyms:
        return
    for w in works:
        seen = {}
        for item in w.get("keywords") or []:
            raw = item.get("display_name") or ""
            word = synonyms.get(raw.casefold(), raw)
            if word.casefold() not in stop:
                seen[word.casefold()] = {**item, "display_name": word, "id": "term:" + word.casefold()}
        w["keywords"] = list(seen.values())


def snapshot(rid, q, api, progress, checkpoint):
    if q.example:
        return json.loads((Path(__file__).parent / "examples" / (q.example + ".json")).read_text())
    works, info = api.acquire(q, progress, checkpoint)
    if not works:
        raise RuntimeError("No eligible works")
    info["validation"] = check_ox(info["params"])
    progress("References · 参考文献", 25)
    refs, geo, ext = api.enrich_refs(works, q.reference_limit, progress, checkpoint)
    info["external"] = ext
    info["audit"] = []
    for w in [w for w in works if w["referenced_works"]][:5]:
        try:
            links = checkpoint(
                "ref-" + w["id"], lambda: api.get("works/" + w["id"] + "/references", {})
            )["references"]
        except RuntimeError:
            break
        if links:
            matched = sum(bool(x.get("work_id")) for x in links)
            info["audit"].append(
                dict(
                    label=w["title"],
                    value=round(100 * matched / len(links), 2),
                    matched=matched,
                    rows=len(links),
                    ids=[w["id"]],
                )
            )
    return {"works": works, "refs": refs, "geo": geo, "info": info}


def vectors(works, models, progress):
    if not models.s.embed.model:
        return None
    import numpy as np

    e = models.s.embed
    root = store.HOME / "vectors"
    root.mkdir(exist_ok=True)
    batches = []
    for start in range(0, len(works), 10):
        texts = [(w["title"] + " " + w.get("abstract", ""))[:3800] for w in works[start : start + 10]]
        h = hashlib.sha256(json.dumps([e.url, e.model, texts]).encode()).hexdigest()
        file = root / (h + ".npy")
        progress(f"Embeddings · {start + len(texts)}/{len(works)}", 32 + int(22 * start / len(works)))
        if not file.exists():
            arr = models.embed(texts)
            buf = io.BytesIO()
            np.save(buf, arr, allow_pickle=False)
            store.write(file, buf.getvalue())
        batches.append(np.load(file, allow_pickle=False))
    return np.concatenate(batches)


def run_job(rid):
    run = store.read(rid)
    q = Query.model_validate(run["query"])
    job = run["job"]
    stage = max(1, run["progress"] if job == "analysis" else 1)

    def progress(message, pct=None):
        nonlocal stage
        if pct is not None:
            stage = pct
        with store.db.begin() as conn:
            res = conn.execute(
                store.runs.update()
                .where(store.runs.c.id == rid, store.runs.c.state.in_(["queued", "running"]))
                .values(state="running", message=message, progress=stage)
            )
            if not res.rowcount:
                raise InterruptedError

    def checkpoint(key, fn):
        return store.cached(rid, "cache-" + key, fn)

    api = None
    try:
        progress("Preparing · 准备中")
        from .research import study, review, enrich

        cfg = Settings() if q.example else config()
        api = OpenAlex(cfg.openalex, ceiling=600 if job == "analysis" else 80)
        models = ModelClient(cfg, q.budget, run["tokens"], lambda used: store.update(rid, tokens=used))
        job_options = store.cached(rid, "job", lambda: {})

        def generate(system, user):
            # A retried run only pays again for the interrupted chapter.
            progress("Language model · " + cfg.chat.model)
            key = hashlib.sha256(
                json.dumps(
                    [cfg.chat.url, cfg.chat.model, job_options.get("nonce"), system, user]
                ).encode()
            ).hexdigest()
            return checkpoint("chat-" + key, lambda: models.chat(system, user))

        chat = generate if cfg.chat.model else None
        if job == "analysis":
            if q.refine and not q.search and chat:
                q.search = checkpoint("strategy", lambda: models.strategy(q.question))
                store.update(rid, query=q.model_dump_json())
            progress("OpenAlex · 检索", 10)
            data = store.cached(rid, "snapshot", lambda: snapshot(rid, q, api, progress, checkpoint))
            excluded = set(q.exclude)
            works = [w for w in data["works"] if w["id"] not in excluded]
            if not works:
                raise RuntimeError("No included works")
            store.update(rid, count=len(works))
            normalize_terms(works, q)
            progress("Vector space · 语义空间", 32)
            vec = vectors(works, models, progress)
            from .analysis import analyze

            progress("Networks · 构建网络", 56)
            options = {**q.model_dump(), "institution_geo": data["geo"]}
            fingerprint = hashlib.sha256((cfg.embed.url + " " + cfg.embed.model).encode()).hexdigest()[
                :20
            ]
            analysis = store.cached(
                rid,
                "computed-" + fingerprint,
                lambda: analyze(works, data["refs"], vec, options, progress),
            )
            if chat:
                from .analysis.labels import annotate

                annotate(analysis, works, chat, progress)
            progress("Evidence · 文献证据", 78)
            if not q.example and q.max_fulltext:
                evidence = checkpoint(
                    "evidence", lambda: enrich(works, q.max_fulltext, cfg.openalex, progress)
                )
                for w in works:
                    if w["id"] in evidence:
                        w["evidence"] = evidence[w["id"]]
            analysis["sections"]["quality"] = summary(works, data["info"], data["refs"])
            analysis["query"] = {
                **q.model_dump(),
                "sample_info": data["info"],
                "embedding_model": cfg.embed.model or "TF-IDF",
                "chat_model": cfg.chat.model,
            }
            store.save(rid, "analysis", analysis)
            store.save(rid, "works", works)
            store.save(rid, "list", [work_view(w) for w in works])
            store.save(rid, "refs", data["refs"])
            store.update(rid, ready=1)
        else:
            works = store.load(rid, "works")
            analysis = store.load(rid, "analysis")
        if job in STUDIES:
            progress("Study · " + job, 40)

            def fetch(endpoint, params):
                progress("OpenAlex · " + endpoint.split("/")[0])
                ident = hashlib.sha256(
                    json.dumps([endpoint, params], sort_keys=True).encode()
                ).hexdigest()
                return checkpoint("study-" + ident, lambda: api.get(endpoint, params))

            panels = study(
                job,
                works,
                store.load(rid, "refs"),
                analysis,
                q.model_dump(),
                None if q.example else fetch,
                chat,
                progress,
            )
            analysis["sections"][job] = panels
            progress("Saving · 正在保存", 95)
            store.save(rid, "analysis", analysis)
        else:
            progress("Review · 撰写综述", 88)
            lang = job_options.get("lang") or q.language
            title = job_options.get("chapter")
            text = review(works, analysis, q.question, lang, chat, progress, title)
            if title:
                current = store.versions(rid)[0]["markdown"]
                pattern = r"^## " + re.escape(title) + r"\s*\n.*?(?=^## |\Z)"
                text, n = re.subn(
                    pattern, lambda _: text.rstrip() + "\n\n", current, count=1, flags=re.M | re.S
                )
                if not n:
                    raise RuntimeError("Section title changed")
            progress("Saving · 正在保存", 98)
            store.report(rid, text, lang)
        store.update(rid, state="complete", progress=100, message="Done")
    except InterruptedError:
        if store.read(rid)["state"] == "cancelling":
            store.update(rid, state="cancelled", message="Cancelled")
        elif store.read(rid)["state"] == "stopping":
            store.update(rid, state="paused", message="Paused")
    except Exception as exc:
        # Keep model responses, prompt text, URLs and secrets out of errors and logs.
        error = (
            str(exc)[:300]
            if type(exc) is RuntimeError
            else f"{type(exc).__name__} · check parameters or resume"
        )
        if api and api.key:
            error = error.replace(api.key, "***")
        traceback.print_tb(exc.__traceback__, limit=6)
        store.update(rid, state="failed", message=error)
    finally:
        if api:
            store.update(rid, cost=str(round(float(run["cost"]) + api.spent, 6)))
            api.close()
