"""Render citations from trusted work records only. No remote lookups."""

from __future__ import annotations

import re
from collections import Counter
from io import BytesIO

CITE = re.compile(r"\[(W[0-9]+)\]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff\ufffe\uffff]")
KINDS = {
    "article": ("J", "article", "JOUR"),
    "review": ("J", "article", "JOUR"),
    "book": ("M", "book", "BOOK"),
    "conference-paper": ("C", "inproceedings", "CONF"),
    "book-chapter": ("M", "incollection", "CHAP"),
    "dissertation": ("D", "phdthesis", "THES"),
    "dataset": ("DS", "misc", "DATA"),
    "software": ("CP", "misc", "COMP"),
    "report": ("R", "techreport", "RPRT"),
    "preprint": ("PP", "misc", "UNPB"),
}


def plain(value):
    return " ".join(CONTROL.sub("", str(value or "")).split())


def _record(work):
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    biblio = work.get("biblio") or {}
    authors = [
        plain((a.get("author") or {}).get("display_name") or a.get("raw_author_name"))
        for a in work.get("authorships") or []
    ]
    authors = [a for a in authors if a] or [
        plain(a) for a in work.get("authors") or [] if isinstance(a, str)
    ]
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/|^doi:\s*", "", plain(work.get("doi")), flags=re.I)
    if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        doi = ""
    start, end = (plain(biblio.get(k)) for k in ("first_page", "last_page"))
    return {
        "wid": work["id"],
        "title": plain(work.get("title") or work.get("display_name") or work["id"]),
        "authors": authors,
        "source": plain(source.get("display_name") or work.get("source")),
        "year": plain(work.get("publication_year")),
        "doi": doi,
        "url": f"https://doi.org/{doi}" if doi else "https://openalex.org/" + work["id"],
        "volume": plain(biblio.get("volume")),
        "issue": plain(biblio.get("issue")),
        "start": start,
        "end": end if end != start else "",
        "type": KINDS.get(work.get("type"), ("Z", "misc", "GEN")),
    }


def _author_parts(name):
    if "," in name:
        last, rest = name.split(",", 1)
        return last.strip(), rest.split()
    if re.search(r"[\u3400-\u9fff]", name):
        return name, []
    *rest, last = name.split()
    return last, rest


def _apa_name(name):
    last, rest = _author_parts(name)
    return last + (", " + " ".join(f"{n[0].upper()}." for n in rest) if rest else "")


def _join_names(names):
    if len(names) < 2:
        return "".join(names)
    if len(names) > 20:
        return ", ".join(names[:19]) + ", … " + names[-1]
    return ", ".join(names[:-1]) + ", & " + names[-1]


def _apa_key(rec):
    names = [_author_parts(name)[0] for name in rec["authors"][:3]]
    if len(names) >= 3:
        return names[0] + " et al."
    return " & ".join(names) if names else rec["title"][:60]


def _reference(rec, english, suffix=""):
    source = rec["source"]
    volume = rec["volume"] + ("(" + rec["issue"] + ")" if rec["issue"] else "")
    pages = "–".join(p for p in (rec["start"], rec["end"]) if p)
    if english:
        names = _join_names([_apa_name(n) for n in rec["authors"]])
        names = names.rstrip(".") + ". " if names else ""
        title = rec["title"].rstrip(".")
        year = (rec["year"] or "n.d.") + suffix
        journal = ", ".join(filter(None, (source, volume, pages)))
        return f"{names}({year}). {title}. " + (journal + ". " if journal else "") + rec["url"]
    names = rec["authors"]
    authors = ", ".join(names[:3])
    if len(names) > 3:
        authors += ", 等" if re.search(r"[\u3400-\u9fff]", authors) else ", et al."
    title = f"{rec['title'].rstrip('.')}[{rec['type'][0]}]"
    publication = ", ".join(filter(None, (source, rec["year"], volume)))
    if pages:
        publication += ": " + pages
    end = "DOI: " + rec["doi"] if rec["doi"] else rec["url"]
    return ". ".join(filter(None, [authors, title, publication, end]))


def formatted(markdown, works, language):
    english = language == "en"
    catalog = {w["id"]: w for w in works}
    ordered = list(dict.fromkeys(CITE.findall(markdown)))
    if any(wid not in catalog for wid in ordered):
        raise ValueError("Unknown OpenAlex citation")
    if not ordered:
        return markdown
    entries = [_record(catalog[wid]) for wid in ordered]
    if english:
        entries.sort(key=lambda r: ([_apa_name(a).lower() for a in r["authors"]], r["year"], r["title"]))
    keys = [(_apa_key(rec), rec["year"] or "n.d.") for rec in entries]
    counts, seen = Counter(keys), Counter()
    citations, bibliography = {}, []
    for i, (rec, key) in enumerate(zip(entries, keys), 1):
        suffix = ""
        if english and counts[key] > 1:
            idx = seen[key] + 1
            while idx:
                idx, rem = divmod(idx - 1, 26)
                suffix = chr(97 + rem) + suffix
            seen[key] += 1
        citations[rec["wid"]] = f"({key[0]}, {key[1]}{suffix})" if english else f"[{i}]"
        bibliography.append(("" if english else f"[{i}] ") + _reference(rec, english, suffix))
    body = CITE.sub(lambda m: citations[m[1]], markdown)
    return (
        body.rstrip()
        + ("\n\n## References\n\n" if english else "\n\n## 参考文献\n\n")
        + "\n\n".join(bibliography)
    )


def _tex(text):
    special = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(special.get(c, "\\" + c if c in "{}&%#$_" else c) for c in text)


def _bib(rec):
    pages = "--".join(filter(None, (rec["start"], rec["end"])))
    kind = rec["type"][1]
    host = "booktitle" if kind in {"inproceedings", "incollection"} else "journal"
    fields = {
        "title": _tex(rec["title"]),
        "author": " and ".join(_tex(a) for a in rec["authors"]),
        host: _tex(rec["source"]),
        "year": rec["year"],
        "volume": _tex(rec["volume"]),
        "number": _tex(rec["issue"]),
        "pages": _tex(pages),
        "doi": _tex(rec["doi"]),
        "url": _tex(rec["url"]),
    }
    return (
        "@"
        + kind
        + "{"
        + rec["wid"]
        + ",\n"
        + ",\n".join(f"  {key} = {{{value}}}" for key, value in fields.items() if value)
        + "\n}"
    )


def _ris(rec):
    fields = [("TY", rec["type"][2]), ("ID", rec["wid"]), ("TI", rec["title"])]
    fields.extend(("AU", a) for a in rec["authors"])
    for field, key in (
        ("PY", "year"),
        ("T2", "source"),
        ("VL", "volume"),
        ("IS", "issue"),
        ("SP", "start"),
        ("EP", "end"),
        ("DO", "doi"),
        ("UR", "url"),
    ):
        if rec[key]:
            fields.append((field, rec[key]))
    return "\r\n".join(f"{k}  - {v}" for k, v in fields) + "\r\nER  -"


def _docx(text):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.4)
    section.top_margin = section.bottom_margin = Cm(2.3)
    for name, size, color in (
        ("Normal", 11, "22353A"),
        ("Title", 24, "114C4A"),
        ("Heading 1", 16, "12615B"),
        ("Heading 2", 13, "235A5B"),
    ):
        style = doc.styles[name]
        style.font.name, style.font.size = "Cambria", Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.element.get_or_add_rPr().rFonts.set(
            qn("w:eastAsia"), "宋体" if name == "Normal" else "黑体"
        )
    normal = doc.styles["Normal"].paragraph_format
    normal.line_spacing = 1.45
    normal.space_after = Pt(7)
    normal.widow_control = True
    section.header.paragraphs[0].text = "GEM    /    RESEARCH"
    section.footer.paragraphs[0].text = "Gem Research     ·     OpenAlex"
    refs = False
    for line in CONTROL.sub("", text).splitlines():
        line = line.strip()
        if not line:
            continue
        heading = re.match(r"^(#{1,3}) (.+)$", line)
        if heading:
            refs = heading[2] in ("参考文献", "References")
            doc.add_heading(heading[2], level=len(heading[1]) - 1)
            continue
        p = doc.add_paragraph(style="List Bullet" if line.startswith("- ") else "Normal")
        if refs:
            p.paragraph_format.left_indent = Cm(0.7)
            p.paragraph_format.first_line_indent = Cm(-0.7)
        for idx, fragment in enumerate(line.removeprefix("- ").split("**")):
            p.add_run(fragment).bold = bool(idx % 2)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def export(fmt, markdown, works, language):
    """Bibliographic datasets contain all works. Report references contain only cited works."""
    if fmt in ("bib", "ris"):
        render = _bib if fmt == "bib" else _ris
        sep = "\n\n" if fmt == "bib" else "\r\n\r\n"
        return (sep.join(render(_record(w)) for w in works) + sep).encode("utf-8")
    if fmt == "pdf":
        from ._pdf import pdf

        return pdf(CONTROL.sub("", formatted(markdown, works, language)))
    if fmt in ("md", "docx"):
        text = formatted(markdown, works, language)
        return _docx(text) if fmt == "docx" else (text + "\n").encode("utf-8")
    raise ValueError("Unsupported export format")
