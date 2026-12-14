"""Local-only catalog and atomic artifacts. Only the worker writes run artifacts."""

from datetime import datetime, timezone
from pathlib import Path
import gzip
import json
import os
import re
import uuid

from sqlalchemy import Column, Integer, MetaData, String, Table, Text, create_engine, event, select

HOME = Path(os.environ.get("GEM_HOME", Path.home() / ".gem-research")).expanduser().resolve()
HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
db = create_engine("sqlite:///" + str(HOME / "workspace.sqlite"), connect_args={"timeout": 30})


@event.listens_for(db, "connect")
def connect(conn, _):
    conn.execute("PRAGMA journal_mode=WAL")


meta = MetaData()
runs = Table(
    "runs",
    meta,
    Column("id", String, primary_key=True),
    Column("project", String),
    Column("created", String),
    Column("query", Text),
    Column("state", String),
    Column("job", String),
    Column("message", Text),
    Column("progress", Integer),
    Column("count", Integer, default=0),
    Column("tokens", Integer, default=0),
    Column("cost", String, default="0"),
    Column("ready", Integer, default=0),
)
reports = Table(
    "reports",
    meta,
    Column("id", String, primary_key=True),
    Column("run", String, index=True),
    Column("created", String),
    Column("lang", String),
    Column("markdown", Text),
)
meta.create_all(db)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def folder(rid):
    if not re.fullmatch(r"[a-f0-9]{32}", rid):
        raise KeyError("Invalid run")
    path = HOME / rid
    path.mkdir(exist_ok=True)
    return path


def write(path, data):
    tmp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(rid, name, data):
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    write(folder(rid) / (name + ".json.gz"), gzip.compress(raw, compresslevel=2))


def load(rid, name):
    with gzip.open(folder(rid) / (name + ".json.gz"), "rt", encoding="utf8") as f:
        return json.load(f)


def cached(rid, name, fn):
    try:
        return load(rid, name)
    except FileNotFoundError:
        val = fn()
        save(rid, name, val)
        return val


def create(query, project=None):
    rid = uuid.uuid4().hex
    with db.begin() as conn:
        conn.execute(
            runs.insert().values(
                id=rid,
                project=project or rid,
                created=now(),
                query=query.model_dump_json(),
                state="queued",
                progress=0,
                job="analysis",
                message="Queued",
            )
        )
    return rid


def update(rid, **values):
    with db.begin() as c:
        c.execute(runs.update().where(runs.c.id == rid).values(**values))


def describe(row):
    r = dict(row)
    r["query"] = json.loads(r["query"])
    return r


def read(rid):
    with db.connect() as conn:
        row = conn.execute(select(runs).where(runs.c.id == rid)).mappings().first()
        if row is None:
            raise KeyError("Unknown run")
        return describe(row)


def listing():
    with db.connect() as conn:
        return [
            describe(r) for r in conn.execute(select(runs).order_by(runs.c.created.desc())).mappings()
        ]


def report(rid, md, lang):
    item = dict(id=uuid.uuid4().hex, run=rid, created=now(), markdown=md, lang=lang)
    with db.begin() as c:
        c.execute(reports.insert().values(**item))
    return item


def versions(rid):
    with db.connect() as conn:
        return [
            dict(r)
            for r in conn.execute(
                select(reports).where(reports.c.run == rid).order_by(reports.c.created.desc())
            ).mappings()
        ]
