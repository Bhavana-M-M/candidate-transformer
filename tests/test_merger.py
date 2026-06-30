"""Unit tests for merger.py — conflict resolution and provenance tracking."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from merger import Merger


class TestMerger:
    def test_csv_only_produces_valid_profile(self):
        csv_row = {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+14155552671",
            "current_company": "Acme",
            "title": "Engineer",
        }
        profile = Merger().merge_one(csv_row, None)
        assert profile.full_name == "Jane Doe"
        assert profile.emails == ["jane@example.com"]
        assert profile.phones == ["+14155552671"]
        assert profile.experience[0].company == "Acme"

    def test_github_only_produces_valid_profile(self):
        github_row = {
            "name": "Linus Torvalds",
            "bio": "Creator of Linux",
            "html_url": "https://github.com/torvalds",
            "languages": ["C", "c", "Python"],
            "location": "Portland, USA",
            "email": None,
        }
        profile = Merger().merge_one(None, github_row)
        assert profile.full_name == "Linus Torvalds"
        assert profile.headline == "Creator of Linux"
        assert profile.links.github == "https://github.com/torvalds"
        # "C" and "c" should de-duplicate to one canonical skill
        skill_names = [s.name for s in profile.skills]
        assert skill_names.count("C") == 1

    def test_both_sources_missing_produces_unknown_name(self):
        profile = Merger().merge_one(None, None)
        assert profile.full_name == "Unknown"
        assert profile.emails == []
        assert profile.provenance == []

    def test_csv_email_preferred_when_both_present_and_distinct(self):
        csv_row = {"name": "Jane Doe", "email": "csv@example.com"}
        github_row = {"name": "Jane Doe", "email": "gh@example.com"}
        profile = Merger().merge_one(csv_row, github_row)
        # Both are valid + distinct -> unioned, with CSV appended first
        assert profile.emails[0] == "csv@example.com"
        assert "gh@example.com" in profile.emails

    def test_malformed_csv_phone_is_dropped_not_invented(self):
        csv_row = {"name": "Jane Doe", "phone": "123"}
        profile = Merger().merge_one(csv_row, None)
        assert profile.phones == []
