#!/usr/bin/env python3
"""Daily cost report that matches provider billing more closely.

- Uses `openclaw gateway usage-cost --json` (includes cacheRead/cacheWrite and internal calls).
- Optionally includes a Telegram group topic breakdown via topic_cost_report.py (message-only; may be lower).

Usage:
  python3 scripts/daily_cost_reconcile_report.py --yesterday
  python3 scripts/daily_cost_reconcile_report.py --date 2026-03-04
  python3 scripts/daily_cost_reconcile_report.py --chat telegram:-1003740642459 --yesterday

Timezone for --date/--yesterday is America/New_York (EST/EDT).
"""

import argparse
import datetime as dt
import json
import subprocess
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise SystemExit(
            "Command failed:\n"
            + " ".join(cmd)
            + "\n--- stderr ---\n"
            + (p.stderr or "")
        )
    return p.stdout


def _load_gateway_daily(days: int = 10) -> dict:
    out = _run(["openclaw", "gateway", "usage-cost", "--days", str(days), "--json"])
    return json.loads(out)


def _pick_day(gw: dict, date: str) -> dict:
    for row in gw.get("daily") or []:
        if row.get("date") == date:
            return row
    raise SystemExit(f"No gateway usage-cost row found for date={date}. Try increasing --days.")


def _fmt_int(n) -> str:
    return f"{int(n):,}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", help="Optional: deliveryContext.to, e.g. telegram:-1003740642459")
    ap.add_argument("--date", help="YYYY-MM-DD in America/New_York")
    ap.add_argument("--yesterday", action="store_true")
    ap.add_argument("--days", type=int, default=10, help="How many days to fetch from gateway usage-cost")
    args = ap.parse_args()

    if args.yesterday:
        d = (dt.datetime.now(TZ) - dt.timedelta(days=1)).date()
    elif args.date:
        y, m, dd = map(int, args.date.split("-"))
        d = dt.date(y, m, dd)
    else:
        raise SystemExit("Provide --date or --yesterday")

    date_str = d.isoformat()

    gw = _load_gateway_daily(days=args.days)
    row = _pick_day(gw, date_str)

    lines = []
    lines.append(f"统计窗口：{date_str} 全天 (EST)")
    lines.append("")
    lines.append("【全量对账口径（gateway usage-cost）】")
    lines.append(
        f"- totalCost=${row['totalCost']:.4f} · totalTokens={_fmt_int(row['totalTokens'])}"
    )
    lines.append(
        "- tokens拆分："
        f"input={_fmt_int(row['input'])} · output={_fmt_int(row['output'])} · "
        f"cacheRead={_fmt_int(row.get('cacheRead', 0))} · cacheWrite={_fmt_int(row.get('cacheWrite', 0))}"
    )
    lines.append(
        "- cost拆分："
        f"input=${row['inputCost']:.4f} · output=${row['outputCost']:.4f} · "
        f"cacheRead=${row.get('cacheReadCost', 0):.4f} · cacheWrite=${row.get('cacheWriteCost', 0):.4f}"
    )
    lines.append(f"- missingCostEntries={row.get('missingCostEntries', 0)}")

    if args.chat:
        # Add group topic breakdown (message-only)
        lines.append("")
        lines.append("【群内拆分（按topic→模型；仅message日志，可能低于对账口径）】")
        out = _run(
            [
                "python3",
                "/Users/fruit/.openclaw/workspace/scripts/topic_cost_report.py",
                "--chat",
                args.chat,
                "--date",
                date_str,
            ]
        ).strip("\n")
        # Drop the first title line from topic_cost_report to avoid duplication.
        out_lines = out.splitlines()
        if out_lines and out_lines[0].startswith("统计窗口："):
            out = "\n".join(out_lines[1:]).lstrip("\n")
        lines.append(out)

    print("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    main()
