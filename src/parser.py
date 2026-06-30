"""
Parser for the structured recruiter CSV source.

Responsible only for reading raw rows from disk and turning them into
plain dictionaries. No normalization or merging happens here — that is
intentionally left to normalizer.py / merger.py so each module has a
single responsibility.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List

from utils import get_logger, safe_strip

logger = get_logger(__name__)

REQUIRED_COLUMNS = {"name", "email", "phone", "current_company", "title"}


class RecruiterCSVParser:
    """Reads a recruiter CSV export into raw candidate dicts."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def parse(self) -> List[Dict[str, Any]]:
        """
        Read the CSV and return a list of raw row dicts.

        Degrades gracefully: a missing file or empty file returns an
        empty list rather than raising, so the overall pipeline can
        continue with whatever sources *are* available.
        """
        if not self.path.exists():
            logger.warning("Recruiter CSV not found at %s; skipping source.", self.path)
            return []

        try:
            with self.path.open(newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames is None:
                    logger.warning("Recruiter CSV %s is empty.", self.path)
                    return []

                missing = REQUIRED_COLUMNS - {c.strip().lower() for c in reader.fieldnames}
                if missing:
                    logger.warning(
                        "Recruiter CSV missing expected columns %s; "
                        "continuing with whatever is present.",
                        missing,
                    )

                rows: List[Dict[str, Any]] = []
                for i, raw_row in enumerate(reader):
                    # Normalize keys to lowercase/stripped so header casing
                    # variance doesn't break lookups downstream.
                    row = {
                        (k.strip().lower() if k else k): safe_strip(v)
                        for k, v in raw_row.items()
                    }
                    if not any(row.values()):
                        logger.debug("Skipping fully empty CSV row at index %d", i)
                        continue
                    row["_source"] = "recruiter_csv"
                    row["_row_index"] = i
                    rows.append(row)
                return rows
        except csv.Error as exc:
            logger.error("Failed to parse recruiter CSV %s: %s", self.path, exc)
            return []
        except OSError as exc:
            logger.error("Could not read recruiter CSV %s: %s", self.path, exc)
            return []
