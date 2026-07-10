from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.core.schemas.api_response import ApiError, ApiNotFound
from app.core.message_i18n import message


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Handles HTTPException raised anywhere in the app (routers, services, repositories).
    
    How it works:
    - When a service raises `raise HTTPException(status_code=404, detail="Not found")`,
      FastAPI catches it and calls this handler.
    - We format it into our standard `ApiError` response shape, or `ApiNotFound` for 404.
    """
    if exc.status_code == 404:
        return JSONResponse(
            status_code = exc.status_code,
            content = ApiNotFound(
                message = exc.detail if exc.detail and exc.detail != "Not Found" else message("general.not_found"),
            ).model_dump(by_alias = True),
        )

    return JSONResponse(
        status_code = exc.status_code,
        content = ApiError(
            status = exc.status_code,
            message = exc.detail,
        ).model_dump(by_alias = True),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Handles request validation errors (e.g. missing or wrong-type query parameters/body fields).
    
    How it works:
    - FastAPI automatically raises `RequestValidationError` when incoming request data 
      does not match the expected Pydantic schema (e.g. BasinFilter).
    - We format each failing field + its error message into our `ErrorData` shape.
    """
    errors: dict[str, list[str]] = {}
    for err in exc.errors():
        # Key `loc` is a tuple like ('query', 'page') — join it into "query.page"
        loc = [str(part) for part in err["loc"] if str(part) != "body"]
        field = ".".join(loc) or "unknown"
        if field not in errors:
            errors[field] = []
        errors[field].append(err["msg"])

    return JSONResponse(
        status_code = 422,
        content = ApiError(
            status = 422,
            message = message("general.validation"),
            errors = errors,
        ).model_dump(by_alias = True),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all for any unexpected exceptions that were not explicitly raised as HTTPException.
    
    How it works:
    - If any code throws a generic Python exception (e.g. a database connection error
      or a programming bug), this prevents FastAPI from exposing a raw 500 traceback.
    - Instead, we return a clean 500 JSON response in our standard ApiError shape.
    """
    return JSONResponse(
        status_code = 500,
        content = ApiError(
            status = 500,
            message = message("general.server_error"),
        ).model_dump(by_alias = True),
    )
