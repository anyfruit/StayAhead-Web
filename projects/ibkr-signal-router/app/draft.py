from __future__ import annotations

import math
from dataclasses import asdict
from typing import Any, Dict, Optional

from .ibkr_paper import OrderDraft


def _ceil_to(x: float, step: int) -> int:
    return int(math.ceil(x / step) * step)


def _floor_to(x: float, step: int) -> int:
    return int(math.floor(x / step) * step)


def build_order_draft(payload: Dict[str, Any], *, default_dte: int = 14, default_width: int = 5, qty: int = 1) -> OrderDraft:
    """Heuristic draft builder (MVP).

    - RL -> Bull Call debit spread
    - RS -> Bear Put debit spread

    Strikes are rounded to $5 increments based on close.
    This is *not* optimal, but it's deterministic and reviewable.
    """

    ticker = str(payload.get("ticker") or payload.get("symbol") or "SPY")
    sig = str(payload.get("signal") or payload.get("sig") or "")
    tf = str(payload.get("timeframe") or payload.get("tf") or "")
    close_val = payload.get("close")
    close = float(close_val) if close_val is not None else float("nan")

    dte = int(payload.get("dte") or default_dte)
    width = int(payload.get("width") or default_width)

    notes = []
    notes.append("MVP draft: strikes rounded to $5")

    if sig.upper() == "RL":
        buy_strike = _ceil_to(close, 5)
        sell_strike = buy_strike + width
        direction = "RL"
        notes.append(f"Structure: Bull Call Spread | Buy {buy_strike}C Sell {sell_strike}C")
    elif sig.upper() == "RS":
        buy_strike = _floor_to(close, 5)
        sell_strike = buy_strike - width
        direction = "RS"
        notes.append(f"Structure: Bear Put Spread | Buy {buy_strike}P Sell {sell_strike}P")
    else:
        direction = sig
        notes.append("Unknown signal; no structure inferred")

    d = OrderDraft(
        ticker=ticker,
        direction=direction,
        timeframe=tf,
        close=close,
        dte=dte,
        width=width,
        qty=qty,
        notes="; ".join(notes),
    )
    # attach inferred strikes for display
    d.__dict__["buy_strike"] = locals().get("buy_strike")
    d.__dict__["sell_strike"] = locals().get("sell_strike")
    return d


def draft_to_dict(d: OrderDraft) -> Dict[str, Any]:
    return dict(d.__dict__)
