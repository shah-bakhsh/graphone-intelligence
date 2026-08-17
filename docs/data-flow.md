# Data Flow

```mermaid
flowchart TD
    A[Source Adapter] --> B[Discovery]
    B --> C[Fetch]
    C --> D[Parse]
    D --> E[Normalize]
    E --> F[Validate - Pydantic]
    F --> G[Deduplicate - fingerprint + Redis claim]
    G --> H[Entity Resolution]
    H --> I[Freshness Engine - news/jobs only]
    I --> J[Store - PostgreSQL]
    J --> K[Export - Google Sheets / CSV / JSON]
```

## LLM-assisted extraction path (413/429-safe)

```mermaid
flowchart TD
    A[Raw HTML/Text] --> B[Strip boilerplate]
    B --> C[Extract main content]
    C --> D{Fits token budget?}
    D -- yes --> E[Single LLM call]
    D -- no --> F[Semantic chunking]
    F --> G[Priority chunk first]
    G --> H[Per-chunk LLM call]
    H --> I[Merge validated fields]
    E --> J[Schema validation]
    I --> J
    J -- pass --> K[Structured record]
    J -- fail --> L[Rejected + logged]
```

Every LLM call goes through the provider chain: **Gemini -> Groq -> DeepSeek**,
with exponential-backoff retry per provider before falling back to the next.
