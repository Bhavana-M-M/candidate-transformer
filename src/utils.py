"""
Small shared utility helpers used across the pipeline.

Keeping these in one place avoids duplicated logic for logging,
safe-get patterns, and ID generation.
"""
from __future__ import annotations

import hashlib
import logging
import sys
from typing import Any, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)


def safe_strip(value: Optional[Any]) -> Optional[str]:
    """Return a stripped string, or None if input is empty/whitespace/None."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None


def make_candidate_id(*parts: Optional[str]) -> str:
    """
    Deterministically derive a candidate_id from identifying parts
    (e.g. name + email). Same inputs always produce the same ID,
    which keeps the pipeline reproducible.
    """
    joined = "|".join(safe_strip(p) or "" for p in parts).lower()
    digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return f"cand_{digest[:12]}"


def first_non_empty(*values: Optional[str]) -> Optional[str]:
    """Return the first non-None, non-empty value, else None."""
    for v in values:
        s = safe_strip(v)
        if s:
            return s
    return None
