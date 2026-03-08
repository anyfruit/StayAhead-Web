#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.storage import SignalStore  # noqa: E402

DATA_DIR = Path(os.environ.get("IBKR_SIGNAL_ROUTER_DATA", Path(__file__).resolve().parents[1] / "data"))
store = SignalStore(DATA_DIR)

for r in store.list(limit=200, status_filter="pending"):
    p = r.payload
    # best-effort summary
    ticker = p.get("ticker") or p.get("symbol") or p.get("t")
    sig = p.get("signal") or p.get("sig") or p.get("alert")
    tf = p.get("timeframe") or p.get("tf")
    close = p.get("close")
    move = p.get("movePct")
    T = p.get("T")
    print(f"{r.id}  {r.received_at}  {ticker=} {sig=} {tf=} close={close} movePct={move} T={T}")
