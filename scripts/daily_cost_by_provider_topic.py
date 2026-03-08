#!/usr/bin/env python3
"""Daily cost report with provider + topic breakdown (EST).

What it does
- Daily totals: OpenAI vs Anthropic vs Total (tokens + cost)
- Per-topic totals: for each Telegram topic, OpenAI / Anthropic / Total

Data sources
- Gateway RPC: sessions.usage (per-session dailyModelUsage includes provider/model/tokens/cost)
- Cron job routing: ~/.openclaw/cron/jobs.json (map jobId -> delivery.to -> topic)
- Topic names: workspace/TOPICS.md

This avoids relying on sessions.json (which can drop older sessionFile pointers).

Usage
  python3 scripts/daily_cost_by_provider_topic.py --yesterday
  python3 scripts/daily_cost_by_provider_topic.py --date 2026-03-04

Notes
- Date interpretation is America/New_York (EST/EDT). We pass utcOffset to gateway RPC.
- Some usage may not map to a Telegram topic; it will be grouped under 【其它/未归因】.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
from collections import defaultdict
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")
UTC_OFFSET = "UTC-5"  # EST; good enough for current usage. (We can make this dynamic if needed.)

WORKSPACE = "/Users/fruit/.openclaw/workspace"
TOPICS_MD = os.path.join(WORKSPACE, "TOPICS.md")
CRON_JOBS_JSON = os.path.expanduser("~/.openclaw/cron/jobs.json")

TOPIC_RE = re.compile(r"topic-(\d+)$")
CRON_RE = re.compile(r":cron:([0-9a-f\-]{36}):run:")


def _run_json(cmd: list[str]) -> dict:
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def load_topic_names() -> dict[int, str]:
    name_map: dict[int, str] = {}
    if not os.path.exists(TOPICS_MD):
        return name_map
    with open(TOPICS_MD, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("|"):
                continue
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) < 2:
                continue
            if parts[0].isdigit():
                name_map[int(parts[0])] = parts[1]
    return name_map


def load_cron_job_topic_map() -> dict[str, int]:
    """jobId -> topicId (if delivery.to is telegram group topic)."""
    if not os.path.exists(CRON_JOBS_JSON):
        return {}
    jobs = json.load(open(CRON_JOBS_JSON, "r", encoding="utf-8"))
    out: dict[str, int] = {}
    for job in jobs.get("jobs") or []:
        job_id = job.get("id")
        if not job_id:
            continue
        delivery = job.get("delivery") or {}
        to = delivery.get("to")
        if not isinstance(to, str):
            continue
        m = re.search(r":topic:(\d+)$", to)
        if not m:
            continue
        out[str(job_id)] = int(m.group(1))
    return out


def fetch_sessions_usage(start_date: str, end_date: str) -> list[dict]:
    params = {
        "startDate": start_date,
        "endDate": end_date,
        "limit": 1000,
        "mode": "specific",
        "utcOffset": UTC_OFFSET,
        "includeContextWeight": True,
    }
    data = _run_json([
        "openclaw",
        "gateway",
        "call",
        "sessions.usage",
        "--json",
        "--params",
        json.dumps(params),
    ])
    return data.get("sessions") or []


def fmt_money(x: float) -> str:
    return f"${x:.4f}"


def fmt_int(x: int) -> str:
    return f"{x:,}"


def add_bucket(buckets: dict, bucket_key: tuple, provider: str, tokens: int, cost: float):
    rec = buckets.setdefault(bucket_key, {})
    p = rec.setdefault(provider, {"tokens": 0, "cost": 0.0})
    p["tokens"] += int(tokens)
    p["cost"] += float(cost)


def main():
    ap = argparse.ArgumentParser()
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

    date_str = d.isoformat()
    next_date_str = (d + dt.timedelta(days=1)).isoformat()

    topic_names = load_topic_names()
    cron_job_to_topic = load_cron_job_topic_map()

    sessions = fetch_sessions_usage(date_str, next_date_str)

    # Buckets:
    # - overall: ('__overall__', None)
    # - per topic: ('topic', topicId)
    # - other: ('other', None)
    buckets: dict[tuple, dict] = {}

    for s in sessions:
        key = str(s.get("key") or "")
        usage = s.get("usage") or {}
        daily = usage.get("dailyModelUsage") or []

        # Find bucket
        bucket: tuple
        m_topic = TOPIC_RE.search(str(s.get("sessionId") or ""))
        if m_topic:
            bucket = ("topic", int(m_topic.group(1)))
        else:
            m_cron = CRON_RE.search(key)
            if m_cron:
                job_id = m_cron.group(1)
                topic_id = cron_job_to_topic.get(job_id)
                if topic_id is not None:
                    bucket = ("topic", int(topic_id))
                else:
                    bucket = ("other", None)
            else:
                bucket = ("other", None)

        for mu in daily:
            if mu.get("date") != date_str:
                continue
            provider = str(mu.get("provider") or "unknown")
            tokens = int(mu.get("tokens") or 0)
            cost = float(mu.get("cost") or 0.0)
            if tokens == 0 and cost == 0:
                continue

            add_bucket(buckets, ("__overall__", None), provider, tokens, cost)
            add_bucket(buckets, bucket, provider, tokens, cost)

    overall = buckets.get(("__overall__", None), {})

    # Normalize provider labels
    def p_label(p: str) -> str:
        pl = p.lower()
        if pl == "openai":
            return "openai"
        if pl == "anthropic":
            return "anthropic"
        return p

    # Build report
    lines: list[str] = []
    lines.append(f"统计窗口：{date_str} 全天 (EST)")
    lines.append("")

    def provider_cost(p: str) -> float:
        return float(overall.get(p, {}).get("cost") or 0.0)

    def provider_tokens(p: str) -> int:
        return int(overall.get(p, {}).get("tokens") or 0)

    # Provider totals
    total_cost = sum(v["cost"] for v in overall.values()) if overall else 0.0
    total_tokens = sum(v["tokens"] for v in overall.values()) if overall else 0

    lines.append("【全量（按 Provider）】")
    for p in sorted(overall.keys(), key=lambda k: -overall[k]["cost"]):
        lines.append(
            f"- {p_label(p)}: cost={fmt_money(provider_cost(p))} tokens={fmt_int(provider_tokens(p))}"
        )
    lines.append(f"- TOTAL: cost={fmt_money(total_cost)} tokens={fmt_int(total_tokens)}")

    # Per-topic
    topic_rows = []
    for (kind, tid), provs in buckets.items():
        if kind != "topic":
            continue
        topic_total_cost = sum(v["cost"] for v in provs.values())
        topic_total_tokens = sum(v["tokens"] for v in provs.values())
        topic_rows.append((topic_total_cost, topic_total_tokens, tid, provs))

    topic_rows.sort(reverse=True)

    lines.append("")
    lines.append("【分 Topic（OpenAI / Anthropic / Total）】")
    if not topic_rows:
        lines.append("- （无可归因到topic的用量）")
    else:
        for topic_total_cost, topic_total_tokens, tid, provs in topic_rows:
            name = topic_names.get(tid, f"topic {tid}")
            openai_cost = float(provs.get("openai", {}).get("cost") or 0.0)
            anthropic_cost = float(provs.get("anthropic", {}).get("cost") or 0.0)
            openai_tokens = int(provs.get("openai", {}).get("tokens") or 0)
            anthropic_tokens = int(provs.get("anthropic", {}).get("tokens") or 0)
            lines.append(
                f"- 【{name}】(id={tid})  openai={fmt_money(openai_cost)} ({fmt_int(openai_tokens)} tok) | "
                f"anthropic={fmt_money(anthropic_cost)} ({fmt_int(anthropic_tokens)} tok) | "
                f"TOTAL={fmt_money(topic_total_cost)} ({fmt_int(topic_total_tokens)} tok)"
            )

    # Other / unattributed
    other = buckets.get(("other", None), {})
    if other:
        other_cost = sum(v["cost"] for v in other.values())
        other_tokens = sum(v["tokens"] for v in other.values())
        if other_cost or other_tokens:
            lines.append("")
            lines.append(
                f"【其它/未归因到topic】TOTAL={fmt_money(other_cost)} ({fmt_int(other_tokens)} tok)"
            )
            for p in sorted(other.keys(), key=lambda k: -other[k]["cost"]):
                lines.append(
                    f"- {p_label(p)}: cost={fmt_money(other[p]['cost'])} tokens={fmt_int(other[p]['tokens'])}"
                )

    print("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    main()
