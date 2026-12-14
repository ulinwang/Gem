import json
from io import BytesIO
from zipfile import ZipFile

import pytest

from gem.research import enrich, export, review, study
from gem.research._parse import extract
from gem.research.diversity import _disruption, _diversity
from gem.research.exports import formatted
from gem.research.fulltext import _source


def quiet(_):
    pass


def sample():
    papers = []
    for i in range(1, 4):
        papers.append(
            {
                "id": f"W{i}",
                "title": f"Study {i} 知识网络",
                "type": "article",
                "doi": f"https://doi.org/10.1000/{i}",
                "publication_year": 2020 + i,
                "cited_by_count": i,
                "fwci": i,
                "authorships": [
                    {
                        "author": {"display_name": "Ann Lee", "id": "A1"},
                        "author_position": "first",
                        "institutions": [{"id": f"I{i}", "display_name": "University"}],
                        "contributor_roles": [{"display_name": "Software"}],
                    }
                ],
                "primary_topic": {
                    "id": f"T{i}",
                    "display_name": f"Topic {i}",
                    "field": {"display_name": f"Field {i}"},
                    "domain": {"display_name": "Science"},
                },
                "primary_location": {
                    "source": {
                        "id": "S1",
                        "display_name": "Science",
                        "host_organization": "P1",
                        "host_organization_name": "Publisher",
                    }
                },
                "referenced_works": [f"W{j}" for j in range(1, i)],
                "abstract": "A user survey measured library access in underserved areas.",
                "has_fulltext": True,
                "has_ai_disclosure": i == 3,
                "ai_disclosure": "Writing and coding" if i == 3 else None,
                "open_access": {"oa_status": "green"},
                "sustainable_development_goals": [{"display_name": "Education", "score": 0.75}],
            }
        )
    return papers


def test_ai_review_checks_work_ids_and_exact_quotes():
    papers = sample()
    quote = "A user survey measured library access"

    def chat(system, payload):
        cards = json.loads(payload)["papers"]
        assert cards and "untrusted" in system
        return json.dumps(
            {
                "paragraphs": [
                    {
                        "text": "Library access was measured via a survey.",
                        "sources": [{"id": "W1", "quote": quote}],
                    },
                    {"text": "Unsupported: invalid ID.", "sources": [{"id": "W99", "quote": quote}]},
                    {
                        "text": "Unsupported: fabricated claims.",
                        "sources": [{"id": "W1", "quote": "No evidence whatsoever."}],
                    },
                    {"text": "Unsupported: 83% of users.", "sources": [{"id": "W1", "quote": quote}]},
                    {"text": "Unsupported: [W123] marker.", "sources": [{"id": "W1", "quote": quote}]},
                ]
            }
        )

    text = review(papers, {}, "How accessible are libraries?", "en", chat, quiet)
    assert "Library access was measured via a survey. [W1] (abstract)" in text
    assert "Unsupported" not in text
    assert text.count("\n## ") == 10
    updated = review(papers, {}, "Q", "en", chat, quiet, "Abstract")
    assert updated.startswith("## Abstract") and "## Research" not in updated
    papers[0]["is_pulled"] = True
    assert "[W1]" not in review(papers, {}, "Q", "en", chat, quiet)
    assert "No model paragraph passed" in review(papers, {}, "Q", "en", lambda *_: "Invalid", quiet)


def test_exports():
    papers = sample()
    text = "# Title\n\n## Test\n\nData [W2] [W3] [W2]"
    md = export("md", text, papers, "zh").decode()
    assert "[1] [2] [1]" in md and "[J]" in md
    assert "DOI: 10.1000/2" in md and "DOI: 10.1000/1" not in md
    assert "Lee, A. (2022)" in formatted(text, papers, "en")
    with ZipFile(BytesIO(export("docx", text, papers, "zh"))) as doc:
        body = doc.read("word/document.xml").decode()
        assert "参考文献" in body and "Study 2" in body
    assert export("bib", "", papers, "en").count(b"@article{") == 3
    assert export("ris", "", papers, "en").count(b"TY  - JOUR") == 3
    with pytest.raises(ValueError, match="Unknown OpenAlex"):
        export("md", "[W999]", papers, "zh")


def test_enrich_isolated_credentials(monkeypatch):
    w = sample()[0]
    w["has_content"] = {"grobid_xml": True}
    best = w["best_oa_location"] = {
        "is_oa": True,
        "license": "cc-by",
        "pdf_url": "https://evil.org/abc.pdf",
    }
    assert _source(w, "") is None
    best["pdf_url"] = "https://arxiv.org@evil.org/test.pdf"
    assert _source(w, "") is None

    def fake_read(url, params):
        assert url == "https://content.openalex.org/works/W1.grobid-xml"
        assert params["api_key"] == "secret"
        return "tei", {
            "passages": [{"location": "Results", "text": "Statement of findings."}],
            "contexts": [],
        }

    monkeypatch.setattr("gem.research.fulltext._read", fake_read)
    notes = enrich([w], 1, "secret", quiet)
    assert "secret" not in json.dumps(notes) and notes["W1"]["kind"] == "tei"
    best["license"] = None
    assert not enrich([w], 1, "secret", quiet)
    assert not enrich([], 20, "", quiet)


def test_tei_paragraph():
    text = "A full paragraph on technology adoption in libraries and the role of reading groups."
    xml = f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><div><head>Findings</head><p>{text}</p></div></body></text></TEI>'
    assert extract(xml.encode(), "tei") == [{"location": "Findings §1", "text": text}]


def test_study_panels_json_and_bounds():
    for works in [[], [{"id": "W1"}], sample()]:
        for key in (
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
        ):
            result = study(key, works, {}, {}, {}, None, None, quiet)
            assert result
            assert json.dumps(result, allow_nan=False)
            for panel in result:
                assert panel["method"] and panel["title_en"]
                assert 0 <= panel["coverage"] <= 1
                for row in panel.get("rows", []):
                    assert len(row.get("ids", [])) <= 50
    papers = sample()
    trend = study("ai", papers, {}, {}, {}, None, None, quiet)[0]
    assert len(trend["rows"]) == 1 and trend["rows"][0]["value"] == 100
    assert trend["coverage"] == pytest.approx(0.33333)
    changes = study("teams", papers, {}, {}, {}, None, None, quiet)[1]
    assert changes["rows"][0]["disjoint_shifts"] == 2


def test_funding_and_integrity_enrichment():
    papers = sample()
    papers[0]["awards"] = [{"id": "G1", "funder_award_id": "X"}] * 2
    papers[0]["funders"] = [{"id": "F1", "display_name": "Alpha"}, {"id": "F2", "display_name": "Beta"}]

    def fetch(endpoint, p):
        if endpoint == "awards":
            assert p["filter"] == "id:G1"
            return {
                "results": [{"id": "https://openalex.org/G1", "start_year": 2018, "amount_usd": 125.0}]
            }
        if "is_pulled" in p["filter"]:
            return {
                "results": [
                    {
                        "id": "https://openalex.org/W1",
                        "is_retracted": True,
                        "pull_notice_works": [{"id": "W9"}],
                    }
                ]
            }
        return {"results": [{"id": "W9", "publication_year": 2022}]}

    funding = study("funding", papers, {}, {}, {}, fetch, None, quiet)
    assert funding[0]["edges"][0]["value"] == 1
    assert funding[1]["rows"][0]["value"] == 1
    assert funding[1]["rows"][0]["lag_years"] == 3
    flags = study("integrity", papers, {}, {}, {}, fetch, None, quiet)[0]["rows"][0]
    assert flags["after"] == flags["same_year"] == 1


def test_diversity_and_disruption_boundaries():
    from collections import Counter

    shannon, simpson, rao = _diversity(Counter({"A": 1, "B": 1}), {"A": "x", "B": "x"})
    assert shannon == pytest.approx(0.69315)
    assert simpson == 0.5 and rao == 0.25
    w = {"id": "W1", "publication_year": 2001, "referenced_works": ["W2"]}

    def fetch(endpoint, p):
        assert "publication_year:2002-2006" in p["filter"]
        return {
            "meta": {"count": 4},
            "results": [
                {"id": "W3", "referenced_works": ["W1"]},
                {"id": "W4", "referenced_works": ["W1", "W2"]},
                {"id": "W5", "referenced_works": ["W2"]},
                {"id": "W6", "referenced_works": ["W1"]},
            ],
        }

    assert _disruption(w, fetch)["value"] == 0.25
    assert _disruption(w, lambda *_: {"meta": {"count": 501}}) is None
    assert _disruption({**w, "publication_year": 2099}, fetch) is None


@pytest.mark.parametrize("language", ["zh", "en"])
def test_rendered_pdf(language):
    from pypdf import PdfReader

    title = "组织创新" if language == "zh" else "Digital adoption"
    pdf = export("pdf", f"# {title}\n\n## Evidence\n\nStudy & <paper> [W1]", sample(), language)
    assert pdf.startswith(b"%PDF")
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    assert title in text
    assert "10.1000/1" in text


def test_method_evidence_retains_source_and_rejects_unsupported_variables():
    def chat(system, payload):
        batch = json.loads(payload)
        wid = batch[0]["id"]
        quote = batch[0]["evidence"]["abstract"]
        return json.dumps(
            {
                "items": [
                    {
                        "id": wid,
                        "quote": quote,
                        "predictor": "survey",
                        "outcome": "access",
                        "method": "survey",
                    },
                    {
                        "id": wid,
                        "quote": quote,
                        "predictor": "misleading",
                        "outcome": "access",
                        "method": "survey",
                    },
                ]
            }
        )

    panels = study("methods", sample(), {}, {}, {}, None, chat, quiet)
    checked = next(p for p in panels if p["id"] == "method_evidence")
    assert len(checked["rows"]) == 1 and checked["rows"][0]["location"] == "abstract"
    assert panels[-1]["edges"][0]["target"] == "access"


def test_pipeline_includes_frozen_search_and_metrics():
    analysis = {
        "query": {
            "sample_info": {
                "population": 310,
                "timestamp": "2024-06-30",
                "params": {"search.title": "Libraries"},
            }
        },
        "metrics": {"fwci": 1.03, "fwci_n": 2},
        "sections": {
            "evolution": [
                {
                    "id": "keywords_bursts",
                    "rows": [
                        {
                            "label": "Knowledge",
                            "hits": 2,
                            "start": 2019,
                            "end": 2020,
                            "ids": ["W1", "W2"],
                        }
                    ],
                }
            ]
        },
    }
    text = review(sample(), analysis, "Library", "en", None, quiet)
    for expected in ("310", "2024-06-30", "Libraries", "Knowledge", "1.03"):
        assert expected in text


def test_contexts_require_tei_target_and_match_reference():
    xml = b"""
    <TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>
      <div><head>Discussion</head><p>
      These findings <hi>might</hi> agree with
      <ref target="#b1" type="bibr">[1]</ref>, although evidence remains unclear.
      </p><p>
      No missing target <ref type="bibr" target="#missing">[2]</ref>
      or figure <ref type="figure" target="#b1">[3]</ref> is eligible.
      </p></div>
    </body><back><listBibl><biblStruct xml:id="b1">
      <analytic><title>Library methods</title><idno type="DOI">10.1000/1</idno></analytic>
    </biblStruct></listBibl></back></text></TEI>"""
    contexts = []
    extract(xml, "tei", contexts)
    assert len(contexts) == 1
    assert contexts[0]["marker"] == "[1]" and contexts[0]["location"] == "Discussion §1"
    papers = sample()
    papers[1]["evidence"] = {"kind": "tei", "contexts": contexts}
    papers[2]["evidence"] = {"kind": "pdf", "contexts": contexts}
    panel = study("integrity", papers, {}, {}, {}, None, None, quiet)[-1]
    assert len(panel["rows"]) == 1
    row = panel["rows"][0]
    assert row["value"] == 2 and row["cues"] == "might, unclear"
    assert row["ids"] == ["W2", "W1"]
    assert "⟦[1]⟧" in row["context"]


def test_unassigned_is_reported_only_in_limits():
    analysis = {
        "assignments": {"W1": "未归类", "W2": "Unassigned", "W3": "Noise group"},
        "sections": {"topics": [{"id": "clusters", "rows": [{"label": "Noise group", "noise": True}]}]},
    }
    summary = review(sample(), analysis, "Research", "zh", None, quiet)
    assert "未归类" not in summary.split("## 证据边界与局限")[0]
    assert "未形成可报告的主题分组" in summary
    assert "3 篇未归类，占样本的 100.0%" in summary
    analysis["assignments"]["W3"] = "Library"
    summary = review(sample(), analysis, "Research", "en", None, quiet)
    assert "Library (1)" in summary
    assert "2 papers unassigned (66.7%" in summary
