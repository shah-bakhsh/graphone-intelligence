"""Exports current database contents to Google Sheets (falls back to local
CSV in data/output/ if credentials are not configured)."""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from src.export.csv_exporter import export_csv
from src.export.google_sheets import SheetsCredentialsUnavailable, export_all_to_sheets
from src.storage.database import get_session
from src.storage.models import EntityMappingModel, JobModel, NewsModel, ProductModel, ResearchPaperModel, StartupModel

logger = logging.getLogger("graphone.scripts.export_sheets")


async def _load_all() -> dict[str, list[dict]]:
    async with get_session() as session:
        startups = [m.payload for m in (await session.execute(select(StartupModel))).scalars()]
        products = [m.payload for m in (await session.execute(select(ProductModel))).scalars()]
        papers = [m.payload for m in (await session.execute(select(ResearchPaperModel))).scalars()]
        jobs = [m.payload for m in (await session.execute(select(JobModel))).scalars()]
        news = [m.payload for m in (await session.execute(select(NewsModel))).scalars()]
        mappings = [
            {"raw_name": m.raw_name, "canonical_name": m.canonical_name, "method": m.method,
             "confidence": m.confidence, "decision": m.decision, "timestamp": str(m.timestamp)}
            for m in (await session.execute(select(EntityMappingModel))).scalars()
        ]
    return {"startups": startups, "products": products, "research_papers": papers,
            "jobs": jobs, "news": news, "entity_mappings": mappings}


async def main() -> None:
    data = await _load_all()
    try:
        export_all_to_sheets(
            data["startups"], data["products"], data["research_papers"],
            data["jobs"], data["news"], data["entity_mappings"],
        )
        print("Exported to Google Sheets.")
    except SheetsCredentialsUnavailable as exc:
        logger.warning("%s - falling back to local CSV export in data/output/", exc)
        for name, records in data.items():
            path = export_csv(records, f"data/output/{name}.csv")
            print(f"Wrote {len(records)} records to {path}")


if __name__ == "__main__":
    asyncio.run(main())
