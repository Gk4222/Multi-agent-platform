from app.domain.models import StudentProfile, CompanyRecord
from app.domain import scoring, taxonomy


def test_normalize_aliases():
    assert taxonomy.normalize("JS") == "javascript"
    assert taxonomy.normalize("k8s") == "kubernetes"


def test_skill_overlap_and_missing():
    student = StudentProfile(resume_id="x", skills=["python", "sql"])
    company = CompanyRecord(id=1, company_name="Acme",
                            required_skills=["Python", "Docker"], preferred_skills=["SQL"])
    result = scoring.score_company(student, company, semantic_sim=0.5,
                                   salary_ceiling=30.0, max_year=2025)
    assert 0.0 <= result.score <= 1.0
    assert "docker" in result.missing_skills


def test_partial_credit_via_taxonomy():
    # having docker should give partial credit toward kubernetes
    student = StudentProfile(resume_id="x", skills=["docker"])
    company = CompanyRecord(id=2, company_name="B", required_skills=["kubernetes"])
    r = scoring.score_company(student, company, 0.0, 10.0, 2025)
    assert r.features.skill_overlap > 0.0
