from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from .storage import SignalStore


DATA_DIR = Path(os.environ.get("IBKR_SIGNAL_ROUTER_DATA", Path(__file__).resolve().parents[1] / "data"))
STORE = SignalStore(DATA_DIR)

app = FastAPI(title="ibkr-signal-router", version="0.1.0")


class TradingViewWebhook(BaseModel):
    # TradingView webhook payload is user-defined; accept arbitrary JSON.
    # Recommend including: ticker, signal, timeframe, close, movePct, T, ts
    __root__: Dict[str, Any]


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/tv/webhook")
async def tv_webhook(req: Request):
    try:
        payload = await req.json()
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid json: {e}")

    rec = STORE.add(source="tradingview", payload=payload)

    # MVP: only store. Notification/approval flow handled by OpenClaw agent polling.
    return {"ok": True, "id": rec.id, "status": rec.status}


@app.get("/signals")
def list_signals(status: str | None = None, limit: int = 50):
    recs = STORE.list(limit=limit, status_filter=status)
    return {
        "ok": True,
        "count": len(recs),
        "signals": [r.__dict__ for r in recs],
    }


@app.post("/signals/{sid}/status")
def set_status(sid: str, body: Dict[str, Any]):
    new_status = body.get("status")
    if new_status not in {"pending", "approved", "rejected", "filled", "error"}:
        raise HTTPException(status_code=400, detail="status must be one of pending|approved|rejected|filled|error")
    try:
        STORE.set_status(sid, new_status)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"ok": True, "id": sid, "status": new_status}
