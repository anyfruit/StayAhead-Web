# SYSTEM_INDEX.md - 迷你猪系统索引（持续维护）

> 目标：把"已完成任务 / 可用命令 / 规则 / prompts / cron"集中到一个可审计索引里。
> 更新频率：至少每小时扫描一次（由 cron `hourly-docs-scan-update-ping` 提醒）。

## 1) 核心运行规则（入口）
- 搬家/迁移指南：`docs/migration.md`
- Prompts/Cron 留痕：`docs/prompts.md`
- 配置/命令变更留痕：`docs/commands-and-config.md`

- 流程总纲：`PROCESS.md`（含 subagent 编排硬规则：§6）
- Topic 映射：`TOPICS.md`
- 角色与硬规则：`SOUL.md`、`AGENTS.md`

## 2) 当前关键能力（已落地）
- 跨 provider 模型切换：支持配置 `primary + fallbacks`（已在本机配置过 Anthropic→OpenAI；目前 primary 固定 openai/gpt-5.2）。
- Token/费用按 topic→模型统计：脚本 `scripts/topic_cost_report.py`（可输出昨日全天；含按模型汇总）。
- Star-Office-UI：已在本机跑通（本地 19000）。
- 隔离浏览器策略：默认用 `browser profile=openclaw`；必要时 Relay。

## 3) 已安装 skills（workspace/skills）
- agent-browser
- agentmail
- automation-workflows
- data-analyst
- github
- linear
- monday
- obsidian-direct
- playwright-mcp
- playwright-scraper-skill
- self-improving-agent
- skill-vetter
- task-status
- weather
- summarize
- openai-whisper
- *（18 个已装 + 若干系统自带 skill）*

## 4) Prompts / Cron（重要）
### 4.1 迷你猪日报（topic 192）
- Cron: `daily-pig-report`（23:00 EST）
- 要求：必须 exec 运行 `scripts/topic_cost_report.py --yesterday` 并粘贴输出；末尾含按模型汇总。

### 4.2 自主学习进度提醒
- Cron: `self-learning-progress-ping`（每4小时 systemEvent 提醒在 topic 762 汇报 Done/Doing/Next）。

### 4.3 每小时文档维护提醒
- Cron: `hourly-docs-scan-update-ping`（每1小时 systemEvent 提醒更新本文档与相关 MD）。

## 5) 当前 Cron 状态（2026-03-07）
| Cron 名称 | 频率 | 目标 Topic | 模型 | 状态 |
|---|---|---|---|---|
| daily-briefing | 10:00 AM EST | 主会话 | sonnet | ✅ 活跃 |
| daily-job-search | 10:15 AM EST | topic 168 | haiku | ✅ 活跃 |
| self-learning-auto-report | 每 4h | topic 762 | gpt-5.2+think:medium | ✅ 活跃（2026-03-03改型） |
| daytime-breaking-news-patrol-v2 | 每 30min（8-23h） | topic 180 | gpt-5.2 | ✅ 活跃（2026-03-04修复静默+去重） |
| news-mini-update | 每 1/5/13/17/21h | topic 180 | haiku | ❌ 禁用（2026-03-04移除重复） |
| daily-pig-report | 23:00 EST | topic 192 | haiku | ✅ 活跃（含 topic_cost_report.py） |
| daily-maintenance-scan-summary | 10:31 AM EST | topic 192 | haiku | ✅ 活跃（2026-03-07新增） |

## 6) 待办（下一步要补齐）
- 确认 topic 248 的真实名称并补入 `TOPICS.md`。
- 确认是否允许 brew 安装 summarize/whisper CLI（让对应 skill 可运行）。
- 将"任务→skill 路由"模板化（新闻/求职/自学三条主线）。
- 追踪"skill 使用统计"（可选：周报形式，统计每个 skill 被调用次数）。

## 7) 最近项目进展（2026-03-07）
- 🚀 **储能政策情报库**：数据库 8828 条政策（全国/地区），11 类分类，AI 分析 & Dashboard MVP 完成
- 🚀 **海归回国福利助手**（returnee-benefits）：Railway 部署上线，53 条政策数据，UX 完成 6 项优化
- 📊 当前主线：政策库产品化（推送/截止提醒/企业定制），福利助手数据深度补齐（18 条金额字段修复）
