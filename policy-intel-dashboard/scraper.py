#!/usr/bin/env python3
"""
scraper.py v2 — 储能政策情报抓取脚本
======================================
用法:
    python scraper.py               # 抓取全部启用的来源
    python scraper.py --source nea_news  # 只抓某个来源
    python scraper.py --dry-run     # 不写DB，仅打印

v2 新增:
  - TENDER_FILTER_KEYWORDS: 招标来源关键词过滤包（过滤与储能无关的招标）
  - snapshot_hash 版本追踪（同一 URL 内容变化时记录 item_versions）
  - 触发站内通知 + 可选 SMTP 邮件（即时频率订阅）
"""
import argparse
import re
import sys
import time
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

import feedparser
import requests
import yaml
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from db import (
    init_db, upsert_item_with_version, log_scrape,
    match_subscriptions_for_item, create_notification,
)
from tags import (
    extract_tags, infer_categories, extract_impact_on,
    extract_doc_no, infer_status, infer_level,
)

# ─────────────────────── 全局配置 ───────────────────────────

SOURCES_FILE       = Path(__file__).parent / "sources.yaml"
DEFAULT_TIMEOUT    = 8
MAX_ITEMS_PER_SRC  = 50
SUMMARY_MAX_LEN    = 400
SUMMARY_MIN_LEN    = 50
CONTENT_MAX_LEN    = 20000

# 省份/区域全集（用于从正文/标题推断地区，提高“地区分布”覆盖）
PROVINCES = [
    "北京","天津","河北","山西","内蒙古","辽宁","吉林","黑龙江",
    "上海","江苏","浙江","安徽","福建","江西","山东","河南",
    "湖北","湖南","广东","广西","海南","重庆","四川","贵州",
    "云南","西藏","陕西","甘肃","青海","宁夏","新疆","兵团",
]
CONTENT_MAX_LEN    = 20000  # 站内全文存档上限

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# ─────────────── 招标来源关键词过滤包 ──────────────────────────
# 招标/采购类来源信噪比高，只保留含以下关键词的条目，
# 避免把国网ECP上各种无关设备招标塞进情报库。
# 可在 sources.yaml 层级通过 apply_keyword_filter: false 关闭。

TENDER_FILTER_KEYWORDS = [
    # 核心设备
    "储能", "电化学储能", "储能电站", "共享储能", "独立储能", "储能系统",
    "PCS", "储能变流器", "双向变流", "功率变换系统",
    "BMS", "电池管理系统",
    "EMS", "能量管理系统",
    # 热管理/消防
    "液冷", "热管理", "消防系统", "气溶胶", "全氟己酮", "七氟丙烷",
    # 建设与交付
    "EPC", "系统集成", "储能集成", "储能集装箱", "预制舱",
    # 测试 / 验收
    "并网测试", "型式试验", "验收检测", "储能检测",
    # 电池材料
    "锂电池", "磷酸铁锂", "三元锂", "LFP", "液流电池",
    # 英文缩写
    "BESS", "ESS",
]

# ─────────────── 政策/资讯来源相关性过滤（去噪） ───────────────
# 目的：避免把“联系我们/网站地图/专题专栏/不相关部委政策”等噪音塞进库里。
# 默认开启；可在 sources.yaml 为单个来源设置 disable_relevance_filter: true 关闭。

RELEVANCE_INCLUDE_KEYWORDS = [
    # 储能核心
    "储能", "新型储能", "电化学储能", "储能电站", "共享储能", "独立储能",
    "PCS", "BMS", "EMS", "BESS", "ESS",
    "锂电", "锂离子", "磷酸铁锂", "液流电池", "钠离子", "钠电",
    # 电力系统/电网/市场
    "电力", "电网", "电力系统", "电力市场", "现货市场", "辅助服务", "调峰", "调频",
    "并网", "消纳", "容量电价", "电价", "峰谷", "虚拟电厂",
    # 新能源相关（允许带入与储能强相关的光伏/风电/充换电/源网荷储）
    "新能源", "风电", "光伏", "充电", "充换电", "车网互动", "V2G", "源网荷储",
]

RELEVANCE_EXCLUDE_TITLE_KEYWORDS = [
    "联系我们", "联系地址", "网站地图", "使用帮助", "办事指南", "领导信箱", "在线访谈",
    "图片新闻", "视频", "专题专栏", "政务公开", "机构职能", "公开指南",
    "公告栏", "下载中心",
]

RELEVANCE_EXCLUDE_URL_FRAGMENTS = [
    "contact", "lianxi", "site", "sitemap", "map", "about", "introduce",
    "video", "vod", "ztzl", "special", "hdjl", "interaction",
]


def is_tender_relevant(title: str, summary: str = "") -> bool:
    """判断招标条目是否与储能相关"""
    text = f"{title} {summary}"
    return any(kw in text for kw in TENDER_FILTER_KEYWORDS)


def is_policy_relevant(source: dict, title: str, summary: str = "", url: str = "") -> bool:
    """判断非招标类条目是否相关（强去噪）。

    默认用全局 RELEVANCE_INCLUDE_KEYWORDS；
    但允许对单个来源配置更严格的 include/exclude（用于 CNESA 这类“行业资讯/栏目页”降噪）。

    sources.yaml 可选字段：
      - include_keywords: [..]  # 命中任意一个才保留
      - exclude_keywords: [..]  # 命中任意一个直接丢弃
    """
    if source.get("disable_relevance_filter") is True:
        return True

    t = (title or "").strip()
    u = (url or "").lower()

    if any(k in t for k in RELEVANCE_EXCLUDE_TITLE_KEYWORDS):
        return False
    if any(frag in u for frag in RELEVANCE_EXCLUDE_URL_FRAGMENTS):
        return False

    text = f"{t} {summary or ''}".strip()

    # source-level strict rules
    inc = source.get("include_keywords") or []
    exc = source.get("exclude_keywords") or []
    if exc and any(kw in text for kw in exc):
        return False
    if inc:
        return any(kw in text for kw in inc)

    return any(kw in text for kw in RELEVANCE_INCLUDE_KEYWORDS)


# ─────────────────────── 工具函数 ──────────────────────────────

def load_sources(source_id: Optional[str] = None) -> list:
    with open(SOURCES_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    sources = [s for s in data.get("sources", []) if s.get("enabled", True)]
    if source_id:
        sources = [s for s in sources if s["id"] == source_id]
    return sources


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text.strip())
    text = re.sub(r"[\r\n\t]+", " ", text)
    return text.strip()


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


def infer_region_from_text(source: dict, title: str, summary: str = "") -> str:
    """从标题/摘要推断地区（只在 source.region=全国 时启用）。

    目的：提升 Dashboard 的省份覆盖度，避免“只有 5 个地区”。
    策略：
      - 若 source.region 不是 全国 → 直接用 source.region
      - 若文本里只命中 1 个省份/兵团 → 取该省
      - 命中多个/未命中 → 仍为 全国
    """
    base = (source.get("region") or "全国").strip() or "全国"
    if base != "全国" or source.get("infer_region_from_text") is False:
        return base

    text = f"{title or ''} {summary or ''}"
    hits = []
    for p in PROVINCES:
        if p and p in text:
            hits.append(p)
    # 去重保序
    hits = list(dict.fromkeys(hits))
    if len(hits) == 1:
        return hits[0]
    return "全国"


def fetch_html(url: str, encoding: str = "utf-8") -> Optional[BeautifulSoup]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        resp.encoding = encoding
        return BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  [WARN] fetch_html failed: {url} → {e}")
        return None


def fetch_detail_summary(url: str, encoding: str = "utf-8") -> str:
    try:
        import trafilatura
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
            if text:
                return clean_text(text)[:SUMMARY_MAX_LEN]
    except ImportError:
        pass

    soup = fetch_html(url, encoding)
    if not soup:
        return ""
    for tag in soup(["script","style","nav","header","footer","aside"]):
        tag.decompose()
    for sel in ["div.content","div.article","div.detail","div#content",
                "article","main","div.TRS_Editor"]:
        el = soup.select_one(sel)
        if el:
            text = clean_text(el.get_text())
            if len(text) >= SUMMARY_MIN_LEN:
                return text[:SUMMARY_MAX_LEN]
    body = soup.find("body")
    if body:
        return clean_text(body.get_text())[:SUMMARY_MAX_LEN]
    return ""


def fetch_detail_content(url: str, encoding: str = "utf-8") -> str:
    """
    抓取详情页全文正文（用于站内阅读存档）。
    优先使用 trafilatura；失败时 fallback 到 bs4 提取主体区域。
    最多返回 CONTENT_MAX_LEN 字符。
    """
    try:
        import trafilatura
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            text = trafilatura.extract(
                downloaded,
                include_comments=False,
                include_tables=True,
                favor_precision=False,
            )
            if text and len(text) >= SUMMARY_MIN_LEN:
                return clean_text(text)[:CONTENT_MAX_LEN]
    except ImportError:
        pass
    except Exception as e:
        print(f"  [WARN] trafilatura content failed: {url} → {e}")

    # bs4 fallback
    soup = fetch_html(url, encoding)
    if not soup:
        return ""
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()
    for sel in [
        "div.content", "div.article-content", "div.article", "div.detail",
        "div#content", "div#article", "article", "main", "div.TRS_Editor",
        "div.news-content", "div.article_con",
    ]:
        el = soup.select_one(sel)
        if el:
            text = clean_text(el.get_text())
            if len(text) >= SUMMARY_MIN_LEN:
                return text[:CONTENT_MAX_LEN]
    body = soup.find("body")
    if body:
        return clean_text(body.get_text())[:CONTENT_MAX_LEN]
    return ""


def fetch_detail_date(url: str, source: dict, encoding: str = "utf-8") -> str:
    """从详情页抓取发布日期（用于列表页无日期字段的来源）。

    支持 sources.yaml:
      - detail_date_sel: CSS selector（可选）
      - detail_date_regex: regex（可选；在全文 HTML 上匹配）
    并包含通用 meta/time 回退。
    """
    soup = fetch_html(url, encoding)
    if not soup:
        return ""

    # 1) selector 优先
    sel = source.get("detail_date_sel")
    if sel:
        el = soup.select_one(sel)
        if el:
            raw = el.get("content") if el.name == "meta" else el.get_text(" ", strip=True)
            dt = parse_date(raw or "")
            if dt:
                return dt

    # 2) meta/time 通用回退
    for msel in [
        "meta[property='article:published_time']",
        "meta[name='pubdate']",
        "meta[name='publishdate']",
        "meta[name='date']",
        "time[datetime]",
        "time",
    ]:
        el = soup.select_one(msel)
        if not el:
            continue
        raw = el.get("content") if el.name == "meta" else (el.get("datetime") or el.get_text(" ", strip=True))
        dt = parse_date(raw or "")
        if dt:
            return dt

    # 3) regex 回退
    rx = source.get("detail_date_regex")
    if rx:
        m = re.search(rx, str(soup))
        if m:
            dt = parse_date(m.group(0))
            if dt:
                return dt

    # 4) 最后：在全文 text 里找首个日期
    dt = parse_date(soup.get_text(" ", strip=True))
    return dt or ""


# ─────────────────── 通知触发 ──────────────────────────────────

def _notify_subscribers(item: dict, item_id: int, is_new: bool, is_changed: bool):
    """
    为匹配的订阅创建站内通知。
    对 frequency='instant' 的订阅还尝试 SMTP 邮件推送。
    """
    if not (is_new or is_changed):
        return

    subs = match_subscriptions_for_item(item)
    if not subs:
        return

    action = "新增" if is_new else "内容更新"
    title  = item.get("title","")[:60]
    region = item.get("region","")
    source = item.get("source_name","")
    msg    = f"[{action}] {title} — {source}{'·' + region if region else ''}"

    for sub in subs:
        create_notification(
            user_id  = sub["user_id"],
            message  = msg,
            item_id  = item_id,
            sub_id   = sub["id"],
        )

        # 即时邮件推送（仅 instant 频率 + 有邮箱 + SMTP 已配置）
        if sub.get("frequency") == "instant" and sub.get("notify_email"):
            try:
                from notifier import (
                    smtp_configured, send_email, build_notification_html
                )
                if smtp_configured():
                    item_copy = dict(item, is_changed=is_changed)
                    html = build_notification_html(
                        [item_copy],
                        subtitle=f"{'新政策' if is_new else '政策更新'}通知",
                        sub_name=sub.get("name",""),
                    )
                    send_email(
                        to      = sub["notify_email"],
                        subject = f"【储能政策情报】{action}：{title[:40]}",
                        html_body = html,
                    )
            except Exception as exc:
                print(f"  [WARN] 邮件发送异常: {exc}")


# ─────────────────────── RSS 抓取 ──────────────────────────────

def scrape_rss(source: dict, dry_run: bool = False) -> tuple:
    url = source["url"]
    print(f"  [RSS] {source['name']} → {url}")
    feed    = feedparser.parse(url, agent=HEADERS["User-Agent"])
    entries = feed.entries[:MAX_ITEMS_PER_SRC]
    candidates = len(entries)
    found   = 0  # 通过过滤后保留的条目数
    new_count = 0

    is_tender_src = any(
        c in ["招标公告","中标结果/候选人公示"]
        for c in source.get("default_categories", source.get("categories", []))
    )
    apply_filter  = source.get("apply_keyword_filter", is_tender_src)

    for entry in entries:
        title = clean_text(entry.get("title", ""))
        link  = entry.get("link", "")
        if not title or not link:
            continue

        # 日期
        dt_str = ""
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            try:
                dt_str = date(*entry.published_parsed[:3]).isoformat()
            except Exception:
                pass
        if not dt_str:
            dt_str = parse_date(entry.get("published","") or entry.get("updated",""))

        # 摘要
        summary = clean_text(re.sub(r"<[^>]+>", "", entry.get("summary","")))
        if len(summary) < SUMMARY_MIN_LEN:
            summary = fetch_detail_summary(link, source.get("encoding","utf-8"))

        # 招标过滤
        if apply_filter and not is_tender_relevant(title, summary):
            continue

        # 相关性去噪（非招标来源）
        if (not is_tender_src) and source.get("apply_relevance_filter", True):
            if not is_policy_relevant(source, title, summary, link):
                continue

        # 全文存档（非招标来源）
        content = ""
        if not is_tender_src and not dry_run:
            content = fetch_detail_content(link, source.get("encoding","utf-8"))

        default_cats = source.get("default_categories", source.get("categories", ["政策/规划/指导意见"]))
        item = {
            "url": link, "title": title[:500],
            "summary": summary[:SUMMARY_MAX_LEN], "date": dt_str,
            "source_id": source["id"], "source_name": source["name"],
            "region": infer_region_from_text(source, title, summary),
            "categories":  infer_categories(title, summary, default_cats),
            "tags":        extract_tags(title, summary),
            "impact_on":   extract_impact_on(title, summary),
            "doc_no":      extract_doc_no(title, summary),
            "status":      infer_status(title, summary),
            "level":       infer_level(source.get("region","全国"), source["id"]),
            "source_reliability": "official",
            "content":     content,
        }
        found += 1
        if dry_run:
            print(f"    [DRY] {dt_str} | {title[:60]}")
        else:
            item_id, is_new, is_changed = upsert_item_with_version(item)
            if is_new:
                new_count += 1
                print(f"    [NEW] {dt_str} | {title[:60]}")
            elif is_changed:
                print(f"    [UPD] {dt_str} | {title[:60]}")
            if item_id:
                _notify_subscribers(item, item_id, is_new, is_changed)

    return found, new_count


# ─────────────────────── HTML 列表页抓取 ───────────────────────

def _extract_items_from_soup(
    soup, source: dict, base_url: str, dry_run: bool = False,
    cutoff_date=None,
) -> tuple:
    """
    从单个页面 soup 中提取条目，返回 (found, new_count, candidates, reached_cutoff)
    cutoff_date: date 对象，早于此日期的条目触发 reached_cutoff=True
    """
    list_sel  = source.get("list_sel","ul li")
    title_sel = source.get("title_sel","a")
    date_sel  = source.get("date_sel","span")
    encoding  = source.get("encoding","utf-8")

    items_els = soup.select(list_sel)
    if not items_els:
        # 默认严格：selector 不命中就不要抓（generic fallback 极易把导航/栏目/页脚当成“新闻”）
        if source.get("allow_generic_fallback"):
            items_els = (soup.select("ul li") or soup.select("div.list li")
                         or soup.select("table tr"))
            if items_els:
                print(f"    [WARN] selector '{list_sel}' not found, fell back to generic")
        else:
            raise RuntimeError(f"selector not found (strict): list_sel='{list_sel}'")

    is_tender_src = any(
        c in ["招标公告","中标结果/候选人公示"]
        for c in source.get("default_categories", source.get("categories", []))
    )
    apply_filter = source.get("apply_keyword_filter", is_tender_src)

    found = 0
    new_count = 0
    candidates = len(items_els)
    reached_cutoff = False

    for el in items_els[:MAX_ITEMS_PER_SRC]:
        title_el = el.select_one(title_sel) if title_sel else el.find("a")
        if not title_el:
            continue
        title = clean_text(title_el.get_text())
        if not title or len(title) < 4:
            continue

        href = title_el.get("href","")
        if not href:
            a = el.find("a")
            href = a.get("href","") if a else ""
        if not href:
            continue
        if not href.startswith("http"):
            href = urljoin(base_url, href)

        date_el = el.select_one(date_sel) if date_sel else None
        dt_str  = parse_date(date_el.get_text() if date_el else "")

        # 列表页无日期时，可按需从详情页补日期（用于 backfill 截止）
        if cutoff_date and (not dt_str) and source.get("fetch_detail_date"):
            time.sleep(0.2)
            dt_str = fetch_detail_date(href, source, encoding)

        # 回溯截止判断
        if cutoff_date and dt_str:
            try:
                item_date = date(*[int(x) for x in dt_str.split("-")])
                if item_date < cutoff_date:
                    reached_cutoff = True
                    continue
            except Exception:
                pass

        summary = ""
        content = ""
        # 非招标来源才抓详情（招标源通常没必要抓全文，且容易触发反爬/超时）
        if not is_tender_src:
            time.sleep(0.3)
            summary = fetch_detail_summary(href, encoding)
            if not dry_run:
                content = fetch_detail_content(href, encoding)

        if apply_filter and not is_tender_relevant(title, summary):
            continue

        if (not is_tender_src) and source.get("apply_relevance_filter", True):
            if not is_policy_relevant(source, title, summary, href):
                continue

        default_cats = source.get("default_categories", source.get("categories", ["政策/规划/指导意见"]))
        item = {
            "url": href, "title": title[:500],
            "summary": summary[:SUMMARY_MAX_LEN], "date": dt_str,
            "source_id": source["id"], "source_name": source["name"],
            "region": infer_region_from_text(source, title, summary),
            "categories":  infer_categories(title, summary, default_cats),
            "tags":        extract_tags(title, summary),
            "impact_on":   extract_impact_on(title, summary),
            "doc_no":      extract_doc_no(title, summary),
            "status":      infer_status(title, summary),
            "level":       infer_level(source.get("region","全国"), source["id"]),
            "source_reliability": "official",
            "content":     content,
        }
        found += 1
        if dry_run:
            print(f"    [DRY] {dt_str} | {title[:60]}")
        else:
            item_id, is_new, is_changed = upsert_item_with_version(item)
            if is_new:
                new_count += 1
                print(f"    [NEW] {dt_str} | {title[:60]}")
            elif is_changed:
                print(f"    [UPD] {dt_str} | {title[:60]}")
            if item_id:
                _notify_subscribers(item, item_id, is_new, is_changed)

    return found, new_count, candidates, reached_cutoff


# 通用"下一页"文字列表
_NEXT_TEXTS = {"下一页","下页","Next","next","›","»",">",">>"}


def find_next_page(soup, current_url: str, source: dict, next_page_num: int) -> Optional[str]:
    """寻找下一页 URL（优先 source 配置，其次通用规则）"""
    # 1. sources.yaml 配置优先
    next_page_sel = source.get("next_page_sel")
    if next_page_sel:
        el = soup.select_one(next_page_sel)
        if el:
            href = el.get("href","")
            if href:
                return urljoin(current_url, href)

    # 2. page_url_template: e.g. "{url}?page={page}" 或 "{base}/index_{page0}.html"
    #    - page:  从 2 开始（下一页）
    #    - page0: 可通过 page_index_offset 调整（例如 NDRC 的 index_1.html 对应第2页）
    page_url_template = source.get("page_url_template")
    if page_url_template:
        try:
            off = int(source.get("page_index_offset", 0))
        except Exception:
            off = 0
        page0 = next_page_num + off
        base  = source.get("page_base_url") or source["url"]
        return page_url_template.format(url=source["url"], base=base, page=next_page_num, page0=page0)

    # 3. <link rel="next">
    link = soup.find("link", rel="next")
    if link and link.get("href"):
        return urljoin(current_url, link["href"])

    # 4. a.next / a[rel=next]
    for sel in ["a.next", "a[rel='next']", "a[rel=next]"]:
        el = soup.select_one(sel)
        if el and el.get("href"):
            return urljoin(current_url, el["href"])

    # 5. 文字匹配
    for a in soup.find_all("a"):
        text = (a.get_text() or "").strip()
        if text in _NEXT_TEXTS:
            href = a.get("href","")
            if href and href not in ("#","javascript:void(0)","javascript:;",""):
                return urljoin(current_url, href)

    return None


def scrape_html(source: dict, dry_run: bool = False) -> tuple:
    """增量抓取单页（默认模式）"""
    url      = source["url"]
    encoding = source.get("encoding","utf-8")

    print(f"  [HTML] {source['name']} → {url}")
    soup = fetch_html(url, encoding)
    if not soup:
        return 0, 0

    found, new_count, candidates, _ = _extract_items_from_soup(
        soup, source, base_url=url, dry_run=dry_run
    )
    print(f"    → candidates={candidates}, found={found}, new={new_count}")
    return found, new_count


def scrape_html_backfill(
    source: dict,
    dry_run: bool = False,
    cutoff_date=None,
    max_pages: int = 20,
) -> tuple:
    """回溯抓取，支持翻页"""
    url      = source["url"]
    encoding = source.get("encoding","utf-8")

    total_found = 0
    total_new   = 0
    total_candidates = 0
    pages_fetched    = 0
    current_url      = url

    for page_num in range(1, max_pages + 1):
        print(f"  [HTML/backfill] {source['name']} page {page_num} → {current_url}")
        soup = fetch_html(current_url, encoding)
        if not soup:
            print(f"    [STOP] 抓取失败，停止翻页")
            break

        pages_fetched += 1
        found, new_count, candidates, reached_cutoff = _extract_items_from_soup(
            soup, source, base_url=current_url, dry_run=dry_run, cutoff_date=cutoff_date
        )
        total_found      += found
        total_new        += new_count
        total_candidates += candidates
        print(f"    → page {page_num}: candidates={candidates}, found={found}, new={new_count}")

        if reached_cutoff:
            print(f"    [STOP] 已到回溯截止日期 {cutoff_date}")
            break

        if page_num >= max_pages:
            print(f"    [STOP] 已达最大页数 {max_pages}")
            break

        next_url = find_next_page(soup, current_url, source, page_num + 1)
        if not next_url:
            print(f"    [STOP] 无下一页，共抓取 {pages_fetched} 页")
            break

        current_url = next_url
        time.sleep(1)

    print(f"    → 总计: candidates={total_candidates}, found={total_found}, new={total_new}, pages={pages_fetched}")
    return total_found, total_new


# ─────────────────────── 自检 / Validation ─────────────────────


def fetch_html_info(url: str, encoding: str = "utf-8", timeout: int = DEFAULT_TIMEOUT):
    """fetch_html 的自检版：不直接打印，返回 (soup, status_code, error_str)"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        status_code = resp.status_code
        resp.raise_for_status()
        resp.encoding = encoding
        return BeautifulSoup(resp.text, "html.parser"), status_code, ""
    except Exception as e:
        return None, None, str(e)


def self_check_source(source: dict, backfill_days: int = 0, max_pages: int = 20, cutoff_date=None) -> dict:
    sid = source.get("id")
    stype = source.get("type", "html")
    enc = source.get("encoding", "utf-8")
    timeout = int(source.get("timeout", DEFAULT_TIMEOUT))

    r = {
        "id": sid,
        "name": source.get("name", sid),
        "type": stype,
        "status": "ok",      # ok | warn | fail
        "reason": "",
        "candidates": 0,
        "fallback_used": False,
        "has_date": False,
        "has_pagination": False,
        "sample": {},
    }

    if stype == "rss":
        try:
            feed = feedparser.parse(source["url"], agent=HEADERS["User-Agent"])
            n = len(feed.entries or [])
            r["candidates"] = n
            if n == 0:
                r["status"] = "warn"
                r["reason"] = "RSS 解析成功但 entries=0（可能是空源/被拦截/结构变更）"
            return r
        except Exception as e:
            r["status"] = "fail"
            r["reason"] = f"RSS 抓取失败: {e}"
            return r

    if stype != "html":
        r["status"] = "warn"
        r["reason"] = f"type={stype} 暂不支持自检（将按现有逻辑跳过/失败）"
        return r

    url = source.get("url")
    if not url:
        r["status"] = "fail"
        r["reason"] = "缺少 url"
        return r

    soup, status_code, err = fetch_html_info(url, enc, timeout=timeout)
    if not soup:
        r["status"] = "fail"
        r["reason"] = f"首屏抓取失败: {err}"
        return r

    list_sel = source.get("list_sel", "ul li")
    title_sel = source.get("title_sel", "a")
    date_sel = source.get("date_sel", "span")

    items = soup.select(list_sel)
    if not items:
        generic = (soup.select("ul li") or soup.select("div.list li") or soup.select("table tr"))
        if generic:
            r["status"] = "warn"
            r["fallback_used"] = True
            r["reason"] = f"list_sel 未命中，回退 generic（高风险抓到导航/噪音），建议修 selector: {list_sel}"
            items = generic
        else:
            r["status"] = "fail"
            r["reason"] = f"list_sel 未命中且 generic 也为空（结构变更或 JS 渲染）: {list_sel}"
            return r

    r["candidates"] = len(items)

    # sample title/url/date
    el = items[0]
    title_el = el.select_one(title_sel) if title_sel else el.find("a")
    if title_el:
        title = clean_text(title_el.get_text())
        href = title_el.get("href", "")
        if href and not href.startswith("http"):
            href = urljoin(url, href)
        r["sample"]["title"] = title[:80]
        r["sample"]["url"] = href

        date_el = el.select_one(date_sel) if date_sel else None
        dt = parse_date(date_el.get_text() if date_el else "")
        if not dt and source.get("fetch_detail_date") and href:
            # 详情页补日期（只探测 1 条）
            dt = fetch_detail_date(href, source, enc)
        r["sample"]["date"] = dt
        r["has_date"] = bool(dt)

    if backfill_days > 0 and (not r["has_date"]):
        r["status"] = "warn" if r["status"] != "fail" else r["status"]
        if not r["reason"]:
            r["reason"] = "无法解析日期（backfill 截止不可用，可能只能跑满 max_pages）"

    if backfill_days > 0 and max_pages > 1:
        next_url = find_next_page(soup, url, source, 2)
        if next_url:
            r["has_pagination"] = True
            # 轻量验证下一页可达
            _s2, _st2, _e2 = fetch_html_info(next_url, enc, timeout=timeout)
            if not _s2:
                r["status"] = "warn" if r["status"] != "fail" else r["status"]
                r["reason"] = (r["reason"] + "; " if r["reason"] else "") + f"下一页不可达: {next_url}"
        else:
            r["status"] = "warn" if r["status"] != "fail" else r["status"]
            r["reason"] = (r["reason"] + "; " if r["reason"] else "") + "未找到下一页（回溯时可能只能抓 1 页）"

    return r


def self_check_sources(sources: list, backfill_days: int = 0, max_pages: int = 20, cutoff_date=None) -> dict:
    """返回 {source_id: result_dict}，并打印人类可读报告。"""
    results = {}
    print("\n" + "=" * 50)
    print("SELF-CHECK（抓取前自检）")
    print("=" * 50)
    for s in sources:
        r = self_check_source(s, backfill_days=backfill_days, max_pages=max_pages, cutoff_date=cutoff_date)
        results[s.get("id")] = r
        tag = {"ok": "OK", "warn": "WARN", "fail": "FAIL"}.get(r["status"], r["status"].upper())
        sample = r.get("sample") or {}
        sample_s = ""
        if sample.get("title"):
            sample_s = f" | eg: {sample.get('date') or '—'} · {sample.get('title')}"
        reason = f" — {r['reason']}" if r.get("reason") else ""
        print(f"- [{tag}] {r['id']} ({r['type']}): candidates={r['candidates']}{reason}{sample_s}")

    ok_n = sum(1 for r in results.values() if r["status"] == "ok")
    warn_n = sum(1 for r in results.values() if r["status"] == "warn")
    fail_n = sum(1 for r in results.values() if r["status"] == "fail")
    print("-" * 50)
    print(f"Summary: OK={ok_n}, WARN={warn_n}, FAIL={fail_n}")
    print("=" * 50 + "\n")
    return results


# ─────────────────────── 主入口 ────────────────────────────────

def run(
    source_id: Optional[str] = None,
    dry_run: bool = False,
    backfill_days: int = 0,
    max_pages: int = 20,
    self_check: bool = False,
    skip_check: bool = False,
):
    # self-check only: 不初始化 DB、不写入，仅做可达性/selector/日期/分页验证
    if self_check:
        sources = load_sources(source_id)
        if not sources:
            print(f"No enabled sources found (filter: {source_id})")
            return
        cutoff_date = None
        if backfill_days > 0:
            from datetime import timedelta as _td
            cutoff_date = (datetime.now() - _td(days=backfill_days)).date()
        self_check_sources(sources, backfill_days=backfill_days, max_pages=max_pages, cutoff_date=cutoff_date)
        return

    if not dry_run:
        init_db()

    sources = load_sources(source_id)
    if not sources:
        print(f"No enabled sources found (filter: {source_id})")
        return

    cutoff_date = None
    if backfill_days > 0:
        from datetime import timedelta as _td
        cutoff_date = (datetime.now() - _td(days=backfill_days)).date()
        print(f"🔄 回溯模式：回溯 {backfill_days} 天（截止日期 {cutoff_date}），最大 {max_pages} 页/来源")

    # 默认：回溯模式先自检，再跑抓取；避免“URL 404 / selector 失效 / 下一页不可达”把整轮 backfill 拖死
    if backfill_days > 0 and (not skip_check):
        check_map = self_check_sources(sources, backfill_days=backfill_days, max_pages=max_pages, cutoff_date=cutoff_date)
        # 默认跳过：FAIL，或 selector 未命中导致 fallback（fallback 很容易抓到导航/栏目噪音）
        skip_sids = [
            sid for sid, r in check_map.items()
            if r.get("status") == "fail" or r.get("fallback_used")
        ]
        if skip_sids:
            print(f"[SELF-CHECK] 跳过来源 {len(skip_sids)} 个（FAIL 或 fallback_used=true）: {', '.join(skip_sids)}")
            # 记录到 scrape_log（方便前端 /api/scrape-status 看）
            if not dry_run:
                for sid in skip_sids:
                    rr = check_map.get(sid) or {}
                    reason = rr.get("reason") or "self-check failed"
                    log_scrape(sid, 0, 0, f"self-check skip: {reason}")
            sources = [s for s in sources if s.get("id") not in set(skip_sids)]
            if not sources:
                print("[SELF-CHECK] 没有可运行的来源（全被跳过），本轮不执行抓取。请先修 sources.yaml/selector。")
                return

    total_found = 0
    total_new   = 0
    start_ts    = datetime.now()

    for src in sources:
        sid   = src["id"]
        stype = src.get("type","html")
        print(f"\n>>> [{sid}] {src['name']} ({stype})")
        try:
            if stype == "rss":
                found, new = scrape_rss(src, dry_run)
            elif backfill_days > 0:
                found, new = scrape_html_backfill(
                    src, dry_run,
                    cutoff_date=cutoff_date,
                    max_pages=max_pages,
                )
            else:
                found, new = scrape_html(src, dry_run)
            total_found += found
            total_new   += new
            if not dry_run:
                log_scrape(sid, found, new)
        except Exception as e:
            print(f"    [ERROR] {e}")
            if not dry_run:
                log_scrape(sid, 0, 0, str(e))
        time.sleep(1)

    elapsed = (datetime.now() - start_ts).total_seconds()
    print(f"\n{'='*50}")
    print(f"完成！found={total_found}, new={total_new}，耗时 {elapsed:.1f}s")
    print(f"{'='*50}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="储能政策情报抓取脚本 v3")
    parser.add_argument("--source",        help="只抓取指定 source_id")
    parser.add_argument("--dry-run",       action="store_true", help="不写数据库，仅打印")
    parser.add_argument("--backfill-days", type=int, default=0,
                        help="回溯天数（0=增量，>0=翻页回溯，建议配合 --max-pages）")
    parser.add_argument("--max-pages",     type=int, default=20,
                        help="回溯模式下每个来源最多翻页数（默认20）")
    parser.add_argument("--self-check",    action="store_true",
                        help="只做自检（可达性/selector/日期/分页），不写DB")
    parser.add_argument("--skip-check",    action="store_true",
                        help="跳过 backfill 前自检（不推荐）")
    args = parser.parse_args()
    run(
        source_id     = args.source,
        dry_run       = args.dry_run,
        backfill_days = args.backfill_days,
        max_pages     = args.max_pages,
        self_check    = args.self_check,
        skip_check    = args.skip_check,
    )
