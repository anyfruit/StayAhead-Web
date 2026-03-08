# 储能政策情报看板 · Policy Intel Dashboard

> 专为储能/新能源行业从业者打造的政策情报聚合平台。  
> 自动采集国家/地方政策文件，AI 解读，关键词订阅推送。

---

## 这是什么

一个**私有部署的政策情报系统**，解决储能行业从业者每天需要手动刷十几个政府官网才能不错过关键政策的痛点。

核心价值：
- **不错过**：自动采集，新政策发布即入库
- **看得懂**：AI 一键生成关键要点/合规建议/截止日期
- **快响应**：订阅推送，关键词命中即通知

---

## 目标客户

| 客群 | 痛点 | 愿意付费原因 |
|------|------|------------|
| 储能项目开发商 | 补贴申报窗口错过，损失几十万 | 及时提醒截止日期 |
| 储能系统集成商 | 地方并网/安全标准更新繁多 | 自动聚合多省标准 |
| 投资机构 / 咨询公司 | 政策研究耗时，人力贵 | 批量摘要/Excel 导出 |
| 律所 / 合规团队 | 合规依据需要可溯源 | 官网链接+存档 |

---

## 功能清单

### 已上线
- **政策列表** — 按时间倒序，支持来源/地区/Tag/关键词过滤
- **全文检索** — FTS5 索引，支持中文短语/英文混合搜索（BESS+消防等）
- **AI 政策解读** — 一键生成要点摘要 / 合规建议 / 适用场景（需 OpenAI Key）
- **订阅通知** — 按关键词/地区/分类订阅，新内容命中发站内通知
- **变更追踪** — 同一政策多次更新时记录版本 diff
- **Excel 导出** — 批量导出当前过滤结果

### 计划中
- **月度趋势图** — 各 tag 按月分布热力/柱状图
- **截止日期提醒** — 自动提取政策中的申报截止日，到期前推送
- **企业微信/邮件推送** — 订阅命中时外部渠道推送
- **省份地图热力** — 中国地图可视化各省政策数量

---

## 数据来源

### 国家级（全量，近 3 年）
| 来源 | 数量 | 采集方式 |
|------|------|---------|
| 国家能源局（NEA） | ~3,163 条 | JSON API |
| 国家发改委（NDRC） | ~1,409 条 | 分页 HTML |
| 应急管理部（MEM） | ~760 条 | 分页 shtml |

### 地方省份
| 来源 | 数量 | 采集方式 |
|------|------|---------|
| 上海市发改委 | ~2,401 条 | 分页 HTML |
| 广东省发改委/能源局 | ~1,004 条 | 分页 HTML |
| 浙江省发改委 | ~49 条 | 单页（AJAX分页） |
| 山东省发改委 | ~42 条 | CDATA regex |

**总计约 8,800+ 条，其中 711 条标注「储能主题」（默认视图）**

### 待接入
- 江苏省发改委
- 国标委（GB/T 储能标准）
- 广东省能源局精准栏目（当前广东相关率偏低）

---

## Tag 体系

所有条目通过 `tag_items.py` 两层规则打标：

**第一层（核心词直接命中）**：储能 / BESS / ESS / 磷酸铁锂 / 液流电池 / 虚拟电厂 / 容量电价 / 绿证 …

**第二层（辅助词需共现）**：新能源 + 电力/能源 → 命中

**细分 tag**（只在储能主题为 True 时打）：
`新能源` / `电力市场` / `并网` / `锂电` / `虚拟电厂` / `调峰调频` / `补贴` / `招标` / `标准`

---

## 技术架构

```
采集层                    存储层               展示层
policy_intel.py   →   policy_intel.db   →   import_policy_intel_db.py
  (各省爬虫)              (原始仓库)                  ↓
                                           policy.db (dashboard DB)
                                                  ↓
                                         server.py (FastAPI)
                                                  ↓
                                         static/index.html (React CDN)
```

### 文件说明

| 文件 | 用途 |
|------|------|
| `projects/policy-intel/src/policy_intel.py` | 核心爬虫，支持 nea_ds_json / ndrc_paged_list / mem_paged_list / sh_fgw_paged_list / generic_paged_html / single_page_html / cdata_paged_html |
| `projects/policy-intel/config/sources.yaml` | 数据源注册表（URL / 分类 / kind） |
| `policy-intel-dashboard/db.py` | SQLite 数据层（建表/查询/FTS/通知/订阅） |
| `policy-intel-dashboard/server.py` | FastAPI 后端，端口 8765 |
| `policy-intel-dashboard/static/index.html` | 前端单文件（React 18 + CDN，零打包） |
| `policy-intel-dashboard/tag_items.py` | 批量打标脚本（规则层） |
| `policy-intel-dashboard/import_policy_intel_db.py` | 原始库 → Dashboard 库导入 |
| `policy-intel-dashboard/rebuild_fts.py` | 重建 FTS5 全文索引 |

---

## 运行方法

### 启动 Server
```bash
cd policy-intel-dashboard
.venv/bin/uvicorn server:app --host 127.0.0.1 --port 8765 --reload
```
访问：http://127.0.0.1:8765

### 更新数据（完整流程）
```bash
# 1. 采集（后台运行，每个 source 单独跑）
cd projects/policy-intel
nohup python3 src/policy_intel.py --source nea_zwgk_policy --years 3 --sleep 0.3 > /tmp/nea.log &
nohup python3 src/policy_intel.py --source shanghai_fgw_policy --years 3 --sleep 0.3 > /tmp/sh.log &
nohup python3 src/policy_intel.py --source guangdong_drc_energy --years 3 --sleep 0.3 > /tmp/gd.log &
# ... 其他 source

# 2. 导入 Dashboard
cd policy-intel-dashboard
python3 import_policy_intel_db.py --src-db ../projects/policy-intel/data/policy_intel.db --no-content

# 3. 重建 FTS 索引
python3 rebuild_fts.py

# 4. 打标
python3 tag_items.py --apply
```

### AI 解读配置（可选）
```bash
export OPENAI_API_KEY=sk-你的key
export POLICY_LLM_MINI_MODEL=gpt-4o-mini  # 默认，便宜
export POLICY_LLM_PRO_MODEL=gpt-4o        # Pro 模式
```

---

## 会员制方向（产品规划）

### 核心付费功能

**① 政策推送订阅**（最高价值）
- 免费：看列表，自己刷
- 付费：关键词/地区/类型命中 → 微信/邮件/钉钉推送
- 变现路径：99元/年 个人版，499元/年 企业版（多账号）

**② 截止日期提醒**（差异化，竞品缺失）
- 自动提取政策中"XX年XX月XX日前申报"等截止日期
- 付费用户：7天/3天到期提醒
- 成本：Haiku 提取，< 0.001元/条

**③ 企业定制情报包**（高客单价 ToB）
- 定制"每周储能招标汇总"等报告
- 邮件发送 Excel + AI 摘要
- 定价：1,000-3,000元/月，边际成本 < 10元

**④ AI 解读按次收费**
- 已有框架，改成付费即可
- 0.5-1元/次，成本 < 0.01元

---

## 已知限制 / 待优化

- [ ] 广东采集相关率偏低（含大量工厂节能报告），需要接入精准栏目
- [ ] 浙江/山东只抓第一页（动态分页限制），需 Playwright 方案
- [ ] 江苏省发改委 URL 未确认
- [ ] `count_items()` 性能问题（现在先全量查再计数）
- [ ] 无日期条目约占 1/3，影响时间范围过滤准确性

---

*最后更新：2026-03-07*
