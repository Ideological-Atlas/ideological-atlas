from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import logger


class ApiError(Exception):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_message = "A server error occurred."
    error_type = "ApiError"

    def __init__(self, message: str | None = None, **extra: Any) -> None:
        self.message = message or self.default_message
        self.extra = extra
        super().__init__(self.message)

    def to_payload(self) -> dict[str, Any]:
        return {
            "message": self.message,
            "detail": self.message,
            "type": self.error_type,
            **self.extra,
        }


class BadRequestError(ApiError):
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "Bad request exception"
    error_type = "BadRequestException"


class PaymentRequiredError(ApiError):
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    default_message = "Payment required exception"
    error_type = "PaymentRequiredException"


class ForbiddenError(ApiError):
    status_code = status.HTTP_403_FORBIDDEN
    default_message = "Forbidden exception"
    error_type = "ForbiddenException"


class NotFoundError(ApiError):
    status_code = status.HTTP_404_NOT_FOUND
    default_message = "Not found exception"
    error_type = "NotFoundException"


class NotAcceptableError(ApiError):
    status_code = status.HTTP_406_NOT_ACCEPTABLE
    default_message = "Not acceptable exception"
    error_type = "NotAcceptableException"


class ConflictError(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_message = "Conflict exception"
    error_type = "ConflictException"


class PreconditionFailedError(ApiError):
    status_code = status.HTTP_412_PRECONDITION_FAILED
    default_message = "Precondition failed exception"
    error_type = "PreconditionFailedException"


class TooEarlyError(ApiError):
    status_code = status.HTTP_425_TOO_EARLY
    default_message = "Too early exception"
    error_type = "TooEarlyException"


class UnauthorizedError(ApiError):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_message = "Authentication credentials were not provided."
    error_type = "NotAuthenticated"


def error_response(status_code: int, message: str, error_type: str, **extra: Any) -> JSONResponse:
    payload: dict[str, Any] = {"message": message, "detail": message, "type": error_type, **extra}
    return JSONResponse(status_code=status_code, content=payload)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        field_errors: dict[str, list[str]] = {}
        for error in exc.errors():
            location = [part for part in error["loc"] if part not in ("body", "query", "path")]
            field = ".".join(str(part) for part in location) or "non_field_errors"
            field_errors.setdefault(field, []).append(error["msg"])

        message = "Invalid input."
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "message": message,
                "detail": message,
                "type": "ValidationError",
                **field_errors,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Error"
        return error_response(exc.status_code, message, "HTTPException")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Only the route goes to the log: queries and bodies can carry personal data.
        logger.error(
            "Unhandled error in %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
            exc_info=exc,
        )
        return error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "A server error occurred.",
            type(exc).__name__,
        )
