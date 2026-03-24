"""Storage abstraction — local filesystem backend."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from app.core.config import settings


class LocalStorageBackend:
    """Saves and retrieves files from a local directory tree.

    In production, replace with an S3/MinIO-compatible backend that implements
    the same interface: save(), get_path(), delete(), url().
    """

    def __init__(self) -> None:
        self.root = Path(settings.storage_local_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, filename: str, sub: str = "uploads") -> str:
        """Persist *data* and return a storage-relative path."""
        dest_dir = self.root / sub
        dest_dir.mkdir(parents=True, exist_ok=True)
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        dest = dest_dir / unique_name
        dest.write_bytes(data)
        return str(Path(sub) / unique_name)

    def get_path(self, storage_path: str) -> Path:
        return self.root / storage_path

    def delete(self, storage_path: str) -> None:
        p = self.root / storage_path
        if p.exists():
            p.unlink()

    def url(self, storage_path: str) -> str:
        return f"/files/{storage_path}"


storage = LocalStorageBackend()
