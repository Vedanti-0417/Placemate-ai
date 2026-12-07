"""PlaceMate AI - FastAPI entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import auth, chat, documents, mock_tests, resumes

# Creates tables on startup (we'll move to Alembic migrations if time permits)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="PlaceMate AI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(mock_tests.router)
app.include_router(resumes.router)
app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok", "service": "placemate-ai"}
