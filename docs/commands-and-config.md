# Commands & Config 变更留痕

最后更新：2026-03-03

## 近期关键配置变更（摘要）

### 1) 模型
- 当前主模型：`openai/gpt-5.2`
- 曾配置过 failover：`anthropic/claude-opus-4-6` → fallback `openai/gpt-5.2`（后按要求固定为 gpt-5.2）。

### 2) 群内命令授权
- 曾出现群内 /status 等报错："You are not authorized to use this command."
- 修复方向：在 `openclaw.json` 的 `commands` 下开启 `text` 并配置 `allowFrom.telegram`（临时放开）。

### 3) Topic 映射
- 映射文件：`TOPICS.md`
- 规则：新建/改名 topic 必须同步更新。

### 4) 成本统计脚本
- 脚本：`scripts/topic_cost_report.py`
- 功能：按 topic→模型汇总昨日全天 token(totalTokens) + cost，并在末尾输出“按模型汇总（跨所有 topic）”。

## 重要命令
- 重启：`openclaw gateway restart`
- 状态：`/status@mininipiggbot`（群里）
