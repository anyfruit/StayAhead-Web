from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Iterable
from urllib.parse import urljoin, urlparse, urlunparse

import requests
import yaml
from bs4 import BeautifulSoup

WORKDIR = os.path.dirname(os.path.dirname(__file__))
DEFAULT_DB_PATH = os.path.join(WORKDIR, "data", "policy_intel.db")
RAW_DIR = os.path.join(WORKDIR, "raw")

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


@dataclass
class ListItem:
    source_id: str
    category: str
    title: str
    publish_time: str
    url: str
    list_url: str


def log(msg: str) -> None:
    print(msg, flush=True)


def read_sources(path: str) -> list[dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    sources = cfg.get("sources") or []
    if not isinstance(sources, list):
        raise ValueError("config.sources must be a list")
    return sources


def connect_db(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    with conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sources (
              id TEXT PRIMARY KEY,
              name TEXT NOT NULL,
              kind TEXT NOT NULL,
              config_json TEXT NOT NULL,
              created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS crawl_runs (
              id TEXT PRIMARY KEY,
              source_id TEXT NOT NULL,
              started_at TEXT NOT NULL,
              ended_at TEXT,
              status TEXT NOT NULL,
              stats_json TEXT,
              FOREIGN KEY(source_id) REFERENCES sources(id)
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS source_instances (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              source_id TEXT NOT NULL,
              category TEXT NOT NULL,
              title TEXT NOT NULL,
              publish_time TEXT,
              list_url TEXT NOT NULL,
              input_url TEXT NOT NULL,
              final_url TEXT,
              canonical_url TEXT,
              content_type TEXT,
              content_bytes INTEGER,
              text_len INTEGER,
              content_sha256 TEXT,
              raw_path TEXT,
              fetched_at TEXT,
              first_seen_at TEXT NOT NULL,
              last_seen_at TEXT NOT NULL,
              status TEXT NOT NULL,
              error TEXT,
              UNIQUE(source_id, canonical_url),
              FOREIGN KEY(source_id) REFERENCES sources(id)
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fetch_failures (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              source_id TEXT NOT NULL,
              input_url TEXT NOT NULL,
              list_url TEXT NOT NULL,
              category TEXT NOT NULL,
              title TEXT,
              publish_time TEXT,
              error TEXT NOT NULL,
              status_code INTEGER,
              content_type TEXT,
              created_at TEXT NOT NULL,
              UNIQUE(source_id, input_url, list_url)
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS source_appearances (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              instance_id INTEGER NOT NULL,
              source_id TEXT NOT NULL,
              category TEXT NOT NULL,
              list_url TEXT NOT NULL,
              first_seen_at TEXT NOT NULL,
              last_seen_at TEXT NOT NULL,
              UNIQUE(instance_id, category, list_url),
              FOREIGN KEY(instance_id) REFERENCES source_instances(id),
              FOREIGN KEY(source_id) REFERENCES sources(id)
            );
            """
        )


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def canonicalize_url(url: str) -> str:
    """Best-effort canonicalization to avoid junk duplicates.

    - normalize scheme to https if possible (we keep the final_url's scheme)
    - drop fragments
    - keep query (some gov sites use it), but strip tracking params
    """
    url = url.strip()
    p = urlparse(url)
    # drop fragment
    fragmentless = p._replace(fragment="")
    # strip common tracking params
    if fragmentless.query:
        parts = []
        for kv in fragmentless.query.split("&"):
            k = kv.split("=", 1)[0]
            if k.lower() in {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "spm"}:
                continue
            parts.append(kv)
        fragmentless = fragmentless._replace(query="&".join(parts))
    return urlunparse(fragmentless)


def extract_text_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    # collapse huge blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def save_raw(content: bytes, suffix: str) -> tuple[str, str]:
    os.makedirs(RAW_DIR, exist_ok=True)
    sha = hashlib.sha256(content).hexdigest()
    path = os.path.join(RAW_DIR, f"{sha}{suffix}")
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(content)
    return sha, path


def validate_fetch(url: str, timeout: int = 25) -> dict[str, Any]:
    """Fetch and validate content. Returns dict with status, metadata, and raw_path."""
    headers = {"User-Agent": UA, "Accept": "text/html,application/pdf,*/*;q=0.8"}
    r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    status = r.status_code
    final_url = str(r.url)
    content_type = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
    content = r.content or b""

    if status != 200:
        raise ValueError(f"HTTP {status}")

    if content_type in {"", "application/octet-stream"}:
        # keep going; some sites mislabel
        pass

    # Basic size check
    if len(content) < 800:
        raise ValueError(f"too_small:{len(content)}")

    # HTML validation
    text_len = None
    suffix = ".bin"
    if "html" in content_type or content_type in {"text/plain", ""}:
        suffix = ".html"
        html = content.decode(r.encoding or "utf-8", errors="replace")
        text = extract_text_from_html(html)
        text_len = len(text)
        if text_len < 200:
            raise ValueError(f"no_content:text_len={text_len}")

    # PDF validation
    if "pdf" in content_type or final_url.lower().endswith(".pdf"):
        suffix = ".pdf"
        if len(content) < 20_000:
            raise ValueError(f"pdf_too_small:{len(content)}")

    sha, raw_path = save_raw(content, suffix)

    return {
        "status_code": status,
        "final_url": final_url,
        "canonical_url": canonicalize_url(final_url),
        "content_type": content_type,
        "content_bytes": len(content),
        "text_len": text_len,
        "content_sha256": sha,
        "raw_path": raw_path,
    }


def nea_list_items(source_id: str, category: str, list_url: str) -> list[ListItem]:
    headers = {"User-Agent": UA}
    html = requests.get(list_url, headers=headers, timeout=25).text
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one("#showData0")
    if not node:
        raise RuntimeError(f"no showData0 on {list_url}")
    data_attr = node.get("data") or ""
    m = re.search(r"datasource:([0-9a-f]{32})", data_attr)
    if not m:
        raise RuntimeError(f"no datasource id on {list_url}")
    dsid = m.group(1)

    base = list_url.rsplit("/", 1)[0] + "/"
    ds_url = urljoin(base, f"ds_{dsid}.json")

    j = requests.get(ds_url, headers=headers, timeout=25)
    j.raise_for_status()
    obj = j.json()

    items: list[ListItem] = []
    for it in obj.get("datasource", []) or []:
        publish_time = it.get("publishTime") or ""
        publish_url = it.get("publishUrl") or ""
        title_html = it.get("showTitle") or it.get("title") or ""
        title = BeautifulSoup(title_html, "html.parser").get_text(" ", strip=True)
        full_url = urljoin("https://www.nea.gov.cn/", publish_url)
        items.append(
            ListItem(
                source_id=source_id,
                category=category,
                title=title,
                publish_time=publish_time,
                url=full_url,
                list_url=list_url,
            )
        )
    return items


def ndrc_list_items(source_id: str, category: str, list_base_url: str, *, max_pages: int = 200) -> list[ListItem]:
    """Parse NDRC /xxgk/zcfb/* paginated lists.

    Pagination pattern:
      - index.html
      - index_1.html, index_2.html, ...

    We only extract items that look like policy entries under ./YYYYMM/tYYYYMMDD_*.html
    and ignore interpretation/news links.
    """
    headers = {"User-Agent": UA}

    def page_url(n: int) -> str:
        base = list_base_url
        if not base.endswith("/"):
            # allow passing index.html directly
            if base.endswith(".html"):
                # treat as page 0
                if n == 0:
                    return base
                base = base.rsplit("/", 1)[0] + "/"
            else:
                base = base + "/"
        return urljoin(base, "index.html" if n == 0 else f"index_{n}.html")

    items: list[ListItem] = []
    seen_urls: set[str] = set()

    for n in range(max_pages):
        u = page_url(n)
        r = requests.get(u, headers=headers, timeout=25)
        if r.status_code == 404:
            break
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        page_items = 0
        for li in soup.select("li"):
            a = li.find("a", href=True)
            if not a:
                continue
            href = (a.get("href") or "").strip()
            if not href:
                continue
            # ignore interpretation/infographics and other sections
            if "/jd/" in href or "jd/" in href or "zctj" in href:
                continue

            # match policy entry url patterns
            if not re.search(r"(^\./\d{6}/t\d{8}_[0-9]+\.(html|pdf)$)|(^\d{6}/t\d{8}_[0-9]+\.(html|pdf)$)", href):
                continue

            title = a.get_text(" ", strip=True)
            if not title:
                continue

            li_text = li.get_text(" ", strip=True)
            m = re.search(r"(\d{4})[/-](\d{2})[/-](\d{2})", li_text)
            publish_time = ""
            if m:
                publish_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)} 00:00:00"

            full_url = urljoin(u, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            items.append(
                ListItem(
                    source_id=source_id,
                    category=category,
                    title=title,
                    publish_time=publish_time,
                    url=full_url,
                    list_url=u,
                )
            )
            page_items += 1

        if page_items == 0 and n > 0:
            # no more content (or layout changed); stop to avoid looping forever
            break

    return items


def mem_list_items(source_id: str, category: str, list_base_url: str, *, max_pages: int = 300) -> list[ListItem]:
    """Parse mem.gov.cn list pages.

    Pagination pattern:
      - index.shtml
      - index_1.shtml, index_2.shtml, ...
    """
    headers = {"User-Agent": UA}

    def page_url(n: int) -> str:
        base = list_base_url
        if not base.endswith("/"):
            base += "/"
        return urljoin(base, "index.shtml" if n == 0 else f"index_{n}.shtml")

    items: list[ListItem] = []
    seen: set[str] = set()

    for n in range(max_pages):
        u = page_url(n)
        r = requests.get(u, headers=headers, timeout=25)
        if r.status_code == 404:
            break
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        page_items = 0
        for a in soup.select(".cont ul li a[href], .cont li a[href]"):
            href = (a.get("href") or "").strip()
            if not href or href.startswith("javascript") or href == "#":
                continue
            full_url = urljoin(u, href)
            # ignore pagination/self links
            if "index" in full_url and full_url.endswith(".shtml"):
                pass

            title = a.get_text(" ", strip=True)
            title = re.sub(r"\s+", " ", title)

            # extract date either from embedded span or from title text
            m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
            publish_time = ""
            if m:
                publish_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)} 00:00:00"
                # remove trailing date text
                title = re.sub(r"\s*\d{4}-\d{2}-\d{2}\s*$", "", title).strip()
            else:
                # sometimes span exists separately
                sp = a.find("span")
                if sp:
                    dm = re.search(r"(\d{4})-(\d{2})-(\d{2})", sp.get_text(strip=True))
                    if dm:
                        publish_time = f"{dm.group(1)}-{dm.group(2)}-{dm.group(3)} 00:00:00"

            if not title:
                continue

            # filter to actual content pages
            if not full_url.endswith(".shtml"):
                continue

            if full_url in seen:
                continue
            seen.add(full_url)

            items.append(
                ListItem(
                    source_id=source_id,
                    category=category,
                    title=title,
                    publish_time=publish_time,
                    url=full_url,
                    list_url=u,
                )
            )
            page_items += 1

        if page_items == 0 and n > 0:
            break

    return items


def sh_fgw_list_items(source_id: str, category: str, list_base_url: str, *, max_pages: int = 500) -> list[ListItem]:
    """Parse Shanghai FGW policy list.

    Pagination pattern:
      - index.html
      - index_2.html, index_3.html, ...

    Publish date is usually embedded in the detail URL path as /YYYYMMDD/.
    """
    headers = {"User-Agent": UA}

    def page_url(n: int) -> str:
        base = list_base_url
        if not base.endswith("/"):
            base += "/"
        if n == 0:
            return urljoin(base, "index.html")
        return urljoin(base, f"index_{n+1}.html")

    items: list[ListItem] = []
    seen: set[str] = set()

    for n in range(max_pages):
        u = page_url(n)
        r = requests.get(u, headers=headers, timeout=25)
        if r.status_code == 404:
            break
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        page_items = 0
        for a in soup.select("a[href]"):
            href = (a.get("href") or "").strip()
            if not href or href.startswith("javascript") or href == "#":
                continue

            full_url = urljoin(u, href)

            # allow detail html on fgw.sh.gov.cn and direct pdfs on cmsres
            if not (
                "fgw.sh.gov.cn" in full_url
                or "fgw.sh.gov.cn" in href
                or "fgw.sh.gov.cn" in urlparse(full_url).netloc
                or "cmsres" in full_url
            ):
                continue

            if not (full_url.endswith(".html") or full_url.endswith(".pdf")):
                continue

            txt = a.get_text(" ", strip=True)
            txt = re.sub(r"\s+", " ", txt)
            if not txt:
                continue

            # ignore nav-like links
            if txt in {"首页", "下一页", "上一页", "尾页"}:
                continue

            publish_time = ""
            m = re.search(r"/(\d{8})/", full_url)
            if m:
                d = m.group(1)
                publish_time = f"{d[:4]}-{d[4:6]}-{d[6:]} 00:00:00"

            if full_url in seen:
                continue
            seen.add(full_url)

            items.append(
                ListItem(
                    source_id=source_id,
                    category=category,
                    title=txt,
                    publish_time=publish_time,
                    url=full_url,
                    list_url=u,
                )
            )
            page_items += 1

        if page_items == 0 and n > 0:
            break

    return items


def cdata_paged_html(
    source_id: str,
    category: str,
    list_url: str,
    allowed_domain: str,
    *,
    href_must_contain: str = "/art/",
) -> list[ListItem]:
    """For sites that embed list items inside CDATA blocks (e.g. Shandong fgw).

    Extracts <a href=...>title</a> pairs via regex from raw HTML (bypassing BS4's CDATA handling).
    Only fetches the first page (dynamic pagination via JS/dataproxy).
    """
    headers = {"User-Agent": UA}
    r = requests.get(list_url, headers=headers, timeout=25)
    r.raise_for_status()
    # Force UTF-8 decoding; many gov sites mis-declare charset
    raw = r.content.decode("utf-8", errors="replace")

    items: list[ListItem] = []
    seen: set[str] = set()

    # Extract all <a href="...">text</a> from raw HTML including CDATA sections
    for m in re.finditer(
        r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>\s*([^<]{4,100})\s*</a',
        raw,
        re.IGNORECASE,
    ):
        href = m.group(1).strip()
        title = re.sub(r"\s+", " ", m.group(2)).strip()
        if not href or not title:
            continue
        if href.startswith("javascript") or href == "#":
            continue

        full_url = urljoin(list_url, href)
        parsed = urlparse(full_url)

        if allowed_domain and parsed.netloc != allowed_domain:
            continue
        if href_must_contain and href_must_contain not in full_url:
            continue
        if not (full_url.lower().endswith(".html") or full_url.lower().endswith(".pdf")):
            continue

        # date from URL path /art/YYYY/M/D/...
        publish_time = ""
        dm = re.search(r"/art/(\d{4})/(\d{1,2})/(\d{1,2})/", full_url)
        if dm:
            publish_time = f"{dm.group(1)}-{dm.group(2).zfill(2)}-{dm.group(3).zfill(2)} 00:00:00"

        if full_url in seen:
            continue
        seen.add(full_url)

        items.append(
            ListItem(
                source_id=source_id,
                category=category,
                title=title,
                publish_time=publish_time,
                url=full_url,
                list_url=list_url,
            )
        )

    return items


def parse_publish_time(ts: str) -> datetime | None:
    ts = (ts or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        with contextlib.suppress(Exception):
            return datetime.strptime(ts[: len(fmt)], fmt)
    return None


def upsert_source(conn: sqlite3.Connection, src: dict[str, Any]) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO sources (id, name, kind, config_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
              name=excluded.name,
              kind=excluded.kind,
              config_json=excluded.config_json
            """,
            (
                src["id"],
                src.get("name") or src["id"],
                src.get("kind") or "unknown",
                json.dumps(src, ensure_ascii=False),
                now_iso(),
            ),
        )


def instance_exists(conn: sqlite3.Connection, source_id: str, canonical_url: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM source_instances WHERE source_id=? AND canonical_url=? LIMIT 1",
        (source_id, canonical_url),
    )
    return cur.fetchone() is not None


def record_failure(conn: sqlite3.Connection, item: ListItem, err: str, status_code: int | None = None, content_type: str | None = None) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO fetch_failures (source_id, input_url, list_url, category, title, publish_time, error, status_code, content_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id, input_url, list_url) DO UPDATE SET
              error=excluded.error,
              status_code=excluded.status_code,
              content_type=excluded.content_type,
              created_at=excluded.created_at
            """,
            (
                item.source_id,
                item.url,
                item.list_url,
                item.category,
                item.title,
                item.publish_time,
                err,
                status_code,
                content_type,
                now_iso(),
            ),
        )


def _upsert_appearance(conn: sqlite3.Connection, *, instance_id: int, item: ListItem) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO source_appearances (instance_id, source_id, category, list_url, first_seen_at, last_seen_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(instance_id, category, list_url) DO UPDATE SET
              last_seen_at=excluded.last_seen_at
            """,
            (instance_id, item.source_id, item.category, item.list_url, now_iso(), now_iso()),
        )


def ingest_item(conn: sqlite3.Connection, item: ListItem, *, min_text_len: int = 200) -> bool:
    """Insert/refresh a single item.

    Hard rule: only pages that are fetchable and contain content are admitted into source_instances.
    Appearances (category/list_url) are tracked separately and can exist without duplicating the instance.
    """
    guess = canonicalize_url(item.url)

    # Fast path: if we already have a valid instance for this URL, don't refetch.
    cur = conn.execute(
        """
        SELECT id, canonical_url
        FROM source_instances
        WHERE source_id=? AND (canonical_url=? OR input_url=?) AND status='ok'
        LIMIT 1
        """,
        (item.source_id, guess, item.url),
    )
    row = cur.fetchone()
    if row is not None:
        _upsert_appearance(conn, instance_id=int(row["id"]), item=item)
        with conn:
            conn.execute(
                "UPDATE source_instances SET last_seen_at=? WHERE id=?",
                (now_iso(), int(row["id"])),
            )
        return False

    # Validate by fetching; only then write into main table
    meta = validate_fetch(item.url)
    if meta.get("text_len") is not None and meta["text_len"] < min_text_len:
        raise ValueError(f"no_content:text_len={meta['text_len']}")

    canonical_url = meta["canonical_url"]

    with conn:
        conn.execute(
            """
            INSERT INTO source_instances (
              source_id, category, title, publish_time, list_url,
              input_url, final_url, canonical_url,
              content_type, content_bytes, text_len,
              content_sha256, raw_path,
              fetched_at, first_seen_at, last_seen_at,
              status, error
            ) VALUES (
              ?,?,?,?,?,
              ?,?,?,
              ?,?,?,
              ?,?,
              ?,?,?,
              ?,?
            )
            ON CONFLICT(source_id, canonical_url) DO UPDATE SET
              category=excluded.category,
              title=excluded.title,
              publish_time=excluded.publish_time,
              list_url=excluded.list_url,
              input_url=excluded.input_url,
              final_url=excluded.final_url,
              content_type=excluded.content_type,
              content_bytes=excluded.content_bytes,
              text_len=excluded.text_len,
              content_sha256=excluded.content_sha256,
              raw_path=excluded.raw_path,
              fetched_at=excluded.fetched_at,
              last_seen_at=excluded.last_seen_at,
              status=excluded.status,
              error=NULL
            """,
            (
                item.source_id,
                item.category,
                item.title,
                item.publish_time,
                item.list_url,
                item.url,
                meta.get("final_url"),
                canonical_url,
                meta.get("content_type"),
                meta.get("content_bytes"),
                meta.get("text_len"),
                meta.get("content_sha256"),
                meta.get("raw_path"),
                now_iso(),
                now_iso(),
                now_iso(),
                "ok",
                None,
            ),
        )

    # Link appearance
    cur2 = conn.execute(
        "SELECT id FROM source_instances WHERE source_id=? AND canonical_url=? LIMIT 1",
        (item.source_id, canonical_url),
    )
    row2 = cur2.fetchone()
    if row2 is not None:
        _upsert_appearance(conn, instance_id=int(row2["id"]), item=item)

    return True


def generic_paged_html(
    source_id: str,
    category: str,
    list_base_url: str,
    allowed_domain: str,
    *,
    max_pages: int = 300,
    link_selector: str = "a[href]",
    href_must_contain: str = "",
    href_must_end: tuple[str, ...] = (".html", ".pdf"),
) -> list[ListItem]:
    """Generic paginated HTML list crawler.

    Pagination: index.html → index_2.html → index_3.html ...
    (same scheme as sh_fgw).

    allowed_domain: netloc that article links must match, e.g. 'drc.gd.gov.cn'
    """
    headers = {"User-Agent": UA}

    def page_url(n: int) -> str:
        base = list_base_url
        if not base.endswith("/"):
            base += "/"
        if n == 0:
            return urljoin(base, "index.html")
        return urljoin(base, f"index_{n + 1}.html")

    items: list[ListItem] = []
    seen: set[str] = set()

    for n in range(max_pages):
        u = page_url(n)
        r = requests.get(u, headers=headers, timeout=25)
        if r.status_code == 404:
            break
        r.raise_for_status()
        r.encoding = r.encoding or "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        page_items = 0
        for a in soup.select(link_selector):
            href = (a.get("href") or "").strip()
            if not href or href.startswith("javascript") or href == "#":
                continue

            full_url = urljoin(u, href)
            parsed = urlparse(full_url)

            # domain filter
            if allowed_domain and parsed.netloc != allowed_domain:
                continue

            # must end with html or pdf
            if href_must_end and not any(full_url.lower().endswith(e) for e in href_must_end):
                continue

            # optional substring filter
            if href_must_contain and href_must_contain not in full_url:
                continue

            txt = a.get_text(" ", strip=True)
            txt = re.sub(r"\s+", " ", txt)
            if not txt or len(txt) < 4:
                continue
            if txt in {"首页", "下一页", "上一页", "尾页", "末页", "首页"}:
                continue

            # date: try URL path first, then parent li text
            publish_time = ""
            m = re.search(r"/(\d{8})/", full_url)
            if m:
                d = m.group(1)
                publish_time = f"{d[:4]}-{d[4:6]}-{d[6:]} 00:00:00"
            else:
                parent_text = ""
                parent = a.parent
                if parent:
                    parent_text = parent.get_text(" ", strip=True)
                dm = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", parent_text + " " + full_url)
                if dm:
                    publish_time = f"{dm.group(1)}-{dm.group(2).zfill(2)}-{dm.group(3).zfill(2)} 00:00:00"

            if full_url in seen:
                continue
            seen.add(full_url)

            items.append(
                ListItem(
                    source_id=source_id,
                    category=category,
                    title=txt,
                    publish_time=publish_time,
                    url=full_url,
                    list_url=u,
                )
            )
            page_items += 1

        if page_items == 0 and n > 0:
            break

    return items


def single_page_html(
    source_id: str,
    category: str,
    list_url: str,
    allowed_domain: str,
    *,
    link_selector: str = "a[href]",
    href_must_contain: str = "",
) -> list[ListItem]:
    """Fetch only one page (for sites with JS/AJAX pagination)."""
    headers = {"User-Agent": UA}
    r = requests.get(list_url, headers=headers, timeout=25)
    r.raise_for_status()
    r.encoding = r.encoding or "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    items: list[ListItem] = []
    seen: set[str] = set()

    for a in soup.select(link_selector):
        href = (a.get("href") or "").strip()
        if not href or href.startswith("javascript") or href == "#":
            continue

        full_url = urljoin(list_url, href)
        parsed = urlparse(full_url)

        if allowed_domain and parsed.netloc != allowed_domain:
            continue

        if not (full_url.lower().endswith(".html") or full_url.lower().endswith(".pdf")):
            continue

        if href_must_contain and href_must_contain not in full_url:
            continue

        # skip nav items
        if not re.search(r"/(art|content|detail|doc)/", full_url):
            continue

        txt = a.get_text(" ", strip=True)
        txt = re.sub(r"\s+", " ", txt)
        if not txt or len(txt) < 4:
            continue

        publish_time = ""
        m = re.search(r"/(\d{8})/", full_url)
        if m:
            d = m.group(1)
            publish_time = f"{d[:4]}-{d[4:6]}-{d[6:]} 00:00:00"
        else:
            dm = re.search(r"/(\d{4})/(\d{1,2})/\d", full_url)
            if dm:
                publish_time = f"{dm.group(1)}-{dm.group(2).zfill(2)}-01 00:00:00"

        if full_url in seen:
            continue
        seen.add(full_url)

        items.append(
            ListItem(
                source_id=source_id,
                category=category,
                title=txt,
                publish_time=publish_time,
                url=full_url,
                list_url=list_url,
            )
        )

    return items


def run_source(conn: sqlite3.Connection, src: dict[str, Any], *, years: int, max_items: int | None, sleep_s: float) -> dict[str, Any]:
    source_id = src["id"]
    kind = src.get("kind")
    SUPPORTED_KINDS = {"nea_ds_json", "ndrc_paged_list", "mem_paged_list", "sh_fgw_paged_list",
                       "generic_paged_html", "single_page_html", "cdata_paged_html"}
    if kind not in SUPPORTED_KINDS:
        raise ValueError(f"unsupported source kind: {kind}")

    cutoff_dt = datetime.utcnow() - timedelta(days=365 * years)

    total_listed = 0
    total_considered = 0
    total_ingested = 0
    total_skipped_existing = 0
    total_failed = 0

    for lp in src.get("list_pages") or []:
        cat = lp["category"]
        url = lp["url"]
        log(f"[list] {source_id} {cat} {url}")
        try:
            if kind == "nea_ds_json":
                items = nea_list_items(source_id, cat, url)
            elif kind == "ndrc_paged_list":
                items = ndrc_list_items(source_id, cat, url)
            elif kind == "mem_paged_list":
                items = mem_list_items(source_id, cat, url)
            elif kind == "sh_fgw_paged_list":
                items = sh_fgw_list_items(source_id, cat, url)
            elif kind == "generic_paged_html":
                base_url = src.get("base_url") or ""
                allowed_domain = urlparse(base_url).netloc if base_url else ""
                items = generic_paged_html(
                    source_id, cat, url,
                    allowed_domain=allowed_domain,
                    href_must_contain=lp.get("href_must_contain", ""),
                )
            elif kind == "single_page_html":
                base_url = src.get("base_url") or ""
                allowed_domain = urlparse(base_url).netloc if base_url else ""
                items = single_page_html(
                    source_id, cat, url,
                    allowed_domain=allowed_domain,
                    href_must_contain=lp.get("href_must_contain", ""),
                )
            elif kind == "cdata_paged_html":
                base_url = src.get("base_url") or ""
                allowed_domain = urlparse(base_url).netloc if base_url else ""
                items = cdata_paged_html(
                    source_id, cat, url,
                    allowed_domain=allowed_domain,
                    href_must_contain=lp.get("href_must_contain", "/art/"),
                )
            else:
                items = sh_fgw_list_items(source_id, cat, url)
        except Exception as e:
            # Never let one broken/renamed list page crash the whole run
            log(f"[list:error] {source_id} {cat} {url} err={e}")
            total_failed += 1
            continue
        items.sort(key=lambda x: x.publish_time or "", reverse=True)

        total_listed += len(items)
        for item in items:
            dt = parse_publish_time(item.publish_time)
            if dt and dt < cutoff_dt:
                continue
            total_considered += 1

            try:
                inserted = ingest_item(conn, item)
                if inserted:
                    total_ingested += 1
                else:
                    total_skipped_existing += 1
            except Exception as e:
                total_failed += 1
                record_failure(conn, item, err=str(e))
            if sleep_s:
                time.sleep(sleep_s)

            if max_items and total_ingested >= max_items:
                return {
                    "listed": total_listed,
                    "considered": total_considered,
                    "ingested": total_ingested,
                    "skipped_existing": total_skipped_existing,
                    "failed": total_failed,
                }

    return {
        "listed": total_listed,
        "considered": total_considered,
        "ingested": total_ingested,
        "skipped_existing": total_skipped_existing,
        "failed": total_failed,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(WORKDIR, "config", "sources.yaml"))
    ap.add_argument("--db", default=DEFAULT_DB_PATH)
    ap.add_argument("--source", default="nea_zwgk_policy")
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--max-items", type=int, default=0, help="0 = no limit")
    ap.add_argument("--sleep", type=float, default=0.2)
    args = ap.parse_args(argv)

    sources = read_sources(args.config)
    src = next((s for s in sources if s.get("id") == args.source), None)
    if not src:
        raise SystemExit(f"source not found: {args.source}")

    conn = connect_db(args.db)
    init_db(conn)
    upsert_source(conn, src)

    run_id = f"run_{args.source}_{int(time.time())}"
    started = now_iso()
    with conn:
        conn.execute(
            "INSERT INTO crawl_runs (id, source_id, started_at, status) VALUES (?,?,?,?)",
            (run_id, args.source, started, "running"),
        )

    try:
        stats = run_source(
            conn,
            src,
            years=args.years,
            max_items=(args.max_items or None),
            sleep_s=args.sleep,
        )
        ended = now_iso()
        with conn:
            conn.execute(
                "UPDATE crawl_runs SET ended_at=?, status=?, stats_json=? WHERE id=?",
                (ended, "ok", json.dumps(stats), run_id),
            )
        log(f"[done] {args.source} stats={stats}")
        return 0
    except Exception as e:
        ended = now_iso()
        with conn:
            conn.execute(
                "UPDATE crawl_runs SET ended_at=?, status=?, stats_json=? WHERE id=?",
                (ended, "error", json.dumps({"error": str(e)}), run_id),
            )
        raise


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
