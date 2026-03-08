# StayAhead (Full-stack)

## What you get
- FastAPI backend (Python) with JWT auth
- React + Vite + Tailwind frontend
- Upload labeled CSVs to train XGBoost model
- Upload snapshot CSV to score → action list + charts
- History page
- Per-user isolated storage on disk (artifacts + run outputs)

## Local dev (Docker)
```bash
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend: http://localhost:8000/docs

## Local dev (no Docker)
### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export JWT_SECRET=dev_secret
export CORS_ORIGINS=http://localhost:5173
uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
# point to backend
export VITE_API_BASE=http://localhost:8000
npm run dev
```

## Railway deploy (recommended)
Create a Railway project with 3 services:
1) **Postgres** (Railway plugin)
2) **Backend**: set root to `backend/`, deploy Dockerfile
   - Env:
     - `DATABASE_URL` = Railway Postgres URL
     - `JWT_SECRET` = long random
     - `CORS_ORIGINS` = your frontend Railway URL
     - `STORAGE_ROOT` = `/data` (and mount a Volume at `/data`)
3) **Frontend**: set root to `frontend/`, deploy Dockerfile
   - Env:
     - `VITE_API_BASE` = your backend Railway URL

Notes:
- Backend auto-creates tables on startup (SQLite/Postgres). For production, you may want Alembic migrations later.
- Default demo artifacts are shipped in `backend/artifacts/` and copied into each user workspace on first use.
