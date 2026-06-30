"""Unit tests for projector.py — runtime-configurable output shaping."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import pytest

from models import CandidateProfile, ProvenanceEntry
from projector import Projector, ProjectionError


def make_profile() -> CandidateProfile:
    return CandidateProfile(
        candidate_id="cand_123",
        full_name="Jane Doe",
        emails=["jane@example.com"],
        phones=["+14155552671"],
        provenance=[ProvenanceEntry(field="full_name", source="recruiter_csv", method="direct")],
        overall_confidence=0.85,
    )


class TestProjector:
    def test_field_subset_selection(self):
        config = {"fields": ["full_name", "emails"], "on_missing": "null"}
        output = Projector(config).project(make_profile())
        assert set(output.keys()) == {"full_name", "emails"}

    def test_field_map_remaps_indexed_path(self):
        config = {
            "fields": [],
            "field_map": {"primary_email": "emails[0]"},
            "on_missing": "null",
        }
        output = Projector(config).project(make_profile())
        assert output["primary_email"] == "jane@example.com"

    def test_on_missing_null_fills_none(self):
        config = {"fields": [], "field_map": {"missing_field": "links.linkedin"}, "on_missing": "null"}
        output = Projector(config).project(make_profile())
        assert output["missing_field"] is None

    def test_on_missing_omit_removes_key(self):
        config = {"fields": [], "field_map": {"missing_field": "links.linkedin"}, "on_missing": "omit"}
        output = Projector(config).project(make_profile())
        assert "missing_field" not in output

    def test_on_missing_error_raises(self):
        config = {"fields": [], "field_map": {"missing_field": "links.linkedin"}, "on_missing": "error"}
        with pytest.raises(ProjectionError):
            Projector(config).project(make_profile())

    def test_include_provenance_false_strips_it(self):
        config = {"fields": ["full_name", "provenance"], "include_provenance": False}
        output = Projector(config).project(make_profile())
        assert "provenance" not in output

    def test_include_confidence_false_strips_it(self):
        config = {"fields": ["full_name", "overall_confidence"], "include_confidence": False}
        output = Projector(config).project(make_profile())
        assert "overall_confidence" not in output
