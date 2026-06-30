"""
Unit tests for github_parser.py, using a stubbed requests.Session so no
real network calls are made.
"""
import sys
from pathlib import Path
from typing import Any, Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from github_parser import GitHubProfileParser


class FakeResponse:
    def __init__(self, status_code: int, json_data: Optional[Dict[str, Any]] = None):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._json_data = json_data or {}

    def json(self):
        return self._json_data


class FakeSession:
    """Stub requests.Session that returns canned responses by URL substring."""

    def __init__(self, responses: Dict[str, FakeResponse]):
        self.responses = responses

    def get(self, url, params=None, timeout=None):
        for key, resp in self.responses.items():
            if key in url:
                return resp
        return FakeResponse(404)


def write_urls(tmp_path: Path, lines: list[str]) -> Path:
    path = tmp_path / "github_urls.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


class TestGitHubProfileParser:
    def test_extracts_username_from_full_url(self):
        assert GitHubProfileParser._extract_username("https://github.com/octocat") == "octocat"

    def test_extracts_username_from_bare_username(self):
        assert GitHubProfileParser._extract_username("octocat") == "octocat"

    def test_invalid_url_pattern_returns_none(self):
        assert GitHubProfileParser._extract_username("not a url at all / bad") is None

    def test_valid_profile_is_parsed(self, tmp_path):
        urls_path = write_urls(tmp_path, ["https://github.com/octocat"])
        session = FakeSession({
            "users/octocat/repos": FakeResponse(200, []),
            "users/octocat": FakeResponse(200, {
                "name": "The Octocat",
                "bio": "GitHub mascot",
                "html_url": "https://github.com/octocat",
                "public_repos": 8,
                "email": None,
            }),
        })
        results = GitHubProfileParser(urls_path, session=session).parse()
        assert len(results) == 1
        assert results[0]["name"] == "The Octocat"

    def test_404_username_is_skipped(self, tmp_path):
        urls_path = write_urls(tmp_path, ["nonexistentuser999"])
        session = FakeSession({"users/nonexistentuser999": FakeResponse(404)})
        results = GitHubProfileParser(urls_path, session=session).parse()
        assert results == []

    def test_missing_urls_file_returns_empty(self, tmp_path):
        missing_path = tmp_path / "missing.txt"
        results = GitHubProfileParser(missing_path, session=FakeSession({})).parse()
        assert results == []

    def test_invalid_json_response_is_skipped(self, tmp_path):
        class BadJsonResponse(FakeResponse):
            def json(self):
                raise ValueError("invalid json")

        urls_path = write_urls(tmp_path, ["baduser"])
        session = FakeSession({"users/baduser": BadJsonResponse(200)})
        results = GitHubProfileParser(urls_path, session=session).parse()
        assert results == []
