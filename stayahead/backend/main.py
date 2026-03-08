import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from settings import settings
from database import engine, get_db
from models import Base, User, Run
from auth import hash_password, verify_password, create_access_token, get_current_user
from storage import ensure_default_artifacts_exist, user_artifacts_dir, new_run_dir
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
    # We use Authorization: Bearer <token> (not cookies), so credentials are not needed.
    # Keeping this False also avoids the invalid combination of allow_credentials=True with allow_origins=['*'].
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Schemas ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeOut(BaseModel):
    id: int
    email: EmailStr
    name: Optional[str]


# ---------- Auth ----------
@app.post("/api/auth/register", response_model=MeOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # seed default artifacts
    ensure_default_artifacts_exist(user.id)

    return MeOut(id=user.id, email=user.email, name=user.name)


@app.post("/api/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(subject=user.email)
    return TokenOut(access_token=token)


@app.get("/api/auth/me", response_model=MeOut)
def me(current_user: User = Depends(get_current_user)):
    return MeOut(id=current_user.id, email=current_user.email, name=current_user.name)


# ---------- Train ----------
@app.post("/api/train/upload")
def train_upload(
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    ensure_default_artifacts_exist(current_user.id)
    artifact_dir = user_artifacts_dir(current_user.id)

    train_dfs = []
    for f in files:
        if not f.filename.lower().endswith(".csv"):
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {f.filename}")
        content = f.file.read()
        try:
            df = pd.read_csv(pd.io.common.BytesIO(content))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read CSV {f.filename}: {e}")
        train_dfs.append(df)

    meta = train_and_save(train_dfs, artifact_dir)

    run = Run(
        user_id=current_user.id,
        kind="train",
        train_meta_json=json.dumps(meta),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return {"run_id": run.id, "meta": meta}


# ---------- Score ----------
@app.post("/api/score/upload")
def score_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file")

    ensure_default_artifacts_exist(current_user.id)
    artifact_dir = user_artifacts_dir(current_user.id)

    # create run record first so we can name dirs
    run = Run(user_id=current_user.id, kind="score")
    db.add(run)
    db.commit()
    db.refresh(run)

    run_dir = new_run_dir(current_user.id, "score", run_id=run.id)

    content = file.file.read()
    try:
        score_df = pd.read_csv(pd.io.common.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read CSV: {e}")

    scored_df, action_df, chart_data, debug, paths = score_and_save(
        score_df=score_df,
        artifact_dir=artifact_dir,
        score_out_dir=run_dir,
    )

    # store paths in db
    run.score_summary_json = json.dumps({
        "chart_data": chart_data,
        "debug": debug,
        "n_scored": int(len(scored_df)),
        "n_action": int(len(action_df)),
    })
    run.scored_csv_path = paths["scored_csv"]
    run.action_csv_path = paths["action_csv"]
    db.add(run)
    db.commit()

    # Return only previews to keep payload sane
    scored_preview = scored_df.head(200).to_dict(orient="records")
    action_records = action_df.to_dict(orient="records")

    return {
        "run_id": run.id,
        "chart_data": chart_data,
        "debug": debug,
        "action_list": action_records,
        "scored_preview": scored_preview,
    }


@app.get("/api/score/{run_id}/download/{kind}")
def download_score_file(
    run_id: int,
    kind: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.query(Run).filter(Run.id == run_id, Run.user_id == current_user.id).first()
    if not run or run.kind != "score":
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
@app.get("/api/history")
def history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    runs = (
        db.query(Run)
        .filter(Run.user_id == current_user.id)
        .order_by(Run.created_at.desc())
        .limit(100)
        .all()
    )

    out = []
    for r in runs:
        out.append({
            "id": r.id,
            "kind": r.kind,
            "created_at": r.created_at.isoformat(),
        })
    return {"runs": out}


@app.get("/api/history/{run_id}")
def history_detail(
    run_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Run).filter(Run.id == run_id, Run.user_id == current_user.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Run not found")

    return {
        "id": r.id,
        "kind": r.kind,
        "created_at": r.created_at.isoformat(),
        "train_meta": json.loads(r.train_meta_json) if r.train_meta_json else None,
        "score_summary": json.loads(r.score_summary_json) if r.score_summary_json else None,
        "downloads": {
            "scored": f"/api/score/{r.id}/download/scored" if r.kind == "score" else None,
            "action": f"/api/score/{r.id}/download/action" if r.kind == "score" else None,
        },
    }


@app.get("/api/health")
def health():
    return {"ok": True, "time": datetime.utcnow().isoformat()}
