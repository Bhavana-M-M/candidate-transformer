"""
Confidence scoring for individual fields and the overall profile.

Policy (documented here, referenced in technical_design):
  - A field sourced from exactly one source gets a base confidence.
  - A field corroborated by 2+ independent sources gets boosted, since
    agreement across sources is the strongest signal we have.
  - Fields with no value are not scored at all (they simply don't
    contribute confidence — "honestly empty" rather than penalized).
  - Overall confidence is the mean of all scored field confidences,
    weighted slightly toward identity fields (name/email) since those
    drive downstream matching.
"""
from __future__ import annotations

from typing import Dict, List

from models import CandidateProfile, ProvenanceEntry, Skill

# Base confidence per originating source type.
SOURCE_BASE_CONFIDENCE = {
    "recruiter_csv": 0.85,
    "github": 0.7,
}

CORROBORATION_BOOST = 0.1
MAX_CONFIDENCE = 0.99

IDENTITY_FIELD_WEIGHT = 1.5
DEFAULT_FIELD_WEIGHT = 1.0


class ConfidenceScorer:
    """Computes per-field and overall confidence scores for a profile."""

    @staticmethod
    def _field_base_confidence(sources: List[str]) -> float:
        if not sources:
            return 0.0
        best = max(SOURCE_BASE_CONFIDENCE.get(s, 0.5) for s in sources)
        if len(set(sources)) > 1:
            best = min(MAX_CONFIDENCE, best + CORROBORATION_BOOST)
        return round(best, 2)

    def score_skills(self, skills: List[Skill]) -> List[Skill]:
        """Assign confidence to each skill based on its source list."""
        scored: List[Skill] = []
        for skill in skills:
            confidence = self._field_base_confidence(skill.sources)
            scored.append(Skill(name=skill.name, confidence=confidence, sources=skill.sources))
        return scored

    def score_overall(self, profile: CandidateProfile) -> float:
        """
        Compute the overall_confidence as a weighted mean across all
        populated top-level fields, using provenance to determine which
        fields have values and from how many sources.
        """
        field_sources: Dict[str, List[str]] = {}
        for entry in profile.provenance:
            base_field = entry.field.split(".")[0]
            field_sources.setdefault(base_field, []).append(entry.source)

        if not field_sources:
            return 0.0

        weighted_sum = 0.0
        weight_total = 0.0
        identity_fields = {"full_name", "emails"}

        for field, sources in field_sources.items():
            conf = self._field_base_confidence(sources)
            weight = IDENTITY_FIELD_WEIGHT if field in identity_fields else DEFAULT_FIELD_WEIGHT
            weighted_sum += conf * weight
            weight_total += weight

        if weight_total == 0:
            return 0.0
        return round(weighted_sum / weight_total, 2)

    def apply(self, profile: CandidateProfile) -> CandidateProfile:
        """Return a copy of the profile with skills and overall_confidence scored."""
        scored_skills = self.score_skills(profile.skills)
        overall = self.score_overall(profile)
        return profile.model_copy(update={"skills": scored_skills, "overall_confidence": overall})
