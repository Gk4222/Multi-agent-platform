from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class CompanyRecord:
    id: int
    company_name: str
    role: str | None = None
    placement_year: int | None = None
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    departments: list[str] = field(default_factory=list)
    programs: list[str] = field(default_factory=list)
    cpi_cutoff: float | None = None
    ctc: float | None = None
    gross_salary: float | None = None
    location: str | None = None
    selection_process: str | None = None
    job_description: str | None = None


@dataclass
class StudentProfile:
    resume_id: str
    skills: list[str] = field(default_factory=list)
    departments: list[str] = field(default_factory=list)
    programs: list[str] = field(default_factory=list)
    cpi: float | None = None
    projects: list[str] = field(default_factory=list)
    experience: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    raw_summary: str = ""


@dataclass
class FeatureBreakdown:
    skill_overlap: float = 0.0
    semantic_fit: float = 0.0
    salary_fit: float = 0.0
    selectivity_fit: float = 0.0
    recency_trend: float = 0.0

    def as_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class MatchResult:
    company: CompanyRecord
    score: float
    features: FeatureBreakdown
    strengths: list[str]
    weaknesses: list[str]
    missing_skills: list[str]
