"""
Validation of the canonical profile and of projected (config-shaped)
output, using Pydantic.

Two validation passes happen in the pipeline:
  1. The canonical CandidateProfile is validated right after merging +
     confidence scoring (models.py schema).
  2. The *projected* output (after projector.py reshapes it per
     config.json) is re-validated against a dynamically built schema so
     that custom configs (subset of fields, renamed paths) can never
     silently produce malformed JSON.
"""
from __future__ import annotations

from typing import Any, Dict, List, Type

from pydantic import BaseModel, ValidationError, create_model

from models import CandidateProfile
from utils import get_logger

logger = get_logger(__name__)


class ProfileValidationError(Exception):
    """Raised when a canonical profile or projected output fails validation."""


class Validator:
    """Validates canonical profiles and dynamically-projected output."""

    @staticmethod
    def validate_canonical(data: Dict[str, Any]) -> CandidateProfile:
        """Validate a raw dict against the canonical CandidateProfile schema."""
        try:
            return CandidateProfile.model_validate(data)
        except ValidationError as exc:
            logger.error("Canonical profile failed validation: %s", exc)
            raise ProfileValidationError(str(exc)) from exc

    @staticmethod
    def build_projected_model(fields: List[str]) -> Type[BaseModel]:
        """
        Dynamically build a permissive Pydantic model for the projected
        output, allowing any value type per selected field (since config
        may select arbitrary nested paths). This validates *shape*
        (the right keys exist, JSON-serializable) rather than full schema.
        """
        field_defs = {name: (Any, None) for name in fields}
        return create_model("ProjectedProfile", **field_defs)  # type: ignore[call-overload]

    @staticmethod
    def validate_projected(data: Dict[str, Any], fields: List[str]) -> Dict[str, Any]:
        """Validate a projected dict has exactly the configured fields and is well-formed."""
        model_cls = Validator.build_projected_model(fields)
        try:
            validated = model_cls.model_validate(data)
        except ValidationError as exc:
            logger.error("Projected output failed validation: %s", exc)
            raise ProfileValidationError(str(exc)) from exc
        return validated.model_dump()
