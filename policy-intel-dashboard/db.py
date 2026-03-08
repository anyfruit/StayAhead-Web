"""
db.py v3 — SQLite 数据层
v3 新增:
  - item_versions  (变更追踪)
  - subscriptions  (用户订阅)
  - notifications  (站内通知)
  - users.email    (可选，用于邮件推送)
  - query_items 增加 version_count 字段
"""
import sqlite3
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

import os as _os
DB_PATH = Path(_os.environ.get("DB_PATH", str(Path(__file__).parent / "data" / "policy.db")))


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    # allow FTS5 virtual tables inside triggers (needed for items_fts sync)
    try:
        conn.execute("PRAGMA trusted_schema=ON")
    except Exception:
        pass
    return conn


# ─────────────────────────────────────────────────────────
# Schema v1-v3 建表脚本
# ─────────────────────────────────────────────────────────
_CREATE_ITEMS = """
CREATE TABLE IF NOT EXISTS items (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    url                TEXT    NOT NULL,
    title              TEXT    NOT NULL,
    summary            TEXT,
    date               TEXT,
    source_id          TEXT,
    source_name        TEXT,
    region             TEXT    DEFAULT '全国',
    categories         TEXT    DEFAULT '[]',
    tags               TEXT    DEFAULT '[]',
    hash               TEXT    UNIQUE NOT NULL,
    created_at         TEXT    DEFAULT (datetime('now', 'localtime')),
    doc_no             TEXT,
    issuer             TEXT    DEFAULT '[]',
    level              TEXT    DEFAULT '国家',
    status             TEXT    DEFAULT '现行',
    effective_date     TEXT,
    impact_on          TEXT    DEFAULT '[]',
    compliance_topics  TEXT    DEFAULT '[]',
    download_url       TEXT,
    summary_1line      TEXT,
    source_reliability TEXT    DEFAULT 'official'
);
"""

_CREATE_LOG = """
CREATE TABLE IF NOT EXISTS scrape_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id    TEXT,
    run_at       TEXT DEFAULT (datetime('now', 'localtime')),
    items_found  INTEGER DEFAULT 0,
    items_new    INTEGER DEFAULT 0,
    error        TEXT
);
"""

# ── v3 新表 ───────────────────────────────────────────────
_CREATE_ITEM_VERSIONS = """
CREATE TABLE IF NOT EXISTS item_versions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id       INTEGER NOT NULL,
    snapshot_hash TEXT    NOT NULL,
    detected_at   TEXT    DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (item_id) REFERENCES items(id)
);
CREATE INDEX IF NOT EXISTS idx_versions_item ON item_versions(item_id);
"""

_CREATE_SUBSCRIPTIONS = """
CREATE TABLE IF NOT EXISTS subscriptions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    name         TEXT    NOT NULL DEFAULT '我的订阅',
    regions      TEXT    DEFAULT '[]',
    categories   TEXT    DEFAULT '[]',
    keywords     TEXT    DEFAULT '[]',
    buckets      TEXT    DEFAULT '[]',
    frequency    TEXT    DEFAULT 'daily',
    notify_email TEXT    DEFAULT '',
    webhook_url  TEXT    DEFAULT '',
    enabled      INTEGER DEFAULT 1,
    created_at   TEXT    DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS idx_sub_user ON subscriptions(user_id);
"""

_CREATE_NOTIFICATIONS = """
CREATE TABLE IF NOT EXISTS notifications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    item_id         INTEGER,
    subscription_id INTEGER,
    message         TEXT    NOT NULL,
    is_read         INTEGER DEFAULT 0,
    created_at      TEXT    DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (item_id) REFERENCES items(id)
);
CREATE INDEX IF NOT EXISTS idx_notif_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_notif_user_ts   ON notifications(user_id, created_at);
"""

_CREATE_INDEXES_V1 = """
CREATE INDEX IF NOT EXISTS idx_date    ON items(date);
CREATE INDEX IF NOT EXISTS idx_source  ON items(source_id);
CREATE INDEX IF NOT EXISTS idx_region  ON items(region);
CREATE INDEX IF NOT EXISTS idx_hash    ON items(hash);
CREATE INDEX IF NOT EXISTS idx_created ON items(created_at);
CREATE INDEX IF NOT EXISTS idx_level   ON items(level);
CREATE INDEX IF NOT EXISTS idx_status  ON items(status);
"""

# 旧库增量迁移列（items + users）
_ITEMS_MIGRATE_COLS = [
    ("doc_no",            "TEXT"),
    ("issuer",            "TEXT DEFAULT '[]'"),
    ("level",             "TEXT DEFAULT '国家'"),
    ("status",            "TEXT DEFAULT '现行'"),
    ("effective_date",    "TEXT"),
    ("impact_on",         "TEXT DEFAULT '[]'"),
    ("compliance_topics", "TEXT DEFAULT '[]'"),
    ("download_url",      "TEXT"),
    ("summary_1line",     "TEXT"),
    ("source_reliability","TEXT DEFAULT 'official'"),
    ("content",           "TEXT"),  # v5: 站内全文存档（正文，最多20000字）
]

_USERS_MIGRATE_COLS = [
    ("email", "TEXT DEFAULT ''"),
]

_VERSIONS_MIGRATE_COLS = [
    ("content_snapshot", "TEXT"),
]


# ─────────────────────────────────────────────────────────
# init_db / migrate_db
# ─────────────────────────────────────────────────────────

def init_db():
    """建表 + 幂等迁移（不破坏已有数据）"""
    conn = get_conn()
    try:
        conn.executescript(_CREATE_ITEMS + _CREATE_LOG)
        conn.executescript(_CREATE_INDEXES_V1)
        conn.executescript(_CREATE_ITEM_VERSIONS)
        conn.executescript(_CREATE_SUBSCRIPTIONS)
        conn.executescript(_CREATE_NOTIFICATIONS)
        conn.executescript(_CREATE_ITEM_ANALYSES)
        conn.executescript(_CREATE_BOOKMARKS)
        conn.commit()
        migrate_db(conn)
        normalize_legacy_categories(conn)
        init_fts(conn)
    finally:
        conn.close()


def migrate_db(conn: Optional[sqlite3.Connection] = None):
    """非破坏性 schema 迁移：逐列检查，缺失则 ADD COLUMN"""
    own = conn is None
    if own:
        conn = get_conn()
    try:
        # items 列迁移
        existing_items = {
            r[1] for r in conn.execute("PRAGMA table_info(items)").fetchall()
        }
        for col, defn in _ITEMS_MIGRATE_COLS:
            if col not in existing_items:
                conn.execute(f"ALTER TABLE items ADD COLUMN {col} {defn}")
                print(f"  [migrate] ADD COLUMN items.{col}")

        # users 列迁移（若 users 表已存在）
        try:
            existing_users = {
                r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            for col, defn in _USERS_MIGRATE_COLS:
                if col not in existing_users:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {col} {defn}")
                    print(f"  [migrate] ADD COLUMN users.{col}")
        except Exception:
            pass  # users 表还不存在，auth 模块会建

        # item_versions 列迁移
        try:
            existing_versions = {
                r[1] for r in conn.execute("PRAGMA table_info(item_versions)").fetchall()
            }
            for col, defn in _VERSIONS_MIGRATE_COLS:
                if col not in existing_versions:
                    conn.execute(f"ALTER TABLE item_versions ADD COLUMN {col} {defn}")
                    print(f"  [migrate] ADD COLUMN item_versions.{col}")
        except Exception:
            pass

        conn.commit()
    finally:
        if own:
            conn.close()


# ─────────────────────────────────────────────────────────
# Legacy normalization
# ─────────────────────────────────────────────────────────

def normalize_legacy_categories(conn: Optional[sqlite3.Connection] = None):
    from tags import CATEGORY_TYPES
    LEGACY_MAP = {
        "政策": "政策/规划/指导意见",
        "规划": "政策/规划/指导意见",
        "通知": "通知/办法/细则/实施方案",
        "办法": "通知/办法/细则/实施方案",
        "细则": "通知/办法/细则/实施方案",
        "实施方案": "通知/办法/细则/实施方案",
        "市场": "市场规则",
        "市场规则": "市场规则",
        "标准": "标准规范",
        "规范": "标准规范",
        "合规": "安全消防",
        "消防": "安全消防",
        "验收": "验收/检测/认证",
        "检测": "验收/检测/认证",
        "认证": "验收/检测/认证",
        "补贴": "补贴资金/奖补",
        "奖补": "补贴资金/奖补",
        "示范": "示范项目/试点清单",
        "试点": "示范项目/试点清单",
        "招标": "招标公告",
        "中标": "中标结果/候选人公示",
        "事故": "事故通报/风险预警/执法处罚",
        "处罚": "事故通报/风险预警/执法处罚",
    }
    own = conn is None
    if own:
        conn = get_conn()
    try:
        rows = conn.execute("SELECT id, categories FROM items").fetchall()
        updated = 0
        for r in rows:
            row_id, cats_json = r[0], r[1] or "[]"
            try:
                cats = json.loads(cats_json)
            except Exception:
                cats = []
            if not isinstance(cats, list):
                cats = []
            new_cats = []
            for c in cats:
                if c in CATEGORY_TYPES and c not in new_cats:
                    new_cats.append(c)
                    continue
                mapped = LEGACY_MAP.get(c)
                if mapped and mapped in CATEGORY_TYPES and mapped not in new_cats:
                    new_cats.append(mapped)
            if not new_cats:
                new_cats = ["政策/规划/指导意见"]
            new_json = json.dumps(new_cats, ensure_ascii=False)
            if new_json != cats_json:
                conn.execute("UPDATE items SET categories=? WHERE id=?", (new_json, row_id))
                updated += 1
        if updated:
            conn.commit()
    finally:
        if own:
            conn.close()


# ─────────────────────────────────────────────────────────
# 哈希
# ─────────────────────────────────────────────────────────

def compute_hash(url: str, title: str) -> str:
    key = f"{url.strip()}|{title.strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def compute_snapshot_hash(title: str, summary: str) -> str:
    """内容快照哈希（用于变更检测，区别于去重 hash）"""
    key = f"{title.strip()}|||{(summary or '').strip()}"
    return hashlib.md5(key.encode("utf-8")).hexdigest()


# ─────────────────────────────────────────────────────────
# 写入 / 版本追踪
# ─────────────────────────────────────────────────────────

def upsert_item(item: dict) -> bool:
    """插入条目（去重 by hash）。True=新增；False=已存在。"""
    h = compute_hash(item.get("url", ""), item.get("title", ""))
    conn = get_conn()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO items (
                url,title,summary,date,source_id,source_name,region,
                categories,tags,hash,
                doc_no,issuer,level,status,effective_date,
                impact_on,compliance_topics,download_url,
                summary_1line,source_reliability,content
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                item.get("url",""), item.get("title",""),
                item.get("summary",""), item.get("date",""),
                item.get("source_id",""), item.get("source_name",""),
                item.get("region","全国"),
                json.dumps(item.get("categories",[]), ensure_ascii=False),
                json.dumps(item.get("tags",[]), ensure_ascii=False),
                h,
                item.get("doc_no","") or "",
                json.dumps(item.get("issuer",[]), ensure_ascii=False),
                item.get("level","国家"), item.get("status","现行"),
                item.get("effective_date","") or "",
                json.dumps(item.get("impact_on",[]), ensure_ascii=False),
                json.dumps(item.get("compliance_topics",[]), ensure_ascii=False),
                item.get("download_url","") or "",
                item.get("summary_1line","") or "",
                item.get("source_reliability","official"),
                item.get("content","") or "",
            ),
        )
        changed = conn.execute("SELECT changes()").fetchone()[0]
        conn.commit()
        return changed > 0
    finally:
        conn.close()


def upsert_item_with_version(item: dict) -> tuple:
    """
    插入/检测变更。返回 (item_id, is_new, is_changed)
    - is_new     True  → 本次新插入
    - is_changed True  → 已存在但内容有变化（新版本）
    两者均为 False → 已存在且内容无变化
    """
    snap = compute_snapshot_hash(item.get("title",""), item.get("summary",""))
    h    = compute_hash(item.get("url",""), item.get("title",""))

    conn = get_conn()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO items (
                url,title,summary,date,source_id,source_name,region,
                categories,tags,hash,
                doc_no,issuer,level,status,effective_date,
                impact_on,compliance_topics,download_url,
                summary_1line,source_reliability,content
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                item.get("url",""), item.get("title",""),
                item.get("summary",""), item.get("date",""),
                item.get("source_id",""), item.get("source_name",""),
                item.get("region","全国"),
                json.dumps(item.get("categories",[]), ensure_ascii=False),
                json.dumps(item.get("tags",[]), ensure_ascii=False),
                h,
                item.get("doc_no","") or "",
                json.dumps(item.get("issuer",[]), ensure_ascii=False),
                item.get("level","国家"), item.get("status","现行"),
                item.get("effective_date","") or "",
                json.dumps(item.get("impact_on",[]), ensure_ascii=False),
                json.dumps(item.get("compliance_topics",[]), ensure_ascii=False),
                item.get("download_url","") or "",
                item.get("summary_1line","") or "",
                item.get("source_reliability","official"),
                item.get("content","") or "",
            ),
        )
        is_new = conn.execute("SELECT changes()").fetchone()[0] > 0
        conn.commit()

        # 查 item_id（不管是新还是旧）
        row = conn.execute("SELECT id FROM items WHERE url=?", (item.get("url",""),)).fetchone()
        if not row:
            return None, False, False
        item_id = row[0]

        # 检查最新快照
        last_ver = conn.execute(
            "SELECT snapshot_hash FROM item_versions WHERE item_id=? ORDER BY id DESC LIMIT 1",
            (item_id,)
        ).fetchone()

        is_changed = False
        if last_ver is None or last_ver[0] != snap:
            content_snap = (item.get("content") or "").strip()[:20000]  # 最多存 20k 字
            conn.execute(
                "INSERT INTO item_versions (item_id, snapshot_hash, content_snapshot) VALUES (?,?,?)",
                (item_id, snap, content_snap)
            )
            conn.commit()
            # is_changed = 不是全新插入 但 有上一个版本 且哈希不同
            if last_ver is not None and last_ver[0] != snap:
                is_changed = True

        return item_id, is_new, is_changed

    finally:
        conn.close()


def get_version_count(item_id: int) -> int:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM item_versions WHERE item_id=?", (item_id,)
        ).fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


def log_scrape(source_id: str, items_found: int, items_new: int, error: str = None):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO scrape_log (source_id,items_found,items_new,error) VALUES (?,?,?,?)",
            (source_id, items_found, items_new, error),
        )
        conn.commit()
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 订阅 (subscriptions)
# ─────────────────────────────────────────────────────────

_SUB_JSON_COLS = ("regions", "categories", "keywords", "buckets")


def _parse_sub(row) -> dict:
    d = dict(row)
    for col in _SUB_JSON_COLS:
        try:
            d[col] = json.loads(d.get(col) or "[]")
        except Exception:
            d[col] = []
    return d


def create_subscription(user_id: int, data: dict) -> dict:
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO subscriptions
               (user_id,name,regions,categories,keywords,buckets,
                frequency,notify_email,webhook_url,enabled)
               VALUES (?,?,?,?,?,?,?,?,?,1)""",
            (
                user_id,
                data.get("name", "我的订阅")[:80],
                json.dumps(data.get("regions", []),    ensure_ascii=False),
                json.dumps(data.get("categories", []), ensure_ascii=False),
                json.dumps(data.get("keywords", []),   ensure_ascii=False),
                json.dumps(data.get("buckets", []),    ensure_ascii=False),
                data.get("frequency", "daily"),
                data.get("notify_email", "") or "",
                data.get("webhook_url", "") or "",
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM subscriptions WHERE id=last_insert_rowid()"
        ).fetchone()
        return _parse_sub(row) if row else {}
    finally:
        conn.close()


def get_subscriptions(user_id: int) -> List[dict]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()
        return [_parse_sub(r) for r in rows]
    finally:
        conn.close()


def get_subscription(sub_id: int) -> Optional[dict]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM subscriptions WHERE id=?", (sub_id,)).fetchone()
        return _parse_sub(row) if row else None
    finally:
        conn.close()


def delete_subscription(sub_id: int, user_id: int) -> bool:
    conn = get_conn()
    try:
        conn.execute(
            "DELETE FROM subscriptions WHERE id=? AND user_id=?",
            (sub_id, user_id)
        )
        conn.commit()
        return conn.execute("SELECT changes()").fetchone()[0] > 0
    finally:
        conn.close()


# ── 订阅匹配 ───────────────────────────────────────────────

_BUCKET_MAP = {
    "policy":     ["政策/规划/指导意见","通知/办法/细则/实施方案","市场规则","并网与调度"],
    "subsidy":    ["补贴资金/奖补","示范项目/试点清单"],
    "tender":     ["招标公告","中标结果/候选人公示"],
    "compliance": ["标准规范","安全消防","验收/检测/认证","事故通报/风险预警/执法处罚"],
}


def _infer_buckets(categories: list) -> list:
    buckets = []
    for bk, bk_cats in _BUCKET_MAP.items():
        if any(c in bk_cats for c in categories):
            buckets.append(bk)
    return buckets


def item_matches_subscription(item: dict, sub: dict) -> bool:
    """检查条目是否匹配订阅条件（所有条件 AND）"""
    if not sub.get("enabled", 1):
        return False

    # 地区
    sub_regions = sub.get("regions", [])
    if sub_regions and item.get("region") not in sub_regions:
        return False

    # 分类
    sub_cats = sub.get("categories", [])
    item_cats = item.get("categories", [])
    if isinstance(item_cats, str):
        try:
            item_cats = json.loads(item_cats)
        except Exception:
            item_cats = []
    if sub_cats and not any(c in sub_cats for c in item_cats):
        return False

    # 关键词（标题或摘要中至少一个命中）
    sub_kws = sub.get("keywords", [])
    if sub_kws:
        text = f"{item.get('title','')} {item.get('summary','')}"
        if not any(kw in text for kw in sub_kws):
            return False

    # 桶（policy/subsidy/tender/compliance）
    sub_buckets = sub.get("buckets", [])
    if sub_buckets:
        item_buckets = _infer_buckets(item_cats)
        if not any(b in sub_buckets for b in item_buckets):
            return False

    return True


def match_subscriptions_for_item(item: dict) -> List[dict]:
    """
    返回所有匹配该条目的已启用订阅（含 user_id + notify_email）。
    用于 scraper 触发通知。
    """
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM subscriptions WHERE enabled=1"
        ).fetchall()
        matched = []
        for r in rows:
            sub = _parse_sub(r)
            if item_matches_subscription(item, sub):
                matched.append(sub)
        return matched
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 通知 (notifications)
# ─────────────────────────────────────────────────────────

def create_notification(
    user_id: int,
    message: str,
    item_id: Optional[int] = None,
    sub_id: Optional[int] = None,
) -> int:
    """插入通知，返回新记录 id"""
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO notifications (user_id,item_id,subscription_id,message) VALUES (?,?,?,?)",
            (user_id, item_id, sub_id, message)
        )
        conn.commit()
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    finally:
        conn.close()


def get_notifications(
    user_id: int,
    unread_only: bool = False,
    limit: int = 60,
    offset: int = 0,
) -> List[dict]:
    conn = get_conn()
    try:
        cond = "WHERE n.user_id=?"
        params: list = [user_id]
        if unread_only:
            cond += " AND n.is_read=0"
        rows = conn.execute(
            f"""SELECT n.id, n.user_id, n.item_id, n.subscription_id,
                       n.message, n.is_read, n.created_at,
                       i.title as item_title, i.url as item_url,
                       i.region as item_region, i.source_name as item_source,
                       s.name as sub_name
               FROM notifications n
               LEFT JOIN items i ON i.id = n.item_id
               LEFT JOIN subscriptions s ON s.id = n.subscription_id
               {cond}
               ORDER BY n.created_at DESC
               LIMIT ? OFFSET ?""",
            params + [limit, offset]
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_unread_count(user_id: int) -> int:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
            (user_id,)
        ).fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


def mark_notification_read(notif_id: int, user_id: int) -> bool:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",
            (notif_id, user_id)
        )
        conn.commit()
        return conn.execute("SELECT changes()").fetchone()[0] > 0
    finally:
        conn.close()


def mark_all_read(user_id: int) -> int:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE notifications SET is_read=1 WHERE user_id=? AND is_read=0",
            (user_id,)
        )
        conn.commit()
        return conn.execute("SELECT changes()").fetchone()[0]
    finally:
        conn.close()


def get_total_notifications(user_id: int, unread_only: bool = False) -> int:
    conn = get_conn()
    try:
        cond = "WHERE user_id=?"
        params: list = [user_id]
        if unread_only:
            cond += " AND is_read=0"
        return conn.execute(f"SELECT COUNT(*) FROM notifications {cond}", params).fetchone()[0]
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 查询 (items)
# ─────────────────────────────────────────────────────────

def query_items(
    days: int = 30,
    categories: Optional[List[str]] = None,
    region: Optional[str] = None,
    source_id: Optional[str] = None,
    keyword: Optional[str] = None,
    tags: Optional[List[str]] = None,
    status: Optional[str] = None,
    level: Optional[str] = None,
    impact_on: Optional[List[str]] = None,
    relevant_only: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        conditions = []
        params: list = []

        if days and days > 0:
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            conditions.append("(i.date >= ? OR i.date IS NULL OR i.date = '')")
            params.append(since)
        if categories:
            cc = ["i.categories LIKE ?" for _ in categories]
            params.extend(f'%"{c}"%' for c in categories)
            conditions.append(f"({' OR '.join(cc)})")
        if region and region not in ("全部", "all", ""):
            conditions.append("i.region = ?")
            params.append(region)
        if source_id:
            conditions.append("i.source_id = ?")
            params.append(source_id)
        if tags:
            tc = ["i.tags LIKE ?" for _ in tags]
            params.extend(f'%"{t}"%' for t in tags)
            conditions.append(f"({' OR '.join(tc)})")
        if status:
            conditions.append("i.status = ?")
            params.append(status)
        if level:
            conditions.append("i.level = ?")
            params.append(level)
        if impact_on:
            ic = ["i.impact_on LIKE ?" for _ in impact_on]
            params.extend(f'%"{d}"%' for d in impact_on)
            conditions.append(f"({' OR '.join(ic)})")
        if keyword:
            conditions.append("(i.title LIKE ? OR i.summary LIKE ? OR i.doc_no LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])
        if relevant_only:
            conditions.append("(i.tags IS NOT NULL AND i.tags != '[]' AND i.tags != '')")

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
            SELECT i.*,
                   (SELECT COUNT(*) FROM item_versions v WHERE v.item_id = i.id) AS version_count
            FROM items i
            {where}
            ORDER BY
                CASE WHEN i.date IS NULL OR i.date = '' THEN 1 ELSE 0 END,
                i.date DESC, i.created_at DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        rows = conn.execute(sql, params).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            for jcol in ("categories","tags","issuer","impact_on","compliance_topics"):
                try:
                    d[jcol] = json.loads(d.get(jcol) or "[]")
                except Exception:
                    d[jcol] = []
            result.append(d)
        return result
    finally:
        conn.close()


def count_items(
    days: int = 30,
    categories: Optional[List[str]] = None,
    region: Optional[str] = None,
    source_id: Optional[str] = None,
    keyword: Optional[str] = None,
    tags: Optional[List[str]] = None,
    status: Optional[str] = None,
    level: Optional[str] = None,
    impact_on: Optional[List[str]] = None,
    relevant_only: bool = False,
) -> int:
    """返回符合筛选条件的 items 数量（高性能 COUNT(*)）。

    之前实现是 query_items 拉 10 万条到内存再 len()，会非常慢。
    这里复用 query_items 的 where 条件拼接逻辑，但直接 SELECT COUNT(*).
    """
    conn = get_conn()
    try:
        conditions = []
        params: list = []

        if days and days > 0:
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            conditions.append("(i.date >= ? OR i.date IS NULL OR i.date = '')")
            params.append(since)
        if categories:
            cc = ["i.categories LIKE ?" for _ in categories]
            params.extend(f'%"{c}"%' for c in categories)
            conditions.append(f"({' OR '.join(cc)})")
        if region and region not in ("全部", "all", ""):
            conditions.append("i.region = ?")
            params.append(region)
        if source_id:
            conditions.append("i.source_id = ?")
            params.append(source_id)
        if tags:
            tc = ["i.tags LIKE ?" for _ in tags]
            params.extend(f'%"{t}"%' for t in tags)
            conditions.append(f"({' OR '.join(tc)})")
        if status:
            conditions.append("i.status = ?")
            params.append(status)
        if level:
            conditions.append("i.level = ?")
            params.append(level)
        if impact_on:
            ic = ["i.impact_on LIKE ?" for _ in impact_on]
            params.extend(f'%"{d}"%' for d in impact_on)
            conditions.append(f"({' OR '.join(ic)})")
        if keyword:
            conditions.append("(i.title LIKE ? OR i.summary LIKE ? OR i.doc_no LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])
        if relevant_only:
            conditions.append("(i.tags IS NOT NULL AND i.tags != '[]' AND i.tags != '')")

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        row = conn.execute(
            f"SELECT COUNT(*) FROM items i {where}",
            params,
        ).fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


def get_stats() -> dict:
    conn = get_conn()
    try:
        total     = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        recent_7d = conn.execute(
            "SELECT COUNT(*) FROM items WHERE date >= date('now','-7 days')"
        ).fetchone()[0]
        by_source = [dict(r) for r in conn.execute(
            "SELECT source_name, COUNT(*) as cnt FROM items GROUP BY source_name ORDER BY cnt DESC"
        ).fetchall()]
        by_region = [dict(r) for r in conn.execute(
            "SELECT region, COUNT(*) as cnt FROM items GROUP BY region ORDER BY cnt DESC"
        ).fetchall()]
        by_status = [dict(r) for r in conn.execute(
            "SELECT status, COUNT(*) as cnt FROM items GROUP BY status ORDER BY cnt DESC"
        ).fetchall()]
        last_scrapes = [dict(r) for r in conn.execute(
            "SELECT run_at,source_id,items_new FROM scrape_log ORDER BY run_at DESC LIMIT 5"
        ).fetchall()]
        return {
            "total": total, "recent_7d": recent_7d,
            "by_source": by_source, "by_region": by_region,
            "by_status": by_status, "last_scrapes": last_scrapes,
        }
    finally:
        conn.close()


def get_sources_list() -> List[dict]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT DISTINCT source_id, source_name, COUNT(*) as cnt "
            "FROM items GROUP BY source_id ORDER BY source_name"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_scrape_status() -> List[dict]:
    """
    返回每个 source_id 最近一次抓取记录，用于数据源状态页。
    包含：source_id, last_run_at, items_found, items_new, error, item_count
    """
    conn = get_conn()
    try:
        # 最近一次每个 source 的 scrape_log
        rows = conn.execute("""
            SELECT l.source_id,
                   MAX(l.run_at)        AS last_run_at,
                   l.items_found, l.items_new, l.error,
                   COUNT(i.id)          AS item_count
            FROM scrape_log l
            LEFT JOIN items i ON i.source_id = l.source_id
            GROUP BY l.source_id
            ORDER BY l.source_id
        """).fetchall()

        # 补全：有数据但没有 scrape_log 的来源
        db_sources = conn.execute(
            "SELECT DISTINCT source_id, source_name, COUNT(*) as cnt "
            "FROM items GROUP BY source_id"
        ).fetchall()
        seen = {r[0] for r in rows}

        result = [dict(r) for r in rows]
        for s in db_sources:
            if s[0] not in seen:
                result.append({
                    "source_id":   s[0],
                    "last_run_at": None,
                    "items_found": 0,
                    "items_new":   0,
                    "error":       None,
                    "item_count":  s[2],
                })
        return result
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 报告辅助
# ─────────────────────────────────────────────────────────

def get_items_for_digest(
    since_days: int,
    sub: dict,
) -> List[dict]:
    """
    获取符合订阅条件的近期条目（用于生成摘要/周报）。
    先按时间范围拉全量，再做订阅匹配过滤。
    """
    all_items = query_items(days=since_days, limit=500, offset=0)
    return [it for it in all_items if item_matches_subscription(it, sub)]


# ─────────────────────────────────────────────────────────
# item_analyses 表（LLM 政策解读缓存）
# ─────────────────────────────────────────────────────────

_CREATE_BOOKMARKS = """
CREATE TABLE IF NOT EXISTS bookmarks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    item_id    INTEGER NOT NULL,
    note       TEXT    DEFAULT '',
    created_at TEXT    DEFAULT (datetime('now', 'localtime')),
    UNIQUE(user_id, item_id),
    FOREIGN KEY (item_id) REFERENCES items(id)
);
CREATE INDEX IF NOT EXISTS idx_bookmarks_user ON bookmarks(user_id);
"""

_CREATE_ITEM_ANALYSES = """
CREATE TABLE IF NOT EXISTS item_analyses (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id       INTEGER NOT NULL,
    mode          TEXT    NOT NULL DEFAULT 'mini',
    model         TEXT    NOT NULL DEFAULT '',
    analysis_json TEXT,
    analysis_md   TEXT,
    confidence    REAL,
    created_at    TEXT    DEFAULT (datetime('now', 'localtime')),
    error         TEXT,
    FOREIGN KEY (item_id) REFERENCES items(id)
);
CREATE INDEX IF NOT EXISTS idx_analyses_item ON item_analyses(item_id, created_at);
"""


def _ensure_analyses_table(conn: sqlite3.Connection):
    """幂等建 item_analyses 表"""
    conn.executescript(_CREATE_ITEM_ANALYSES)
    conn.commit()


def get_latest_analysis(item_id: int) -> Optional[dict]:
    """返回最新一条分析记录；若无则返回 None"""
    conn = get_conn()
    try:
        _ensure_analyses_table(conn)
        row = conn.execute(
            """SELECT * FROM item_analyses WHERE item_id=? ORDER BY id DESC LIMIT 1""",
            (item_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        if d.get("analysis_json"):
            try:
                d["analysis"] = json.loads(d["analysis_json"])
            except Exception:
                d["analysis"] = None
        else:
            d["analysis"] = None
        return d
    finally:
        conn.close()


def save_analysis(
    item_id: int,
    mode: str,
    model: str,
    analysis_json: Optional[str] = None,
    analysis_md: Optional[str] = None,
    confidence: Optional[float] = None,
    error: Optional[str] = None,
) -> int:
    """插入一条分析记录，返回新记录 id"""
    conn = get_conn()
    try:
        _ensure_analyses_table(conn)
        conn.execute(
            """INSERT INTO item_analyses
               (item_id, mode, model, analysis_json, analysis_md, confidence, error)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (item_id, mode, model, analysis_json, analysis_md, confidence, error)
        )
        conn.commit()
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# FTS5 全文检索
# ─────────────────────────────────────────────────────────

_CREATE_ITEMS_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    title, summary, content,
    content='items', content_rowid='id',
    tokenize='trigram'
);
"""

_FTS_TRIGGER_AI = """
CREATE TRIGGER IF NOT EXISTS items_fts_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts(rowid, title, summary, content)
    VALUES (new.id, COALESCE(new.title,''), COALESCE(new.summary,''), COALESCE(new.content,''));
END;
"""
_FTS_TRIGGER_AD = """
CREATE TRIGGER IF NOT EXISTS items_fts_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, title, summary, content)
    VALUES ('delete', old.id, COALESCE(old.title,''), COALESCE(old.summary,''), COALESCE(old.content,''));
END;
"""
_FTS_TRIGGER_AU = """
CREATE TRIGGER IF NOT EXISTS items_fts_au AFTER UPDATE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, title, summary, content)
    VALUES ('delete', old.id, COALESCE(old.title,''), COALESCE(old.summary,''), COALESCE(old.content,''));
    INSERT INTO items_fts(rowid, title, summary, content)
    VALUES (new.id, COALESCE(new.title,''), COALESCE(new.summary,''), COALESCE(new.content,''));
END;
"""


def init_fts(conn: Optional[sqlite3.Connection] = None):
    """创建 FTS5 虚表 + 触发器（幂等）。首次创建后自动 rebuild。"""
    own = conn is None
    if own:
        conn = get_conn()
    try:
        existing = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='items_fts'"
        ).fetchone()
        first_time = existing is None

        conn.execute(_CREATE_ITEMS_FTS.strip())
        conn.execute(_FTS_TRIGGER_AI.strip())
        conn.execute(_FTS_TRIGGER_AD.strip())
        conn.execute(_FTS_TRIGGER_AU.strip())
        conn.commit()

        if first_time:
            print("  [fts] 首次建表，自动重建 FTS5 索引…")
            conn.execute("INSERT INTO items_fts(items_fts) VALUES('rebuild')")
            conn.commit()
            cnt = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            print(f"  [fts] 已索引 {cnt} 条")
    except Exception as e:
        print(f"  [fts] 警告: {e}")
    finally:
        if own:
            conn.close()


def rebuild_fts() -> int:
    """重建 FTS5 索引（幂等）。返回 items 总数。"""
    conn = get_conn()
    try:
        conn.execute(_CREATE_ITEMS_FTS.strip())
        conn.execute("INSERT INTO items_fts(items_fts) VALUES('rebuild')")
        conn.commit()
        return conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    except Exception as e:
        print(f"  [fts] rebuild 失败: {e}")
        return 0
    finally:
        conn.close()


def _make_snippet(content: str, query: str, pre: int = 80, post: int = 200) -> str:
    """在 content 中找到 query 首次出现位置，提取上下文摘要。"""
    if not content:
        return ""
    idx = content.lower().find(query.lower())
    if idx >= 0:
        start = max(0, idx - pre)
        end   = min(len(content), idx + post)
        return ("…" if start > 0 else "") + content[start:end] + ("…" if end < len(content) else "")
    return content[:260] + ("…" if len(content) > 260 else "")


def _split_query_tokens(q: str):
    """将查询拆成适合 trigram FTS 和 LIKE 的 token。

    - trigram FTS 对 >=3 字符更友好（比如“消防标准”“并网管理办法”）
    - 2 字词（如“消防”“江苏”）用 LIKE 更可靠
    - 英文/数字串（BESS/PCS/GB/T）走 FTS
    """
    q = (q or "").strip()
    if not q:
        return [], []

    tokens = []
    buf = ""
    mode = None  # 'cjk' | 'ascii'

    def flush():
        nonlocal buf, mode
        if buf:
            tokens.append(buf)
        buf = ""
        mode = None

    for ch in q:
        is_cjk = "\u4e00" <= ch <= "\u9fff"
        is_ascii = ("a" <= ch.lower() <= "z") or ("0" <= ch <= "9")
        if is_cjk:
            if mode != "cjk":
                flush()
                mode = "cjk"
            buf += ch
        elif is_ascii:
            if mode != "ascii":
                flush()
                mode = "ascii"
            buf += ch
        else:
            flush()
    flush()

    fts_tokens = []
    like_tokens = []
    for t in tokens:
        t = t.strip()
        if not t:
            continue
        # ascii token（BESS/PCS/GB/T）
        if all((("a" <= c.lower() <= "z") or ("0" <= c <= "9") or c in ("-","_","/",".")) for c in t):
            fts_tokens.append(t)
            continue
        # cjk token
        if len(t) >= 3:
            fts_tokens.append(t)
        else:
            like_tokens.append(t)

    return fts_tokens, like_tokens


def fts_search(q: str, limit: int = 20) -> List[dict]:
    """FTS5 全文检索（trigram tokenizer）+ 可靠的 LIKE 回退。

    解决用户反馈：长串混合查询（如“BESS消防标准”）搜不到、2字词搜不到。
    策略：
      1) 先按 token 组装 FTS query（>=3字 + 英文）
      2) 若无结果，再用 LIKE（含 2 字词）兜底
    """
    if not q or not q.strip():
        return []

    conn = get_conn()
    try:
        q_safe = q.strip()
        fts_tokens, like_tokens = _split_query_tokens(q_safe)

        # 组装 MATCH query：空格=AND；对包含特殊字符的 token 用引号
        fts_q = " ".join([f'"{t}"' if any(x in t for x in ("-","/",".")) else t for t in fts_tokens]).strip()

        rows = []
        if fts_q:
            try:
                rows = conn.execute("""
                    SELECT i.id, i.title, i.url, i.date, i.source_name, i.region,
                           i.categories, i.tags, i.summary, i.doc_no, i.status, i.level,
                           i.content,
                           (SELECT COUNT(*) FROM item_versions v WHERE v.item_id = i.id) AS version_count
                    FROM items_fts
                    JOIN items i ON i.rowid = items_fts.rowid
                    WHERE items_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                """, (fts_q, limit)).fetchall()
            except Exception as e:
                print(f"FTS search error ({e}), fallback to LIKE")
                rows = []

        # FTS 无结果 → LIKE 兜底（包含 2 字词 / 混合串）
        if not rows:
            return _like_search_fallback(q_safe, limit, conn)

        result = []
        for row in rows:
            d = dict(row)
            for jcol in ("categories", "tags"):
                try:
                    d[jcol] = json.loads(d.get(jcol) or "[]")
                except Exception:
                    d[jcol] = []
            content = d.get("content") or d.get("summary") or ""
            # snippet 优先用最长 token 做定位
            anchor = max((fts_tokens + like_tokens + [q_safe]), key=lambda x: len(x))
            d["snippet"] = _make_snippet(content, anchor)
            d.pop("content", None)
            result.append(d)
        return result

    finally:
        conn.close()


def _like_search_fallback(q: str, limit: int, conn: sqlite3.Connection) -> List[dict]:
    """FTS5 降级方案：LIKE 搜索（短词 / FTS 异常时）"""
    try:
        rows = conn.execute("""
            SELECT i.id, i.title, i.url, i.date, i.source_name, i.region,
                   i.categories, i.tags, i.summary, i.doc_no, i.status, i.level,
                   i.content,
                   (SELECT COUNT(*) FROM item_versions v WHERE v.item_id = i.id) AS version_count
            FROM items i
            WHERE i.title LIKE ? OR i.summary LIKE ? OR i.content LIKE ?
            ORDER BY date DESC, created_at DESC
            LIMIT ?
        """, (f"%{q}%", f"%{q}%", f"%{q}%", limit)).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            for jcol in ("categories", "tags"):
                try:
                    d[jcol] = json.loads(d.get(jcol) or "[]")
                except Exception:
                    d[jcol] = []
            content = d.get("content") or d.get("summary") or ""
            d["snippet"] = _make_snippet(content, q)
            d.pop("content", None)
            result.append(d)
        return result
    except Exception:
        return []


# ─────────────────────────────────────────────────────────
# Dashboard 增强智能面板（SQL 聚合，0 成本）
# ─────────────────────────────────────────────────────────

def get_dashboard_intel() -> dict:
    """
    解读覆盖率 + 机会雷达 + 风险预警 + 本周新增按桶
    全部使用 SQL 聚合，不扫全表在 Python 计算。
    """
    conn = get_conn()
    try:
        # 1. 解读覆盖率（最近100条）
        coverage_row = conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END) AS analyzed
            FROM (
                SELECT id FROM items
                ORDER BY CASE WHEN date IS NULL OR date='' THEN 1 ELSE 0 END,
                         date DESC, created_at DESC
                LIMIT 100
            ) recent
            LEFT JOIN item_analyses a ON a.item_id = recent.id
        """).fetchone()
        total_r = coverage_row["total"] or 0
        analyzed_r = coverage_row["analyzed"] or 0
        coverage = {
            "total": total_r,
            "analyzed": analyzed_r,
            "pct": round(analyzed_r / max(total_r, 1) * 100, 1),
        }

        # 2. 机会雷达（近30天，含关键词）
        opp_rows = conn.execute("""
            SELECT id, title, url, date, source_name, region, categories
            FROM items
            WHERE date >= date('now', '-30 days')
              AND (
                title   LIKE '%补贴%' OR title   LIKE '%试点%' OR title   LIKE '%申报%'
                OR title   LIKE '%征集%' OR title   LIKE '%招标%' OR title   LIKE '%资金%'
                OR summary LIKE '%补贴%' OR summary LIKE '%试点%' OR summary LIKE '%申报%'
                OR summary LIKE '%征集%' OR summary LIKE '%招标%' OR summary LIKE '%资金%'
              )
            ORDER BY date DESC, created_at DESC
            LIMIT 15
        """).fetchall()

        # 3. 风险预警（近30天）
        risk_rows = conn.execute("""
            SELECT id, title, url, date, source_name, region, categories
            FROM items
            WHERE date >= date('now', '-30 days')
              AND (
                title   LIKE '%事故%' OR title   LIKE '%处罚%' OR title   LIKE '%风险%'
                OR title   LIKE '%消防%' OR title   LIKE '%整改%' OR title   LIKE '%通报%'
                OR summary LIKE '%事故%' OR summary LIKE '%处罚%' OR summary LIKE '%风险%'
                OR summary LIKE '%消防%' OR summary LIKE '%整改%' OR summary LIKE '%通报%'
              )
            ORDER BY date DESC, created_at DESC
            LIMIT 15
        """).fetchall()

        # 4. 本周新增按桶（近7天）
        week_row = conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN categories LIKE '%政策%' OR categories LIKE '%通知%'
                              OR categories LIKE '%市场规则%' OR categories LIKE '%并网%'
                         THEN 1 ELSE 0 END) AS policy,
                SUM(CASE WHEN categories LIKE '%补贴%' OR categories LIKE '%示范%'
                         THEN 1 ELSE 0 END) AS subsidy,
                SUM(CASE WHEN categories LIKE '%招标%' OR categories LIKE '%中标%'
                         THEN 1 ELSE 0 END) AS tender,
                SUM(CASE WHEN categories LIKE '%标准%' OR categories LIKE '%安全消防%'
                              OR categories LIKE '%验收%' OR categories LIKE '%事故%'
                         THEN 1 ELSE 0 END) AS compliance
            FROM items
            WHERE date >= date('now', '-7 days')
        """).fetchone()

        def _fmt(r):
            try:
                cats = json.loads(r["categories"] or "[]")
            except Exception:
                cats = []
            return {
                "id": r["id"], "title": r["title"], "url": r["url"],
                "date": r["date"] or "", "source_name": r["source_name"] or "",
                "region": r["region"] or "全国", "categories": cats,
            }

        return {
            "coverage": coverage,
            "opportunity": {
                "count": len(opp_rows),
                "keywords": ["补贴", "试点", "申报", "征集", "招标", "资金"],
                "items": [_fmt(r) for r in opp_rows[:10]],
            },
            "risk": {
                "count": len(risk_rows),
                "keywords": ["事故", "处罚", "风险", "消防", "整改", "通报"],
                "items": [_fmt(r) for r in risk_rows[:10]],
            },
            "week_new": {
                "total":      week_row["total"]      or 0,
                "policy":     week_row["policy"]     or 0,
                "subsidy":    week_row["subsidy"]    or 0,
                "tender":     week_row["tender"]     or 0,
                "compliance": week_row["compliance"] or 0,
            },
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# Project Scope (表单1-4落地) — 轻量配置存储
# ─────────────────────────────────────────────────────────

_CREATE_PROJECT_SCOPE = """
CREATE TABLE IF NOT EXISTS project_scope (
  id INTEGER PRIMARY KEY CHECK (id=1),
  config_json TEXT NOT NULL,
  updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);
"""

# v0 默认配置（按迷你猪当前建议的 Must/Should/Could/Won't）
DEFAULT_PROJECT_SCOPE = {
    "version": 1,
    "form1": {
        "buckets": {"policy": "M", "subsidy": "M", "tender": "M", "compliance": "C"},
        "geo_mode": "key_provinces",  # key_provinces | nationwide
        "key_provinces": ["广东", "江苏", "浙江", "山东", "内蒙古"],
        "scenarios": {"工商业储能": "S", "独立/共享储能": "S", "电网侧": "C"},
    },
    "form2": {
        "official_sites": "M",
        "trading_centers": "M",
        "grid_ecp": "S",
        "aggregators": "S",
        "wechat_notices": "C",
        "login_paywalled": "W",
    },
    "form3": {
        "fields": {
            "title": "M",
            "url": "M",
            "published_at": "M",
            "issuer": "S",
            "region": "S",
            "bucket": "S",
            "deadline": "S",
            "doc_no": "C",
            "content_fulltext": "S",
            "attachments": "C",
            "versioning": "C",
        }
    },
    "form4": {
        "website": "M",
        "wechat_oa": "M",
        "mini_program": "S",
        "alert_rules": {"high_priority": "M", "daily_digest": "S", "real_time": "C"},
    },
}


def _ensure_project_scope_row(conn: sqlite3.Connection) -> None:
    conn.executescript(_CREATE_PROJECT_SCOPE)
    row = conn.execute("SELECT config_json FROM project_scope WHERE id=1").fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO project_scope (id, config_json) VALUES (1, ?)",
            (json.dumps(DEFAULT_PROJECT_SCOPE, ensure_ascii=False),),
        )
        conn.commit()


def get_project_scope() -> dict:
    conn = get_conn()
    try:
        _ensure_project_scope_row(conn)
        row = conn.execute("SELECT config_json, updated_at FROM project_scope WHERE id=1").fetchone()
        cfg = {}
        if row and row[0]:
            try:
                cfg = json.loads(row[0])
            except Exception:
                cfg = DEFAULT_PROJECT_SCOPE
        return {"config": cfg, "updated_at": row[1] if row else None}
    finally:
        conn.close()


def set_project_scope(config: dict) -> dict:
    # 最少校验：必须是 dict
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    conn = get_conn()
    try:
        _ensure_project_scope_row(conn)
        conn.execute(
            "UPDATE project_scope SET config_json=?, updated_at=datetime('now','localtime') WHERE id=1",
            (json.dumps(config, ensure_ascii=False),),
        )
        conn.commit()
        return get_project_scope()
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# Import helper: ingest external offline scrape SQLite (zip包产出)
# ─────────────────────────────────────────────────────────

def upsert_item_by_url(item: dict) -> tuple:
    """按 url upsert（避免 hash= url|title 导致同URL重复插入）。

    返回 (item_id, is_new, is_changed)
    """
    snap = compute_snapshot_hash(item.get("title", ""), item.get("summary", ""))

    conn = get_conn()
    try:
        row = conn.execute("SELECT id, title FROM items WHERE url=? ORDER BY id DESC LIMIT 1", (item.get("url", ""),)).fetchone()
        if row is None:
            # 新插入：沿用现有逻辑
            item_id, is_new, is_changed = upsert_item_with_version(item)
            return item_id, True, is_changed

        item_id = row[0]

        # 更新主要字段（轻量覆盖）
        conn.execute(
            """
            UPDATE items
            SET title=?, summary=?, date=?, source_id=?, source_name=?, region=?,
                categories=?, tags=?, doc_no=?, issuer=?, level=?, status=?, effective_date=?,
                impact_on=?, compliance_topics=?, download_url=?, summary_1line=?,
                source_reliability=?, content=?
            WHERE id=?
            """,
            (
                item.get("title", "") or row[1] or "",
                item.get("summary", "") or "",
                item.get("date", "") or "",
                item.get("source_id", "") or "",
                item.get("source_name", "") or "",
                item.get("region", "全国") or "全国",
                json.dumps(item.get("categories", []), ensure_ascii=False),
                json.dumps(item.get("tags", []), ensure_ascii=False),
                item.get("doc_no", "") or "",
                json.dumps(item.get("issuer", []), ensure_ascii=False),
                item.get("level", "国家"),
                item.get("status", "现行"),
                item.get("effective_date", "") or "",
                json.dumps(item.get("impact_on", []), ensure_ascii=False),
                json.dumps(item.get("compliance_topics", []), ensure_ascii=False),
                item.get("download_url", "") or "",
                item.get("summary_1line", "") or "",
                item.get("source_reliability", "official"),
                item.get("content", "") or "",
                item_id,
            ),
        )
        conn.commit()

        # 版本追踪（复用 item_versions）
        last_ver = conn.execute(
            "SELECT snapshot_hash FROM item_versions WHERE item_id=? ORDER BY id DESC LIMIT 1",
            (item_id,),
        ).fetchone()

        is_changed = False
        if last_ver is None or last_ver[0] != snap:
            content_snap = (item.get("content") or "").strip()[:20000]
            conn.execute(
                "INSERT INTO item_versions (item_id, snapshot_hash, content_snapshot) VALUES (?,?,?)",
                (item_id, snap, content_snap),
            )
            conn.commit()
            if last_ver is not None and last_ver[0] != snap:
                is_changed = True

        return item_id, False, is_changed

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 收藏夹
# ─────────────────────────────────────────────────────────

def get_bookmarks(user_id: int) -> list:
    conn = get_conn()
    try:
        rows = conn.execute("""
            SELECT b.item_id, b.note, b.created_at,
                   i.title, i.date, i.region, i.source_name, i.categories, i.url, i.status, i.level
            FROM bookmarks b JOIN items i ON b.item_id = i.id
            WHERE b.user_id = ?
            ORDER BY b.created_at DESC
        """, (user_id,)).fetchall()
        result = []
        for r in rows:
            import json as _json
            cats = _json.loads(r[7] or "[]") if isinstance(r[7], str) else r[7] or []
            result.append({
                "item_id": r[0], "note": r[1], "created_at": r[2],
                "title": r[3], "date": r[4], "region": r[5],
                "source_name": r[6], "categories": cats, "url": r[8],
                "status": r[9], "level": r[10],
            })
        return result
    finally:
        conn.close()

def add_bookmark(user_id: int, item_id: int, note: str = "") -> bool:
    conn = get_conn()
    try:
        conn.execute("INSERT OR IGNORE INTO bookmarks(user_id,item_id,note) VALUES(?,?,?)",
                     (user_id, item_id, note))
        conn.commit()
        return True
    finally:
        conn.close()

def remove_bookmark(user_id: int, item_id: int) -> bool:
    conn = get_conn()
    try:
        conn.execute("DELETE FROM bookmarks WHERE user_id=? AND item_id=?", (user_id, item_id))
        conn.commit()
        return True
    finally:
        conn.close()

def is_bookmarked(user_id: int, item_id: int) -> bool:
    conn = get_conn()
    try:
        r = conn.execute("SELECT 1 FROM bookmarks WHERE user_id=? AND item_id=?",
                         (user_id, item_id)).fetchone()
        return r is not None
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print(f"DB initialized/migrated at {DB_PATH}")
