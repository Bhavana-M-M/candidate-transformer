"""Unit tests for confidence.py — field and overall confidence scoring."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from confidence import ConfidenceScorer
from models import CandidateProfile, ProvenanceEntry, Skill


class TestConfidenceScorer:
    def test_single_source_skill_gets_base_confidence(self):
        skills = [Skill(name="Python", confidence=0.0, sources=["github"])]
        scored = ConfidenceScorer().score_skills(skills)
        assert scored[0].confidence == 0.7

    def test_corroborated_skill_gets_boosted(self):
        skills = [Skill(name="Python", confidence=0.0, sources=["github", "recruiter_csv"])]
        scored = ConfidenceScorer().score_skills(skills)
        assert scored[0].confidence == 0.95  # 0.85 base + 0.10 boost

    def test_empty_provenance_gives_zero_overall_confidence(self):
        profile = CandidateProfile(candidate_id="x", full_name="Unknown")
        assert ConfidenceScorer().score_overall(profile) == 0.0

    def test_identity_fields_are_weighted_higher(self):
        profile = CandidateProfile(
            candidate_id="x",
            full_name="Jane Doe",
            provenance=[
                ProvenanceEntry(field="full_name", source="recruiter_csv", method="direct"),
                ProvenanceEntry(field="headline", source="github", method="bio_direct"),
            ],
        )
        overall = ConfidenceScorer().score_overall(profile)
        # full_name (0.85, weight 1.5) + headline (0.7, weight 1.0) -> weighted mean
        expected = round((0.85 * 1.5 + 0.7 * 1.0) / 2.5, 2)
        assert overall == expected

    def test_apply_returns_updated_profile_copy(self):
        profile = CandidateProfile(
            candidate_id="x",
            full_name="Jane Doe",
            skills=[Skill(name="Go", confidence=0.0, sources=["github"])],
            provenance=[ProvenanceEntry(field="full_name", source="recruiter_csv", method="direct")],
        )
        scored = ConfidenceScorer().apply(profile)
        assert scored.skills[0].confidence == 0.7
        assert scored.overall_confidence > 0.0
        # original is untouched
        assert profile.overall_confidence == 0.0
