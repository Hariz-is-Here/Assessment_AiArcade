import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import logs
import recorder
from arcade import PLAYER_ID, REPORT_RUN, REQUEST_ID, internal_secret, secrets_match

ERROR_CODES = {400: "bad_request", 401: "signed_out", 403: "forbidden", 404: "not_found", 409: "conflict",
               413: "too_large", 422: "bad_input", 429: "rate_limited", 500: "server_error", 503: "model_unavailable",
               504: "timeout"}


def error_body(status, message, code=None):
    return {"error": {"code": code or ERROR_CODES.get(status, "error"), "message": message}}


class GameError(HTTPException):
    def __init__(self, status, message, code=None):
        super().__init__(status, message)
        self.code = code


def make_app(service):
    logs.setup(service)
    app = FastAPI(title=service, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def context(request: Request, call_next):
        trusted = secrets_match(request.headers.get("x-internal-secret", ""), internal_secret())
        REQUEST_ID.set(request.headers.get("x-request-id", "")[:40] if trusted else logs.new_request_id())
        PLAYER_ID.set(request.headers.get("x-player-id", "")[:20] if trusted else "")
        REPORT_RUN.set(request.headers.get("x-report-run", "")[:10] if trusted else "")
        recorder.start_usage()
        started = time.time()
        response = await call_next(request)
        logs.log_event("INFO" if response.status_code < 500 else "ERROR", "request", method=request.method,
                       path=request.url.path, status=response.status_code,
                       latency_ms=int((time.time() - started) * 1000),
                       outcome="ok" if response.status_code < 400 else "rejected")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, error: HTTPException):
        message = error.detail if isinstance(error.detail, str) else "Request refused."
        return JSONResponse(error_body(error.status_code, message, getattr(error, "code", None)), error.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        logs.log_event("WARNING", "input_rejected", path=request.url.path, reason="validation")
        return JSONResponse(error_body(422, "Some of what you sent is not in the right shape."), 422)

    @app.exception_handler(Exception)
    async def crash(request, error):
        logs.log_event("ERROR", "crash", path=request.url.path, error=type(error).__name__)
        return JSONResponse(error_body(500, "Something went wrong inside the game. Try again."), 500)

    @app.get("/health")
    def health():
        return {"ok": True, "service": service}

    return app


def with_meta(body, result=None):
    usage = recorder.USAGE.get() or {"input_tokens": 0, "output_tokens": 0, "calls": 0}
    body["_meta"] = {"tokens": {"input": usage["input_tokens"], "output": usage["output_tokens"]},
                     "calls": usage["calls"]}
    if result:
        body["_meta"]["result"] = result
    return body
