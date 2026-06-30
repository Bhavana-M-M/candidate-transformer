"""
Parser for the unstructured GitHub source, using the public GitHub REST API.

Reads a list of GitHub profile URLs/usernames, fetches profile + repo
data, and returns raw dicts. Network failures, invalid usernames, and
missing fields are all handled gracefully — this source is allowed to
be partially or fully unavailable without crashing the pipeline.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from utils import get_logger, safe_strip

logger = get_logger(__name__)

GITHUB_API_BASE = "https://api.github.com"
REQUEST_TIMEOUT_SECONDS = 10
USERNAME_RE = re.compile(r"github\.com/([A-Za-z0-9-]+)/?$")


class GitHubProfileParser:
    """Fetches and parses public GitHub profile data via the REST API."""

    def __init__(self, urls_path: str | Path, session: Optional[requests.Session] = None) -> None:
        self.urls_path = Path(urls_path)
        self.session = session or requests.Session()

    @staticmethod
    def _extract_username(url_or_username: str) -> Optional[str]:
        """Pull a bare username out of a full GitHub URL or pass it through."""
        url_or_username = url_or_username.strip()
        if not url_or_username:
            return None
        match = USERNAME_RE.search(url_or_username)
        if match:
            return match.group(1)
        # Assume it's already a bare username if no URL pattern matched.
        if "/" not in url_or_username and " " not in url_or_username:
            return url_or_username
        logger.warning("Could not extract a GitHub username from: %s", url_or_username)
        return None

    def _read_urls(self) -> List[str]:
        if not self.urls_path.exists():
            logger.warning("GitHub URLs file not found at %s; skipping source.", self.urls_path)
            return []
        try:
            lines = self.urls_path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            logger.error("Could not read GitHub URLs file %s: %s", self.urls_path, exc)
            return []
        return [safe_strip(line) for line in lines if safe_strip(line)]

    def _fetch_user(self, username: str) -> Optional[Dict[str, Any]]:
        """Fetch a single user's profile data. Returns None on any failure."""
        try:
            resp = self.session.get(
                f"{GITHUB_API_BASE}/users/{username}", timeout=REQUEST_TIMEOUT_SECONDS
            )
        except requests.RequestException as exc:
            logger.error("GitHub API request failed for %s: %s", username, exc)
            return None

        if resp.status_code == 404:
            logger.warning("GitHub username not found: %s", username)
            return None
        if resp.status_code == 403:
            logger.warning("GitHub API rate-limited while fetching %s.", username)
            return None
        if not resp.ok:
            logger.warning(
                "GitHub API returned status %d for %s.", resp.status_code, username
            )
            return None

        try:
            data = resp.json()
        except ValueError:
            logger.error("GitHub API returned invalid JSON for %s.", username)
            return None
        return data

    def _fetch_languages(self, username: str) -> List[str]:
        """
        Best-effort fetch of distinct languages used across a user's repos.
        Failures here are non-fatal; we simply return an empty list.
        """
        try:
            resp = self.session.get(
                f"{GITHUB_API_BASE}/users/{username}/repos",
                params={"per_page": 100},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            logger.warning("Failed to fetch repos for %s: %s", username, exc)
            return []

        if not resp.ok:
            return []

        try:
            repos = resp.json()
        except ValueError:
            return []

        languages = {
            repo.get("language")
            for repo in repos
            if isinstance(repo, dict) and repo.get("language")
        }
        return sorted(languages)

    def parse(self) -> List[Dict[str, Any]]:
        """Return raw GitHub profile dicts for every resolvable username."""
        raw_entries = self._read_urls()
        results: List[Dict[str, Any]] = []

        for entry in raw_entries:
            username = self._extract_username(entry)
            if not username:
                continue

            profile = self._fetch_user(username)
            if profile is None:
                continue

            languages = self._fetch_languages(username)

            results.append(
                {
                    "_source": "github",
                    "_username": username,
                    "name": safe_strip(profile.get("name")),
                    "bio": safe_strip(profile.get("bio")),
                    "company": safe_strip(profile.get("company")),
                    "location": safe_strip(profile.get("location")),
                    "blog": safe_strip(profile.get("blog")),
                    "html_url": safe_strip(profile.get("html_url")),
                    "public_repos": profile.get("public_repos"),
                    "languages": languages,
                    "email": safe_strip(profile.get("email")),
                }
            )

        return results
