"""Domain exceptions, mapped centrally to HTTP responses in the API layer."""
from __future__ import annotations


class DomainError(Exception):
    status_code = 400
    code = "domain_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class DependencyUnavailableError(DomainError):
    """Raised when an optional backing service (DB/LLM/cache) is not reachable."""
    status_code = 503
    code = "dependency_unavailable"
