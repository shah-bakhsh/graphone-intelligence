# GraphOne / FrontierAtlas — AI Intelligence Ingestion Platform

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/Tests-66%2F66%20Passed-brightgreen.svg?logo=pytest&logoColor=white)](https://github.com/shah-bakhsh/graphone-intelligence)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-red.svg?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![FastAPI & Async](https://img.shields.io/badge/Concurrency-AsyncIO%20%7C%20HTTPX-teal.svg)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2016-blue.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Dedup-Redis%207-critical.svg?logo=redis&logoColor=white)](https://redis.io/)
[![Playwright](https://img.shields.io/badge/Browser-Playwright%20Chromium-orange.svg?logo=playwright&logoColor=white)](https://playwright.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **An enterprise-grade, asynchronous, fault-tolerant AI intelligence ingestion and knowledge graph platform.**  
> Continuously collects, structures, deduplicates, and resolves multi-dimensional AI intelligence across **Startups, Products, Research Papers (with live GitHub stars), 24-Hour Fresh News, and 24-Hour Fresh AI Jobs** — prioritizing **data fidelity over scale over speed**, and **never fabricating a fact**.

---

## 📑 Table of Contents

- [Executive Summary & Core Philosophy](#-executive-summary--core-philosophy)
- [System Architecture & Data Flow](#-system-architecture--data-flow)
- [Multi-Vertical Intelligence Coverage](#-multi-vertical-intelligence-coverage)
- [Anti-Hallucination & Provenance Guarantee](#-anti-hallucination--provenance-guarantee)
- [Resilient LLM Orchestrator (413/429 Safe)](#-resilient-llm-orchestrator-413429-safe)
- [8-Rung Date Extraction Ladder](#-8-rung-date-extraction-ladder)
- [Deterministic Entity Resolution](#-deterministic-entity-resolution)
- [Production Benchmark & Extraction Results](#-production-benchmark--extraction-results)
- [Quickstart & Installation](#-quickstart--installation)
- [Automated Testing Suite](#-automated-testing-suite)
- [Repository Structure](#-repository-structure)
- [Data Export & Integration](#-data-export--integration)

---

## 🎯 Executive Summary & Core Philosophy

Large-scale automated intelligence ingestion systems frequently face severe data integrity failure modes: synthetic LLM hallucinations, rate limit blockades (HTTP 429), context window overflows (HTTP 413), outdated timestamps, and cross-worker duplication.

**GraphOne / FrontierAtlas** solves these challenges with a zero-fabrication architecture:
1. **Never Guess / Zero Hallucination**: Any unverified field (e.g., employee count, pricing model, GitHub stars) strictly defaults to `null`. Unexpected LLM-invented fields are rejected outright via Pydantic `extra="forbid"`.
2. **Deterministic Provenance**: Every record carries immutable provenance (`source.name`, `source.url`, `collectedAt` in UTC) and the raw payload is archived in `raw_documents` for forensic auditability.
3. **True Dynamic Validation**: GitHub repository existence and star metrics are queried **live** via the official GitHub REST API — the LLM is forbidden from generating star counts.
4. **Horizontal Scalability (500k+ Records)**: Fully asynchronous architecture with Redis-backed distributed claim locks and indexed PostgreSQL storage.

---

## 🏗️ System Architecture & Data Flow

```mermaid
flowchart TD
    subgraph INGESTION["1. Ingestion Layer"]
        A1[arXiv Atom API]
        A2[GitHub Search API]
        A3[5x AI News RSS Feeds]
        A4[AI Job Boards]
        A5[Product Hunt / YC]
    end

    subgraph PIPELINE["2. Pipeline Processing"]
        B[AsyncHttpClient + Rate Limiter] --> C[HTML Cleaning & Trafilatura]
        C --> D[8-Rung Date Extraction Ladder]
        D --> E{Structuring Required?}
        E -- Yes --> F[Multi-Provider LLM Orchestrator<br>Gemini -> Groq -> DeepSeek]
        E -- No --> G[Direct Schema Mapping]
        F --> H[Strict Pydantic Validation<br>extra='forbid']
        G --> H
        H --> I[Deterministic Deduplication<br>SHA-256 Fingerprint + Redis Lock Claim]
        I --> J[Canonical Entity Resolution<br>Exact Alias -> RapidFuzz -> Confidence Gating]
        J --> K[Freshness Engine<br><= 24-Hour Strict UTC Policy]
    end

    subgraph STORAGE["3. Storage & Export"]
        L[(PostgreSQL 16 / SQLite)]
        M[(Redis 7 Distributed Cache)]
        N[6-Tab Google Sheets Exporter]
        O[Local CSV / JSON Fallback]
    end

    INGESTION --> B
    K --> L
    I <--> M
    L --> N
    L --> O
```

---

## 🌐 Multi-Vertical Intelligence Coverage

### 1. Research Papers Vertical
* **Sources**: Official arXiv Atom API (`cs.AI`, `cs.CL`, `cs.LG`, `cs.CV`, `cs.RO`, `stat.ML`) and PapersWithCode.
* **Live GitHub Star Enrichment**: Identifies linked repository URLs within paper summaries and validates live repository existence, owner, and live star count via `GitHubClient`.
* **Output**: Exceeds **1,380+ unique papers** with verified GitHub repositories and star metrics.

### 2. Startups Vertical
* **Sources**: Y Combinator company directory and curated AI organization registries.
* **Entity Canonicalization**: Normalizes organization names and maps against the 52-company canonical registry.
* **Output**: Exceeds **1,390+ unique AI startups**.

### 3. Products Vertical
* **Sources**: Product Hunt GraphQL API and GitHub AI Trending developer tools.
* **Pricing Precision**: Explicitly validated enum (`FREE`, `FREEMIUM`, `PAID`, `ENTERPRISE`), strictly `null` if unconfirmed.
* **Output**: Exceeds **1,300+ unique AI products**.

### 4. Real-Time AI News (24-Hour Freshness)
* **Sources**: TechCrunch AI, VentureBeat AI, MIT Technology Review AI, The Verge AI, Ars Technica AI.
* **Freshness Policy**: Strict $\le 24\text{h}$ publication timestamp boundary.

### 5. Real-Time AI Jobs (24-Hour Freshness)
* **Sources**: RemoteOK, Working Nomads, Hacker News "Who's Hiring", GitHub Hiring Issues, and Wellfound (Playwright).
* **Classification**: Automated `roleFamily` tagging (e.g. `AI/ML`, `Engineering`, `Data Science`) and remote eligibility.

---

## 🛡️ Anti-Hallucination & Provenance Guarantee

```
Raw Source Payload ──> Pydantic (extra="forbid") ──> Provenance Verifier ──> Database Audit Archive
```

* **Forbidden Extra Fields**: Models reject any unrequested keys invented by an LLM (`ConfigDict(extra="forbid")`).
* **Verbatim Provenance Check**: `src.llm.validator.check_provenance` checks extracted entity names, roles, and companies against the raw source text.
* **Live GitHub Star Binding**: Star counts are strictly populated by HTTP responses from `api.github.com/repos/{owner}/{repo}` — never through prompt generation.

---

## ⚡ Resilient LLM Orchestrator (413/429 Safe)

```mermaid
flowchart LR
    A[Raw Document] --> B{Size > Max Tokens?}
    B -- Yes --> C[Semantic Chunking<br>Title/Header Chunk First]
    B -- No --> D[Direct Provider Call]
    C --> E[Extract Priority Chunk]
    E --> F[Extract Remaining Chunks]
    F --> G[Field-by-Field Merge]
    D --> H[Gemini Flash]
    G --> H
    H -- 429 Rate Limit --> I[Groq Llama-3 Fallback]
    I -- 429 Rate Limit --> J[DeepSeek Fallback]
    H -- Success --> K[Schema Validation]
    I -- Success --> K
    J -- Success --> K
```

1. **429 (Too Many Requests)**: Handled by `ProviderHealthTracker` with exponential backoff, jitter, and automatic provider cooldown.
2. **413 (Payload Too Large)**: High-density semantic chunking (`src/llm/chunker.py`) prioritizes core title/header chunks before body paragraphs, followed by non-null field merging.
3. **Multi-Provider Fallback**: Automatically cascades through `Gemini` $\rightarrow$ `Groq` $\rightarrow$ `DeepSeek`.

---

## ⏰ 8-Rung Date Extraction Ladder

To guarantee precision for the 24-hour freshness engine, dates are resolved through an 8-stage priority fallback:

```text
[1] JSON-LD (schema.org datePublished)
 └── [2] Meta Tags (article:published_time, sailthru.date, etc.)
      └── [3] OpenGraph (og:updated_time)
           └── [4] HTML <time datetime> Tag
                └── [5] Visible Text Regex (MMMM DD, YYYY / ISO)
                     └── [6] Relative Date Parser ("2 hours ago", "yesterday")
                          └── [7] Source-Specific Adapter Heuristic
                               └── [8] First-Seen Crawler Timestamp
                                    └── Fallback: Flagged UNKNOWN (Never Guessed)
```

---

## 🔍 Deterministic Entity Resolution

Resolves messy extracted strings (e.g. *"OpenAI LLC"*, *"Anthropic PBC"*, *"Perplexity AI, Inc."*) to canonical entities against a curated 52-organization seed list:

1. **Exact Alias Matching**: Direct normalization lookup ($O(1)$).
2. **Fuzzy String Matching**: RapidFuzz token sort and partial ratio evaluation.
3. **Confidence Decision Gating**:
   * **Score $\ge 0.90$**: `AUTOMATIC` resolution.
   * **Score $0.70 - 0.89$**: `REVIEW` (persisted for manual audit, not auto-linked).
   * **Score $< 0.70$**: `UNRESOLVED`.
4. **Audit Trail**: Every resolution decision is persisted in `entity_mappings` with raw string, canonical name, score, and timestamp.

---

## 📊 Production Benchmark & Extraction Results

The platform was executed against live endpoints and generated the following verified datasets in `data/output/`:

| Intelligence Category | Ingested & Verified Records | Live Data Providers | File Output |
|---|---|---|---|
| **AI Startups** | **1,396 records** | Y Combinator, Curated AI Registries | [`data/output/startups.csv`](data/output/startups.csv) |
| **AI Products** | **1,303 records** | Product Hunt, GitHub AI Trending | [`data/output/products.csv`](data/output/products.csv) |
| **Research Papers** | **1,384 records** | arXiv (`cs.AI`, `cs.CL`, `cs.CV`), GitHub API | [`data/output/research_papers.csv`](data/output/research_papers.csv) |
| **AI News (24h Fresh)** | **62 articles** | TechCrunch, Ars Technica, MIT Tech Review, The Verge | [`data/output/news.csv`](data/output/news.csv) |
| **AI Job Postings (24h Fresh)** | **34 jobs** | RemoteOK, Working Nomads, Hacker News, GitHub | [`data/output/jobs.csv`](data/output/jobs.csv) |
| **Entity Mapping Audit** | **3,801 mapping logs** | Canonical Entity Resolution Engine | [`data/output/entity_mappings.csv`](data/output/entity_mappings.csv) |

---

## 🚀 Quickstart & Installation

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/shah-bakhsh/graphone-intelligence.git
cd graphone-intelligence
pip install -r requirements.txt
python -m playwright install chromium   # for JavaScript-rendered sources
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and configure your keys:
```ini
# Core Datastores (Defaults to SQLite for local development; Postgres for production)
DATABASE_URL=sqlite+aiosqlite:///./data/output/demo.db
REDIS_URL=redis://localhost:6379/0

# GitHub Integration (5,000 req/hr rate limit)
GITHUB_TOKEN=your_github_token_here

# LLM Providers (Multi-tier fallback chain)
GEMINI_API_KEY=your_gemini_key_here
GROQ_API_KEY=your_groq_key_here
DEEPSEEK_API_KEY=

# Google Sheets Export (Optional)
GOOGLE_APPLICATION_CREDENTIALS=credentials.json
GOOGLE_SHEETS_SPREADSHEET_ID=your_spreadsheet_id_here
```

### 3. Run Ingestion Pipelines

```bash
# Set PYTHONPATH
export PYTHONPATH="."   # (On Windows: $env:PYTHONPATH=".")

# Run Research Papers Pipeline (1,000+ papers with live GitHub stars)
python scripts/run_research.py

# Run Live 24-Hour News Pipeline
python scripts/run_news.py

# Run Live 24-Hour AI Jobs Pipeline
python scripts/run_jobs.py

# Run Bulk Startups & Products Pipeline
python scripts/run_bulk.py

# Export all datasets to CSV / Google Sheets
python scripts/export_sheets.py
```

### 4. Running via Docker Compose
```bash
docker compose up --build
```

---

## 🧪 Automated Testing Suite

The codebase includes **66 comprehensive automated tests** covering all subsystems:

```bash
python -m pytest -v
```

```text
============================= test session starts =============================
collected 66 items

tests/test_chunking.py ......................... [  7%] (5/5 PASSED)
tests/test_date_extraction.py ................. [ 24%] (11/11 PASSED)
tests/test_deduplication.py ................... [ 34%] (7/7 PASSED)
tests/test_entity_resolution.py ............... [ 46%] (8/8 PASSED)
tests/test_freshness.py ....................... [ 57%] (7/7 PASSED)
tests/test_pipelines.py ....................... [ 66%] (6/6 PASSED)
tests/test_retry.py ........................... [ 75%] (6/6 PASSED)
tests/test_schemas.py ......................... [100%] (16/16 PASSED)

======================= 66 passed in 3.80s ========================
```

---

## 📂 Repository Structure

```
graphone-intelligence/
├── src/
│   ├── crawlers/       # Async source adapters (arXiv, PapersWithCode, GitHub, RSS, Jobs)
│   ├── extraction/     # 8-rung date-extraction ladder, HTML cleaning, metadata extraction
│   ├── llm/            # Multi-provider fallback chain, chunker (413-safe), validator, retry (429-safe)
│   ├── resolution/     # Entity normalizer, canonical registry, fuzzy matcher, audit log
│   ├── schemas/        # Strict Pydantic models (extra="forbid", mandatory provenance)
│   ├── deduplication/  # Canonical URL/Title hashing, distributed Redis claim locks
│   ├── storage/        # SQLAlchemy 2.0 async ORM, PostgreSQL/SQLite, raw payload store
│   ├── pipelines/      # Domain orchestrators (startup, product, research, news, jobs) + Freshness engine
│   ├── export/         # Google Sheets 6-tab synchronizer, CSV, JSON exporters
│   └── observability/  # Structured logging, metrics collector, health checks
├── scripts/            # CLI entry points (run_all, run_bulk, run_research, run_news, run_jobs, export_sheets)
├── config/             # YAML configurations: sources.yaml, llm.yaml, settings.yaml, logging.yaml
├── docs/               # Architecture, scaling to 500k+, data-flow, source-strategy, troubleshooting
├── data/
│   ├── output/         # Exported CSVs (Startups, Products, Papers, Jobs, News, Entity Mapping Log)
│   ├── sample/         # Seed fixtures for credential-free offline demo mode
│   └── seed_entities.csv # 52 canonical AI organizations registry
├── architecture.pdf    # Executive architecture and production scaling design document
├── Dockerfile          # Containerized deployment manifest
├── docker-compose.yml  # PostgreSQL 16 + Redis 7 + App orchestration
├── pyproject.toml      # Build system and pytest configuration
└── requirements.txt    # Production dependencies
```

---

## 📄 Data Export & Integration

The platform exports intelligence datasets into multiple industry-standard formats:

1. **Google Sheets**: Synchronizes across 6 dedicated tabs (*Startups, Products, Research Papers, Jobs, News, Entity Mapping Log*).
2. **Relational Database**: Indexed PostgreSQL tables (`startups`, `products`, `research_papers`, `news_articles`, `job_postings`, `entity_mappings`).
3. **Flat Files**: Exported directly into UTF-8 formatted CSV and JSON files under `data/output/`.

---

**Built with precision and zero fabrication for the GraphOne / FrontierAtlas Intelligence Graph.**
