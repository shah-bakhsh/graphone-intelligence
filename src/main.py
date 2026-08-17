"""CLI entry point. Thin dispatcher - actual logic lives in scripts/*.py so
each pipeline can also be invoked directly (see README "Running X" sections).
"""
from __future__ import annotations

import argparse
import asyncio
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="graphone", description="GraphOne / FrontierAtlas intelligence platform")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ["demo", "research", "news", "jobs", "bulk", "export-sheets", "seed-entities"]:
        sp = sub.add_parser(name)
        sp.add_argument("--limit", type=int, default=None)

    return parser


async def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "demo":
        from scripts.run_all import run_demo
        await run_demo()
    elif args.command == "research":
        from scripts.run_research import main as run_research
        await run_research(limit=args.limit)
    elif args.command == "news":
        from scripts.run_news import main as run_news
        await run_news(limit=args.limit)
    elif args.command == "jobs":
        from scripts.run_jobs import main as run_jobs
        await run_jobs(limit=args.limit)
    elif args.command == "bulk":
        from scripts.run_bulk import main as run_bulk
        await run_bulk(limit=args.limit)
    elif args.command == "export-sheets":
        from scripts.export_sheets import main as export_main
        await export_main()
    elif args.command == "seed-entities":
        from scripts.seed_entities import main as seed_main
        seed_main()
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    from src.observability.logging import setup_logging
    setup_logging()
    parser = build_parser()
    args = parser.parse_args()
    asyncio.run(_dispatch(args))


if __name__ == "__main__":
    main()
