"""Runbase API — FastAPI application factory."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import admin, artifacts, auth, health, jobs, preferences, tools
from app.core.config import Settings, settings
from app.core.errors import register_exception_handlers
from app.db.migrate import upgrade_head
from app.db.seed import seed_dev_user
from app.db.session import SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Check the settings, bring the schema up to date, seed the dev user."""
    problems = settings.production_problems()
    if problems:
        raise RuntimeError(
            "Refusing to start in production: " + "; ".join(problems) + ". See infra/.env.example."
        )
    if settings.auto_migrate:
        # The schema comes from the Alembic migrations only (#22).
        upgrade_head(settings.database_url)
    db = SessionLocal()
    try:
        seed_dev_user(db)
    finally:
        db.close()
    yield


def create_app(config: Settings) -> FastAPI:
    application = FastAPI(
        title=f"{config.project_name} API",
        description="Computation-job platform for scientific algorithms.",
        version="0.1.0",
        contact={"email": config.contact_email} if config.contact_email else None,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    origins = config.cors_origin_list()
    if origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(application)

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(tools.router)
    application.include_router(jobs.router)
    application.include_router(artifacts.router)
    application.include_router(admin.router)
    application.include_router(preferences.router)

    # Serve locally stored artifact files
    storage_path = Path(config.artifact_storage_root)
    storage_path.mkdir(parents=True, exist_ok=True)
    application.mount("/files", StaticFiles(directory=str(storage_path)), name="files")
    return application


app = create_app(settings)
