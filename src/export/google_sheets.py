"""Google Sheets exporter: populates six tabs (Startups, Products, Research
Papers, Jobs, News, Entity Mapping Log).

Requires a service-account JSON key referenced by
GOOGLE_APPLICATION_CREDENTIALS and a target spreadsheet ID in
GOOGLE_SHEETS_SPREADSHEET_ID (see docs/troubleshooting.md for setup).
When credentials are unavailable, `export_all_to_sheets` raises
SheetsCredentialsUnavailable so callers can fall back to
export.csv_exporter/json_exporter (spec section 29) instead of failing the
whole run.
"""
from __future__ import annotations

import logging
from typing import Any

from src.export.csv_exporter import _flatten
from src.utils.config import Settings, get_settings

logger = logging.getLogger("graphone.export.google_sheets")

TAB_NAMES = ["Startups", "Products", "Research Papers", "Jobs", "News", "Entity Mapping Log"]
BATCH_SIZE = 500


class SheetsCredentialsUnavailable(Exception):
    pass


def _get_sheets_service(settings: Settings):
    if not settings.google_application_credentials or not settings.google_sheets_spreadsheet_id:
        raise SheetsCredentialsUnavailable(
            "GOOGLE_APPLICATION_CREDENTIALS and GOOGLE_SHEETS_SPREADSHEET_ID must both be set"
        )
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    credentials = service_account.Credentials.from_service_account_file(
        settings.google_application_credentials,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return build("sheets", "v4", credentials=credentials)


def _rows_from_records(records: list[dict[str, Any]]) -> tuple[list[str], list[list[Any]]]:
    if not records:
        return [], []
    flattened = [_flatten(r) for r in records]
    headers: list[str] = []
    for row in flattened:
        for key in row:
            if key not in headers:
                headers.append(key)
    rows = [[row.get(h, "") for h in headers] for row in flattened]
    return headers, rows


def _write_tab(service, spreadsheet_id: str, tab_name: str, records: list[dict[str, Any]]) -> None:
    headers, rows = _rows_from_records(records)
    if not headers:
        logger.info("no records for tab %s, skipping", tab_name)
        return

    sheet = service.spreadsheets()
    sheet.values().clear(spreadsheetId=spreadsheet_id, range=f"{tab_name}!A:ZZ").execute()
    sheet.values().update(
        spreadsheetId=spreadsheet_id, range=f"{tab_name}!A1",
        valueInputOption="RAW", body={"values": [headers]},
    ).execute()

    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i:i + BATCH_SIZE]
        sheet.values().append(
            spreadsheetId=spreadsheet_id, range=f"{tab_name}!A2",
            valueInputOption="RAW", insertDataOption="INSERT_ROWS",
            body={"values": batch},
        ).execute()
    logger.info("wrote %s rows to tab %s", len(rows), tab_name)


def export_all_to_sheets(
    startups: list[dict], products: list[dict], research_papers: list[dict],
    jobs: list[dict], news: list[dict], entity_mappings: list[dict],
    settings: Settings | None = None,
) -> None:
    """Populate all six tabs. Safe to re-run (each tab is cleared then
    rewritten, so no duplicate rows accumulate across runs)."""
    settings = settings or get_settings()
    service = _get_sheets_service(settings)
    spreadsheet_id = settings.google_sheets_spreadsheet_id

    tab_data = dict(zip(TAB_NAMES, [startups, products, research_papers, jobs, news, entity_mappings]))
    for tab_name, records in tab_data.items():
        try:
            _write_tab(service, spreadsheet_id, tab_name, records)
        except Exception as exc:  # noqa: BLE001 - one failing tab must not abort the export
            logger.error("failed to write tab %s: %s", tab_name, exc)
