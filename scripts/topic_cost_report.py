#!/usr/bin/env python3
"""Summarize OpenClaw session usage by Telegram forum topic.

Reads OpenClaw session jsonl logs and aggregates usage.totalTokens + usage.cost.total
by topic(threadId) and model.

Usage:
  python scripts/topic_cost_report.py --chat telegram:-1003740642459 --date 2026-03-02
  python scripts/topic_cost_report.py --chat telegram:-1003740642459 --yesterday

Outputs plain text.
"""

import argparse, datetime as dt, json, os
from zoneinfo import ZoneInfo

WORKSPACE = os.path.expanduser("/Users/fruit/.openclaw/workspace")
SESSIONS_JSON = os.path.expanduser("~/.openclaw/agents/main/sessions/sessions.json")
TOPICS_MD = os.path.join(WORKSPACE, "TOPICS.md")
TZ = ZoneInfo("America/New_York")


def load_topic_names():
    name_map = {}
    if not os.path.exists(TOPICS_MD):
        return name_map
    for line in open(TOPICS_MD, "r", encoding="utf-8"):
        line = line.strip()
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 4:
            continue
        if parts[0].isdigit():
            name_map[int(parts[0])] = parts[1]
    return name_map


def iter_usage(session_file: str, start_ms: int, end_ms: int):
    if not session_file or not os.path.exists(session_file):
        return
    with open(session_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") != "message":
                continue
            m = o.get("message")
            if not isinstance(m, dict):
                continue
            ts = m.get("timestamp")
            if not isinstance(ts, (int, float)):
                continue
            if ts < start_ms or ts >= end_ms:
                continue
            usage = m.get("usage")
            if not isinstance(usage, dict):
                continue
            prov = m.get("provider")
            model = m.get("model")
            if not prov or not model:
                continue
            yield prov, model, usage


def summarize(chat_to: str, start_ms: int, end_ms: int):
    sessions = json.load(open(SESSIONS_JSON, "r", encoding="utf-8"))
    out = {}
    for meta in sessions.values():
        if not isinstance(meta, dict):
            continue
        dc = meta.get("deliveryContext") or {}
        if dc.get("channel") != "telegram":
            continue
        if dc.get("to") != chat_to:
            continue
        tid = dc.get("threadId")
        if tid is None:
            continue
        sf = meta.get("sessionFile")
        for prov, model, usage in iter_usage(sf, start_ms, end_ms):
            key = (prov, model)
            t = out.setdefault(tid, {}).setdefault(
                key, {"tokens": 0, "cost": 0.0, "msgs": 0}
            )
            t["msgs"] += 1
            t["tokens"] += int(usage.get("totalTokens") or 0)
            t["cost"] += float((usage.get("cost") or {}).get("total") or 0)
    return out


def format_report(title: str, name_map: dict, data: dict):
    rows = []
    for tid, models in data.items():
        total_cost = sum(s["cost"] for s in models.values())
        total_tokens = sum(s["tokens"] for s in models.values())
        rows.append((total_cost, total_tokens, tid))
    rows.sort(reverse=True)

    lines = [title]
    for total_cost, total_tokens, tid in rows:
        tname = name_map.get(tid, f"topic {tid}")
        lines.append(f"【{tname}】(id={tid}) 合计 tokens={total_tokens:,} cost=${total_cost:.4f}")
        for (prov, model), s in sorted(
            data[tid].items(), key=lambda kv: -kv[1]["cost"]
        ):
            lines.append(
                f"  - {prov}/{model}: tokens={s['tokens']:,} cost=${s['cost']:.4f} msgs={s['msgs']}"
            )
        lines.append("")

    total_cost = sum(r[0] for r in rows)
    total_tokens = sum(r[1] for r in rows)
    lines.append(f"总计：tokens={total_tokens:,} cost=${total_cost:.4f}")

    # Totals by model across all topics
    model_totals = {}
    for tid, models in data.items():
        for (prov, model), s in models.items():
            k = f"{prov}/{model}"
            mt = model_totals.setdefault(k, {"tokens": 0, "cost": 0.0, "msgs": 0})
            mt["tokens"] += int(s["tokens"])
            mt["cost"] += float(s["cost"])
            mt["msgs"] += int(s.get("msgs") or 0)

    lines.append("")
    lines.append("按模型汇总（跨所有topic）：")
    for k, mt in sorted(model_totals.items(), key=lambda kv: -kv[1]["cost"]):
        lines.append(f"- {k}: tokens={mt['tokens']:,} cost=${mt['cost']:.4f} msgs={mt['msgs']}")

    return "\n".join(lines).strip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", required=True, help="deliveryContext.to, e.g. telegram:-1003740642459")
    ap.add_argument("--date", help="YYYY-MM-DD in America/New_York")
    ap.add_argument("--yesterday", action="store_true")
    args = ap.parse_args()

    if args.yesterday:
        d = (dt.datetime.now(TZ) - dt.timedelta(days=1)).date()
    elif args.date:
        y, m, dd = map(int, args.date.split("-"))
        d = dt.date(y, m, dd)
    else:
        raise SystemExit("Provide --date or --yesterday")

    start = dt.datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=TZ)
    end = start + dt.timedelta(days=1)
    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)

    name_map = load_topic_names()
    data = summarize(args.chat, start_ms, end_ms)

    title = f"统计窗口：{d.isoformat()} 全天 (EST)"
    print(format_report(title, name_map, data))


if __name__ == "__main__":
    main()
