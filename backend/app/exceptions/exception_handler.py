import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.exceptions.google_auth_exception import GoogleReauthRequiredError
from app.constants.error_codes import ResponseErrorCodes
from app.constants.messages import ErrorMessages

logger = logging.getLogger(__name__)

def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GoogleReauthRequiredError)
    async def google_reauth_handler(request: Request, exc: GoogleReauthRequiredError):
        return JSONResponse(
            status_code=401,
            content={
                "code": exc.code,
                "message": exc.message,
                "detail": exc.message,
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict):
            code = detail.get("code") or f"HTTP_{exc.status_code}"
            message = detail.get("message") or detail.get("detail") or str(detail)
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(detail) if detail else f"Request failed ({exc.status_code})"

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": code,
                "message": message,
                "detail": detail,
            },
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        first_msg = errors[0].get("msg", "Validation error") if errors else "Validation error"
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": first_msg,
                "detail": errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "code": ResponseErrorCodes.INTERNAL_SERVER_ERROR,
                "message": ErrorMessages.INTERNAL_SERVER_ERROR,
                "detail": ErrorMessages.INTERNAL_SERVER_ERROR,
            },
        )