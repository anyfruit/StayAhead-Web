# IBKR Signal Router (MVP)

Goal: receive TradingView webhook alerts, persist them safely, then let a human approve before an IBKR paper trade is placed.

This repo is intentionally **MVP-first**:
- ✅ Webhook receiver (FastAPI)
- ✅ Durable local storage (JSONL + status index)
- ✅ List pending signals
- ⏳ Approval UI (Telegram buttons) via OpenClaw agent
- ⏳ IBKR paper execution (ib_insync)

## Run locally

```bash
cd projects/ibkr-signal-router
./scripts/run_dev.sh
```

Health check:
- http://localhost:8787/health

## TradingView webhook

Set TradingView Alert → Webhook URL:
- `http(s)://<your-public-url>/tv/webhook`

Recommended payload keys:
```json
{
  "ticker": "SPY",
  "signal": "RL",
  "timeframe": "10m",
  "close": 673.39,
  "movePct": -1.162,
  "T": 1.188,
  "ts": "{{time}}"
}
```

## Inspect pending

```bash
export IBKR_SIGNAL_ROUTER_DATA=$(pwd)/data
./scripts/list_pending.py
```
