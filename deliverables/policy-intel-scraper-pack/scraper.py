#!/usr/bin/env python3
"""policy-intel-scraper-pack

目标：让人在中国大陆/HK 网络环境下，跑一次 URL 列表抓取正文，产出一个可带走的 SQLite + 快照文件。

用法示例：
  python scraper.py --seeds seeds.txt --out data
  python scraper.py --url https://example.com --out data

输出：
  data/content.sqlite
  data/snapshots/<doc_id>.html/.txt/.pdf
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

from db import ensure_db, url_to_id, utc_now_iso, DocumentRecord, upsert_document, log_attempt


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()


def guess_source(url: str) -> str:
    try:
        return urlparse(url).netloc
    except Exception:
        return ""


def read_urls_from_seeds(path: Path) -> list[str]:
    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        urls.append(line)
    return urls


def safe_filename(doc_id: str, ext: str) -> str:
    return f"{doc_id}.{ext.lstrip('.')}"


def detect_published_at(html: str) -> Optional[str]:
    """尽力而为从页面里猜发布时间。猜不到返回 None。"""
    # 常见格式：2025-12-31 / 2025年12月31日 / 2025/12/31
    patterns = [
        r"(20\d{2})[-/\.](\d{1,2})[-/\.](\d{1,2})",
        r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日",
    ]
    for pat in patterns:
        m = re.search(pat, html)
        if m:
            try:
                dt = dateparser.parse(m.group(0), fuzzy=True)
                if dt:
                    return dt.date().isoformat()
            except Exception:
                pass
    return None


def extract_title_and_text(html: str, url: str) -> Tuple[Optional[str], str]:
    soup = BeautifulSoup(html, "lxml")

    title = None
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        title = og.get("content").strip()
    if not title and soup.title and soup.title.string:
        title = soup.title.string.strip()

    # 优先用 trafilatura（更像正文提取），失败再降级。
    text = ""
    try:
        import trafilatura

        extracted = trafilatura.extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            no_fallback=False,
        )
        if extracted:
            text = extracted.strip()
    except Exception:
        text = ""

    if not text:
        # 简单降级：去掉 script/style
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text("\n", strip=True)

    # 简单清洗：去掉过多空行
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    text = "\n".join(lines)

    return title, text


def fetch_url(session: requests.Session, url: str, timeout: int) -> Tuple[Optional[requests.Response], Optional[str]]:
    try:
        resp = session.get(url, timeout=timeout, allow_redirects=True)
        return resp, None
    except Exception as e:
        return None, str(e)


def save_bytes(path: Path, b: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b)


def save_text(path: Path, s: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(s, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=str, help="seeds.txt (每行一个URL)")
    ap.add_argument("--url", type=str, help="单个URL")
    ap.add_argument("--out", type=str, default="data", help="输出目录")
    ap.add_argument("--db", type=str, default=None, help="SQLite 路径 (默认 <out>/content.sqlite)")
    ap.add_argument("--timeout", type=int, default=15)
    ap.add_argument("--sleep", type=float, default=0.3, help="每次请求后 sleep 秒数")
    ap.add_argument("--max", type=int, default=0, help="最多抓取多少条；0=不限制")
    args = ap.parse_args()

    out_dir = Path(args.out)
    snapshot_dir = out_dir / "snapshots"
    schema_path = Path(__file__).parent / "schema.sql"
    db_path = Path(args.db) if args.db else (out_dir / "content.sqlite")

    urls: list[str] = []
    if args.url:
        urls = [args.url.strip()]
    elif args.seeds:
        urls = read_urls_from_seeds(Path(args.seeds))
    else:
        print("ERROR: 需要 --url 或 --seeds", file=sys.stderr)
        return 2

    if args.max and args.max > 0:
        urls = urls[: args.max]

    conn = ensure_db(db_path, schema_path)

    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)

    for i, url in enumerate(urls, start=1):
        url = url.strip()
        if not url:
            continue

        doc_id = url_to_id(url)
        source = guess_source(url)
        started = time.time()
        resp, err = fetch_url(session, url, timeout=args.timeout)
        elapsed_ms = int((time.time() - started) * 1000)

        if resp is None:
            log_attempt(conn, doc_id=doc_id, url=url, method="requests", ok=False, http_status=None, elapsed_ms=elapsed_ms, error=err)
            upsert_document(
                conn,
                DocumentRecord(
                    id=doc_id,
                    url=url,
                    source=source,
                    title=None,
                    published_at=None,
                    fetched_at=utc_now_iso(),
                    status="failed",
                    http_status=None,
                    content_type=None,
                    content_html_path=None,
                    content_text_path=None,
                    content_pdf_path=None,
                    text_sha256=None,
                    lang=None,
                    error=err,
                ),
            )
            print(f"[{i}/{len(urls)}] FAIL {url} :: {err}")
            continue

        ct = (resp.headers.get("Content-Type") or "").lower()
        http_status = resp.status_code
        ok = 200 <= http_status < 300
        log_attempt(conn, doc_id=doc_id, url=url, method="requests", ok=ok, http_status=http_status, elapsed_ms=elapsed_ms, error=None if ok else f"HTTP {http_status}")

        fetched_at = utc_now_iso()
        if not ok:
            upsert_document(
                conn,
                DocumentRecord(
                    id=doc_id,
                    url=url,
                    source=source,
                    title=None,
                    published_at=None,
                    fetched_at=fetched_at,
                    status="failed",
                    http_status=http_status,
                    content_type=ct,
                    content_html_path=None,
                    content_text_path=None,
                    content_pdf_path=None,
                    text_sha256=None,
                    lang=None,
                    error=f"HTTP {http_status}",
                ),
            )
            print(f"[{i}/{len(urls)}] HTTP{http_status} {url}")
            continue

        pdf_path = None
        html_path = None
        txt_path = None
        title = None
        published_at = None
        text_sha = None

        try:
            if "application/pdf" in ct or url.lower().endswith(".pdf"):
                pdf_path = str((snapshot_dir / safe_filename(doc_id, "pdf")).as_posix())
                save_bytes(Path(pdf_path), resp.content)
                # PDF 文本提取：轻量优先，失败也不阻塞
                extracted_text = ""
                try:
                    from pypdf import PdfReader  # type: ignore

                    reader = PdfReader(Path(pdf_path))
                    extracted_text = "\n".join([p.extract_text() or "" for p in reader.pages]).strip()
                except Exception:
                    extracted_text = ""
                if extracted_text:
                    txt_path = str((snapshot_dir / safe_filename(doc_id, "txt")).as_posix())
                    save_text(Path(txt_path), extracted_text)
                    text_sha = sha256_text(extracted_text)
                status = "ok"
            else:
                html = resp.text
                html_path = str((snapshot_dir / safe_filename(doc_id, "html")).as_posix())
                save_text(Path(html_path), html)
                title, text = extract_title_and_text(html, url)
                published_at = detect_published_at(html)
                if text:
                    txt_path = str((snapshot_dir / safe_filename(doc_id, "txt")).as_posix())
                    save_text(Path(txt_path), text)
                    text_sha = sha256_text(text)
                status = "ok" if text else "partial"

            upsert_document(
                conn,
                DocumentRecord(
                    id=doc_id,
                    url=url,
                    source=source,
                    title=title,
                    published_at=published_at,
                    fetched_at=fetched_at,
                    status=status,
                    http_status=http_status,
                    content_type=ct,
                    content_html_path=html_path,
                    content_text_path=txt_path,
                    content_pdf_path=pdf_path,
                    text_sha256=text_sha,
                    lang="zh" if (txt_path and title and re.search(r"[\u4e00-\u9fff]", title)) else None,
                    error=None,
                ),
            )

            print(f"[{i}/{len(urls)}] OK {url} -> {txt_path or pdf_path or html_path}")

        except Exception as e:
            upsert_document(
                conn,
                DocumentRecord(
                    id=doc_id,
                    url=url,
                    source=source,
                    title=title,
                    published_at=published_at,
                    fetched_at=fetched_at,
                    status="failed",
                    http_status=http_status,
                    content_type=ct,
                    content_html_path=html_path,
                    content_text_path=txt_path,
                    content_pdf_path=pdf_path,
                    text_sha256=text_sha,
                    lang=None,
                    error=str(e),
                ),
            )
            print(f"[{i}/{len(urls)}] FAIL {url} :: {e}")

        time.sleep(max(0.0, float(args.sleep)))

    print(f"\nDone. DB: {db_path}  Snapshots: {snapshot_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
