"""Same-origin local API. Run a single server per GEM_HOME."""

import asyncio
import io
import json
import multiprocessing
import re
import shutil
import signal
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import storage as st
from .models import Settings, ModelClient, config, public, persist, merge
from .openalex import Query, OpenAlex, EXAMPLES, work_view
from .worker import STUDIES, check_ox, run_job

BUSY = {"queued", "running", "stopping", "cancelling"}
lock = threading.Lock()


def worker_signals():
    # The parent handles terminal interrupts and requests a checkpoint on shutdown.
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def new_pool():
    return ProcessPoolExecutor(
        1, mp_context=multiprocessing.get_context("spawn"), initializer=worker_signals
    )


@asynccontextmanager
async def lifespan(app):
    with st.db.begin() as c:
        c.execute(
            st.runs.update()
            .where(st.runs.c.state.in_(BUSY))
            .values(state="paused", message="Session ended")
        )
    app.state.pool = new_pool()
    yield
    with st.db.begin() as c:
        c.execute(st.runs.update().where(st.runs.c.state.in_(BUSY)).values(state="stopping"))
    app.state.pool.shutdown(wait=True, cancel_futures=True)


app = FastAPI(title="Gem Research", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1200)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def local(request: Request, call_next):
    # Block cross-origin requests even from another local web app.
    origin = request.headers.get("origin")
    if request.url.path.startswith("/api/") and (
        (origin and origin != f"{request.url.scheme}://{request.headers['host']}")
        or request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
        or (request.method not in ("GET", "HEAD") and request.headers.get("x-gem") != "1")
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    error = exc.errors()[0]
    return JSONResponse({"detail": str(error["loc"][-1]) + " · " + error["msg"]}, 422)


@app.exception_handler(KeyError)
@app.exception_handler(FileNotFoundError)
async def missing(request, exc):
    return JSONResponse({"detail": "Not found"}, 404)


@app.exception_handler(RuntimeError)
async def problem(request, exc):
    return JSONResponse({"detail": str(exc)[:300]}, 400)


@app.get("/health")
def health():
    return {"status": "healthy", "version": "1.0.0"}


@app.get("/api/v1/settings")
def settings():
    return public(config())


@app.put("/api/v1/settings")
def preferences(s: Settings):
    with lock:
        values = merge(s, config())
        persist(values)
        return public(values)


@app.post("/api/v1/settings/test/{kind}")
def test_endpoint(kind: Literal["openalex", "chat", "embed"], s: Settings):
    s = merge(s, config())
    m = ModelClient(s, 10000)
    if kind == "openalex":
        api = OpenAlex(s.openalex)
        try:
            api.get("works", {"per_page": 1, "select": "id"})
        finally:
            api.close()
    elif kind == "chat":
        m.chat("Reply OK only.", "Test")
    else:
        return {"dimensions": len(m.embed(["research"])[0])}
    return {"ok": True}


@app.post("/api/v1/search/strategy")
def strategy(q: Query):
    return {"search": ModelClient(config(), 10000).strategy(q.question)}


@app.post("/api/v1/search")
def preview(q: Query):
    api = OpenAlex(config().openalex)
    try:
        info = api.preview(q)
        return {**info, "validation": check_ox(info["params"])}
    finally:
        api.close()


@app.get("/api/v1/projects")
def projects():
    return st.listing()


def enqueue(rid):
    def failed():
        st.update(rid, state="failed", message="Worker stopped. Resume to retry.")

    def done(f):
        if f.cancelled() or f.exception():
            failed()

    # The caller holds the queue lock. Recreate a crashed process on the next
    # submission, without silently rerunning a potentially billable task.
    try:
        try:
            future = app.state.pool.submit(run_job, rid)
        except BrokenProcessPool:
            app.state.pool.shutdown(wait=False, cancel_futures=True)
            app.state.pool = new_pool()
            future = app.state.pool.submit(run_job, rid)
        future.add_done_callback(done)
    except (OSError, RuntimeError):
        failed()
    return st.read(rid)


@app.post("/api/v1/runs")
def start(q: Query, previous: str = ""):
    if q.example:
        q = q.model_copy(
            update=dict(
                search='"' + EXAMPLES[q.example] + '"',
                start=2015,
                end=2025,
                sample="cited",
                limit=72,
                reference_limit=80,
                max_fulltext=0,
                refine=False,
            )
        )
    with lock:
        parent = st.read(previous) if previous else None
        rid = st.create(q, parent["project"] if parent else None)
        if parent and parent["ready"]:
            old = Query.model_validate(parent["query"])
            fields = [
                "example",
                "search",
                "start",
                "end",
                "sample",
                "corpus",
                "field",
                "types",
                "filters",
                "limit",
                "seed",
                "seed_id",
                "expansion",
                "semantic",
                "reference_limit",
            ]
            if (
                all(getattr(q, k) == getattr(old, k) for k in fields)
                and not (q.refine and not q.search)
                and ((q.search and not q.semantic) or q.question == old.question)
            ):
                shutil.copyfile(
                    st.folder(previous) / "snapshot.json.gz", st.folder(rid) / "snapshot.json.gz"
                )
        return enqueue(rid)


@app.get("/api/v1/runs/{rid}")
def status(rid: str):
    return st.read(rid)


@app.get("/api/v1/runs/{rid}/events")
def events(rid: str):
    st.read(rid)

    async def stream():
        prev = None
        while True:
            row = st.read(rid)
            if row != prev:
                yield "data: " + json.dumps(row) + "\n\n"
                prev = row
            if row["state"] not in BUSY:
                break
            await asyncio.sleep(0.45)

    return StreamingResponse(stream(), media_type="text/event-stream")


class Action(BaseModel):
    lang: Literal["zh", "en"] | None = None
    chapter: str | None = Field(None, max_length=180)
    budget: int | None = Field(None, ge=1000, le=50000000)


@app.post("/api/v1/runs/{rid}/{action}")
def control(rid: str, action: str, body: Action):
    with lock:
        row = st.read(rid)
        if action in {"pause", "cancel"}:
            if row["state"] in {"running", "queued"}:
                if action == "cancel":
                    st.update(rid, state="cancelling", message="Cancelling")
                else:
                    st.update(rid, state="stopping", message="Pausing after current step")
            return st.read(rid)
        if row["state"] in BUSY:
            raise HTTPException(409, "Job already active")
        if action == "resume" and row["state"] in {"paused", "failed"}:
            if body.budget:
                st.update(rid, query=json.dumps({**row["query"], "budget": body.budget}))
            st.update(rid, state="queued", message="Resuming")
        elif action in STUDIES | {"review"} and row["ready"]:
            st.save(rid, "job", {**body.model_dump(), "nonce": st.now()})
            st.update(rid, state="queued", message="Queued", progress=0, job=action)
        else:
            raise HTTPException(400, "Invalid action")
        return enqueue(rid)


@app.delete("/api/v1/runs/{rid}")
def remove(rid: str):
    with lock:
        if st.read(rid)["state"] in BUSY:
            raise HTTPException(409, "Pause first")
        with st.db.begin() as c:
            c.execute(st.reports.delete().where(st.reports.c.run == rid))
            c.execute(st.runs.delete().where(st.runs.c.id == rid))
        shutil.rmtree(st.folder(rid))
    return {"removed": True}


def artifact(rid, name):
    st.read(rid)
    return st.load(rid, name)


@app.get("/api/v1/works/{rid}")
def works(rid: str):
    return artifact(rid, "list")


@app.get("/api/v1/works/{rid}/{wid}")
def paper(rid: str, wid: str):
    for name in ("works", "refs"):
        data = artifact(rid, name)
        for w in data if name == "works" else data.values():
            if w["id"] == wid:
                return work_view(w, True)
    raise KeyError(wid)


@app.get("/api/v1/entities/{rid}")
def entities(rid: str):
    return [work_view(w) for w in artifact(rid, "refs").values()]


@app.get("/api/v1/analyses/{rid}")
def analysis(rid: str):
    return artifact(rid, "analysis")


@app.get("/api/v1/quality/{rid}")
def quality(rid: str):
    return analysis(rid)["sections"]["quality"]


@app.get("/api/v1/reports/{rid}")
def reports(rid: str):
    st.read(rid)
    return st.versions(rid)


class Draft(BaseModel):
    markdown: str = Field(min_length=1, max_length=800000)
    lang: Literal["zh", "en"]


@app.post("/api/v1/reports/{rid}")
def revision(rid: str, d: Draft):
    known = {w["id"] for w in works(rid)}
    if set(re.findall(r"\[(W\d+)\]", d.markdown)) - known:
        raise HTTPException(422, "Unknown work ID")
    return st.report(rid, d.markdown, d.lang)


@app.get("/api/v1/reports/{rid}/export/{fmt}")
def download(
    rid: str,
    fmt: Literal["bib", "ris", "pdf", "docx", "md", "json", "csv", "parquet"],
    version: str = "",
):
    header = {"Content-Disposition": f'attachment; filename="gem-{rid[:8]}.{fmt}"'}
    if fmt == "json":
        return JSONResponse(
            {"snapshot": artifact(rid, "snapshot"), "analysis": analysis(rid)}, headers=header
        )
    if fmt in ("csv", "parquet"):
        import polars as pl

        records = [work_view(w, True) for w in artifact(rid, "works")]
        for row in records:
            row["evidence"] = bool(row["evidence"])
            for key, val in row.items():
                if isinstance(val, list):
                    row[key] = " | ".join(str(v) for v in val if v)
        frame = pl.from_dicts(records, infer_schema_length=None)
        if fmt == "csv":
            frame = frame.with_columns(
                [
                    pl.when(pl.col(k).str.contains(r"^\s*[=+@-]"))
                    .then(pl.lit("'") + pl.col(k))
                    .otherwise(pl.col(k))
                    .alias(k)
                    for k, d in frame.schema.items()
                    if d == pl.String
                ]
            )
            return Response(frame.write_csv(include_bom=True), media_type="text/csv", headers=header)
        buffer = io.BytesIO()
        frame.write_parquet(buffer)
        return Response(buffer.getvalue(), media_type="application/octet-stream", headers=header)
    from .research import export

    r = next((r for r in reports(rid) if not version or r["id"] == version), None)
    if not r and fmt in {"md", "pdf", "docx"}:
        raise KeyError("report")
    r = r or {"markdown": "", "lang": "en"}
    return Response(
        export(fmt, r["markdown"], artifact(rid, "works"), r["lang"]),
        headers=header,
        media_type={
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "md": "text/markdown",
        }.get(fmt, "application/octet-stream"),
    )


dist = Path(__file__).resolve().parent.parent / "web" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
