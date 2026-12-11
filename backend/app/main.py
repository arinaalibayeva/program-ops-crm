"""The Program Ops API: the app and its middleware. The endpoints are in
app/routes/, a file for each area, and what they share is in app/deps.py.

Admin routes reply to every change with what changed (or the whole cohort,
when the browser was behind), in the shape the frontend already uses. See
app/changes.py.
"""

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware

from .config import settings
from .routes import auth, cohort, google, importing, programs, public, records, teams

app = FastAPI(title="Program Ops API")
# Every change sends the whole cohort back, and its JSON shrinks about 9x when
# compressed. Small replies aren't worth compressing.
app.add_middleware(GZipMiddleware, minimum_size=1000)

logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("program_ops")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One line per API request: what, how it went and how long it took.
    Failures are logged with their traceback, so problems can be traced."""
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("%s %s failed", request.method, request.url.path)
        raise
    ms = (time.perf_counter() - started) * 1000
    level = logging.WARNING if response.status_code >= 500 or ms > settings.slow_request_ms else logging.INFO
    log.log(level, "%s %s %s %.0fms", request.method, request.url.path, response.status_code, ms)
    return response


# Matched in this order, as they were when this was one file: the public ones
# first, then the signed-in ones.
for router in (public.public, auth.public, google.public):
    app.include_router(router)
for module in (cohort, teams, programs, importing, auth, records, google):
    app.include_router(module.admin)
