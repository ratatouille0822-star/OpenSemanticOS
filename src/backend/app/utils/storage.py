from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from ..config import settings


def ensure_dir(path: str) -> Path:
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def save_upload(file: UploadFile, subdir: str) -> str:
    storage_root = Path(settings.storage_root)
    target_dir = ensure_dir(str(storage_root / subdir))
    suffix = Path(file.filename or "upload").suffix
    target_path = target_dir / f"{uuid4().hex}{suffix}"
    with target_path.open("wb") as f:
        f.write(file.file.read())
    return str(target_path)
