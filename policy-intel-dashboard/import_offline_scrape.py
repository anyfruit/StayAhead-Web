#!/usr/bin/env python3
"""import_offline_scrape.py

把“离线抓取包（policy-intel-scraper-pack.zip）”产出的 SQLite + snapshots 导入到本看板的 data/policy.db。

离线抓取包产出结构（朋友跑完回传的 data/）：
  data/
    content.sqlite
    snapshots/<doc_id>.txt/.html/.pdf

用法：
  cd policy-intel-dashboard
  source .venv/bin/activate
  python import_offline_scrape.py --data-dir /path/to/data

可选：
  python import_offline_scrape.py --data-dir /path/to/data --limit 100 --dry-run

说明：
- 会把 documents.content_text_path 指向的 txt 读入 items.content
- summary 用正文前 400 字（可改）
- 以 url 为主键 upsert（避免同URL重复插入）
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from db import init_db, upsert_item_by_url


def resolve_path(base: Path, p: str | None) -> Path | None:
    if not p:
        return None
    pp = Path(p)
    if pp.is_absolute():
        return pp
    return (base / pp).resolve()


def read_text(p: Path | None) -> str:
    if not p or not p.exists() or not p.is_file():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        try:
            return p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True, help="朋友回传的 data/ 目录")
    ap.add_argument("--limit", type=int, default=0, help="最多导入多少条；0=不限制")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data_dir = Path(args.data_dir).expanduser().resolve()
    ext_db = data_dir / "content.sqlite"
    if not ext_db.exists():
        raise SystemExit(f"找不到 {ext_db}（请确认 --data-dir 指向 data/ 目录）")

    init_db()

    conn = sqlite3.connect(str(ext_db))
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT id, url, source, title, published_at, fetched_at, status, http_status,
               content_type, content_html_path, content_text_path, content_pdf_path, error
        FROM documents
        WHERE status IN ('ok','partial')
        ORDER BY fetched_at DESC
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

        txt_path = resolve_path(data_dir, r["content_text_path"])
        content = read_text(txt_path)
        title = (r["title"] or "").strip() or url
        date = (r["published_at"] or "").strip()
        source = (r["source"] or "").strip()

        summary = ""
        if content:
            summary = content.strip().replace("\n", " ")[:400]

        item = {
            "url": url,
            "title": title,
            "summary": summary,
            "summary_1line": summary[:120] if summary else "",
            "date": date,
            "source_id": source,
            "source_name": source,
            "region": "全国",
            "categories": [],
            "tags": [],
            "content": content[:20000] if content else "",
            "source_reliability": "official" if source.endswith(".gov.cn") else "public",
        }

        n += 1

        if args.dry_run:
            print(f"[DRY] {url}  title={title[:40]}  content_len={len(item['content'])}")
            continue

        item_id, is_new, is_changed = upsert_item_by_url(item)
        if is_new:
            new_cnt += 1
        if is_changed:
            changed_cnt += 1

        print(f"[{n}] {'NEW' if is_new else 'UPD'}{'*' if is_changed else ''} id={item_id}  {title[:60]}")

    conn.close()

    print(f"\nDone. scanned={n} new={new_cnt} changed={changed_cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
