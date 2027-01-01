"""Turn a domain error into the same JSON error body FastAPI already returned."""

from fastapi import HTTPException

from .errors import AppError


def http_error(err: AppError) -> HTTPException:
    """Build the HTTPException a route should raise for this domain error."""
    headers = {"Retry-After": str(err.retry_after)} if err.retry_after else None
    return HTTPException(err.status, err.message, headers=headers)
