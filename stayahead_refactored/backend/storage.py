from __future__ import annotations

from pathlib import Path
from datetime import datetime

from settings import settings


def client_root(client_id: int) -> Path:
    p = Path(settings.storage_root) / f"client_{client_id}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def client_uploads_dir(client_id: int) -> Path:
    p = client_root(client_id) / "uploads"
    p.mkdir(parents=True, exist_ok=True)
    return p


def client_models_dir(client_id: int) -> Path:
    p = client_root(client_id) / "models"
    p.mkdir(parents=True, exist_ok=True)
    return p


def client_runs_dir(client_id: int) -> Path:
    p = client_root(client_id) / "runs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_run_dir(client_id: int, kind: str, run_id: int | None = None) -> Path:
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{run_id}" if run_id is not None else ""
    p = client_runs_dir(client_id) / f"{kind}_{ts}{suffix}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_model_dir(client_id: int, model_version: str) -> Path:
    p = client_models_dir(client_id) / model_version
    p.mkdir(parents=True, exist_ok=True)
    return p
