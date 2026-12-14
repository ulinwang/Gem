"""Refresh the three small, public OpenAlex metadata fixtures. No full text or abstracts."""

import json
from pathlib import Path
from gem.openalex import EXAMPLES, OpenAlex, Query


def publish(w):
    for k in ("abstract", "ai_disclosure", "locations", "content_urls", "related_works", "has_content"):
        w.pop(k, None)
    for a in w.get("authorships", []):
        for k in list(a):
            if k not in (
                "author",
                "countries",
                "institutions",
                "author_position",
                "is_corresponding",
                "contributor_roles",
            ):
                del a[k]
        a["author"] = {k: v for k, v in (a.get("author") or {}).items() if k in ("id", "display_name")}
        a["institutions"] = [
            {
                k: v
                for k, v in i.items()
                if k in ("id", "display_name", "country_code", "type", "lineage")
            }
            for i in a.get("institutions", [])
        ]
    if w.get("primary_location"):
        w["primary_location"] = {"source": w["primary_location"].get("source")}
    return w


def main():
    c = OpenAlex()
    for key, term in EXAMPLES.items():
        q = Query(question=term, search=f'"{term}"', start=2015, end=2025, sample="cited", limit=72)

        def passthrough(_, fn):
            return fn()

        works, meta = c.acquire(q, print, passthrough)
        refs, geo, ext = c.enrich_refs(works, 80, print, passthrough)
        data = {
            "works": [publish(w) for w in works],
            "info": dict(meta, external=ext, example=True),
            "refs": {k: publish(v) for k, v in refs.items()},
            "geo": geo,
        }
        path = Path("gem/examples", key + ".json")
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(path, path.stat().st_size)


if __name__ == "__main__":
    main()
