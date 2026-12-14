# Gem Research

[中文](README.md) · [Download v1.0.0](https://github.com/ulinwang/Gem/releases/download/v1.0.0/Gem-1.0.0.zip) · [Release notes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [OpenAlex field coverage (中文)](docs/openalex.md)

Gem is a local research workspace in English and Chinese. Preview a search in OpenAlex, map collaborations, citations and topics, then draft a literature review from the same set of papers. Select a chart element or a citation in the draft to inspect the underlying records.

![Research overview and analysis charts](docs/images/overview.png)

## Try a study

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Download and extract [Gem-1.0.0.zip](https://github.com/ulinwang/Gem/releases/download/v1.0.0/Gem-1.0.0.zip). The release includes the built web app. The first launch needs internet access to install Python 3.12 and its dependencies.
2. On macOS, double-click `Start Gem.command`. On macOS or Linux, you can also run `./start_server.sh` in the extracted directory. Open [127.0.0.1:8765](http://127.0.0.1:8765/). Keep the terminal open and press `Ctrl+C` when finished.
3. Under **Example studies**, open **Information retrieval**. Select a node in the co-citation network to see which papers cited it. The other examples cover digital transformation and microRNA. Each contains 72 highly cited OpenAlex works and runs offline after installation, without API keys. Citation-based selection makes these samples unsuitable for estimating growth across a field.

![Home screen, search controls and example studies](docs/images/home.png)

## Run your own study

**Connect your services.** Open **Settings**, enter the Base URL, model name and required key for each OpenAI-compatible service, then test and save. Use a base such as `https://api.openai.com/v1`. Gem appends `/chat/completions` or `/embeddings`. Re-enter the key when changing the URL.

| Service | When configured | When omitted |
| --- | --- | --- |
| Chat | Helps draft queries, label topics and synthesize selected evidence | A descriptive report based on computed results |
| Embeddings | Encodes titles and abstracts for topic clustering | Local TF-IDF features |
| [OpenAlex key](https://openalex.org/settings/api) | Raises the quota and enables cached open full texts | Anonymous search quota and eligible direct links only |

**Build a sample.** Try “How do studies of digital transformation measure firm performance?” In **Advanced**, enter `"digital transformation" AND ("firm performance" OR "business performance")` and choose 2015–2025. Use **Preview** to check the titles, then select **Run research**. The default limit is 1,000 works, adjustable up to 10,000. For larger result sets Gem samples proportionally by year unless you choose the most cited or most recent records.

**Verify and export.** Compare the sample with the search population, check chart coverage and inspect representative papers, abstracts or located passages. Write in English or Chinese, rewrite individual sections and save versions. Word, PDF and Markdown list the works cited in the report. BibTeX, RIS, CSV and Parquet cover the included sample. You can also save a JSON research snapshot and export figures as SVG or PNG.

## What can you investigate?

| Question | Methods and views |
| --- | --- |
| Who works together across institutions and regions? | Author, institution and country collaboration networks, centrality, communities and maps |
| Which papers connect research traditions? | Direct citations, bibliographic coupling, co-citation of works, authors and sources, main paths and dual-map overlays |
| Which topics are emerging or splitting? | Co-word networks, semantic and citation features, burst detection, timelines and topic evolution |
| How are output and impact distributed? | Bradford, Lotka, Price and Zipf distributions, local and global citations, and FWCI |
| What else can I explore? | Ten optional studies covering funding, teams, interdisciplinarity, open science, publishing, integrity, AI in research, sustainable development, theories and methods, and breakthroughs |

Gem implements several techniques familiar to CiteSpace users. Different databases, time slices, pruning rules and clustering methods can lead to different results. Network statistics describe the displayed graph. Missing affiliations, references and fields of study reduce coverage. See [algorithms](docs/algorithms.md) and [studies, evidence and review](docs/research.md) for definitions and limits.

**Read the sources before relying on a draft.** By default, Gem attempts to extract passages from up to 20 eligible open works. Set the full-text limit to 0 to disable this step. Model-assisted synthesis uses selected evidence and checks that work IDs and quotations match. Researchers still need to verify interpretation, causal claims and citations. A systematic review also requires independent screening and quality appraisal.

## Run from source

Install [uv](https://docs.astral.sh/uv/) and [Node.js 24](https://nodejs.org/), then run the following command from the repository root. The script uses `npx --yes pnpm@10.15.1` to install dependencies and build the interface.

```sh
GEM_REBUILD=1 ./start_server.sh
```

For Docker, run `docker compose up --build` from the repository root. The default address is [127.0.0.1:8765](http://127.0.0.1:8765/). When running locally, set `GEM_PORT` to change the port and `GEM_HOME` to change the default `~/.gem-research` data directory. Run one server per directory. Docker uses a separate `workspace` volume mounted at `/data`.

- **Web app.** React, TypeScript and Vite power the interface. ECharts, D3 and Sigma render charts and networks.
- **Backend.** FastAPI serves the local API. A separate worker handles retrieval, analysis and reports. SQLite tracks projects and revisions, and local files store snapshots and results.
- **Privacy.** Gem is for a single user on a local machine. Keep it off the public internet. Keys use the system credential store when available. The fallback encrypts them with a key kept alongside settings in the data directory. Keep that directory private. Online queries go to OpenAlex. Configured model services may receive research questions, metadata, abstracts and selected passages.

## Data, costs and licenses

The [OpenAlex API](https://help.openalex.org/api/) provides CC0 metadata. Check its [work fields](https://help.openalex.org/data/works/attributes/), [authentication and quotas](https://help.openalex.org/api/authentication/) and [pricing](https://help.openalex.org/access/pricing/). [Cached full-text downloads](https://help.openalex.org/access/fulltext/) count toward API usage. Model providers bill separately. Check the [license of each version](https://help.openalex.org/data/works/open-access/) before sharing or reusing article text or figures.

Gem is released under the [MIT License](LICENSE). [Report an issue](https://github.com/ulinwang/Gem/issues) or [contribute](CONTRIBUTING.md).
