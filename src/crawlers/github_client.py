"""GitHub API client - the sole authoritative source for star counts and
repository validity (spec section 7). The LLM is NEVER used to guess stars.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.crawlers.http_client import AsyncHttpClient, HttpError
from src.utils.time import utcnow

logger = logging.getLogger("graphone.crawlers.github_client")

GITHUB_API_BASE = "https://api.github.com"
_REPO_URL_RE = re.compile(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")


@dataclass
class GitHubRepoInfo:
    url: str
    stars: Optional[int]
    exists: bool
    checked_at: datetime
    error: Optional[str] = None


def parse_owner_repo(url: str) -> Optional[tuple[str, str]]:
    match = _REPO_URL_RE.search(url)
    if not match:
        return None
    owner, repo = match.group(1), match.group(2).removesuffix(".git")
    return owner, repo


class GitHubClient:
    """Thin wrapper over the GitHub REST API for repo validation + stars."""

    def __init__(self, http_client: AsyncHttpClient, token: Optional[str] = None):
        self.http = http_client
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def get_repo_info(self, repo_url: str) -> GitHubRepoInfo:
        """Validate a candidate GitHub URL and fetch its current star count.

        Handles: invalid URLs, missing/deleted repos (404), and API failures,
        all without raising - callers get a structured result they can log
        and skip on, per the fault-tolerance requirement.
        """
        parsed = parse_owner_repo(repo_url)
        now = utcnow()
        if not parsed:
            return GitHubRepoInfo(url=repo_url, stars=None, exists=False, checked_at=now, error="invalid_url")

        owner, repo = parsed
        api_url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        try:
            resp = await self.http.get(api_url, headers=self._headers())
        except HttpError as exc:
            if exc.status_code == 404:
                return GitHubRepoInfo(url=repo_url, stars=None, exists=False, checked_at=now, error="not_found")
            logger.warning("GitHub API error for %s: %s", repo_url, exc)
            return GitHubRepoInfo(url=repo_url, stars=None, exists=False, checked_at=now, error=str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.warning("GitHub API failure for %s: %s", repo_url, exc)
            return GitHubRepoInfo(url=repo_url, stars=None, exists=False, checked_at=now, error=str(exc))

        try:
            data = resp.json()
        except ValueError:
            return GitHubRepoInfo(url=repo_url, stars=None, exists=False, checked_at=now, error="invalid_json")

        stars = data.get("stargazers_count")
        canonical_url = data.get("html_url", repo_url)
        return GitHubRepoInfo(url=canonical_url, stars=stars, exists=True, checked_at=now)
