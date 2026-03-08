# 迁移/搬家指南（新电脑快速复原迷你猪）

目标：即使换新电脑，也能用 workspace 里的 MD + 少量配置文件，快速恢复 OpenClaw 的能力、规则、脚本、topic 映射与日报输出。

> 安全原则：**不要把 API key/密码明文写进 workspace**。
> 秘钥建议用 1Password 或手动在新机器重新导入。

---

## 1) 必须备份的内容（最小集合）

### A. Workspace（核心）
复制整个目录：
- `/Users/fruit/.openclaw/workspace/`

这里包含：
- `SYSTEM_INDEX.md`（总索引）
- `PROCESS.md`（执行流程/硬规则）
- `TOPICS.md`（topic_id↔topic_name 映射）
- `memory/`（每日留痕）
- `docs/`（长期文档：prompts/commands/迁移等）
- `scripts/`（成本统计脚本等）
- `skills/`（已安装 skills）

### B. OpenClaw 配置（不含 secrets 或尽量少含）
- `~/.openclaw/openclaw.json`

> 若里面含有 botToken 等敏感字段，备份时注意加密或改为新机重配。

### C. 会话/日志（可选，但有助于追溯）
- `~/.openclaw/agents/main/sessions/`（体积可能大；可只备份 `sessions.json` + 最近几天 jsonl）

---

## 2) 新电脑恢复步骤（推荐顺序）

1) 安装 OpenClaw（同版本或更高版本）
2) 把 workspace 放回：
   - `/Users/fruit/.openclaw/workspace/`
3) 放回配置：
   - `~/.openclaw/openclaw.json`
4) 重新导入 secrets（不要从旧机明文搬）：
   - OpenAI/Anthropic keys
   - Telegram botToken
   - 其它 OAuth
5) 重启 gateway：
   - `openclaw gateway restart`
6) 验证：
   - 在群里 `/status@mininipiggbot`
   - 检查 cron 是否存在、是否投递到正确 topic

---

## 3) 需要人工重新确认/可能变化的东西

- Telegram forum 的 threadId（topic_id）通常稳定，但若群结构变化，需要重新校准 `TOPICS.md`
- 新机浏览器：需要重新登录并（如使用）重新启用 Relay
- brew 依赖（例如 summarize/whisper CLI）：需要在新机重新安装

---

## 4) 搬家后的第一件事（建议检查清单）

- [ ] `TOPICS.md` 是否完整
- [ ] `daily-pig-report` 是否仍在 `topic 192（迷你猪日报）`
- [ ] `scripts/topic_cost_report.py` 是否能正常跑
- [ ] 隔离浏览器 profile=openclaw 是否能打开并登录常用网站

---

## 5) 未来增强（可选）

- 把 secrets 全部迁入 1Password，并用 `1password` skill 读取（实现无明文迁移）
- 把 workspace 做成 git repo（只放非敏感内容），新机直接 clone
