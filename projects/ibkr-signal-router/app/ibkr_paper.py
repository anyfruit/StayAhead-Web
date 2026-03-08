from __future__ import annotations

"""IBKR paper execution (stub).

We intentionally keep this as a stub until:
1) IB Gateway/TWS API is confirmed reachable
2) We agree on exact order construction rules (DTE, width, strike selection)
3) We add hard risk guards (max loss, max trades/day, whitelist)

Implementation target: ib_insync + IB Gateway.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class OrderDraft:
    ticker: str
    direction: str  # RL/RS
    timeframe: str
    close: float
    dte: int = 14
    width: int = 5
    qty: int = 1
    notes: str = ""


def build_draft_from_signal(payload: dict) -> OrderDraft:
    return OrderDraft(
        ticker=str(payload.get("ticker", "")),
        direction=str(payload.get("signal", "")),
        timeframe=str(payload.get("timeframe", "")),
        close=float(payload.get("close")) if payload.get("close") is not None else float("nan"),
    )


def place_paper_order(draft: OrderDraft) -> str:
    """Return an execution id (placeholder)."""
    # TODO: connect to IB() and place ComboOrder.
    # For now: do nothing.
    return f"stub_exec_{draft.ticker}_{draft.direction}"
