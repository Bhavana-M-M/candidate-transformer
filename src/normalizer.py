"""
Normalization routines: emails, phone numbers (E.164), dates, skills,
and URLs.

Each normalizer function is pure (input -> output, no side effects) and
returns None on unrecoverable malformed input rather than raising, in
line with the "wrong-but-confident is worse than honestly-empty" principle.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional

import phonenumbers
from dateutil import parser as date_parser

from utils import get_logger, safe_strip

logger = get_logger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Canonical skill name map: lowercase alias -> canonical display form.
# This is intentionally small and extensible; unknown skills pass through
# title-cased rather than being dropped.
SKILL_CANONICAL_MAP = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "golang": "Go",
    "go": "Go",
    "reactjs": "React",
    "react": "React",
    "react.js": "React",
    "nodejs": "Node.js",
    "node": "Node.js",
    "node.js": "Node.js",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "aws": "AWS",
    "html": "HTML",
    "css": "CSS",
    "sql": "SQL",
}


class Normalizer:
    """Stateless collection of field-level normalization routines."""

    @staticmethod
    def normalize_email(raw: Optional[str]) -> Optional[str]:
        """Lowercase and validate an email address; None if malformed."""
        s = safe_strip(raw)
        if not s:
            return None
        s = s.lower()
        if not EMAIL_RE.match(s):
            logger.warning("Discarding malformed email: %r", raw)
            return None
        return s

    @staticmethod
    def normalize_phone(raw: Optional[str], default_region: str = "US") -> Optional[str]:
        """
        Normalize a phone number to E.164 format (e.g. +14155552671).
        Returns None if the number cannot be parsed/validated.
        """
        s = safe_strip(raw)
        if not s:
            return None
        try:
            parsed = phonenumbers.parse(s, default_region)
        except phonenumbers.NumberParseException as exc:
            logger.warning("Could not parse phone number %r: %s", raw, exc)
            return None

        if not phonenumbers.is_valid_number(parsed):
            logger.warning("Phone number failed validation: %r", raw)
            return None

        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    @staticmethod
    def normalize_date(raw: Optional[str]) -> Optional[str]:
        """Normalize a free-form date string to YYYY-MM. None if unparseable."""
        s = safe_strip(raw)
        if not s:
            return None
        if s.lower() in {"present", "current", "now"}:
            return datetime.utcnow().strftime("%Y-%m")
        try:
            parsed = date_parser.parse(s, default=datetime(1900, 1, 1))
        except (ValueError, OverflowError) as exc:
            logger.warning("Could not parse date %r: %s", raw, exc)
            return None
        return parsed.strftime("%Y-%m")

    @staticmethod
    def normalize_skill(raw: Optional[str]) -> Optional[str]:
        """Map a raw skill string to its canonical display name."""
        s = safe_strip(raw)
        if not s:
            return None
        key = s.lower()
        return SKILL_CANONICAL_MAP.get(key, s.title())

    @staticmethod
    def normalize_skills(raw_skills: List[Optional[str]]) -> List[str]:
        """Normalize a list of raw skill strings, de-duplicating canonical names."""
        seen: List[str] = []
        for raw in raw_skills:
            canon = Normalizer.normalize_skill(raw)
            if canon and canon not in seen:
                seen.append(canon)
        return seen

    @staticmethod
    def normalize_url(raw: Optional[str]) -> Optional[str]:
        """Ensure a URL has a scheme; None if input is empty."""
        s = safe_strip(raw)
        if not s:
            return None
        if not re.match(r"^https?://", s, re.IGNORECASE):
            s = f"https://{s}"
        return s

    @staticmethod
    def normalize_country(raw: Optional[str]) -> Optional[str]:
        """
        Best-effort normalization of a free-form location string into an
        ISO-3166 alpha-2 country code. Falls back to None when uncertain
        rather than guessing — avoiding false confidence.
        """
        s = safe_strip(raw)
        if not s:
            return None
        # Minimal lookup table; extend as needed. Unknown -> None (honest gap).
        country_map = {
            "usa": "US", "united states": "US", "u.s.a.": "US", "us": "US",
            "uk": "GB", "united kingdom": "GB", "england": "GB",
            "india": "IN", "germany": "DE", "canada": "CA", "france": "FR",
        }
        for key, code in country_map.items():
            if key in s.lower():
                return code
        return None
