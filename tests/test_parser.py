"""Unit tests for parser.py (RecruiterCSVParser) — including edge cases."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from parser import RecruiterCSVParser


def write_csv(tmp_path: Path, content: str) -> Path:
    csv_path = tmp_path / "recruiter.csv"
    csv_path.write_text(content, encoding="utf-8")
    return csv_path


class TestRecruiterCSVParser:
    def test_parses_valid_rows(self, tmp_path):
        content = (
            "name,email,phone,current_company,title\n"
            "Jane Doe,jane@example.com,+14155552671,Acme,Engineer\n"
        )
        path = write_csv(tmp_path, content)
        rows = RecruiterCSVParser(path).parse()
        assert len(rows) == 1
        assert rows[0]["name"] == "Jane Doe"
        assert rows[0]["_source"] == "recruiter_csv"

    def test_missing_file_returns_empty_list(self, tmp_path):
        missing_path = tmp_path / "does_not_exist.csv"
        rows = RecruiterCSVParser(missing_path).parse()
        assert rows == []

    def test_empty_file_returns_empty_list(self, tmp_path):
        path = write_csv(tmp_path, "")
        rows = RecruiterCSVParser(path).parse()
        assert rows == []

    def test_fully_empty_row_is_skipped(self, tmp_path):
        content = (
            "name,email,phone,current_company,title\n"
            ",,,,\n"
            "Jane Doe,jane@example.com,,,\n"
        )
        path = write_csv(tmp_path, content)
        rows = RecruiterCSVParser(path).parse()
        assert len(rows) == 1
        assert rows[0]["name"] == "Jane Doe"

    def test_missing_expected_columns_does_not_crash(self, tmp_path):
        content = "foo,bar\nbaz,qux\n"
        path = write_csv(tmp_path, content)
        rows = RecruiterCSVParser(path).parse()
        assert len(rows) == 1  # still parses, just logs a warning
