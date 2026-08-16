"""Playwright-backed browser fetcher for JavaScript-heavy pages.

Used only where a legitimate structured source (API/RSS) is unavailable and
the page genuinely requires JS execution to render content (spec section
21). This module deliberately does NOT implement CAPTCHA solving or any
anti-bot circumvention: challenge pages are detected and reported so the
caller can fall back to an alternative source or skip gracefully.
"""
from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger("graphone.crawlers.browser")

_CHALLENGE_MARKERS = [
    "checking your browser",
    "cf-browser-verification",
    "attention required",
    "captcha",
    "please verify you are a human",
    "ddos protection by",
]


class ChallengePageDetected(Exception):
    """Raised when a bot-challenge page is detected instead of real content."""


async def fetch_rendered_html(url: str, wait_selector: Optional[str] = None, timeout_ms: int = 30000) -> str:
    """Fetch a page's fully-rendered HTML using headless Chromium.

    Raises ChallengePageDetected if the response looks like a bot-challenge
    page rather than real content, so callers can log/skip/fallback instead
    of retrying indefinitely against a wall.
    """
    from playwright.async_api import async_playwright  # local import: optional heavy dependency

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(user_agent=(
                "Mozilla/5.0 GraphOneIntelligenceBot/1.0 (+research/demo use)"
            ))
            await page.goto(url, timeout=timeout_ms, wait_until="networkidle")
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=timeout_ms)
                except Exception:  # noqa: BLE001
                    logger.warning("wait_selector %r not found on %s", wait_selector, url)
            html = await page.content()
        finally:
            await browser.close()

    lowered = html.lower()
    if any(marker in lowered for marker in _CHALLENGE_MARKERS):
        raise ChallengePageDetected(f"Bot-challenge page detected at {url}")

    return html
