#!/usr/bin/env python3
"""fill missing item.date by fetching detail pages.

Usage:
  .venv/bin/python fix_missing_dates.py --source cnesa_news --limit 200

Notes:
- This is meant as a one-off repair after early scrapes inserted items without dates.
- It updates only rows where date is NULL/empty.
"""

import argparse
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from db import get_conn

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def parse_date(raw: str) -> str:
    if not raw:
        return ""
    raw = clean_text(raw)
    for pat in [
        r"(\d{4})[年\-/](\d{1,2})[月\-/](\d{1,2})",
        r"(\d{4})(\d{2})(\d{2})",
    ]:
        m = re.search(pat, raw)
        if m:
            y, mo, d = m.groups()
            try:
                return date(int(y), int(mo), int(d)).isoformat()
            except ValueError:
                continue
    return ""


def fetch_detail_date(url: str, selector: str | None = None, timeout: int = 15) -> str:
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    soup = BeautifulSoup(resp.text, "html.parser")

    if selector:
        el = soup.select_one(selector)
        if el:
            dt = parse_date(el.get_text(" ", strip=True))
            if dt:
                return dt

    # common fallback
    for sel in [
        "meta[property='article:published_time']",
        "meta[name='pubdate']",
        "meta[name='publishdate']",
        "time[datetime]",
        ".date",
        ".time",
    ]:
        el = soup.select_one(sel)
        if not el:
            continue
        raw = el.get("content") if el.name == "meta" else (el.get("datetime") or el.get_text(" ", strip=True))
        dt = parse_date(raw or "")
        if dt:
            return dt

    return parse_date(soup.get_text(" ", strip=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="cnesa_news")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--detail-date-sel", default=".union-time")
    args = ap.parse_args()

    conn = get_conn()
    try:
        rows = conn.execute(
            """SELECT id,url,title FROM items
               WHERE source_id=? AND (date IS NULL OR date='')
               ORDER BY created_at DESC
               LIMIT ?""",
            (args.source, args.limit),
        ).fetchall()

        print(f"missing-date rows: {len(rows)} (source={args.source})")
        updated = 0
        skipped = 0

        for r in rows:
            item_id, url, title = r[0], r[1], r[2]
            try:
                dt = fetch_detail_date(url, selector=args.detail_date_sel)
                if not dt:
                    print(f"[SKIP] id={item_id} no date | {title[:60]}")
                    skipped += 1
                    continue

                # guardrail: don't write absurd future dates
                if dt > date.today().isoformat():
                    # allow today only; future means probably extracted wrong
                    print(f"[SKIP] id={item_id} future date={dt} | {title[:60]}")
                    skipped += 1
                    continue

                conn.execute("UPDATE items SET date=? WHERE id=?", (dt, item_id))
                updated += 1
                if updated % 20 == 0:
                    conn.commit()
                print(f"[OK] id={item_id} date={dt} | {title[:60]}")
            except Exception as e:
                print(f"[ERR] id={item_id} {e}")
                skipped += 1

        conn.commit()
        print(f"done. updated={updated}, skipped={skipped}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
