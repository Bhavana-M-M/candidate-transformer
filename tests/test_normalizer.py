"""Unit tests for normalizer.py — emails, phones, dates, skills, URLs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from normalizer import Normalizer


class TestNormalizeEmail:
    def test_valid_email_is_lowercased(self):
        assert Normalizer.normalize_email("Jane.DOE@Example.com") == "jane.doe@example.com"

    def test_malformed_email_returns_none(self):
        assert Normalizer.normalize_email("john.smith@example") is None

    def test_none_input_returns_none(self):
        assert Normalizer.normalize_email(None) is None

    def test_empty_string_returns_none(self):
        assert Normalizer.normalize_email("   ") is None


class TestNormalizePhone:
    def test_valid_us_number_to_e164(self):
        assert Normalizer.normalize_phone("+1 415-555-2671") == "+14155552671"

    def test_valid_number_with_default_region(self):
        assert Normalizer.normalize_phone("(415) 555-2671", default_region="US") == "+14155552671"

    def test_invalid_short_number_returns_none(self):
        assert Normalizer.normalize_phone("123") is None

    def test_none_input_returns_none(self):
        assert Normalizer.normalize_phone(None) is None


class TestNormalizeDate:
    def test_standard_date_string(self):
        assert Normalizer.normalize_date("January 2020") == "2020-01"

    def test_present_keyword(self):
        result = Normalizer.normalize_date("Present")
        assert len(result) == 7 and result[4] == "-"

    def test_unparseable_date_returns_none(self):
        assert Normalizer.normalize_date("not a date at all !!") is None

    def test_none_input_returns_none(self):
        assert Normalizer.normalize_date(None) is None


class TestNormalizeSkill:
    def test_known_alias_maps_to_canonical(self):
        assert Normalizer.normalize_skill("js") == "JavaScript"

    def test_unknown_skill_title_cased(self):
        assert Normalizer.normalize_skill("rust") == "Rust"

    def test_none_returns_none(self):
        assert Normalizer.normalize_skill(None) is None


class TestNormalizeSkillsList:
    def test_deduplicates_by_canonical_name(self):
        result = Normalizer.normalize_skills(["js", "JavaScript", "Python", "py"])
        assert result == ["JavaScript", "Python"]

    def test_empty_list_returns_empty(self):
        assert Normalizer.normalize_skills([]) == []


class TestNormalizeUrl:
    def test_adds_https_scheme_when_missing(self):
        assert Normalizer.normalize_url("github.com/octocat") == "https://github.com/octocat"

    def test_preserves_existing_scheme(self):
        assert Normalizer.normalize_url("http://example.com") == "http://example.com"

    def test_none_returns_none(self):
        assert Normalizer.normalize_url(None) is None


class TestNormalizeCountry:
    def test_known_country_alias(self):
        assert Normalizer.normalize_country("San Francisco, USA") == "US"

    def test_unknown_country_returns_none(self):
        assert Normalizer.normalize_country("Mars Colony 1") is None

    def test_none_returns_none(self):
        assert Normalizer.normalize_country(None) is None
