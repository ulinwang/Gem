"""Isolated parser for the bounded public paper downloads in fulltext.py."""

from __future__ import annotations

import json
import re
import sys
from io import BytesIO


def _bibliography(tree):
    """Only accept unique targets inside TEI bibliography entries."""
    references = {}
    for group in tree.findall(".//{*}listBibl"):
        for item in group:
            if item.tag.split("}")[-1] not in {"biblStruct", "bibl"}:
                continue
            key = item.get("{http://www.w3.org/XML/1998/namespace}id")
            if not key:
                continue
            if key in references:
                references[key] = None
                continue
            title = item.find(".//{*}title")
            cited = " ".join("".join(title.itertext()).split())[:200] if title is not None else ""
            doi = next(
                (
                    v.text.strip()[:140]
                    for v in item.findall(".//{*}idno")
                    if v.get("type", "").lower() == "doi" and v.text
                ),
                "",
            )
            references[key] = dict(cited_title=cited, doi=doi)
    return references


def _contexts(node, location, bibliography, output):
    """Measure marker offsets in document order, including nested inline elements."""
    parts = []
    refs = []
    offset = 0

    def add(text):
        nonlocal offset
        if text:
            parts.append(text)
            offset += len(text)

    def flatten(elem):
        add(elem.text)
        for child in elem:
            start = offset
            flatten(child)
            if child.tag.split("}")[-1] == "ref" and child.get("type") == "bibr":
                refs.append((start, offset, child.get("target", "").split()))
            add(child.tail)

    flatten(node)
    text = "".join(parts)
    for start, end, targets in refs:
        for key in dict.fromkeys(targets):
            if len(output) >= 40:
                return
            if not key.startswith("#") or not bibliography.get(key[1:]):
                continue
            before = " ".join(text[max(0, start - 160) : start].split())
            after = " ".join(text[end : end + 160].split())
            cite = " ".join(text[start:end].split())[:60]
            if cite and (before or after):
                output.append(
                    dict(
                        location=location,
                        ref=key[1:][:80],
                        marker=cite,
                        before=before,
                        after=after,
                        **bibliography[key[1:]],
                    )
                )


def paragraphs(data, kind, contexts=None):
    if kind == "tei":
        from defusedxml.ElementTree import fromstring

        tree = fromstring(data, forbid_dtd=True)
        body = tree.find(".//{*}body")
        if body is not None:
            heading = ""
            bibliography = _bibliography(tree) if contexts is not None else {}
            paragraph = 0
            for node in body.iter():
                tag = node.tag.split("}")[-1]
                if tag == "head":
                    heading = " ".join("".join(node.itertext()).split())[:80]
                elif tag == "p":
                    paragraph += 1
                    if bibliography and len(contexts) < 40:
                        _contexts(node, f"{heading} §{paragraph}".strip(), bibliography, contexts)
                    yield heading, "".join(node.itertext())
    elif data[:5] == b"%PDF-":
        from pypdf import PdfReader

        pdf = PdfReader(BytesIO(data), strict=False)
        if not pdf.is_encrypted:
            for i, page in enumerate(pdf.pages):
                if i >= 60:
                    break
                yield f"p. {i + 1}", page.extract_text() or ""


def extract(data, kind, contexts=None):
    parts = []
    for index, (location, text) in enumerate(paragraphs(data, kind, contexts)):
        if index > 1500:
            break
        text = " ".join(text.split())
        if len(text) < 75:
            continue
        place = f"{location} §{index + 1}" if kind == "tei" else location
        parts.append((place.strip(), text[:450]))
    if len(parts) > 6:
        priority = []
        for pattern in (
            r"methods?|design|sample|方法",
            r"results?|findings|结果",
            r"discuss|implicat|conclu|讨论|结论",
            r"limit|future|局限",
        ):
            match = next(
                (p for p in parts if p not in priority and re.search(pattern, " ".join(p), re.I)), None
            )
            if match:
                priority.append(match)
        priority.extend(parts[round((len(parts) - 1) * j / 5)] for j in range(6))
        chosen = set(list(dict.fromkeys(priority))[:6])
        parts = [p for p in parts if p in chosen][:6]
    return [{"location": p, "text": t} for p, t in parts]


if __name__ == "__main__":
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    except (ImportError, ValueError, OSError):
        pass
    contexts = []
    passages = extract(sys.stdin.buffer.read(), sys.argv[1], contexts)
    print(json.dumps({"passages": passages, "contexts": contexts}))
