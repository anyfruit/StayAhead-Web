#!/usr/bin/env python3
"""Backfill items.content for existing rows.

Usage:
  .venv/bin/python fill_missing_content.py --limit 200

This script is safe to run multiple times: it only updates rows where content is NULL/empty.
"""

import argparse
import time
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

CONTENT_MAX_LEN = 20000
TIMEOUT = 15


def clean_text(s: str) -> str:
    if not s:
        return ""
    return " ".join(s.split()).strip()


def fetch_content(url: str) -> str:
    # 1) trafilatura first
    try:
        import trafilatura
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
            if text:
                return clean_text(text)[:CONTENT_MAX_LEN]
    except Exception:
        pass

    # 2) fallback: bs4 main/article/content heuristics
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    for sel in [
        "article",
        "main",
        "div.TRS_Editor",
        "div.content",
        "div.article",
        "div.detail",
        "div#content",
        "div#zoom",
    ]:
        el = soup.select_one(sel)
        if el:
            text = clean_text(el.get_text(" ", strip=True))
            if len(text) > 200:
                return text[:CONTENT_MAX_LEN]

    body = soup.find("body")
    if body:
        return clean_text(body.get_text(" ", strip=True))[:CONTENT_MAX_LEN]
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--sleep", type=float, default=0.3)
    args = ap.parse_args()

    conn = get_conn()
    try:
        rows = conn.execute(
            """SELECT id, url, title FROM items
               WHERE content IS NULL OR content=''
               ORDER BY CASE WHEN date IS NULL OR date='' THEN 1 ELSE 0 END,
                        date DESC, created_at DESC
               LIMIT ?""",
            (args.limit,),
        ).fetchall()

        total = len(rows)
        print(f"missing content rows: {total}")
        ok = 0
        fail = 0

        for i, r in enumerate(rows, 1):
            item_id, url, title = r[0], r[1], r[2]
            try:
                text = fetch_content(url)
                if not text or len(text) < 120:
                    print(f"[{i}/{total}] SKIP id={item_id} (too short) | {title[:50]}")
                    fail += 1
                else:
                    conn.execute("UPDATE items SET content=? WHERE id=?", (text, item_id))
                    ok += 1
                    if ok % 10 == 0:
                        conn.commit()
                    print(f"[{i}/{total}] OK   id={item_id} len={len(text)} | {title[:50]}")
            except Exception as e:
                print(f"[{i}/{total}] ERR  id={item_id} {e} | {title[:50]}")
                fail += 1
            time.sleep(args.sleep)

        conn.commit()
        print(f"done. ok={ok}, fail={fail}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
