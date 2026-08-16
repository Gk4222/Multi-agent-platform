"""
Schema mapping layer.

The existing `placement_agent` DB is the source of truth, but its exact table and
column names are project-specific. Instead of hardcoding guesses, all SQL is built
from this mapping. Point these at your real table/columns (or set them via env) and
every query adapts -- no business logic changes.

Use `python -m app.db.introspect` to print your real tables/columns, then edit here.
"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CompanySchema:
    table: str = "placements"                 # <-- your table name
    id: str = "id"
    company_name: str = "company_name"
    placement_year: str = "placement_year"
    role: str = "role"
    job_description: str = "job_description"
    required_skills: str = "required_skills"
    preferred_skills: str = "preferred_skills"
    programs: str = "programs"
    departments: str = "departments"
    cpi_cutoff: str = "cpi_cutoff"
    selection_process: str = "selection_process"
    ctc: str = "ctc"
    gross_salary: str = "gross_salary"
    location: str = "location"

    # Columns that must exist for a given logical read. Used by the graceful
    # health check to tell you which mapping entries don't match your DB yet.
    def all_columns(self) -> list[str]:
        return [
            self.id, self.company_name, self.placement_year, self.role,
            self.job_description, self.required_skills, self.preferred_skills,
            self.programs, self.departments, self.cpi_cutoff,
            self.selection_process, self.ctc, self.gross_salary, self.location,
        ]


COMPANY = CompanySchema()
