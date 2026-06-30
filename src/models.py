"""
Pydantic models defining the canonical candidate profile schema.

These models are the single source of truth for validation. Every
profile produced by the pipeline must pass `CandidateProfile.model_validate`
before being written to disk.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class Location(BaseModel):
    """Geographic location of a candidate."""
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None  # ISO-3166 alpha-2

    @field_validator("country")
    @classmethod
    def validate_country_code(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and (len(v) != 2 or not v.isalpha()):
            raise ValueError(f"country must be ISO-3166 alpha-2, got: {v}")
        return v.upper() if v else v


class Links(BaseModel):
    """External profile links for a candidate."""
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: List[str] = Field(default_factory=list)


class Skill(BaseModel):
    """A single normalized skill with confidence and provenance."""
    name: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: List[str] = Field(default_factory=list)


class Experience(BaseModel):
    """A single work experience entry."""
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None  # YYYY-MM
    end: Optional[str] = None    # YYYY-MM
    summary: Optional[str] = None


class Education(BaseModel):
    """A single education entry."""
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None


class ProvenanceEntry(BaseModel):
    """Tracks where a field's value came from and how it was derived."""
    field: str
    source: str
    method: str


class CandidateProfile(BaseModel):
    """
    The canonical candidate profile.

    This is the internal, fully-populated record. The runtime config
    (see projector.py) decides what subset of this gets exposed.
    """
    candidate_id: str
    full_name: str
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    location: Location = Field(default_factory=Location)
    links: Links = Field(default_factory=Links)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[Skill] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    provenance: List[ProvenanceEntry] = Field(default_factory=list)
    overall_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
