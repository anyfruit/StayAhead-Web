#!/usr/bin/env python3
"""cleanup_noise.py — 清理与能源/电力/储能无关的噪音条目

背景：部分来源（如综合政策发布页）会产生大量与储能无关的条目，甚至抓到「联系我们/网站地图」等页面。
本脚本使用与 scraper.py 相同的一组关键词规则做一次性清理。

用法：
  python cleanup_noise.py --dry-run   # 只统计/抽样，不删除
  python cleanup_noise.py --apply     # 执行删除（不可逆，建议先备份 DB）

注意：
- 规则是“强过滤”：只保留命中能源/电力/储能/新能源关键词的条目。
- 如果你希望更宽松（例如保留更多宏观能源政策），请先改 KEYWORDS。
"""

import argparse
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "policy.db"

# 与 scraper.py 保持一致（可按需调整）
INCLUDE = [
    "储能", "新型储能", "电化学储能", "储能电站", "共享储能", "独立储能",
    "PCS", "BMS", "EMS", "BESS", "ESS",
    "锂电", "锂离子", "磷酸铁锂", "液流电池", "钠离子", "钠电",
    "电力", "电网", "电力系统", "电力市场", "现货市场", "辅助服务", "调峰", "调频",
    "并网", "消纳", "容量电价", "电价", "峰谷", "虚拟电厂",
    "新能源", "风电", "光伏", "充电", "充换电", "车网互动", "V2G", "源网荷储",
]

EXCLUDE_TITLE = [
    "联系我们", "联系地址", "网站地图", "使用帮助", "办事指南", "领导信箱", "在线访谈",
    "图片新闻", "视频", "专题专栏", "机构职能", "公开指南", "公告栏", "下载中心",
]


def looks_relevant(title: str, summary: str, url: str) -> bool:
    t = (title or "").strip()
    if any(k in t for k in EXCLUDE_TITLE):
        return False
    text = f"{t} {summary or ''}"
    return any(k in text for k in INCLUDE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=30, help="dry-run 时最多打印多少条将被删除的样例")
    args = ap.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB 不存在: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows = cur.execute("SELECT id,title,summary,url,source_id,source_name,date FROM items ORDER BY date DESC, id DESC").fetchall()

    to_del = []
    for r in rows:
        if not looks_relevant(r["title"], r["summary"], r["url"]):
            to_del.append(r)

    keep = len(rows) - len(to_del)
    print(f"Total items: {len(rows)} | Keep: {keep} | Delete: {len(to_del)}")

    if args.dry_run or not args.apply:
        print("\n[DRY-RUN] 将删除样例：")
        for r in to_del[: args.limit]:
            print(f"- ({r['source_id']}) {r['date']} | {r['title'][:80]}")
        if not args.apply:
            print("\n未执行删除。要执行请加 --apply")
        return

    # apply delete
    ids = [r["id"] for r in to_del]
    if not ids:
        print("没有需要删除的条目")
        return

    # 事务删除
    cur.execute("BEGIN")
    cur.executemany("DELETE FROM items WHERE id=?", [(i,) for i in ids])
    conn.commit()
    print(f"✅ 已删除 {len(ids)} 条噪音条目")


if __name__ == "__main__":
    main()
