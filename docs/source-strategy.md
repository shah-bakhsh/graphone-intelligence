# Source Strategy

This document expands on `config/sources.yaml`, which is the machine-readable
registry adapters read from. For each category, sources are evaluated against:

1. **Legitimacy** - official API, RSS, or clearly-public structured endpoint preferred over scraping.
2. **Volume** - can it realistically supply the target record count (1,000+ for startups/products/papers)?
3. **Traceability** - does every record carry a stable source URL?
4. **Date reliability** - is there a trustworthy publication timestamp?

## Research Papers
- **arXiv** (official Atom API, no key) - primary source, easily exceeds 1,000 records across `cs.AI/cs.CL/cs.LG/cs.MA/cs.NE`.
- **PapersWithCode** (public REST API) - supplementary source; frequently provides direct GitHub repo linkage, reducing reliance on free-text URL extraction.

## Startups
- **Y Combinator company directory** - public, browsable, but backed by a frontend-internal Algolia index whose credentials rotate. The adapter (`src/crawlers/startup_crawler.py`) is built with an injectable `credential_resolver` so a production deployment can resolve current credentials (e.g. by parsing the site's `__NEXT_DATA__` payload) without touching pipeline logic. Employee counts are usually unavailable here and are left `null`.

## Products
- **Product Hunt GraphQL API** - official, requires a developer OAuth token (`PRODUCTHUNT_TOKEN`). `pricingType` is not always populated by makers; when absent, `pricingModel` stays `null` rather than being inferred.
- **GitHub Trending** - supplementary adoption signal for developer-tool products.

## News (5 sources, all RSS)
TechCrunch AI, VentureBeat AI, MIT Technology Review AI, The Verge AI, Ars Technica AI. RSS gives a reliable discovery mechanism and an initial `pubDate` signal, which is then re-verified against the on-page date-extraction ladder (`src/extraction/date_extractor.py`) rather than trusted blindly.

## Jobs (5 sources)
- **RemoteOK** (public JSON API) - reliable `date` field.
- **Working Nomads** (public JSON API) - reliable `pub_date` field.
- **HN "Who's Hiring"** (Algolia HN Search API) - `created_at` is authoritative; AI-relevance is filtered via keyword matching on comment text.
- **Wellfound** (JS-heavy; Playwright) - relative-date text ("posted 2 days ago") parsed via `relative_date_parser.py`; a documented freshness heuristic, not a guarantee.
- **GitHub "hiring" issues** (GitHub Search API) - supplementary source to help reach volume targets; `created_at` is authoritative.

## Known Limitations
- YC and Product Hunt credential/token requirements mean those adapters degrade gracefully (return a `skipped` RawDocument) rather than fabricate data when unconfigured - demo mode uses bundled sample data instead.
- Wellfound and any Cloudflare/Datadome-protected page: the browser fetcher (`src/crawlers/browser.py`) detects challenge pages and raises `ChallengePageDetected` rather than retrying indefinitely or attempting bypass.
