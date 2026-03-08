import json
from datetime import datetime, date
from io import BytesIO
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from settings import settings
from database import engine, get_db
from models import Base, Client, Upload, Run
from storage import client_uploads_dir, new_run_dir, new_model_dir
from pipeline import train_and_save, score_and_save


Base.metadata.create_all(bind=engine)

app = FastAPI(title="StayAhead API")

# CORS
if settings.cors_origins == "*":
    origins = ["*"]
else:
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Helpers ----------

def _read_table_bytes(filename: str, raw: bytes) -> pd.DataFrame:
    name = (filename or "").lower()
    bio = BytesIO(raw)

    try:
        if name.endswith(".csv"):
            df = pd.read_csv(bio)
        elif name.endswith(".xlsx") or name.endswith(".xls"):
            df = pd.read_excel(bio)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {filename}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file {filename}: {e}")

    df.columns = df.columns.astype(str).str.strip()
    return df


def _infer_snapshot_date(df: pd.DataFrame) -> Optional[date]:
    if "snapshot_date" not in df.columns:
        return None
    s = pd.to_datetime(df["snapshot_date"], errors="coerce").dropna()
    if s.empty:
        return None
    return s.iloc[0].date()


def _get_latest_train_run(db: Session, client_id: int) -> Optional[Run]:
    return (
        db.query(Run)
        .filter(Run.client_id == client_id, Run.run_type == "train", Run.status == "done")
        .order_by(Run.created_at.desc())
        .first()
    )


def _require_client(db: Session, client_id: int) -> Client:
    c = db.query(Client).filter(Client.id == client_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Client not found")
    return c


# ---------- Schemas ----------
class ClientCreateIn(BaseModel):
    name: str
    slug: str
    is_active: bool = True


# ---------- Clients ----------
@app.post("/api/clients")
def create_client(payload: ClientCreateIn, db: Session = Depends(get_db)):
    slug = payload.slug.strip()
    if not slug:
        raise HTTPException(status_code=400, detail="slug is required")

    existing = db.query(Client).filter(Client.slug == slug).first()
    if existing:
        raise HTTPException(status_code=400, detail="client slug already exists")

    c = Client(name=payload.name.strip(), slug=slug, is_active=payload.is_active)
    db.add(c)
    db.commit()
    db.refresh(c)

    return {"id": c.id, "name": c.name, "slug": c.slug, "is_active": c.is_active, "created_at": c.created_at.isoformat()}


@app.get("/api/clients")
def list_clients(db: Session = Depends(get_db)):
    clients = db.query(Client).order_by(Client.created_at.desc()).all()

    out = []
    for c in clients:
        latest_train = (
            db.query(Run)
            .filter(Run.client_id == c.id, Run.run_type == "train")
            .order_by(Run.created_at.desc())
            .first()
        )
        latest_score = (
            db.query(Run)
            .filter(Run.client_id == c.id, Run.run_type == "score")
            .order_by(Run.created_at.desc())
            .first()
        )
        out.append(
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "is_active": c.is_active,
                "created_at": c.created_at.isoformat(),
                "latest_train": {
                    "run_id": latest_train.id,
                    "status": latest_train.status,
                    "created_at": latest_train.created_at.isoformat(),
                    "model_version": latest_train.model_version,
                }
                if latest_train
                else None,
                "latest_score": {
                    "run_id": latest_score.id,
                    "status": latest_score.status,
                    "created_at": latest_score.created_at.isoformat(),
                }
                if latest_score
                else None,
            }
        )

    return {"clients": out}


@app.get("/api/clients/{client_id}")
def get_client(client_id: int, db: Session = Depends(get_db)):
    c = _require_client(db, client_id)
    latest_train = _get_latest_train_run(db, client_id)
    return {
        "id": c.id,
        "name": c.name,
        "slug": c.slug,
        "is_active": c.is_active,
        "created_at": c.created_at.isoformat(),
        "latest_model_version": latest_train.model_version if latest_train else None,
    }


# ---------- Train (Upload Labeled + Train) ----------
@app.post("/api/clients/{client_id}/train/upload")
def train_upload(
    client_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    _require_client(db, client_id)

    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    uploads_dir = client_uploads_dir(client_id)

    # 1) Save each labeled upload + record it
    created_uploads: list[Upload] = []
    for f in files:
        raw = f.file.read()
        if not raw:
            raise HTTPException(status_code=400, detail=f"Empty file: {f.filename}")

        ext = Path(f.filename or "").suffix.lower() or ".dat"
        fname = f"{uuid4().hex}{ext}"
        path = uploads_dir / fname
        path.write_bytes(raw)

        df = _read_table_bytes(f.filename or fname, raw)
        snap = _infer_snapshot_date(df)

        up = Upload(
            client_id=client_id,
            kind="labeled",
            snapshot_date=snap,
            original_name=f.filename,
            file_path=str(path),
        )
        db.add(up)
        db.commit()
        db.refresh(up)
        created_uploads.append(up)

    # 2) Create a train run
    run = Run(client_id=client_id, run_type="train", status="running")
    db.add(run)
    db.commit()
    db.refresh(run)

    run.started_at = datetime.utcnow()
    db.add(run)
    db.commit()

    # 3) Load ALL labeled uploads for this client (history + latest) and train
    labeled_uploads = (
        db.query(Upload)
        .filter(Upload.client_id == client_id, Upload.kind == "labeled")
        .order_by(Upload.uploaded_at.asc())
        .all()
    )

    train_dfs: list[pd.DataFrame] = []
    for up in labeled_uploads:
        p = Path(up.file_path)
        raw = p.read_bytes()
        df = _read_table_bytes(up.original_name or p.name, raw)
        train_dfs.append(df)

    model_version = f"model_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_run{run.id}"
    model_dir = new_model_dir(client_id, model_version)

    try:
        meta = train_and_save(train_dfs, model_dir)
        run.status = "done"
        run.finished_at = datetime.utcnow()
        run.model_version = model_version
        run.model_dir = str(model_dir)
        run.train_meta_json = meta
        db.add(run)
        db.commit()
    except Exception as e:
        run.status = "failed"
        run.finished_at = datetime.utcnow()
        run.error_text = str(e)
        db.add(run)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Training failed: {e}")

    return {
        "run_id": run.id,
        "model_version": model_version,
        "meta": meta,
        "labeled_snapshots_count": len(labeled_uploads),
        "new_upload_ids": [u.id for u in created_uploads],
    }


# ---------- Score (Upload Score + Score) ----------
@app.post("/api/clients/{client_id}/score/upload")
def score_upload(
    client_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    _require_client(db, client_id)

    raw = file.file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file")

    uploads_dir = client_uploads_dir(client_id)
    ext = Path(file.filename or "").suffix.lower() or ".dat"
    fname = f"{uuid4().hex}{ext}"
    path = uploads_dir / fname
    path.write_bytes(raw)

    score_df = _read_table_bytes(file.filename or fname, raw)
    snap = _infer_snapshot_date(score_df)

    up = Upload(
        client_id=client_id,
        kind="score",
        snapshot_date=snap,
        original_name=file.filename,
        file_path=str(path),
    )
    db.add(up)
    db.commit()
    db.refresh(up)

    latest_train = _get_latest_train_run(db, client_id)
    if not latest_train or not latest_train.model_dir:
        raise HTTPException(status_code=400, detail="No trained model found for this client. Upload labeled data and train first.")

    # Create run record first so we can name dirs
    run = Run(client_id=client_id, run_type="score", status="running", trigger_upload_id=up.id)
    db.add(run)
    db.commit()
    db.refresh(run)

    run.started_at = datetime.utcnow()
    run.model_version = latest_train.model_version
    run.model_dir = latest_train.model_dir
    db.add(run)
    db.commit()

    run_dir = new_run_dir(client_id, "score", run_id=run.id)

    try:
        scored_df, action_df, chart_data, debug, paths = score_and_save(
            score_df=score_df,
            artifact_dir=Path(latest_train.model_dir),
            score_out_dir=run_dir,
        )

        run.status = "done"
        run.finished_at = datetime.utcnow()
        run.chart_data_json = chart_data
        run.score_summary_json = {
            "debug": debug,
            "n_scored": int(len(scored_df)),
            "n_action": int(len(action_df)),
            "snapshot_date": snap.isoformat() if snap else None,
        }
        run.scored_csv_path = paths.get("scored_csv")
        run.action_csv_path = paths.get("action_csv")
        db.add(run)
        db.commit()

    except Exception as e:
        run.status = "failed"
        run.finished_at = datetime.utcnow()
        run.error_text = str(e)
        db.add(run)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Scoring failed: {e}")

    scored_preview = scored_df.head(200).to_dict(orient="records")
    action_records = action_df.to_dict(orient="records")

    return {
        "run_id": run.id,
        "model_version": run.model_version,
        "chart_data": chart_data,
        "debug": debug,
        "action_list": action_records,
        "scored_preview": scored_preview,
    }


@app.get("/api/clients/{client_id}/score/{run_id}/download/{kind}")
def download_score_file(
    client_id: int,
    run_id: int,
    kind: str,
    db: Session = Depends(get_db),
):
    _require_client(db, client_id)

    run = db.query(Run).filter(Run.id == run_id, Run.client_id == client_id).first()
    if not run or run.run_type != "score":
        raise HTTPException(status_code=404, detail="Run not found")

    if kind == "scored":
        path = run.scored_csv_path
        filename = "scored_all_with_value_and_riskbands.csv"
    elif kind == "action":
        path = run.action_csv_path
        filename = "action_list.csv"
    else:
        raise HTTPException(status_code=400, detail="kind must be scored|action")

    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(path, filename=filename)


# ---------- History ----------
@app.get("/api/clients/{client_id}/history")
def history(client_id: int, db: Session = Depends(get_db)):
    _require_client(db, client_id)

    runs = (
        db.query(Run)
        .filter(Run.client_id == client_id)
        .order_by(Run.created_at.desc())
        .limit(200)
        .all()
    )

    out = []
    for r in runs:
        out.append(
            {
                "id": r.id,
                "run_type": r.run_type,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "model_version": r.model_version,
            }
        )
    return {"runs": out}


@app.get("/api/clients/{client_id}/history/{run_id}")
def history_detail(client_id: int, run_id: int, db: Session = Depends(get_db)):
    _require_client(db, client_id)

    r = db.query(Run).filter(Run.id == run_id, Run.client_id == client_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Run not found")

    return {
        "id": r.id,
        "run_type": r.run_type,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
        "model_version": r.model_version,
        "train_meta": r.train_meta_json if r.run_type == "train" else None,
        "score_summary": r.score_summary_json if r.run_type == "score" else None,
        "chart_data": r.chart_data_json if r.run_type == "score" else None,
        "downloads": {
            "scored": f"/api/clients/{client_id}/score/{r.id}/download/scored" if r.run_type == "score" else None,
            "action": f"/api/clients/{client_id}/score/{r.id}/download/action" if r.run_type == "score" else None,
        },
        "error_text": r.error_text,
    }


@app.get("/api/health")
def health():
    return {"ok": True, "time": datetime.utcnow().isoformat()}
