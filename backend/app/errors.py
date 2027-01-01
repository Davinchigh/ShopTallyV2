"""Domain errors raised by services.

Routes catch these and turn them into HTTP responses. Services stay free of FastAPI,
so a missing product or a short shelf is a shop rule, not a web detail.
"""


class AppError(Exception):
    """A shop rule failed. `status` is the HTTP code the route should return."""

    def __init__(self, message: str, status: int = 400, retry_after: int | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.retry_after = retry_after


class NotFound(AppError):
    """The shop asked for a row it does not own, or that does not exist."""

    def __init__(self, message: str):
        super().__init__(message, 404)


class Conflict(AppError):
    """The request clashes with current stock, a duplicate key, or payment state."""

    def __init__(self, message: str):
        super().__init__(message, 409)


class Invalid(AppError):
    """The request is well formed JSON but breaks a shop rule, such as a cash sale with a MoMo reference."""

    def __init__(self, message: str):
        super().__init__(message, 422)


class Unauthorized(AppError):
    """The caller is not allowed to do this, for example a webhook with a bad signature."""

    def __init__(self, message: str):
        super().__init__(message, 401)


class TooMany(AppError):
    """A rate limit was hit. `retry_after` is seconds until another try may go ahead."""

    def __init__(self, message: str, retry_after: int | None = None):
        super().__init__(message, 429, retry_after)


class TooLarge(AppError):
    """The upload is bigger than the API will read."""

    def __init__(self, message: str):
        super().__init__(message, 413)


class BadGateway(AppError):
    """An outside payment provider could not be reached or refused the call."""

    def __init__(self, message: str):
        super().__init__(message, 502)
