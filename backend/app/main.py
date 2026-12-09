"""PlaceMate AI - FastAPI entry point."""
import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .database import Base, engine
from .routers import auth, automation, chat, documents, mock_tests, reminders, resumes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("placemate")

# Creates tables on startup (we'll move to Alembic migrations if time permits)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="PlaceMate AI", version="0.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,  # set CORS_ORIGINS in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SLOW_REQUEST_SECONDS = 3.0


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
    """Last line of defence: log the real error, but never show internals to the client."""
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
    return {"status": "ok", "service": "placemate-ai"}
