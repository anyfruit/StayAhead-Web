#!/usr/bin/env python3
"""Import validated items from projects/policy-intel/data/policy_intel.db into the dashboard DB.

- Optional purge of existing items (keeps users/subscriptions)
- Only imports instances with status='ok'
- Uses appearances to build categories
- Uses local raw snapshots to populate items.content/summary when possible

Usage:
  cd policy-intel-dashboard
  python import_policy_intel_db.py \
    --src-db ../projects/policy-intel/data/policy_intel.db \
    --purge

Optional:
  --limit 100
  --no-content   (skip reading raw snapshots)
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from bs4 import BeautifulSoup

from db import init_db, upsert_item_by_url, get_conn


def extract_text_from_html_bytes(b: bytes) -> str:
    try:
        html = b.decode("utf-8", errors="replace")
    except Exception:
        html = b.decode(errors="replace")
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-db", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--purge", action="store_true")
    ap.add_argument("--no-content", action="store_true")
    args = ap.parse_args()

    src_db = Path(args.src_db).expanduser().resolve()
    if not src_db.exists():
        raise SystemExit(f"src db not found: {src_db}")

    init_db()

    if args.purge:
        conn = get_conn()
        try:
            # child tables first (keep users/subscriptions)
            conn.execute("DELETE FROM notifications")
            conn.execute("DELETE FROM item_versions")
            conn.execute("DELETE FROM item_analyses")
            conn.execute("DELETE FROM scrape_log")
            conn.execute("DELETE FROM items")
            # FTS will be rebuilt after import
            conn.commit()
            print("[purge] cleared items + versions + analyses + notifications + log")
        finally:
            conn.close()

    src = sqlite3.connect(str(src_db))
    src.row_factory = sqlite3.Row

    # sources map
    src_name = {r["id"]: r["name"] for r in src.execute("SELECT id, name FROM sources").fetchall()}

    rows = src.execute(
        """
        SELECT si.id AS instance_id,
               si.source_id,
               si.title,
               si.publish_time,
               si.canonical_url AS url,
               si.content_type,
               si.raw_path,
               GROUP_CONCAT(sa.category, '||') AS cats
        FROM source_instances si
        LEFT JOIN source_appearances sa ON sa.instance_id = si.id
        WHERE si.status='ok'
        GROUP BY si.id
        ORDER BY si.publish_time DESC
        """
    ).fetchall()

    n = 0
    new_cnt = 0
    changed_cnt = 0

    for r in rows:
        if args.limit and n >= args.limit:
            break

        url = (r["url"] or "").strip()
        if not url:
            continue

        title = (r["title"] or "").strip() or url
        date = (r["publish_time"] or "").strip()
        if date:
            date = date[:10]

        categories = []
        if r["cats"]:
            categories = [c for c in r["cats"].split("||") if c]
            # unique preserve order
            seen = set()
            categories = [c for c in categories if not (c in seen or seen.add(c))]

        content = ""
        summary = ""
        if not args.no_content:
            raw_path = (r["raw_path"] or "").strip()
            if raw_path:
                p = Path(raw_path)
                if p.exists() and p.is_file() and p.suffix.lower() == ".html":
                    try:
                        text = extract_text_from_html_bytes(p.read_bytes())
                        content = text.strip()[:20000]
                        summary = content.replace("\n", " ")[:400]
                    except Exception:
                        pass

        item = {
            "url": url,
            "title": title,
            "summary": summary,
            "summary_1line": (summary[:120] if summary else ""),
            "date": date,
            "source_id": r["source_id"],
            "source_name": src_name.get(r["source_id"], r["source_id"]),
            "region": "全国",
            "categories": categories,
            "tags": [],
            "level": "国家",
            "source_reliability": "official",
            "content": content,
            "download_url": url if (r["content_type"] or "").lower().find("pdf") >= 0 else "",
        }

        n += 1
        item_id, is_new, is_changed = upsert_item_by_url(item)
        if is_new:
            new_cnt += 1
        if is_changed:
            changed_cnt += 1

        if n % 200 == 0:
            print(f"[{n}] imported...")

    src.close()

    print(f"Done. imported={n} new={new_cnt} changed={changed_cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
