-- SQLite schema for policy/tender scraping snapshots

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  source TEXT,
  title TEXT,
  published_at TEXT,
  fetched_at TEXT NOT NULL,
  status TEXT NOT NULL,
  http_status INTEGER,
  content_type TEXT,
  content_html_path TEXT,
  content_text_path TEXT,
  content_pdf_path TEXT,
  text_sha256 TEXT,
  lang TEXT,
  error TEXT
);

CREATE TABLE IF NOT EXISTS fetch_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_id TEXT,
  url TEXT NOT NULL,
  attempt_at TEXT NOT NULL,
  method TEXT NOT NULL,
  ok INTEGER NOT NULL,
  http_status INTEGER,
  elapsed_ms INTEGER,
  error TEXT,
  FOREIGN KEY(doc_id) REFERENCES documents(id)
);

CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);
CREATE INDEX IF NOT EXISTS idx_documents_fetched_at ON documents(fetched_at);
CREATE INDEX IF NOT EXISTS idx_fetch_attempts_doc_id ON fetch_attempts(doc_id);
