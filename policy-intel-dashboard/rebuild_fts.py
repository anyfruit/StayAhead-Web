#!/usr/bin/env python3
"""
rebuild_fts.py — 重建 FTS5 全文检索索引（幂等）

用途：
  - 初次部署后执行一次，建立全量索引
  - 历史数据导入后执行，补充索引
  - 系统异常后重建索引
  - 可加入 crontab 定期刷新（cost = 0）

用法：
  python rebuild_fts.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("📦 初始化数据库…")
from db import init_db, rebuild_fts

init_db()

print("🔍 重建 FTS5 全文索引…")
count = rebuild_fts()

print(f"✅ 完成：已索引 {count} 条记录")
print()
print("现在可以通过 GET /api/search?q=关键词 进行全文检索了。")
