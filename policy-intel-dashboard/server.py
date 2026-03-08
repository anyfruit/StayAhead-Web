#!/usr/bin/env python3
"""
server.py v4 — FastAPI 后端 + 静态文件托管
启动: python server.py  或  uvicorn server:app --reload --port 8765

v4 新增:
  - /api/scrape-status          数据源状态（最近抓取时间/条数/错误）
  - /api/subscriptions          GET / POST  订阅管理
  - /api/subscriptions/{id}     DELETE
  - /api/notifications          GET  站内通知
  - /api/notifications/{id}/read   POST 标记已读
  - /api/notifications/read-all   POST 全部标记已读
  - /api/notifications/count    GET  未读数
  - /api/digest/daily           GET  每日摘要（JSON）
  - /api/report/weekly          GET  ?format=md 周报 Markdown
  - /api/auth/profile           GET/PATCH 用户邮箱
"""
import csv
import difflib
import io
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

import yaml
from fastapi import FastAPI, Query, Depends, Response, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import sys
sys.path.insert(0, str(Path(__file__).parent))

# Load local .env (for OPENAI_API_KEY etc.)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except Exception:
    pass

from db import (
    init_db, query_items, count_items, get_stats,
    get_sources_list, get_conn,
    get_scrape_status,
    # subscriptions
    create_subscription, get_subscriptions, get_subscription, delete_subscription,
    # notifications
    create_notification, get_notifications, get_unread_count,
    mark_notification_read, mark_all_read, get_total_notifications,
    # digest
    get_items_for_digest,
    # analyses
    get_latest_analysis, save_analysis,
    # v5 新增
    fts_search, get_dashboard_intel,
    # scope (表单1-4)
    get_project_scope, set_project_scope,
    # 收藏夹
    get_bookmarks, add_bookmark, remove_bookmark, is_bookmarked,
)
from tags import CATEGORY_TYPES
from auth import (
    init_users_table, create_user, authenticate_user,
    create_access_token, get_current_user, get_optional_user,
)
from notifier import smtp_configured

# ── 初始化 ─────────────────────────────────────────────────────
init_db()
init_users_table()

app = FastAPI(
    title="储能政策情报看板 API v4",
    description="中国储能政策/合规/补贴/招标/标准 实时情报聚合（本地运行）",
    version="4.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
    allow_credentials=True,
)

STATIC_DIR   = Path(__file__).parent / "static"
SOURCES_FILE = Path(__file__).parent / "sources.yaml"

# ── 桶映射（共享常量）─────────────────────────────────────────
BUCKET_MAP = {
    "policy":     ["政策/规划/指导意见","通知/办法/细则/实施方案","市场规则","并网与调度"],
    "subsidy":    ["补贴资金/奖补","示范项目/试点清单"],
    "tender":     ["招标公告","中标结果/候选人公示"],
    "compliance": ["标准规范","安全消防","验收/检测/认证","事故通报/风险预警/执法处罚"],
}

PROVINCE_ORDER = [
    "全国","北京","天津","河北","山西","内蒙古","辽宁","吉林","黑龙江",
    "上海","江苏","浙江","安徽","福建","江西","山东","河南","湖北","湖南",
    "广东","广西","海南","重庆","四川","贵州","云南","西藏",
    "陕西","甘肃","青海","宁夏","新疆","兵团",
]


# ─────────────────────────────────────────────────────────
# Pydantic 模型
# ─────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class ProfilePatch(BaseModel):
    email: Optional[str] = None

class ScopeUpdate(BaseModel):
    config: dict

class SubscriptionCreate(BaseModel):
    name:         str = "我的订阅"
    regions:      List[str] = []
    categories:   List[str] = []
    keywords:     List[str] = []
    buckets:      List[str] = []
    frequency:    str = "daily"      # instant | daily
    notify_email: str = ""
    webhook_url:  str = ""


# ─────────────────────────────────────────────────────────
# Auth API
# ─────────────────────────────────────────────────────────
@app.post("/api/auth/register")
def api_register(req: RegisterRequest, response: Response):
    try:
        user = create_user(req.username, req.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    token = create_access_token(user["id"], user["username"])
    response.set_cookie("access_token", token, httponly=True, samesite="lax", max_age=86400*7)
    return {"ok": True, "username": user["username"]}


@app.post("/api/auth/login")
def api_login(req: LoginRequest, response: Response):
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_access_token(user["id"], user["username"])
    response.set_cookie("access_token", token, httponly=True, samesite="lax", max_age=86400*7)
    return {"ok": True, "username": user["username"]}


@app.post("/api/auth/logout")
def api_logout(response: Response):
    response.delete_cookie("access_token")
    return {"ok": True}


@app.get("/api/auth/me")
def api_me(current_user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id,username,email,created_at FROM users WHERE id=?",
            (current_user["id"],)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="用户不存在")
        d = dict(row)
        d["smtp_configured"] = smtp_configured()
        return d
    finally:
        conn.close()


@app.patch("/api/auth/profile")
def api_profile_patch(req: ProfilePatch, current_user: dict = Depends(get_current_user)):
    """更新用户邮箱（用于接收摘要邮件）"""
    if req.email is not None:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE users SET email=? WHERE id=?",
                (req.email.strip(), current_user["id"])
            )
            conn.commit()
        finally:
            conn.close()
    return {"ok": True}


# ─────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────
@app.get("/api/dashboard")
def api_dashboard(
    latest_n: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT region, categories FROM items").fetchall()
        matrix_data: dict = {}
        for row in rows:
            region = (row[0] or "全国").strip() or "全国"
            try:
                cats = json.loads(row[1] or "[]")
            except Exception:
                cats = []
            if region not in matrix_data:
                matrix_data[region] = {"policy":0,"subsidy":0,"tender":0,"compliance":0}
            for bucket, bcats in BUCKET_MAP.items():
                if any(c in bcats for c in cats):
                    matrix_data[region][bucket] += 1

        matrix = []
        for region, counts in matrix_data.items():
            total = sum(counts.values())
            matrix.append({"region":region,"total":total,**counts})

        def _sort_key(r):
            try: idx = PROVINCE_ORDER.index(r["region"])
            except ValueError: idx = len(PROVINCE_ORDER)
            return (idx, -r["total"])
        matrix.sort(key=_sort_key)

        latest_rows = conn.execute(
            """SELECT id,title,url,date,source_name,region,categories
               FROM items
               ORDER BY CASE WHEN date IS NULL OR date='' THEN 1 ELSE 0 END,
                        date DESC, created_at DESC
               LIMIT ?""",
            (latest_n,)
        ).fetchall()

        latest = []
        for r in latest_rows:
            try: cats = json.loads(r[6] or "[]")
            except Exception: cats = []
            bucket_label = "政策"
            for bk, bcats in BUCKET_MAP.items():
                if any(c in bcats for c in cats):
                    bucket_label = {"policy":"政策","subsidy":"补贴","tender":"招标","compliance":"合规"}[bk]
                    break
            latest.append({
                "id":r[0],"title":r[1],"url":r[2],"date":r[3] or "",
                "source_name":r[4] or "","region":r[5] or "全国",
                "categories":cats,"bucket":bucket_label,
            })

        return {"matrix":matrix,"latest":latest,"updated_at":datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# Items API
# ─────────────────────────────────────────────────────────
@app.get("/api/items")
def api_items(
    days:           int                  = Query(30, ge=1, le=365),
    categories:     Optional[List[str]] = Query(None),
    region:         Optional[str]        = Query(None),
    source_id:      Optional[str]        = Query(None),
    keyword:        Optional[str]        = Query(None),
    tags:           Optional[List[str]] = Query(None),
    status:         Optional[str]        = Query(None),
    level:          Optional[str]        = Query(None),
    impact_on:      Optional[List[str]] = Query(None),
    relevant_only:  bool                 = Query(False),
    limit:          int                  = Query(25, ge=1, le=200),
    offset:         int                  = Query(0, ge=0),
    current_user:   Optional[dict]       = Depends(get_optional_user),
):
    items = query_items(
        days=days, categories=categories, region=region, source_id=source_id,
        keyword=keyword, tags=tags, status=status, level=level, impact_on=impact_on,
        relevant_only=relevant_only, limit=limit, offset=offset,
    )
    total = count_items(
        days=days, categories=categories, region=region, source_id=source_id,
        keyword=keyword, tags=tags, status=status, level=level, impact_on=impact_on,
        relevant_only=relevant_only,
    )
    return {"total": total, "limit": limit, "offset": offset, "items": items}


# ─────────────────────────────────────────────────────────
# Stats & Sources
# ─────────────────────────────────────────────────────────
@app.get("/api/stats")
def api_stats():
    return get_stats()


@app.get("/api/stats/trend")
def api_stats_trend(months: int = Query(12, ge=3, le=24)):
    """返回最近 N 个月每月政策数量（按主要 tag 分组）。

    返回格式:
      {"months": ["2025-04", ...], "series": {"储能主题": [..], ...}}

    只统计有有效 date（YYYY-MM-DD）的条目；无日期条目不纳入趋势。
    """

    def add_months(d: datetime, dm: int) -> datetime:
        y = d.year + (d.month - 1 + dm) // 12
        m = (d.month - 1 + dm) % 12 + 1
        return d.replace(year=y, month=m, day=1)

    now0 = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start = add_months(now0, -(months - 1))
    month_labels = [add_months(start, i).strftime("%Y-%m") for i in range(months)]
    start_date = start.strftime("%Y-%m-01")

    TAGS = ["储能主题", "新能源", "电力市场", "补贴", "招标"]

    conn = get_conn()
    try:
        series = {t: {m: 0 for m in month_labels} for t in TAGS}
        for t in TAGS:
            rows = conn.execute(
                """
                SELECT strftime('%Y-%m', date) AS month, COUNT(*) AS cnt
                FROM items
                WHERE date >= ?
                  AND date IS NOT NULL AND date != ''
                  AND tags LIKE ?
                GROUP BY month
                ORDER BY month
                """,
                (start_date, f'%"{t}"%'),
            ).fetchall()
            for r in rows:
                mm = r[0]
                if mm in series[t]:
                    series[t][mm] = int(r[1] or 0)

        return {
            "months": month_labels,
            "series": {t: [series[t][m] for m in month_labels] for t in TAGS},
        }
    finally:
        conn.close()


@app.get("/api/sources")
def api_sources():
    """直接从 items 表读取实际存在的来源（不依赖 sources.yaml）"""
    return [
        {"id": s["source_id"], "name": s["source_name"], "item_count": s["cnt"]}
        for s in get_sources_list()
        if s["source_id"] and s["cnt"] > 0
    ]


# ─────────────────────────────────────────────────────────
# Project Scope (表单1-4)
# ─────────────────────────────────────────────────────────
@app.get("/api/scope")
def api_get_scope(current_user: dict = Depends(get_current_user)):
    return get_project_scope()


@app.post("/api/scope")
def api_set_scope(req: ScopeUpdate, current_user: dict = Depends(get_current_user)):
    try:
        return set_project_scope(req.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─────────────────────────────────────────────────────────
# 数据源状态
# ─────────────────────────────────────────────────────────
@app.get("/api/scrape-status")
def api_scrape_status(current_user: dict = Depends(get_current_user)):
    """
    返回每个 source 的最近一次抓取记录 + yaml 中的 source 元信息。
    用于"数据源状态"页。
    """
    # 从 yaml 读 source 配置
    try:
        with open(SOURCES_FILE, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        src_cfg = {s["id"]: s for s in data.get("sources",[])}
    except Exception:
        src_cfg = {}

    db_status = {r["source_id"]: r for r in get_scrape_status()}

    result = []
    for sid, cfg in src_cfg.items():
        db_row = db_status.get(sid, {})
        result.append({
            "source_id":         sid,
            "name":              cfg.get("name", sid),
            "region":            cfg.get("region","全国"),
            "type":              cfg.get("type","html"),
            "enabled":           cfg.get("enabled", True),
            "fetch_interval_h":  cfg.get("fetch_interval_h",24),
            "last_run_at":       db_row.get("last_run_at"),
            "items_found":       db_row.get("items_found", 0),
            "items_new":         db_row.get("items_new", 0),
            "error":             db_row.get("error"),
            "item_count":        db_row.get("item_count", 0),
        })

    # 最近 10 次全局抓取日志
    conn = get_conn()
    try:
        recent_log = [dict(r) for r in conn.execute(
            """SELECT run_at, source_id, items_found, items_new, error
               FROM scrape_log ORDER BY run_at DESC LIMIT 10"""
        ).fetchall()]
    finally:
        conn.close()

    return {"sources": result, "recent_log": recent_log}


# ─────────────────────────────────────────────────────────
# 订阅 API
# ─────────────────────────────────────────────────────────
@app.get("/api/subscriptions")
def api_get_subscriptions(current_user: dict = Depends(get_current_user)):
    subs = get_subscriptions(current_user["id"])
    return {"subscriptions": subs}


@app.post("/api/subscriptions", status_code=201)
def api_create_subscription(
    req: SubscriptionCreate,
    current_user: dict = Depends(get_current_user),
):
    if not req.name.strip():
        raise HTTPException(status_code=400, detail="订阅名称不能为空")
    if req.frequency not in ("instant","daily"):
        raise HTTPException(status_code=400, detail="频率只能是 instant 或 daily")
    sub = create_subscription(current_user["id"], req.model_dump())
    return {"ok": True, "subscription": sub}


@app.delete("/api/subscriptions/{sub_id}")
def api_delete_subscription(sub_id: int, current_user: dict = Depends(get_current_user)):
    ok = delete_subscription(sub_id, current_user["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="订阅不存在或无权限")
    return {"ok": True}


# ─────────────────────────────────────────────────────────
# 通知 API
# ─────────────────────────────────────────────────────────
@app.get("/api/notifications/count")
def api_notif_count(current_user: dict = Depends(get_current_user)):
    return {"unread": get_unread_count(current_user["id"])}


@app.get("/api/notifications")
def api_get_notifications(
    unread_only: bool = Query(False),
    limit:       int  = Query(60, ge=1, le=200),
    offset:      int  = Query(0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    uid    = current_user["id"]
    items  = get_notifications(uid, unread_only=unread_only, limit=limit, offset=offset)
    total  = get_total_notifications(uid, unread_only=unread_only)
    unread = get_unread_count(uid)
    return {"total": total, "unread": unread, "notifications": items}


@app.post("/api/notifications/{notif_id}/read")
def api_mark_read(notif_id: int, current_user: dict = Depends(get_current_user)):
    ok = mark_notification_read(notif_id, current_user["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="通知不存在或无权限")
    return {"ok": True}


@app.post("/api/notifications/read-all")
def api_mark_all_read(current_user: dict = Depends(get_current_user)):
    count = mark_all_read(current_user["id"])
    return {"ok": True, "marked": count}


# ─────────────────────────────────────────────────────────
# 日报 / 摘要
# ─────────────────────────────────────────────────────────
@app.get("/api/digest/daily")
def api_digest_daily(
    days:         int          = Query(1, ge=1, le=30, description="回溯天数，默认1（今日）"),
    sub_id:       Optional[int] = Query(None, ge=1, description="仅生成某个订阅的摘要（订阅 id）"),
    brief:        bool         = Query(False, description="仅返回 count，不返回 items 列表（用于订阅列表展示）"),
    send_email:   bool         = Query(False, description="同时发送邮件（需配置 SMTP）"),
    current_user: dict         = Depends(get_current_user),
):
    """
    按用户订阅生成每日摘要。
    返回 JSON，每个订阅对应一个 section。
    ?send_email=true 时额外触发 SMTP 发送（收件人 = 各订阅的 notify_email）。
    """
    subs = get_subscriptions(current_user["id"])

    # 支持只查看某一个订阅（用于订阅列表“匹配数量”/调试）
    if sub_id is not None:
        subs = [s for s in subs if int(s.get("id") or 0) == int(sub_id)]
        if not subs:
            raise HTTPException(status_code=404, detail="订阅不存在或无权限")

    if not subs:
        return {"sections": [], "period": f"近{days}天", "generated_at": datetime.now().isoformat()}

    sections = []
    for sub in subs:
        if not sub.get("enabled", 1):
            continue
        items = get_items_for_digest(since_days=days, sub=sub)
        cnt = len(items)
        sections.append({
            "subscription_id":   sub["id"],
            "subscription_name": sub["name"],
            "items": ([] if brief else items),
            "count": cnt,
        })

    # 可选邮件发送（brief 模式不发送）
    if send_email and (not brief) and smtp_configured():
        from notifier import send_email as _send, build_digest_html
        for sec in sections:
            sub = next((s for s in subs if s["id"] == sec["subscription_id"]), None)
            if not sub:
                continue
            to = sub.get("notify_email","")
            if not to:
                # fallback: 用户账户邮箱
                conn = get_conn()
                try:
                    row = conn.execute("SELECT email FROM users WHERE id=?", (current_user["id"],)).fetchone()
                    to = row[0] if row else ""
                finally:
                    conn.close()
            if to:
                html = build_digest_html([sec], period_label=f"每日摘要（近{days}天）")
                _send(to=to, subject=f"【储能政策情报】每日摘要 {datetime.now().strftime('%Y-%m-%d')}",
                      html_body=html)

    return {
        "sections":     sections,
        "period":       f"近{days}天",
        "generated_at": datetime.now().isoformat(),
        "smtp_enabled": smtp_configured(),
    }


# ─────────────────────────────────────────────────────────
# 周报 Markdown 导出
# ─────────────────────────────────────────────────────────
@app.get("/api/report/weekly")
def api_report_weekly(
    days:         int = Query(7, ge=1, le=30),
    format:       str = Query("md", description="md | json"),
    current_user: dict = Depends(get_current_user),
):
    """
    生成周报（默认近7天）。
    ?format=md  → Markdown 文本（Content-Type: text/markdown）
    ?format=json → JSON
    """
    subs = get_subscriptions(current_user["id"])
    date_range = f"{(datetime.now()-timedelta(days=days)).strftime('%Y-%m-%d')} ~ {datetime.now().strftime('%Y-%m-%d')}"

    # 无订阅时退回到全量
    if not subs:
        all_items = query_items(days=days, limit=200)
        sections = [{"subscription_name":"全部", "items": all_items}]
    else:
        sections = []
        for sub in subs:
            if not sub.get("enabled",1):
                continue
            items = get_items_for_digest(since_days=days, sub=sub)
            sections.append({"subscription_name": sub["name"], "items": items})

    if format == "json":
        return {"sections": sections, "date_range": date_range, "days": days}

    # ── Markdown 格式 ────────────────────────────────────────
    lines = [
        f"# 储能政策情报周报",
        f"",
        f"> 时间范围：{date_range}  ",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"> 用户：{current_user['username']}",
        f"",
        "---",
        "",
    ]

    total_count = 0
    for sec in sections:
        items = sec["items"]
        if not items:
            continue
        total_count += len(items)
        lines.append(f"## {sec['subscription_name']} ({len(items)} 条)")
        lines.append("")

        # 按桶分组
        buckets: dict = {"政策": [], "补贴": [], "招标": [], "合规": [], "其他": []}
        for it in items:
            cats = it.get("categories", [])
            placed = False
            for bk, bcats in BUCKET_MAP.items():
                if any(c in bcats for c in cats):
                    label = {"policy":"政策","subsidy":"补贴","tender":"招标","compliance":"合规"}[bk]
                    buckets[label].append(it)
                    placed = True
                    break
            if not placed:
                buckets["其他"].append(it)

        for bucket_label, bitems in buckets.items():
            if not bitems:
                continue
            lines.append(f"### {bucket_label}")
            lines.append("")
            for it in bitems:
                title   = it.get("title","").replace("|","｜")
                url     = it.get("url","")
                date_s  = it.get("date","")[:10] or "—"
                region  = it.get("region","") or ""
                source  = it.get("source_name","") or ""
                ver_cnt = it.get("version_count",0) or 0
                ver_tag = f" 🔄×{ver_cnt}" if ver_cnt > 1 else ""
                lines.append(f"- **[{title}]({url})**{ver_tag}  ")
                meta = []
                if date_s != "—": meta.append(f"📅 {date_s}")
                if source: meta.append(source)
                if region and region != "全国": meta.append(f"📍{region}")
                if meta:
                    lines.append(f"  *{' · '.join(meta)}*")
                lines.append("")
            lines.append("")
        lines.append("---")
        lines.append("")

    if total_count == 0:
        lines.append("*本周期内暂无符合订阅条件的新内容。*")
        lines.append("")

    lines += [
        "---",
        f"*本报告由 储能政策情报看板 v4 自动生成 · {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
    ]

    md_text = "\n".join(lines)
    return PlainTextResponse(
        content=md_text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition":
                 f'attachment; filename="weekly_report_{datetime.now().strftime("%Y%m%d")}.md"'},
    )


# ─────────────────────────────────────────────────────────
# Filters meta
# ─────────────────────────────────────────────────────────
@app.get("/api/filters/meta")
def api_filters_meta(days: int = Query(0, ge=0, le=365)):
    """
    返回筛选器所需的元数据（地区/分类/状态/层级/影响域统计）。
    统计逻辑与 query_items 保持一致：days>0 时包含无日期条目。
    """
    conn = get_conn()
    try:
        # 日期条件（与 query_items 保持一致：包含无日期条目）
        date_cond = ""
        date_params: list = []
        if days > 0:
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            date_cond = "WHERE (date >= ? OR date IS NULL OR date = '')"
            date_params = [since]

        # 地区统计
        db_region_rows = conn.execute(
            f"SELECT region, COUNT(*) as cnt FROM items {date_cond} GROUP BY region",
            date_params,
        ).fetchall()
        region_counts = {r[0]: int(r[1]) for r in db_region_rows if r[0]}

        # 只显示有数据的地区（全国 + 实际来源地区）
        regions = sorted(
            [r for r in region_counts if region_counts[r] > 0],
            key=lambda r: (0 if r == "全国" else 1, r)
        )

        # 分类统计
        category_counts = {c: 0 for c in CATEGORY_TYPES}
        cat_rows = conn.execute(
            f"SELECT categories FROM items {date_cond}", date_params
        ).fetchall()
        for (cats_json,) in cat_rows:
            try:
                cats = json.loads(cats_json or "[]")
            except Exception:
                cats = []
            for c in (cats if isinstance(cats, list) else []):
                if c in category_counts:
                    category_counts[c] += 1

        # 状态统计
        status_rows = conn.execute(
            f"SELECT status, COUNT(*) FROM items {date_cond} GROUP BY status",
            date_params,
        ).fetchall()
        status_counts = {r[0]: r[1] for r in status_rows if r[0]}

        # 层级统计
        level_rows = conn.execute(
            f"SELECT level, COUNT(*) FROM items {date_cond} GROUP BY level",
            date_params,
        ).fetchall()
        level_counts = {r[0]: r[1] for r in level_rows if r[0]}

        # 影响域统计（从 JSON array LIKE 查）
        IMPACTS = ["电站开发商","储能系统集成商","设备制造商","电网公司","检测认证机构","运维单位","消防部门"]
        impact_counts = {}
        for imp in IMPACTS:
            if days > 0:
                since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
                sql = "SELECT COUNT(*) FROM items WHERE impact_on LIKE ? AND (date >= ? OR date IS NULL OR date = '')"
                params_imp = [f'%"{imp}"%', since]
            else:
                sql = "SELECT COUNT(*) FROM items WHERE impact_on LIKE ?"
                params_imp = [f'%"{imp}"%']
            cnt = conn.execute(sql, params_imp).fetchone()[0]
            impact_counts[imp] = cnt

    finally:
        conn.close()

    return {
        "regions":        regions,
        "region_counts":  region_counts,
        "categories":     CATEGORY_TYPES,
        "category_counts": category_counts,
        "statuses":       ["现行","征求意见","废止"],
        "status_counts":  status_counts,
        "levels":         ["国家","省"],
        "level_counts":   level_counts,
        "impact_on":      ["电站开发商","储能系统集成商","设备制造商","电网公司","检测认证机构","运维单位","消防部门"],
        "impact_counts":  impact_counts,
        "time_ranges": [
            {"label":"近7天","days":7},{"label":"近30天","days":30},
            {"label":"近90天","days":90},{"label":"近180天","days":180},{"label":"近1年","days":365},
        ],
    }


# ─────────────────────────────────────────────────────────
# 公开 API（无需登录）
# ─────────────────────────────────────────────────────────

@app.get("/api/public/dashboard")
def api_public_dashboard(latest_n: int = Query(10, ge=1, le=10)):
    """公开 Dashboard：部分统计 + Top10 最新动态（无需登录）"""
    conn = get_conn()
    try:
        total     = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        recent_7d = conn.execute(
            "SELECT COUNT(*) FROM items WHERE date >= date('now','-7 days')"
        ).fetchone()[0]

        latest_rows = conn.execute(
            """SELECT id,title,url,date,source_name,region,categories
               FROM items
               ORDER BY CASE WHEN date IS NULL OR date='' THEN 1 ELSE 0 END,
                        date DESC, created_at DESC
               LIMIT ?""",
            (latest_n,)
        ).fetchall()

        latest = []
        for r in latest_rows:
            try: cats = json.loads(r[6] or "[]")
            except Exception: cats = []
            bucket_label = "政策"
            for bk, bcats in BUCKET_MAP.items():
                if any(c in bcats for c in cats):
                    bucket_label = {"policy":"政策","subsidy":"补贴","tender":"招标","compliance":"合规"}[bk]
                    break
            latest.append({
                "id":r[0],"title":r[1],"url":r[2],"date":r[3] or "",
                "source_name":r[4] or "","region":r[5] or "全国",
                "bucket":bucket_label,
            })

        return {
            "total":      total,
            "recent_7d":  recent_7d,
            "latest":     latest,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    finally:
        conn.close()


@app.get("/api/public/items")
def api_public_items():
    """公开条目列表：最近10条，只读（无需登录）"""
    conn = get_conn()
    try:
        rows = conn.execute(
            """SELECT i.id,i.title,i.url,i.date,i.source_name,i.region,
                      i.categories,i.tags,i.summary,i.doc_no,i.status,i.level,
                      (SELECT COUNT(*) FROM item_versions v WHERE v.item_id = i.id) AS version_count
               FROM items i
               ORDER BY CASE WHEN i.date IS NULL OR i.date='' THEN 1 ELSE 0 END,
                        i.date DESC, i.created_at DESC
               LIMIT 10"""
        ).fetchall()

        items = []
        for row in rows:
            d = dict(row)
            for jcol in ("categories","tags"):
                try:    d[jcol] = json.loads(d.get(jcol) or "[]")
                except: d[jcol] = []
            items.append(d)

        return {"items": items, "total": len(items)}
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 条目全文内容（站内阅读存档）
# ─────────────────────────────────────────────────────────

@app.get("/api/items/{item_id}/content")
def api_item_content(item_id: int, current_user: dict = Depends(get_current_user)):
    """返回条目全文存档（登录后可访问）。content 为空时返回 has_content=false。"""
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, title, url, content FROM items WHERE id=?", (item_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="条目不存在")
        content = row["content"] or ""
        return {
            "item_id":     item_id,
            "title":       row["title"],
            "url":         row["url"],
            "has_content": bool(content),
            "content":     content,
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 条目版本时间线
# ─────────────────────────────────────────────────────────

@app.get("/api/items/{item_id}/versions")
def api_item_versions(item_id: int, current_user: dict = Depends(get_current_user)):
    """返回条目的版本时间线（登录后才可访问）"""
    conn = get_conn()
    try:
        item = conn.execute(
            "SELECT id,title,url,date FROM items WHERE id=?", (item_id,)
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="条目不存在")

        versions = conn.execute(
            "SELECT id, snapshot_hash, detected_at FROM item_versions WHERE item_id=? ORDER BY id ASC",
            (item_id,)
        ).fetchall()

        return {
            "item_id": item_id,
            "title":   item[1],
            "versions": [dict(v) for v in versions],
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 「问政策」全文检索（FTS5）
# ─────────────────────────────────────────────────────────

@app.get("/api/search")
def api_search(
    q:     str = Query(..., min_length=1, description="搜索关键词（支持中文短语）"),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """
    全文检索（FTS5），匹配 title / summary / content。
    需要登录。返回匹配条目 + 文本摘要片段（snippet）。
    """
    results = fts_search(q.strip(), limit)
    return {
        "q":     q,
        "total": len(results),
        "items": results,
    }


# ─────────────────────────────────────────────────────────
# 条款变化 Diff（0成本，difflib）
# ─────────────────────────────────────────────────────────

@app.get("/api/items/{item_id}/diff")
def api_item_diff(item_id: int, current_user: dict = Depends(get_current_user)):
    """
    返回条目最近两版 content_snapshot 之间的 unified diff。
    has=false → 版本数 < 2 或无快照数据。
    """
    conn = get_conn()
    try:
        item = conn.execute(
            "SELECT id, title FROM items WHERE id=?", (item_id,)
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="条目不存在")

        ver_count = conn.execute(
            "SELECT COUNT(*) FROM item_versions WHERE item_id=?", (item_id,)
        ).fetchone()[0]

        if ver_count < 2:
            return {"has": False, "item_id": item_id, "version_count": ver_count,
                    "reason": "版本数不足 2，暂无可比较的变化"}

        # 取最近两版（id DESC）
        versions = conn.execute(
            """SELECT id, snapshot_hash, detected_at, content_snapshot
               FROM item_versions WHERE item_id=? ORDER BY id DESC LIMIT 2""",
            (item_id,)
        ).fetchall()

        newer = dict(versions[0])
        older = dict(versions[1])

        old_snap = (older.get("content_snapshot") or "")
        new_snap = (newer.get("content_snapshot") or "")

        if not old_snap and not new_snap:
            return {
                "has": False, "item_id": item_id, "version_count": ver_count,
                "reason": "历史版本尚无 content_snapshot（新功能，需等下次内容变更后自动记录）",
            }

        old_lines = old_snap.splitlines(keepends=True)
        new_lines = new_snap.splitlines(keepends=True)

        from_label = f"版本 {older['id']}  {(older.get('detected_at') or '')[:16]}"
        to_label   = f"版本 {newer['id']}  {(newer.get('detected_at') or '')[:16]}"

        diff_lines = list(difflib.unified_diff(
            old_lines, new_lines,
            fromfile=from_label, tofile=to_label,
            lineterm="",
        ))

        return {
            "has":           True,
            "item_id":       item_id,
            "title":         item["title"],
            "version_count": ver_count,
            "from_version":  {"id": older["id"], "detected_at": older.get("detected_at")},
            "to_version":    {"id": newer["id"], "detected_at": newer.get("detected_at")},
            "diff":          "\n".join(diff_lines),
            "diff_lines":    len(diff_lines),
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# 合规清单导出（基于 AI 解读 actions）
# ─────────────────────────────────────────────────────────

@app.get("/api/items/{item_id}/checklist")
def api_item_checklist(
    item_id: int,
    format:  str = Query("md", description="md | csv"),
    current_user: dict = Depends(get_current_user),
):
    """
    基于最新 AI 解读（analysis_json.actions）导出合规清单。
    format=md  → Markdown（下载）
    format=csv → CSV（下载）
    """
    cached = get_latest_analysis(item_id)
    if not cached or not cached.get("analysis"):
        raise HTTPException(
            status_code=404,
            detail="暂无解读数据，请先生成 AI 政策解读（POST /api/items/{id}/analysis）"
        )

    analysis = cached["analysis"]
    actions  = analysis.get("actions") or []

    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT title, url, date FROM items WHERE id=?", (item_id,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="条目不存在")

    title   = row["title"]
    url     = row["url"]
    date_s  = row["date"] or "—"
    gen_at  = (cached.get("created_at") or "")[:16]

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["#", "角色", "行动", "截止时间", "难度", "状态", "来源政策"])
        for i, ac in enumerate(actions, 1):
            writer.writerow([
                i,
                ac.get("role", ""),
                ac.get("action", ""),
                ac.get("deadline") or "",
                ac.get("effort") or "",
                "待完成",
                title,
            ])
        if not actions:
            writer.writerow(["—", "—", "暂无行动建议", "", "", "", title])
        return Response(
            content=output.getvalue().encode("utf-8-sig"),  # BOM for Excel
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="checklist_{item_id}.csv"'},
        )

    # ── Markdown 格式 ──────────────────────────────────────
    one_liner = analysis.get("one_liner", "")
    stance_map = {
        "positive": "🟢 利好", "negative": "🔴 利空",
        "neutral": "⚪ 中性", "mixed": "🟡 混合",
    }
    stance = stance_map.get(analysis.get("stance", "neutral"), "⚪ 中性")

    lines = [
        f"# ✅ 合规行动清单",
        f"",
        f"**政策标题：** {title}",
        f"**发布日期：** {date_s}",
        f"**政策链接：** {url}",
        f"**政策摘要：** {one_liner}",
        f"**利好/利空：** {stance}",
        f"**清单生成：** {gen_at}（基于 AI 解读，仅供参考）",
        f"",
        "---",
        "",
        "## 📋 行动清单（按角色）",
        "",
    ]

    if actions:
        for i, ac in enumerate(actions, 1):
            deadline = f"（⏰ 截止：{ac['deadline']}）" if ac.get("deadline") else ""
            effort   = f" `[{ac['effort']}]`" if ac.get("effort") else ""
            lines.append(f"- [ ] **{i}. [{ac.get('role', '负责方')}]** {ac.get('action', '')} {deadline}{effort}")
    else:
        lines.append("*暂无行动建议（请先生成 AI 解读）*")

    lines += [
        "",
        "---",
        "",
        "## 📌 关键条款",
        "",
    ]
    for kp in (analysis.get("key_points") or []):
        lines.append(f"- **{kp.get('point', '')}**")
        if kp.get("why_it_matters"):
            lines.append(f"  > {kp['why_it_matters']}")

    lines += [
        "",
        "## ⚠️ 风险提示",
        "",
    ]
    for r in (analysis.get("risks") or []):
        lines.append(f"- {r}")

    lines += [
        "",
        "---",
        f"*本清单由 储能政策情报看板 AI 功能自动生成，仅供参考，不构成法律建议。*",
    ]

    return PlainTextResponse(
        content="\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="checklist_{item_id}.md"',
        },
    )


# ─────────────────────────────────────────────────────────
# Dashboard 增强智能面板
# ─────────────────────────────────────────────────────────

@app.get("/api/dashboard/intel")
def api_dashboard_intel(current_user: dict = Depends(get_current_user)):
    """
    Dashboard 增强组件（SQL 聚合，0 LLM 成本）：
    - 解读覆盖率（最近100条）
    - 机会雷达（近30天含关键词条目）
    - 风险预警（近30天含风险关键词条目）
    - 本周新增（按桶分类）
    """
    return get_dashboard_intel()


# ─────────────────────────────────────────────────────────
# Dashboard 趋势数据
# ─────────────────────────────────────────────────────────

@app.get("/api/dashboard/trends")
def api_dashboard_trends(current_user: dict = Depends(get_current_user)):
    """近30天日度 + 近365天周度趋势 + 近90天 Top关键词"""
    conn = get_conn()
    try:
        daily_30 = conn.execute("""
            SELECT
                date,
                SUM(CASE WHEN categories LIKE '%政策%' OR categories LIKE '%通知%'
                               OR categories LIKE '%市场规则%' OR categories LIKE '%并网%'
                         THEN 1 ELSE 0 END) AS policy,
                SUM(CASE WHEN categories LIKE '%招标%' OR categories LIKE '%中标%'
                         THEN 1 ELSE 0 END) AS tender,
                COUNT(*) AS total
            FROM items
            WHERE date >= date('now', '-30 days') AND date IS NOT NULL AND date != ''
            GROUP BY date ORDER BY date ASC
        """).fetchall()

        weekly_365 = conn.execute("""
            SELECT
                strftime('%Y-W%W', date) AS week,
                SUM(CASE WHEN categories LIKE '%政策%' OR categories LIKE '%通知%'
                               OR categories LIKE '%市场规则%' OR categories LIKE '%并网%'
                         THEN 1 ELSE 0 END) AS policy,
                SUM(CASE WHEN categories LIKE '%招标%' OR categories LIKE '%中标%'
                         THEN 1 ELSE 0 END) AS tender,
                COUNT(*) AS total
            FROM items
            WHERE date >= date('now', '-365 days') AND date IS NOT NULL AND date != ''
            GROUP BY strftime('%Y-W%W', date) ORDER BY week ASC
        """).fetchall()

        tag_rows = conn.execute("""
            SELECT tags FROM items
            WHERE date >= date('now', '-90 days') AND tags IS NOT NULL AND tags != '[]'
        """).fetchall()

        tag_counts: dict = {}
        for r in tag_rows:
            try:
                for t in json.loads(r[0] or "[]"):
                    if t and len(t) >= 2:
                        tag_counts[t] = tag_counts.get(t, 0) + 1
            except Exception:
                pass

        top_keywords = sorted(tag_counts.items(), key=lambda x: -x[1])[:20]

        return {
            "daily_30":     [dict(r) for r in daily_30],
            "weekly_365":   [dict(r) for r in weekly_365],
            "top_keywords": [{"tag": t, "count": c} for t, c in top_keywords],
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────
# LLM 政策解读 API
# ─────────────────────────────────────────────────────────
import os
import requests as _requests

OPENAI_API_URL   = "https://api.openai.com/v1/chat/completions"
_MINI_MODEL_ENV  = "POLICY_LLM_MINI_MODEL"
_PRO_MODEL_ENV   = "POLICY_LLM_PRO_MODEL"
_DEFAULT_MINI    = "gpt-4o-mini"
_DEFAULT_PRO     = "gpt-4o"
# 输入文本最大字符数（避免超 token 上限，约 6000 汉字 ≈ 8000 tokens）
_MAX_INPUT_CHARS = 6000
# LLM 单次最大输出 token 数
_MAX_OUTPUT_TOKENS = 1200

_ANALYSIS_SYSTEM_PROMPT = """你是一位中国储能/新能源行业合规政策分析专家。
请严格按照用户要求输出 **纯 JSON**，不要包含任何 Markdown 代码块标记（不要```json 等）。
JSON 字段说明：
- one_liner: string，一句话概括政策影响（≤50字）
- stance: "positive"|"negative"|"neutral"|"mixed"，整体利好/利空/中性/混合
- confidence: float 0-1，本次解读置信度
- affected_segments: list[string]，受影响的市场/企业细分领域
- key_points: list[{point: string, why_it_matters: string}]，关键条款要点（≤5条）
- opportunities: list[string]，机会/利好点（≤4条）
- risks: list[string]，风险/挑战（≤4条）
- actions: list[{role: string, action: string, deadline: string|null, effort: string}]，分角色行动建议（≤5条）
- evidence: list[{quote: string, reason: string}]，原文引用支撑（≤3条）
- needs_pro: bool，是否建议用更强模型重分析（如政策复杂度高、置信度低）"""

_ANALYSIS_USER_TEMPLATE = """请分析以下中国储能/新能源政策文件，输出严格 JSON：

【标题】{title}
【发文机关】{issuer}
【发文字号】{doc_no}
【发布日期】{date}
【地区】{region}
【政策层级】{level}
【状态】{status}

【正文/摘要】
{content}

输出纯JSON，不要markdown代码块。"""


def _get_openai_key() -> Optional[str]:
    # Allow updating .env without restarting the server
    try:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).parent / ".env", override=True)
    except Exception:
        pass
    return os.environ.get("OPENAI_API_KEY", "").strip() or None


def _get_mini_model() -> str:
    return os.environ.get(_MINI_MODEL_ENV, _DEFAULT_MINI).strip()


def _get_pro_model() -> str:
    return os.environ.get(_PRO_MODEL_ENV, _DEFAULT_PRO).strip()


def _call_llm(
    model: str,
    user_msg: str,
    api_key: str,
    user_context: str = "",
    system_prompt: Optional[str] = None,
) -> dict:
    """调用 OpenAI Chat Completions，返回解析后的 JSON dict（失败抛异常）

    - system_prompt: 覆盖默认的 _ANALYSIS_SYSTEM_PROMPT（例如 compare 专用系统提示词）
    - user_context: 作为 system prompt 的附加上下文（可选）
    """
    sys_prompt = (system_prompt or _ANALYSIS_SYSTEM_PROMPT) + (f"\n\n{user_context}" if user_context else "")

    resp = _requests.post(
        OPENAI_API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user",   "content": user_msg},
            ],
            "max_tokens": _MAX_OUTPUT_TOKENS,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
        },
        timeout=90,
    )
    resp.raise_for_status()
    data = resp.json()
    raw_text = data["choices"][0]["message"]["content"]
    # 清理可能残留的 markdown 代码块
    raw_text = raw_text.strip()
    if raw_text.startswith("```"):
        raw_text = re.sub(r"^```[a-z]*\n?", "", raw_text)
        raw_text = re.sub(r"\n?```$", "", raw_text)
    return json.loads(raw_text)


def _build_user_msg(item: dict) -> str:
    """构建 LLM 用户消息，内容优先 content，兜底 summary"""
    content_text = (item.get("content") or "").strip()
    if not content_text:
        content_text = (item.get("summary") or "").strip()
    if not content_text:
        content_text = "(无正文/摘要，仅凭标题分析)"
    # 截断防止超限
    if len(content_text) > _MAX_INPUT_CHARS:
        content_text = content_text[:_MAX_INPUT_CHARS] + "\n…（正文已截断）"

    issuer = item.get("issuer", [])
    if isinstance(issuer, list):
        issuer = "、".join(issuer) if issuer else "—"

    return _ANALYSIS_USER_TEMPLATE.format(
        title=item.get("title", "—"),
        issuer=issuer,
        doc_no=item.get("doc_no") or "—",
        date=item.get("date") or "—",
        region=item.get("region") or "全国",
        level=item.get("level") or "—",
        status=item.get("status") or "现行",
        content=content_text,
    )


def _analysis_to_md(a: dict, item_title: str, model: str, created_at: str) -> str:
    """将解读 dict 转为 Markdown 格式"""
    stance_map = {"positive":"🟢 利好","negative":"🔴 利空","neutral":"⚪ 中性","mixed":"🟡 混合"}
    stance = stance_map.get(a.get("stance","neutral"), a.get("stance",""))
    lines = [
        f"# 政策解读：{item_title}",
        f"",
        f"> **{a.get('one_liner','')}**  ",
        f"> 立场：{stance}  |  置信度：{int(a.get('confidence',0)*100)}%  |  模型：{model}  |  生成时间：{created_at}",
        f"",
        "## 受影响群体",
        "",
    ]
    for s in (a.get("affected_segments") or []):
        lines.append(f"- {s}")
    lines += ["", "## 关键条款要点", ""]
    for kp in (a.get("key_points") or []):
        lines.append(f"- **{kp.get('point','')}**：{kp.get('why_it_matters','')}")
    lines += ["", "## 机会", ""]
    for o in (a.get("opportunities") or []):
        lines.append(f"- {o}")
    lines += ["", "## 风险", ""]
    for r in (a.get("risks") or []):
        lines.append(f"- {r}")
    lines += ["", "## 行动建议", ""]
    for ac in (a.get("actions") or []):
        dl = f"（{ac['deadline']}）" if ac.get("deadline") else ""
        lines.append(f"- **[{ac.get('role','')}]** {ac.get('action','')} {dl} *[{ac.get('effort','')}]*")
    lines += ["", "## 原文引用", ""]
    for ev in (a.get("evidence") or []):
        lines.append(f"> 「{ev.get('quote','')}」")
        lines.append(f"> → {ev.get('reason','')}")
        lines.append("")
    lines += ["", "---", f"*本解读由 储能政策情报看板 AI 功能生成，仅供参考，不构成法律/投资建议。*"]
    return "\n".join(lines)


def _do_analysis(item: dict, mode: str, api_key: str) -> tuple:
    """
    执行 LLM 分析，返回 (analysis_dict, model_used, error_str)
    mode: mini | pro | auto
    """
    mini_model = _get_mini_model()
    pro_model  = _get_pro_model()
    user_msg   = _build_user_msg(item)
    user_ctx   = item.get("_user_context", "")
    error = None

    if mode == "pro":
        try:
            a = _call_llm(pro_model, user_msg, api_key, user_ctx)
            return a, pro_model, None
        except Exception as e:
            return None, pro_model, str(e)

    elif mode == "mini":
        try:
            a = _call_llm(mini_model, user_msg, api_key, user_ctx)
            return a, mini_model, None
        except Exception as e:
            return None, mini_model, str(e)

    else:  # auto
        # 先跑 mini
        try:
            a = _call_llm(mini_model, user_msg, api_key, user_ctx)
            # 判断是否需要升级 pro
            needs_upgrade = (
                a.get("needs_pro", False) or
                (a.get("confidence", 1.0) < 0.6)
            )
            if not needs_upgrade:
                return a, mini_model, None
        except Exception as e:
            # mini 失败，尝试 pro
            needs_upgrade = True
            error = f"mini失败({e})，已升级pro"

        # 升级到 pro
        try:
            a = _call_llm(pro_model, user_msg, api_key, user_ctx)
            return a, pro_model, error
        except Exception as e2:
            return None, pro_model, f"{error or ''}; pro失败: {e2}"


@app.get("/api/items/{item_id}/analysis")
def api_get_analysis(item_id: int, current_user: dict = Depends(get_current_user)):
    """获取最新缓存的政策解读（若无则 has=false）"""
    cached = get_latest_analysis(item_id)
    if not cached:
        return {"has": False, "item_id": item_id}
    return {
        "has":        True,
        "item_id":    item_id,
        "id":         cached["id"],
        "mode":       cached["mode"],
        "model":      cached["model"],
        "analysis":   cached["analysis"],
        "analysis_md": cached.get("analysis_md"),
        "confidence": cached["confidence"],
        "created_at": cached["created_at"],
        "error":      cached.get("error"),
    }


# ─────────────────────────────────────────────────────────
# 收藏夹 API
# ─────────────────────────────────────────────────────────

@app.get("/api/bookmarks")
def api_get_bookmarks(current_user: dict = Depends(get_current_user)):
    return get_bookmarks(current_user["id"])

@app.post("/api/bookmarks/{item_id}")
def api_add_bookmark(item_id: int, current_user: dict = Depends(get_current_user)):
    add_bookmark(current_user["id"], item_id)
    return {"ok": True, "bookmarked": True}

@app.delete("/api/bookmarks/{item_id}")
def api_remove_bookmark(item_id: int, current_user: dict = Depends(get_current_user)):
    remove_bookmark(current_user["id"], item_id)
    return {"ok": True, "bookmarked": False}

@app.get("/api/bookmarks/{item_id}/status")
def api_bookmark_status(item_id: int, current_user: dict = Depends(get_current_user)):
    return {"bookmarked": is_bookmarked(current_user["id"], item_id)}


# ─────────────────────────────────────────────────────────
# 政策对比 API
# ─────────────────────────────────────────────────────────

_COMPARE_SYSTEM = """你是中国储能/新能源行业政策分析专家。
用户提供两份政策文件，请对比分析：
1. 核心差异（3-5条，突出关键变化）
2. 新增要求（第二份比第一份新增了什么）
3. 删除/放宽内容（什么被取消或削弱了）
4. 企业应对建议（针对主要变化的实操建议）
5. 一句话总结（两份文件的本质区别）

输出 JSON 格式：
{
  "summary": "一句话总结",
  "key_diffs": ["差异1", "差异2", ...],
  "added": ["新增1", ...],
  "removed": ["删除/放宽1", ...],
  "actions": ["建议1", ...]
}
"""

class CompareRequest(BaseModel):
    item_id_a: int
    item_id_b: int
    user_context: str = ""

@app.post("/api/compare")
def api_compare_policies(req: CompareRequest, current_user: dict = Depends(get_current_user)):
    api_key = _get_openai_key()
    if not api_key:
        raise HTTPException(status_code=400, detail="未配置 OPENAI_API_KEY")

    conn = get_conn()
    try:
        cols = "id,title,summary,content,doc_no,issuer,date,region,level,status,source_name"
        row_a = conn.execute(f"SELECT {cols} FROM items WHERE id=?", (req.item_id_a,)).fetchone()
        row_b = conn.execute(f"SELECT {cols} FROM items WHERE id=?", (req.item_id_b,)).fetchone()
    finally:
        conn.close()

    if not row_a or not row_b:
        raise HTTPException(status_code=404, detail="条目不存在")

    def fmt(r):
        content = (r[3] or r[2] or "").strip()[:2000]
        return f"【{r[1]}】\n发文机关：{r[5] or ''} | 日期：{r[6] or ''} | 地区：{r[7] or ''}\n正文摘要：\n{content}"

    user_msg = f"请对比以下两份政策文件：\n\n=== 文件A ===\n{fmt(row_a)}\n\n=== 文件B ===\n{fmt(row_b)}"
    if req.user_context:
        user_msg += f"\n\n用户背景：{req.user_context}"

    try:
        # compare 使用专用 system prompt，避免混入通用“政策解读”系统提示词
        result = _call_llm(
            _get_mini_model(),
            user_msg,
            api_key,
            system_prompt=_COMPARE_SYSTEM,
        )
        return {
            "ok": True,
            "item_a": {"id": row_a[0], "title": row_a[1], "date": row_a[6]},
            "item_b": {"id": row_b[0], "title": row_b[1], "date": row_b[6]},
            "compare": result,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM 调用失败：{e}")


class AnalysisRequest(BaseModel):
    user_context: str = ""

@app.post("/api/items/{item_id}/analysis")
def api_post_analysis(
    item_id: int,
    req:     AnalysisRequest = None,
    mode:    str  = Query("auto", description="mini|pro|auto"),
    force:   bool = Query(False,  description="强制重新生成，忽略缓存"),
    current_user: dict = Depends(get_current_user),
):
    """
    生成（或返回缓存）政策解读。
    mode=auto → 先mini，若置信度低/<0.6/needs_pro=true → 升级pro
    force=true → 忽略缓存，重新调用 LLM
    """
    # 检查 API Key
    api_key = _get_openai_key()
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail=(
                "未配置 OPENAI_API_KEY。请在终端 export OPENAI_API_KEY=sk-... 后重启服务，"
                "或在 .env 文件中设置并用 'python-dotenv' 加载。"
            )
        )

    if mode not in ("mini", "pro", "auto"):
        raise HTTPException(status_code=400, detail="mode 必须为 mini|pro|auto")

    # 检查缓存
    if not force:
        cached = get_latest_analysis(item_id)
        if cached and not cached.get("error"):
            return {
                "has":        True,
                "cached":     True,
                "item_id":    item_id,
                "id":         cached["id"],
                "mode":       cached["mode"],
                "model":      cached["model"],
                "analysis":   cached["analysis"],
                "analysis_md": cached.get("analysis_md"),
                "confidence": cached["confidence"],
                "created_at": cached["created_at"],
                "error":      None,
            }

    # 读取条目
    conn = get_conn()
    try:
        row = conn.execute(
            """SELECT id,title,summary,content,doc_no,issuer,date,region,
                      level,status,source_name,url
               FROM items WHERE id=?""",
            (item_id,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="条目不存在")

    item = dict(row)
    # issuer 可能是 JSON 字符串
    if isinstance(item.get("issuer"), str):
        try:
            item["issuer"] = json.loads(item["issuer"])
        except Exception:
            item["issuer"] = []

    # 注入用户画像 context 到 system prompt
    user_ctx = (req.user_context if req else "") or ""
    if user_ctx:
        item["_user_context"] = user_ctx

    # 调用 LLM
    analysis_dict, model_used, error_str = _do_analysis(item, mode, api_key)

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if analysis_dict:
        analysis_json = json.dumps(analysis_dict, ensure_ascii=False)
        confidence    = float(analysis_dict.get("confidence", 0.8))
        analysis_md   = _analysis_to_md(analysis_dict, item["title"], model_used, now_str)
    else:
        analysis_json = None
        confidence    = None
        analysis_md   = None

    rec_id = save_analysis(
        item_id=item_id,
        mode=mode,
        model=model_used,
        analysis_json=analysis_json,
        analysis_md=analysis_md,
        confidence=confidence,
        error=error_str,
    )

    if not analysis_dict:
        raise HTTPException(
            status_code=502,
            detail=f"LLM 调用失败：{error_str}"
        )

    return {
        "has":        True,
        "cached":     False,
        "item_id":    item_id,
        "id":         rec_id,
        "mode":       mode,
        "model":      model_used,
        "analysis":   analysis_dict,
        "analysis_md": analysis_md,
        "confidence": confidence,
        "created_at": now_str,
        "error":      error_str,  # 可能有降级提示
    }


# ─────────────────────────────────────────────────────────
# 静态文件
# ─────────────────────────────────────────────────────────
@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8765, reload=True)
