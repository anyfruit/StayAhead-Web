#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.draft import build_order_draft  # noqa: E402
from app.storage import SignalStore  # noqa: E402

DATA_DIR = Path(os.environ.get("IBKR_SIGNAL_ROUTER_DATA", Path(__file__).resolve().parents[1] / "data"))
store = SignalStore(DATA_DIR)
ann_path = DATA_DIR / "announced.json"

if ann_path.exists():
    try:
        announced = json.loads(ann_path.read_text(encoding="utf-8"))
    except Exception:
        announced = {}
else:
    announced = {}

pending = store.list(limit=200, status_filter="pending")
new = [r for r in pending if r.id not in announced]

if not new:
    raise SystemExit(0)

lines = []
lines.append(f"【TradingView 信号待审核】新增 {len(new)} 条")

for r in new:
    p = r.payload
    d = build_order_draft(p)
    ticker = p.get("ticker") or p.get("symbol")
    sig = p.get("signal")
    tf = p.get("timeframe")
    close = p.get("close")
    movePct = p.get("movePct")
    T = p.get("T")
    buyK = getattr(d, "buy_strike", None)
    sellK = getattr(d, "sell_strike", None)

    lines.append(
        f"- id={r.id} | {ticker} {sig} {tf} | close={close} movePct={movePct}% T={T}% | 草稿: DTE={d.dte} 宽={d.width} 买={buyK} 卖={sellK} qty={d.qty}"
    )

lines.append("\n回复指令：approve <id> / reject <id>（MVP：先走文字审批）")

print("\n".join(lines))

# mark announced
for r in new:
    announced[r.id] = int(time.time())
ann_path.write_text(json.dumps(announced, ensure_ascii=False, indent=2), encoding="utf-8")
