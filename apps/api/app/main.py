"""FastAPI application factory."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import data, health, jobs, proteins, search, studies
from app.core.config import settings
from app.core.errors import register_exception_handlers

app = FastAPI(
    title=settings.app_name,
    description="Bioinformatics platform API — PTM, RNA-seq, alignment jobs.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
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
app.include_router(studies.router)
app.include_router(data.router)
app.include_router(proteins.router)
app.include_router(jobs.router)
app.include_router(search.router)

# Serve locally stored files for download
storage_path = Path(settings.storage_local_root)
storage_path.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=str(storage_path)), name="files")
