from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.core.schemas.api_response import ApiError, ApiNotFound
from app.core.message_i18n import message


def _add_cors_headers(request: Request, response: JSONResponse) -> JSONResponse:
    origin = request.headers.get("origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    return response


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    # Handles HTTPException raised anywhere in the app (routers, services, repositories).
    if exc.status_code == 404:
        return _add_cors_headers(request, JSONResponse(
            status_code = exc.status_code,
            content = ApiNotFound(
                message = exc.detail if exc.detail and exc.detail != "Not Found" else message("general.not_found"),
            ).model_dump(by_alias = True),
        ))

    # A dict detail carries structured errors next to the message: {"message": ..., "errors": {...}, "code": ...}
    detail = exc.detail if isinstance(exc.detail, dict) else {"message": exc.detail}
    return _add_cors_headers(request, JSONResponse(
        status_code = exc.status_code,
        content = ApiError(
            status = exc.status_code,
            message = detail["message"],
            errors = detail.get("errors"),
            code = detail.get("code"),
        ).model_dump(by_alias = True),
        # e.g. WWW-Authenticate on a 401
        headers = exc.headers,
    ))


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Handles request validation errors (e.g. missing or wrong-type query parameters/body fields).
    errors: dict[str, list[str]] = {}
    for err in exc.errors():
        loc = [str(part) for part in err["loc"] if str(part) != "body"]
        field = ".".join(loc) or "unknown"
        if field not in errors:
            errors[field] = []
        errors[field].append(err["msg"])

    return _add_cors_headers(request, JSONResponse(
        status_code = 422,
        content = ApiError(
            status = 422,
            message = message("general.validation"),
            errors = errors,
        ).model_dump(by_alias = True),
    ))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Catch-all for any unexpected exceptions that were not explicitly raised as HTTPException.
    return _add_cors_headers(request, JSONResponse(
        status_code = 500,
        content = ApiError(
            status = 500,
            message = message("general.server_error"),
        ).model_dump(by_alias = True),
    ))
