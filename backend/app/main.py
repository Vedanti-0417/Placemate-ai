"""PlaceMate AI - FastAPI entry point."""
import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .config import settings
from .database import Base, engine
from .routers import auth, automation, chat, documents, mock_tests, reminders, resumes
from .schema_sync import sync_missing_columns

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("placemate")

# Creates missing tables, then adds missing columns to tables created by an older version.
# (We'd move to Alembic migrations in a bigger project.)
Base.metadata.create_all(bind=engine)
try:
    sync_missing_columns(engine)
except Exception:  # never stop the app from starting because of this helper
    log.exception("Schema sync failed")

app = FastAPI(title="PlaceMate AI", version="0.7.0")

SLOW_REQUEST_SECONDS = 3.0

# ---------------------------------------------------------------------------
# MIDDLEWARE ORDER MATTERS. Each add_middleware/decorator wraps everything added BEFORE it,
# so the LAST one added is the OUTERMOST. We need:
#     timing (outermost)  ->  CORS  ->  error catcher (innermost)  ->  the app
# The error catcher must sit INSIDE the CORS layer: then even a 500 response gets CORS headers.
# Without that, the browser hides every server error as a network failure
# ("Cannot reach the server") and the real problem is invisible.
# ---------------------------------------------------------------------------


@app.middleware("http")
async def error_catcher(request: Request, call_next):
    """Gives every request an ID and turns unexpected crashes into a clean JSON 500."""
    request_id = uuid.uuid4().hex[:8]
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Unhandled error [%s] on %s %s", request_id, request.method, request.url.path)
        response = JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on our side. Please try again.", "request_id": request_id},
        )
    response.headers["X-Request-ID"] = request_id
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,  # set CORS_ORIGINS in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    """Adds an X-Process-Time header and warns about slow requests (helps spot slow AI calls)."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed * 1000:.0f}ms"
    if elapsed > SLOW_REQUEST_SECONDS:
        log.warning("Slow request: %s %s took %.1fs", request.method, request.url.path, elapsed)
    return response


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    """Fallback for errors that escape the middleware above."""
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


app.include_router(auth.router)
app.include_router(mock_tests.router)
app.include_router(resumes.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(reminders.router)
app.include_router(automation.router)


@app.get("/api/health", tags=["health"])
def health():
    """Cheap check used by hosting platforms and the website's 'wake up' ping. Does not touch the database."""
    return {"status": "ok", "service": "placemate-ai"}


@app.get("/api/health/ready", tags=["health"])
def ready():
    """Deeper check: can the app actually reach its database?"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("Readiness check failed")
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": "ok"}
