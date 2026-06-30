"""
Projection layer: reshapes the canonical CandidateProfile into the
runtime-configured output shape, per config.json.

This is the only module aware of "what the output looks like" — the
canonical record (models.py) never changes shape based on config. That
separation is what lets us support arbitrary output configs without
touching pipeline code.

Supported config keys:
  - "fields": list of canonical field names to include (top-level).
  - "field_map": dict mapping an *output key* -> a canonical dotted/indexed
    path to pull the value from (e.g. "primary_email": "emails[0]").
  - "normalize": dict mapping a field name -> normalization strategy
    (kept for documentation purposes; actual normalization already
    happened upstream in normalizer.py, so this acts as a pass-through
    flag rather than re-normalizing here).
  - "include_provenance": bool, whether to include the provenance field.
  - "include_confidence": bool, whether to include confidence/overall_confidence.
  - "on_missing": "null" | "omit" | "error" — behavior when a configured
    field/path resolves to nothing.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from models import CandidateProfile
from utils import get_logger

logger = get_logger(__name__)

ON_MISSING_OPTIONS = {"null", "omit", "error"}

_INDEX_RE = re.compile(r"^([A-Za-z_]+)\[(\d+)\]$")


class ProjectionError(Exception):
    """Raised when on_missing is 'error' and a required path is absent."""


class Projector:
    """Projects a canonical profile into a config-shaped output dict."""

    def __init__(self, config: Dict[str, Any]) -> None:
        self.fields: List[str] = config.get("fields", [])
        self.field_map: Dict[str, str] = config.get("field_map", {})
        self.include_provenance: bool = config.get("include_provenance", True)
        self.include_confidence: bool = config.get("include_confidence", True)
        on_missing = config.get("on_missing", "null")
        if on_missing not in ON_MISSING_OPTIONS:
            logger.warning("Invalid on_missing %r; defaulting to 'null'.", on_missing)
            on_missing = "null"
        self.on_missing: str = on_missing

    @staticmethod
    def _resolve_path(data: Dict[str, Any], path: str) -> Any:
        """
        Resolve a simple dotted/indexed path against a dict, e.g.
        'emails[0]' or 'links.github'. Returns None if any segment is
        missing rather than raising, so callers can apply on_missing policy.
        """
        current: Any = data
        for segment in path.split("."):
            match = _INDEX_RE.match(segment)
            if match:
                key, idx = match.group(1), int(match.group(2))
                current = current.get(key) if isinstance(current, dict) else None
                if isinstance(current, list) and len(current) > idx:
                    current = current[idx]
                else:
                    return None
            else:
                current = current.get(segment) if isinstance(current, dict) else None
            if current is None:
                return None
        return current

    def _handle_missing(self, output: Dict[str, Any], key: str) -> None:
        if self.on_missing == "null":
            output[key] = None
        elif self.on_missing == "omit":
            output.pop(key, None)
        elif self.on_missing == "error":
            raise ProjectionError(f"Required field/path '{key}' resolved to no value.")

    def project(self, profile: CandidateProfile) -> Dict[str, Any]:
        """Build the final output dict according to the runtime config."""
        canonical = profile.model_dump(mode="json")
        output: Dict[str, Any] = {}

        # 1) Direct field selection.
        for field in self.fields:
            if field == "provenance" and not self.include_provenance:
                continue
            if field == "overall_confidence" and not self.include_confidence:
                continue
            value = canonical.get(field)
            output[field] = value
            if value is None:
                self._handle_missing(output, field)

        # 2) Remapped/renamed fields from field_map (e.g. "primary_email").
        for output_key, source_path in self.field_map.items():
            value: Optional[Any] = self._resolve_path(canonical, source_path)
            output[output_key] = value
            if value is None:
                self._handle_missing(output, output_key)

        # 3) Strip provenance/confidence if toggled off but accidentally
        # present (defensive; covers configs that list them anyway).
        if not self.include_provenance:
            output.pop("provenance", None)
        if not self.include_confidence:
            output.pop("overall_confidence", None)

        return output
