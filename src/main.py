"""
Entry point for the Multi-Source Candidate Data Transformer.

Pipeline stages (see technical_design.pdf for full rationale):
    detect -> extract -> normalize -> merge -> confidence ->
    project-to-output -> validate -> export

Usage:
    python src/main.py --config config.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from confidence import ConfidenceScorer
from github_parser import GitHubProfileParser
from merger import Merger
from parser import RecruiterCSVParser
from projector import ProjectionError, Projector
from utils import get_logger
from validator import ProfileValidationError, Validator

logger = get_logger(__name__)

DEFAULT_INPUT_DIR = Path("input")
DEFAULT_OUTPUT_PATH = Path("output/profile.json")


def load_config(config_path: str) -> Dict[str, Any]:
    """Load and lightly validate the runtime config.json."""
    path = Path(config_path)
    if not path.exists():
        logger.error("Config file not found at %s; using built-in defaults.", path)
        return {}
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        logger.error("Config file %s is not valid JSON (%s); using defaults.", path, exc)
        return {}


def build_candidates(csv_rows: List[Dict[str, Any]], github_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Pair up CSV rows and GitHub rows for the same candidate.

    Matching policy: match by case-insensitive full name when available,
    since that is the only field guaranteed to exist in both sources for
    this assignment's sample data. Unmatched rows still produce a
    (possibly sparser) profile rather than being dropped.
    """
    github_by_name = {
        (row.get("name") or "").strip().lower(): row
        for row in github_rows
        if row.get("name")
    }
    used_github_names: set[str] = set()
    pairs: List[Dict[str, Any]] = []

    for csv_row in csv_rows:
        name_key = (csv_row.get("name") or "").strip().lower()
        github_row = github_by_name.get(name_key)
        if github_row:
            used_github_names.add(name_key)
        pairs.append({"csv": csv_row, "github": github_row})

    # Any GitHub rows with no matching CSV row still become their own profile.
    for name_key, github_row in github_by_name.items():
        if name_key not in used_github_names:
            pairs.append({"csv": None, "github": github_row})

    return pairs


def run_pipeline(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Run the full pipeline and return a list of projected, validated profiles."""
    input_dir = Path(config.get("input_dir", DEFAULT_INPUT_DIR))
    csv_path = input_dir / "recruiter.csv"
    github_urls_path = input_dir / "github_urls.txt"

    csv_rows = RecruiterCSVParser(csv_path).parse()
    github_rows = GitHubProfileParser(github_urls_path).parse()

    if not csv_rows and not github_rows:
        logger.warning("Both sources are empty/missing. Producing no profiles.")
        return []

    merger = Merger()
    scorer = ConfidenceScorer()
    projector = Projector(config)

    results: List[Dict[str, Any]] = []
    for pair in build_candidates(csv_rows, github_rows):
        try:
            canonical_profile = merger.merge_one(pair["csv"], pair["github"])
            canonical_profile = Validator.validate_canonical(
                canonical_profile.model_dump(mode="json")
            )
            scored_profile = scorer.apply(canonical_profile)

            projected = projector.project(scored_profile)
            validated_projected = Validator.validate_projected(projected, list(projected.keys()))
            results.append(validated_projected)
        except ProfileValidationError as exc:
            logger.error("Skipping a candidate due to validation failure: %s", exc)
            continue
        except ProjectionError as exc:
            logger.error("Skipping a candidate due to projection error: %s", exc)
            continue

    return results


def write_output(profiles: List[Dict[str, Any]], output_path: Path) -> None:
    """Write the produced profiles to disk as JSON, creating dirs as needed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)
    logger.info("Wrote %d profile(s) to %s", len(profiles), output_path)


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Multi-Source Candidate Data Transformer CLI"
    )
    parser.add_argument(
        "--config", required=True, help="Path to config.json controlling output shape."
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_PATH),
        help="Path to write the resulting JSON (default: output/profile.json).",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    config = load_config(args.config)
    profiles = run_pipeline(config)
    write_output(profiles, Path(args.output))
    print(json.dumps(profiles, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
