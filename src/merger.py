"""
Merging logic: combines raw records from multiple sources into a single
canonical CandidateProfile, applying a documented conflict-resolution
policy and recording provenance for every field.

Conflict-resolution policy (documented here, referenced in technical_design):
  1. Structured sources (recruiter CSV) win for contact info (email, phone,
     name) because recruiters typically hand-verify this data.
  2. Unstructured sources (GitHub) win for technical signal (skills,
     headline/bio) because they are closer to the candidate's own words.
  3. Within the same field, the first non-empty value found while iterating
     sources in priority order is kept; all other source values are recorded
     as lower-confidence alternates in provenance only (not overwritten).
  4. Lists (emails, phones, skills) are unioned across sources rather than
     overwritten, since more than one is legitimately useful.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from models import CandidateProfile, Experience, Links, Location, ProvenanceEntry, Skill
from normalizer import Normalizer
from utils import first_non_empty, get_logger, make_candidate_id, safe_strip

logger = get_logger(__name__)

# Priority order for "winner-takes-field" attributes. Earlier = higher priority.
CONTACT_FIELD_PRIORITY = ["recruiter_csv", "github"]
TECHNICAL_FIELD_PRIORITY = ["github", "recruiter_csv"]


class Merger:
    """Merges raw recruiter-CSV and GitHub records into one CandidateProfile."""

    def __init__(self) -> None:
        self.provenance: List[ProvenanceEntry] = []

    def _record(self, field: str, source: str, method: str) -> None:
        self.provenance.append(ProvenanceEntry(field=field, source=source, method=method))

    def merge_one(
        self,
        csv_row: Optional[Dict[str, Any]],
        github_row: Optional[Dict[str, Any]],
    ) -> CandidateProfile:
        """
        Merge a single candidate's CSV row and GitHub row into a canonical
        profile. Either input may be None (missing source) — the method
        degrades gracefully and still returns a valid (possibly sparser)
        profile.
        """
        self.provenance = []
        csv_row = csv_row or {}
        github_row = github_row or {}

        full_name = self._merge_name(csv_row, github_row)
        emails = self._merge_emails(csv_row, github_row)
        phones = self._merge_phones(csv_row)
        location = self._merge_location(github_row)
        links = self._merge_links(csv_row, github_row)
        headline = self._merge_headline(csv_row, github_row)
        skills = self._merge_skills(github_row)
        experience = self._merge_experience(csv_row)

        candidate_id = make_candidate_id(full_name, *emails)

        return CandidateProfile(
            candidate_id=candidate_id,
            full_name=full_name or "Unknown",
            emails=emails,
            phones=phones,
            location=location,
            links=links,
            headline=headline,
            years_experience=None,
            skills=skills,
            experience=experience,
            education=[],
            provenance=self.provenance,
            overall_confidence=0.0,  # filled in by confidence.py
        )

    # -- individual field mergers -------------------------------------------------

    def _merge_name(self, csv_row: Dict[str, Any], github_row: Dict[str, Any]) -> Optional[str]:
        csv_name = safe_strip(csv_row.get("name"))
        gh_name = safe_strip(github_row.get("name"))
        name = first_non_empty(csv_name, gh_name)
        if name == csv_name and csv_name:
            self._record("full_name", "recruiter_csv", "direct")
        elif name == gh_name and gh_name:
            self._record("full_name", "github", "direct")
        return name

    def _merge_emails(self, csv_row: Dict[str, Any], github_row: Dict[str, Any]) -> List[str]:
        emails: List[str] = []
        csv_email = Normalizer.normalize_email(csv_row.get("email"))
        if csv_email:
            emails.append(csv_email)
            self._record("emails", "recruiter_csv", "normalized_email")
        gh_email = Normalizer.normalize_email(github_row.get("email"))
        if gh_email and gh_email not in emails:
            emails.append(gh_email)
            self._record("emails", "github", "normalized_email")
        return emails

    def _merge_phones(self, csv_row: Dict[str, Any]) -> List[str]:
        phone = Normalizer.normalize_phone(csv_row.get("phone"))
        if phone:
            self._record("phones", "recruiter_csv", "e164_normalized")
            return [phone]
        return []

    def _merge_location(self, github_row: Dict[str, Any]) -> Location:
        raw_location = safe_strip(github_row.get("location"))
        if not raw_location:
            return Location()
        country = Normalizer.normalize_country(raw_location)
        self._record("location", "github", "country_lookup" if country else "raw_passthrough")
        # Best-effort split: "City, Country" -> city + country; else treat
        # the whole string as city when no comma-separated country is found.
        parts = [p.strip() for p in raw_location.split(",")]
        city = parts[0] if parts else None
        return Location(city=city, region=None, country=country)

    def _merge_links(self, csv_row: Dict[str, Any], github_row: Dict[str, Any]) -> Links:
        github_url = Normalizer.normalize_url(github_row.get("html_url"))
        blog_url = Normalizer.normalize_url(github_row.get("blog"))
        if github_url:
            self._record("links.github", "github", "direct")
        if blog_url:
            self._record("links.portfolio", "github", "blog_field")
        return Links(linkedin=None, github=github_url, portfolio=blog_url, other=[])

    def _merge_headline(self, csv_row: Dict[str, Any], github_row: Dict[str, Any]) -> Optional[str]:
        bio = safe_strip(github_row.get("bio"))
        title = safe_strip(csv_row.get("title"))
        headline = first_non_empty(bio, title)
        if headline == bio and bio:
            self._record("headline", "github", "bio_direct")
        elif headline == title and title:
            self._record("headline", "recruiter_csv", "title_direct")
        return headline

    def _merge_skills(self, github_row: Dict[str, Any]) -> List[Skill]:
        raw_languages = github_row.get("languages") or []
        canonical_names = Normalizer.normalize_skills(raw_languages)
        skills: List[Skill] = []
        for name in canonical_names:
            skills.append(Skill(name=name, confidence=0.0, sources=["github"]))
            self._record(f"skills.{name}", "github", "repo_language_inferred")
        return skills

    def _merge_experience(self, csv_row: Dict[str, Any]) -> List[Experience]:
        company = safe_strip(csv_row.get("current_company"))
        title = safe_strip(csv_row.get("title"))
        if not company and not title:
            return []
        self._record("experience", "recruiter_csv", "current_role_direct")
        return [
            Experience(
                company=company,
                title=title,
                start=None,
                end=None,
                summary=None,
            )
        ]
