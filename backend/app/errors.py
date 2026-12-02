"""Centralized error types and exception handlers returning the standard JSON envelope.

Messages are always fixed safe strings chosen by us. Never echo exc.detail, str(exc),
stack traces, SQL, file paths, or raw user input back to clients.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("dawai")

CODE_FILE_TOO_LARGE = "FILE_TOO_LARGE"
CODE_UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
CODE_LOW_IMAGE_QUALITY = "LOW_IMAGE_QUALITY"
CODE_VISION_UNAVAILABLE = "VISION_UNAVAILABLE"

STATUS_CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    413: "FILE_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    501: "NOT_IMPLEMENTED",
    503: "SERVICE_UNAVAILABLE",
}

STATUS_MESSAGES = {
    400: "Malformed request.",
    404: "The requested resource was not found.",
    405: "This HTTP method is not allowed.",
    413: "Request body is too large.",
    415: "Unsupported media type.",
    422: "The request contains invalid fields.",
    429: "Too many requests. Please slow down.",
    500: "Something went wrong. Please try again.",
    501: "This endpoint is not implemented yet.",
    503: "Service is temporarily unavailable.",
}

VALIDATION_TYPE_MESSAGES = {
    "missing": "This field is required.",
    "extra_forbidden": "Unexpected field is not allowed.",
    "int_parsing": "Must be a valid integer.",
    "int_type": "Must be a valid integer.",
    "float_parsing": "Must be a valid number.",
    "bool_parsing": "Must be a valid boolean.",
    "string_type": "Must be a valid string.",
    "string_too_short": "Value is too short.",
    "string_too_long": "Value is too long.",
    "greater_than_equal": "Value is below the minimum allowed.",
    "less_than_equal": "Value exceeds the maximum allowed.",
    "greater_than": "Value is below the minimum allowed.",
    "less_than": "Value exceeds the maximum allowed.",
    "literal_error": "Value is not one of the allowed options.",
    "json_invalid": "Request body is not valid JSON.",
}


class AppError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details: list[dict] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []
        self.headers = headers


def error_response(
    status: int,
    code: str,
    message: str,
    details=None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "success": False,
            "error": {"code": code, "message": message, "details": details or []},
        },
        headers=headers,
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return error_response(
            exc.status, exc.code, exc.message, exc.details, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            field = ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path"))
            safe_msg = VALIDATION_TYPE_MESSAGES.get(str(err.get("type", "")), "Invalid value.")
            details.append({"field": field or None, "message": safe_msg})
        return error_response(
            422, "VALIDATION_ERROR", "The request contains invalid fields.", details
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = STATUS_CODES.get(exc.status_code, "ERROR")
        message = STATUS_MESSAGES.get(exc.status_code, "Request failed.")
        return error_response(exc.status_code, code, message)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        # Log type + request id only: never message content, stack traces go to logs not clients.
        req_id = str(getattr(request.state, "request_id", "-")).replace("\r", "").replace("\n", "")
        log.exception("unhandled error request_id=%s", req_id)
        return error_response(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
