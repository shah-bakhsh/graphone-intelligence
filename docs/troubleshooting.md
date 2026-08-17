# Troubleshooting

## Google Sheets export fails with "credentials unavailable"
Set both `GOOGLE_APPLICATION_CREDENTIALS` (path to a service-account JSON key)
and `GOOGLE_SHEETS_SPREADSHEET_ID` in `.env`. To create a service account:
1. In Google Cloud Console, create a service account with the Sheets API enabled.
2. Download its JSON key and reference the path in `.env`.
3. Share your target spreadsheet with the service account's email address (Editor access).
Without these, `scripts/export_sheets.py` automatically falls back to writing
CSV files under `data/output/`.

## PostgreSQL / Redis not running locally
`docker-compose up` starts both. For a quick local check without Docker,
`src/storage/redis.py` falls back to an in-memory (non-distributed) dedup
store, and demo mode (`python scripts/run_all.py --demo`) uses a local SQLite
file (`DATABASE_URL` is overridden automatically) so it never requires a
running Postgres instance.

## GitHub API rate limiting
Unauthenticated requests are capped at 60/hour. Set `GITHUB_TOKEN` (a
fine-grained PAT with public read access) to raise this to 5,000/hour.

## Product Hunt / Y Combinator adapters return no records
Both require credentials this environment does not assume you have
(`PRODUCTHUNT_TOKEN` for Product Hunt; a resolved Algolia app id/key for YC -
see the `credential_resolver` injection point in `startup_crawler.py`).
Without them, the adapters return a `skipped` document rather than
fabricating data - use `data/sample/` for a credential-free demo run.

## Cloudflare/Datadome challenge pages
`src/crawlers/browser.py` detects common challenge-page markers and raises
`ChallengePageDetected` instead of retrying indefinitely. This is
intentional: the platform does not implement CAPTCHA/anti-bot bypass. Prefer
an API/RSS source for that data instead.
