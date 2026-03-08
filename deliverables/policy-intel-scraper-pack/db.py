from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def url_to_id(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()


def ensure_db(db_path: Path, schema_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    with open(schema_path, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    return conn


@dataclass
class DocumentRecord:
    id: str
    url: str
    source: Optional[str]
    title: Optional[str]
    published_at: Optional[str]
    fetched_at: str
    status: str
    http_status: Optional[int]
    content_type: Optional[str]
    content_html_path: Optional[str]
    content_text_path: Optional[str]
    content_pdf_path: Optional[str]
    text_sha256: Optional[str]
    lang: Optional[str]
    error: Optional[str]


def upsert_document(conn: sqlite3.Connection, doc: DocumentRecord) -> None:
    conn.execute(
        """
        INSERT INTO documents (
          id, url, source, title, published_at, fetched_at,
          status, http_status, content_type,
          content_html_path, content_text_path, content_pdf_path,
          text_sha256, lang, error
        ) VALUES (
          :id, :url, :source, :title, :published_at, :fetched_at,
          :status, :http_status, :content_type,
          :content_html_path, :content_text_path, :content_pdf_path,
          :text_sha256, :lang, :error
        )
        ON CONFLICT(url) DO UPDATE SET
          source=excluded.source,
          title=COALESCE(excluded.title, documents.title),
          published_at=COALESCE(excluded.published_at, documents.published_at),
          fetched_at=excluded.fetched_at,
          status=excluded.status,
          http_status=excluded.http_status,
          content_type=excluded.content_type,
          content_html_path=excluded.content_html_path,
          content_text_path=excluded.content_text_path,
          content_pdf_path=excluded.content_pdf_path,
          text_sha256=excluded.text_sha256,
          lang=excluded.lang,
          error=excluded.error
        """,
        {
            "id": doc.id,
            "url": doc.url,
            "source": doc.source,
            "title": doc.title,
            "published_at": doc.published_at,
            "fetched_at": doc.fetched_at,
            "status": doc.status,
            "http_status": doc.http_status,
            "content_type": doc.content_type,
            "content_html_path": doc.content_html_path,
            "content_text_path": doc.content_text_path,
            "content_pdf_path": doc.content_pdf_path,
            "text_sha256": doc.text_sha256,
            "lang": doc.lang,
            "error": doc.error,
        },
    )
    conn.commit()


def log_attempt(
    conn: sqlite3.Connection,
    *,
    doc_id: Optional[str],
    url: str,
    method: str,
    ok: bool,
    http_status: Optional[int],
    elapsed_ms: int,
    error: Optional[str],
) -> None:
    conn.execute(
        """
        INSERT INTO fetch_attempts (doc_id, url, attempt_at, method, ok, http_status, elapsed_ms, error)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            doc_id,
            url,
            utc_now_iso(),
            method,
            1 if ok else 0,
            http_status,
            elapsed_ms,
            error,
        ),
    )
    conn.commit()
