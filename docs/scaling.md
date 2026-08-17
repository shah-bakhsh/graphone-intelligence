# Scaling to 500,000+ Records

The architecture is designed so **crawler and pipeline business logic never
changes** as volume grows - only the number of worker processes and the
concurrency configuration change.

```text
                    Job Queue (Redis today -> Kafka/Celery at higher scale)
                        |
        +---------------+---------------+
        v               v               v
     Worker 1        Worker 2        Worker N
        |               |               |
        +---------------+---------------+
                        v
                 Deduplication (Redis claim, distributed-safe)
                        v
                    PostgreSQL (indexed on fingerprint, source_url,
                                 published_date, canonical entity)
```

- **More data -> more workers -> more throughput.** Each `BaseCrawler` subclass
  is stateless aside from its `discover()` cursor, so N processes can each run
  a shard of the discovery space concurrently.
- **Deduplication is distributed-safe** because `Deduplicator.claim()` uses an
  atomic Redis `SETNX`-equivalent; two workers racing on the same fingerprint
  will only have one succeed.
- **Concurrency is bounded at three levels**: global (`MAX_CONCURRENCY`),
  per-domain (`PER_DOMAIN_CONCURRENCY`), and per-LLM-provider - so scaling out
  workers does not risk overwhelming any single source or provider.
- **Storage indexes** (`src/storage/models.py`) cover the query patterns that
  matter at scale: fingerprint lookup (dedup), published_date range scans
  (freshness reporting), and canonical entity joins.
- **Migration path beyond 500k**: swap the in-process `asyncio` task scheduling
  in `run_crawler_pipeline` for Celery tasks or a Kafka consumer group: the
  `processor` callback signature (`raw_dict -> Optional[Record]`) does not
  change, so this is an infrastructure swap, not a rewrite.
