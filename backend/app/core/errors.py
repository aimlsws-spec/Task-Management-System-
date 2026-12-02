import logging
import re

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("tms.errors")


class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, details: dict | None = None):
        self.code, self.message, self.status, self.details = code, message, status, details or {}


def NotFound(what: str = "Resource") -> AppError:  # noqa: N802
    # Also used for out-of-scope objects, so existence is not leaked.
    return AppError("NOT_FOUND", f"{what} not found", 404)


def Forbidden(message: str = "You do not have permission to perform this action") -> AppError:  # noqa: N802
    return AppError("FORBIDDEN_ACTION", message, 403)


def Unauthorized(message: str = "Please sign in to continue") -> AppError:  # noqa: N802
    return AppError("UNAUTHENTICATED", message, 401)


def Conflict(code: str, message: str) -> AppError:  # noqa: N802
    return AppError(code, message, 409)


def _body(request: Request, code: str, message: str, details: dict | None = None) -> dict:
    return {
        "code": code,
        "message": message,
        "details": details or {},
        "request_id": getattr(request.state, "request_id", None),
    }


def _human_field_label(loc: list | tuple) -> str:
    parts = [p for p in loc if p not in ("body", "query", "path")]
    if not parts:
        return "Input"
    cleaned: list[str] = []
    for p in parts:
        if isinstance(p, int):
            cleaned.append(f"#{p + 1}")
        else:
            s = str(p).replace("_id", "").replace("_", " ").strip()
            cleaned.append(s.capitalize() if not cleaned else s)
    return " ".join(cleaned)


def _human_validation_msg(raw: str, err_type: str = "") -> str:
    msg = re.sub(r"^Value error,\s*", "", raw or "").strip()
    low = msg.lower()
    if err_type == "missing" or low == "field required":
        return "This field is required"
    if err_type == "extra_forbidden" or "extra inputs are not permitted" in low:
        return "This extra field is not allowed"
    if "not a valid email address" in low:
        return "Enter a valid email address"
    if err_type.startswith("date_") or "valid date" in low:
        return "Enter a valid date (YYYY-MM-DD)"
    return msg[:1].upper() + msg[1:] if msg else "Invalid value"


def _format_validation_errors(exc: RequestValidationError) -> tuple[str, list[dict]]:
    errs: list[dict] = []
    readable: list[str] = []
    for e in exc.errors():
        loc = list(e.get("loc") or [])
        field = _human_field_label(loc)
        msg = _human_validation_msg(str(e.get("msg") or ""), str(e.get("type") or ""))
        errs.append({"loc": loc, "field": field, "msg": msg})
        readable.append(f"{field}: {msg}" if field != "Input" else msg)

    if not readable:
        summary = "Please check your input and try again."
    elif len(readable) == 1:
        summary = readable[0]
    else:
        shown = "; ".join(readable[:3])
        more = f" (+{len(readable) - 3} more)" if len(readable) > 3 else ""
        summary = f"Please fix the following: {shown}{more}"
    return summary, errs


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(_body(request, exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        summary, errs = _format_validation_errors(exc)
        return JSONResponse(
            _body(request, "VALIDATION_ERROR", summary, {"errors": errs}),
            status_code=422,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc(request: Request, exc: StarletteHTTPException):
        defaults = {
            401: ("UNAUTHENTICATED", "Please sign in to continue."),
            403: ("FORBIDDEN_ACTION", "You do not have permission to perform this action."),
            404: ("NOT_FOUND", "The requested resource or endpoint was not found."),
            405: ("METHOD_NOT_ALLOWED", "This action method is not supported on this endpoint."),
            413: ("PAYLOAD_TOO_LARGE", "The uploaded file or request is too large."),
            429: ("RATE_LIMITED", "Too many requests. Please wait a moment and try again."),
        }
        code, fallback_msg = defaults.get(exc.status_code, ("HTTP_ERROR", "Request could not be completed."))
        detail = exc.detail if isinstance(exc.detail, str) and exc.detail else fallback_msg
        if exc.status_code == 404 and detail == "Not Found":
            detail = fallback_msg
        return JSONResponse(_body(request, code, detail), status_code=exc.status_code)

    @app.exception_handler(IntegrityError)
    async def _integrity_error(request: Request, exc: IntegrityError):
        req_id = getattr(request.state, "request_id", None)
        raw = str(getattr(exc, "orig", exc)).lower()
        log.warning("Database integrity error (request_id=%s): %s", req_id, raw[:300])
        if "duplicate entry" in raw or "unique" in raw:
            return JSONResponse(
                _body(request, "DUPLICATE_ENTRY", "A record with these details already exists."),
                status_code=409,
            )
        if "foreign key constraint" in raw or "cannot delete or update a parent row" in raw:
            return JSONResponse(
                _body(
                    request,
                    "CONSTRAINT_CONFLICT",
                    "This action cannot be completed because other records depend on this item.",
                ),
                status_code=409,
            )
        return JSONResponse(
            _body(request, "INVALID_DATA", "The submitted values conflict with database rules. Please review your input."),
            status_code=422,
        )

    @app.exception_handler(SQLAlchemyError)
    async def _db_error(request: Request, exc: SQLAlchemyError):
        req_id = getattr(request.state, "request_id", None)
        log.exception("Database error (request_id=%s): %s", req_id, exc)
        if isinstance(exc, OperationalError):
            return JSONResponse(
                _body(
                    request,
                    "DATABASE_UNAVAILABLE",
                    "Cannot complete the request right now because the database is temporarily unavailable. Please try again.",
                ),
                status_code=503,
            )
        return JSONResponse(
            _body(request, "DATABASE_ERROR", "A database error occurred while saving your changes. Please try again."),
            status_code=500,
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", None)
        log.exception("Unhandled server error (request_id=%s): %s", req_id, exc)
        return JSONResponse(
            _body(
                request,
                "INTERNAL_ERROR",
                "Something went wrong on the server while processing your request. Please try again shortly.",
                {"request_id": req_id},
            ),
            status_code=500,
        )
