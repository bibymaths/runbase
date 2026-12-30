"""AlgoCell API — FastAPI application factory."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import admin, artifacts, auth, health, jobs, preferences, tools
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db.migrate import upgrade_head
from app.db.seed import seed_dev_user
from app.db.session import SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_migrate:
        # The schema comes from the Alembic migrations only (#22).
        upgrade_head(settings.database_url)
    db = SessionLocal()
    try:
        seed_dev_user(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AlgoCell API",
    description="Computation-job platform for scientific algorithms.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(tools.router)
app.include_router(jobs.router)
app.include_router(artifacts.router)
app.include_router(admin.router)
app.include_router(preferences.router)

# Serve locally stored artifact files
storage_path = Path(settings.artifact_storage_root)
storage_path.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=str(storage_path)), name="files")
