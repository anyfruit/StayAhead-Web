from pathlib import Path
from datetime import datetime

from settings import settings


def user_root(user_id: int) -> Path:
    p = Path(settings.storage_root) / f"user_{user_id}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def user_artifacts_dir(user_id: int) -> Path:
    p = user_root(user_id) / "artifacts"
    p.mkdir(parents=True, exist_ok=True)
    return p


def user_runs_dir(user_id: int) -> Path:
    p = user_root(user_id) / "runs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_run_dir(user_id: int, kind: str, run_id: int | None = None) -> Path:
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{run_id}" if run_id is not None else ""
    p = user_runs_dir(user_id) / f"{kind}_{ts}{suffix}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ensure_default_artifacts_exist(user_id: int) -> None:
    """Copy default artifacts (repo-shipped) to user's artifacts dir if missing."""
    src = Path(__file__).parent / "artifacts"
    dst = user_artifacts_dir(user_id)
    for name in ["xgb_model.joblib", "train_columns.json", "best_threshold.json", "training_meta.json"]:
        s = src / name
        d = dst / name
        if s.exists() and not d.exists():
            d.write_bytes(s.read_bytes())
