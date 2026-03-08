#!/usr/bin/env python3
"""tag_items.py — 给 items 回填主题标签（不删除数据，只更新 tags 字段）

目标：解决“全量入库导致页面不相关内容太多”的问题。
做法：
- 给命中主题规则的条目打一个统一标签："储能主题"
- 同时按 TAGS_PRESET 命中补充细分标签（如 招标/补贴/并网/消防…）

用法：
  python tag_items.py --apply
  python tag_items.py --dry-run

注意：这只是 UI 视图层过滤；原始数据仍然都在库里，可补漏可追溯。
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "policy.db"

TOPIC_TAG = "储能主题"

# 核心储能词：命中其中任意一个 → 直接判定相关
CORE_KEYWORDS = [
    "储能", "新型储能", "电化学储能", "储能电站", "储能系统", "储能项目",
    "BESS", "ESS", "PCS", "BMS", "EMS",
    "锂电池", "锂离子电池", "磷酸铁锂", "液流电池", "钠离子电池", "固态电池",
    "虚拟电厂", "源网荷储", "调峰", "调频", "辅助服务", "容量电价",
    "电力现货", "绿电", "绿证",
    "光储", "风储", "配储",
]

# 辅助词：本身太宽泛，需要和"新能源/电力"类词共现才算相关
SECONDARY_KEYWORDS = [
    "新能源", "风电", "光伏", "分布式", "充电桩", "电网",
    "电力市场", "并网", "涉网",
]

SECONDARY_REQUIRE_COEXIST = [
    "储能", "电化学", "光伏", "新能源", "风电", "充电", "电池", "电力", "能源",
]

# 强排除：明显跑题，即使命中辅助词也排除
EXCLUDE_ANY = [
    "殡葬", "春耕", "化肥", "粮食", "养老", "低空", "瓶装液化气",
    "考试", "遴选", "录用", "招聘", "面试",
    "地震", "洪水", "防汛", "山洪", "泥石流", "台风", "自然灾害",
    "矿山", "煤矿", "采矿", "危化品", "烟花爆竹", "森林防火",
    "医疗", "药品", "疫苗", "学校", "教材", "教辅",
]

# 细分标签：与前端 TAGS_PRESET 保持一致/包含
TAG_RULES = {
    "招标": ["招标", "投标", "采购", "中标", "询价", "磋商"],
    "补贴": ["补贴", "专项资金", "奖励", "扶持", "申报"],
    "标准": ["标准", "规范", "技术要求", "试验", "型式试验"],
    "安全": ["储能安全", "储能火灾", "储能消防", "电池安全", "事故隐患"],
    "消防": ["消防"],
    "并网": ["并网", "涉网"],
    "电力市场": ["电力市场", "现货", "辅助服务", "容量电价"],
    "新能源": ["新能源", "风电", "光伏", "分布式"],
    "锂电": ["锂电", "锂离子", "磷酸铁锂", "钠离子"],
    "虚拟电厂": ["虚拟电厂", "源网荷储"],
    "调峰调频": ["调峰", "调频"],
}


def is_relevant(text: str) -> bool:
    t = text or ""

    # 强排除优先（除非直接命中核心储能词）
    if any(k in t for k in EXCLUDE_ANY):
        if any(k in t for k in ["储能", "电化学", "BESS", "ESS", "锂电池", "液流电池", "虚拟电厂"]):
            return True
        return False

    # 核心词直接命中
    if any(k in t for k in CORE_KEYWORDS):
        return True

    # 辅助词需要共现
    if any(k in t for k in SECONDARY_KEYWORDS):
        if any(k in t for k in SECONDARY_REQUIRE_COEXIST):
            return True

    return False


def tags_for(text: str) -> list[str]:
    t = text or ""
    if not is_relevant(t):
        return []
    out = [TOPIC_TAG]
    for tag, kws in TAG_RULES.items():
        if any(k in t for k in kws):
            out.append(tag)
    # de-dup while preserving order
    seen: set[str] = set()
    out2 = []
    for x in out:
        if x not in seen:
            seen.add(x)
            out2.append(x)
    return out2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB not found: {DB_PATH}")

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")

    rows = conn.execute("SELECT id,title,summary,content,tags,url FROM items ORDER BY date DESC, id DESC").fetchall()

    changed = 0
    sample = []

    for r in rows:
        text = " ".join([(r["title"] or ""), (r["summary"] or ""), (r["content"] or "")])
        new_tags = tags_for(text)
        old_tags = []
        try:
            old_tags = json.loads(r["tags"] or "[]")
        except Exception:
            old_tags = []
        if old_tags != new_tags:
            changed += 1
            if len(sample) < args.limit:
                sample.append((r["title"], old_tags, new_tags, r["url"]))
            if args.apply:
                conn.execute("UPDATE items SET tags=? WHERE id=?", (json.dumps(new_tags, ensure_ascii=False), r["id"]))

    if args.apply:
        conn.commit()

    conn.close()

    print(f"items={len(rows)} changed={changed}")
    for t, old, new, url in sample:
        print(f"- {t[:60]}\n  old={old}\n  new={new}\n  {url}")

    if not args.apply:
        print("(dry-run) 未写入。要写入请加 --apply")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
