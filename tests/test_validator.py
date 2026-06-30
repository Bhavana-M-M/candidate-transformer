"""Unit tests for validator.py — canonical and projected-output validation."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import pytest

from validator import Validator, ProfileValidationError


class TestValidateCanonical:
    def test_valid_minimal_data_passes(self):
        data = {"candidate_id": "cand_1", "full_name": "Jane Doe"}
        profile = Validator.validate_canonical(data)
        assert profile.full_name == "Jane Doe"

    def test_missing_required_field_raises(self):
        data = {"full_name": "Jane Doe"}  # missing candidate_id
        with pytest.raises(ProfileValidationError):
            Validator.validate_canonical(data)

    def test_invalid_country_code_raises(self):
        data = {
            "candidate_id": "cand_1",
            "full_name": "Jane Doe",
            "location": {"country": "USA"},  # not alpha-2
        }
        with pytest.raises(ProfileValidationError):
            Validator.validate_canonical(data)


class TestValidateProjected:
    def test_valid_projected_dict_passes(self):
        data = {"full_name": "Jane Doe", "emails": ["jane@example.com"]}
        result = Validator.validate_projected(data, ["full_name", "emails"])
        assert result["full_name"] == "Jane Doe"

    def test_empty_projected_dict_passes(self):
        result = Validator.validate_projected({}, [])
        assert result == {}
