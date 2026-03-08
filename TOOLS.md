# TOOLS.md - Local Notes
Skills define _how_ tools work. This file is for _your_ specifics — the stuff that's unique to your setup.

## What Goes Here
Things like:

- Camera names and locations
- SSH hosts and aliases
- Preferred voices for TTS
- Speaker/room names, Device nicknames, Anything environment-specific

## Examples
```markdown

### Cameras
- living-room → Main area, 180° wide angle
- front-door → Entrance, motion-triggered

### SSH
- home-server → 192.168.1.100, user: admin

### TTS
- Preferred voice: "Nova" (warm, slightly British)
- Default speaker: Kitchen HomePod
```

## Why Separate?
Skills are shared. Your setup is yours. Keeping them apart means you can update skills without losing your notes, and share skills without leaking your infrastructure.

---

Add whatever helps you do your job. This is your cheat sheet.

### 迷你猪专属 Google 账号
- Email: j.minipig@gmail.com
- Password: JCjc990912
- 用途: gog CLI OAuth授权、Google Sheets/Drive/Gmail操作
- 使用隔离浏览器 (profile=openclaw) 登录，不用点点的Chrome

### Brave Search
- API Key: stored in ~/.openclaw/.env as BRAVE_API_KEY

### Telegram
- Bot: @mininipiggbot (迷你猪)
- 猪之家群 chat ID: -1003740642459 (forum/topics supergroup)
- 日志推送 Channel（推送）chat ID: -1003581161355
- Topic 168 名称：小猪求职
- Topic 180 名称：每日大事件
- Topic 191 名称：生活日常
- 群配置: channels.telegram.groups in openclaw.json

### 安全规则
- **每次安装新 skill 前，必须先用 skill-vetter 审核安全性**，通过后再装

### Obsidian Vault（迷你猪知识库）
- **Vault 路径**: `~/Desktop/MyVault`
- **OBSIDIAN_VAULT 环境变量**: `export OBSIDIAN_VAULT=~/Desktop/MyVault`
- **Skill 脚本**: `/Users/fruit/.openclaw/workspace/skills/obsidian-direct/scripts/`
- **用途**: 迷你猪所有 session/agent/worker 的长期知识库，写入重要发现/决策/研究/任务结果
- **QMD 语义搜索**: `export PATH="/opt/homebrew/opt/node@22/bin:$PATH" && qmd query "<问题>" -n 10`
- **目录结构**: journals（日记）/ projects（项目）/ research（研究）/ clippings（剪报）/ meetings（会议）/ reflections（思考）

#### 写入规则（强制）
- 完成任何有价值的研究 → 写入 research/
- 重要决策/讨论结论 → 写入 reflections/ 或 projects/
- 任务结果/进展 → 写入 projects/
- 外部资讯剪报 → 写入 clippings/
- 会议/对话要点 → 写入 meetings/
- 日常记录/重要事件 → 写入 journals/YYYY-MM-DD.md（追加模式）

#### 写入命令（obsidian-direct skill）
```bash
export OBSIDIAN_VAULT=~/Desktop/MyVault
SCRIPTS=/Users/fruit/.openclaw/workspace/skills/obsidian-direct/scripts

# 创建新笔记
python3 $SCRIPTS/obsidian_cli.py --json create "标题" -c "内容" -f "folder" -t tag1 tag2

# 追加到已有笔记（如日记）
python3 $SCRIPTS/obsidian_cli.py --json edit "笔记名" append -c "追加内容"

# 语义搜索（跨所有笔记）
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
qmd query "问题" -n 10
```

### Installed ClawHub Skills (workspace/skills/)
- agent-browser, playwright-scraper-skill, data-analyst, self-improving-agent, task-status, github, agentmail, linear, automation-workflows, monday
- playwright-mcp
- obsidian-direct

### Cron Jobs
- **daily-briefing**: 每天 10:00 AM EST,发送日报到 Telegram(新闻/回顾/token用量/创业想法/赚钱想法)
- **daily-job-search**: 每天 10:15 AM EST,猎聘+Boss直聘自动搜岗位推送(DS/DA/咨询,上海)

### Cron 投递规则（重要）
- 在 Telegram 群的 forum/topic 里设提醒时：**必须显式设置 delivery.to=telegram:group:<chat_id>:topic:<topic_id>**。
- 如果用户没指定 topic：默认投递到“布置任务的那个地方”（当前会话/当前 topic），不要只写 channel=telegram。
- 可选更稳的默认：delivery.channel="last" + delivery.to=<当前sessionKey对应chat>（避免“找不到投递目标”）。

### 找工作搜索范围
- 平台:猎聘(web_fetch直接抓),Boss直聘(web_search间接搜), 方向:数据科学/数据分析/技术咨询/数字化咨询, 行业:电储能新能源,咨询(MBB/四大),互联网大厂,特斯拉/普洛斯等外企, 地点:上海