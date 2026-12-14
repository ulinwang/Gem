"""Bounded, opt-in reading of licensed open-access texts.

Do not send credentials to URLs coming from metadata. OpenAlex content URLs
are constructed locally. No redirects, ambient cookies or arbitrary origins.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

# Without an OpenAlex key, try the publisher's or repository's direct public PDF.
# No suffix/wildcard matching. Do not expand this to arbitrary URLs in records.
PDF_HOSTS = {
    "arxiv.org",
    "www.biorxiv.org",
    "www.medrxiv.org",
    "europepmc.org",
    "pmc.ncbi.nlm.nih.gov",
    "journals.plos.org",
    "www.nature.com",
    "link.springer.com",
    "www.frontiersin.org",
    "www.mdpi.com",
    "www.bmj.com",
    "www.scielo.br",
    "dl.acm.org",
    "aclanthology.org",
    "proceedings.mlr.press",
    "papers.neurips.cc",
    "openreview.net",
    "ojs.aaai.org",
    "jmlr.org",
    "www.jmlr.org",
    "zenodo.org",
}
MAX_BYTES = 16 * 1024**2


def _source(w, key):
    wid = w.get("id", "")
    best = w.get("best_oa_location") or w.get("primary_location") or {}
    license_name = best.get("license")
    if (
        not re.fullmatch(r"W\d+", wid)
        or not best.get("is_oa")
        or license_name not in {"cc-by", "cc-by-sa", "cc0", "public-domain"}
    ):
        return None
    available = w.get("has_content") or {}
    if key and (available.get("grobid_xml") or available.get("pdf")):
        ext = "grobid-xml" if available.get("grobid_xml") else "pdf"
        return f"https://content.openalex.org/works/{wid}.{ext}", {"api_key": key}, license_name
    url = best.get("pdf_url")
    if url and isinstance(url, str):
        try:
            parts = urlsplit(url)
            if (
                parts.scheme == "https"
                and parts.netloc in PDF_HOSTS
                and url.startswith(f"https://{parts.netloc}/")
                and "\\" not in url
            ):
                return url, {}, license_name
        except ValueError:
            pass
    return None


def representatives(works, limit, assignments=None):
    """Round-robin across topics, alternating influential and recent works."""
    from collections import defaultdict

    assignments = assignments or {}
    groups = defaultdict(list)
    for w in works:
        if not w.get("is_pulled") and not w.get("is_retracted"):
            topic = assignments.get(w["id"]) or (w.get("primary_topic") or {}).get("id") or ""
            groups[topic].append(w)
    queues = []
    for name in sorted(groups, key=lambda g: (-len(groups[g]), g)):
        rows = groups[name]
        prominent = sorted(
            rows,
            key=lambda w: (
                w.get("fwci") is None,
                -(w.get("fwci") or 0),
                -(w.get("cited_by_count") or 0),
            ),
        )
        recent = sorted(rows, key=lambda w: -(w.get("publication_year") or 0))
        ordering = {}
        for pair in zip(prominent, recent):
            for paper in pair:
                ordering[paper["id"]] = paper
        queues.append(list(ordering.values()))
    selected = []
    for idx in range(limit):
        for q in queues:
            if idx < len(q):
                selected.append(q[idx])
                if len(selected) == limit:
                    return selected
        if not selected or idx + 1 == max(map(len, queues)):
            break
    return selected


def _read(url, params):
    start = time.monotonic()
    data = bytearray()
    with httpx.stream(
        "GET", url, params=params or None, timeout=12, trust_env=False, follow_redirects=False
    ) as response:
        if response.status_code != 200:
            return None
        for chunk in response.iter_bytes(64 * 1024):
            if time.monotonic() - start > 30 or len(data) + len(chunk) > MAX_BYTES:
                return None
            data.extend(chunk)
    kind = "tei" if url.endswith(".grobid-xml") else "pdf"
    # A malformed PDF must not crash or hold up the analysis worker.
    result = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).with_name("_parse.py")), kind],
        input=bytes(data),
        timeout=15,
        capture_output=True,
        check=True,
    )
    return kind, json.loads(result.stdout)


def enrich(works, limit, openalex_key, progress):
    if limit <= 0:
        return {}
    sources = {w["id"]: src for w in works if (src := _source(w, openalex_key))}
    chosen = representatives((w for w in works if w["id"] in sources), limit)
    records = {}
    for i, w in enumerate(chosen):
        wid = w["id"]
        progress(f"全文 · Full text {i + 1}/{len(chosen)} · {wid}")
        url, params, license_name = sources[wid]
        try:
            read = _read(url, params)
            if read and (read[1]["passages"] or read[1]["contexts"]):
                records[wid] = {
                    "kind": read[0],
                    "license": license_name,
                    "passages": read[1]["passages"],
                    "contexts": read[1]["contexts"],
                    "source": urlsplit(url)._replace(query="", fragment="").geturl(),
                }
        except (httpx.HTTPError, subprocess.SubprocessError, OSError, ValueError):
            # Exception text can contain a key. Keep only the stable work ID.
            continue
    progress(f"全文证据 · Full-text evidence {len(records)}/{len(chosen)}")
    return records
