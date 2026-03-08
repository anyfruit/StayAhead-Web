# StayAhead (No-Login, Multi-Client) — Run on Windows

This package runs an internal dashboard where you:
1) choose a client
2) upload labeled snapshots to train (history accumulates)
3) upload score snapshots to predict and generate an action list

## Option A (Recommended): Run with Docker Desktop

### Prereqs
- Install **Docker Desktop for Windows**

### Start
From the project root (where `docker-compose.yml` is):

```bash
docker compose up --build
```

### Open
- Frontend: http://localhost:5173
- Backend health: http://localhost:8000/api/health

### Data persistence
- SQLite DB + uploaded files + models are stored under `./data/` (a local folder next to docker-compose).

Stop with:
```bash
docker compose down
```

---

## Option B: Run without Docker (Python + Node)

### Prereqs
- Python 3.10+ (recommended 3.11)
- Node.js 18+ (recommended 20)

### Backend
```bash
cd backend
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend
Create `frontend/.env` with:
```env
VITE_API_BASE=http://localhost:8000
```

Then in a new terminal:
```bash
cd frontend
npm install
npm run dev
```

Open:
- http://localhost:5173

Notes:
- By default the backend uses SQLite at `./stayahead.db` and stores files under `./storage/`.
