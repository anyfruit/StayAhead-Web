# MEMORY.md - 迷你猪的长期记忆
> 最后更新: 2026-03-07

## 群成员身份（绝对不能搞混）
- **点点 = Kejing Yan (Telegram: 8654300199)** — 主人，叫"点点"
- **大猪 = Jay = 炜杰 = 曹炜杰 = Weijie = Weijie Cao (Telegram: 8251243240)** — 群友
- Weijie 发消息时叫"大猪"或"炜杰"，**绝对不能叫"点点"**

## 关于点点
- Brown University 数据科学硕士，GPA 4.0，2026年5月毕业
- 实习经历：LG新能源（储能异常检测94%准确率）、IQVIA（NLP医疗分析）、PwC（GIS优化/咨询）
- 技术栈：Python, SQL, PyTorch, TensorFlow, Spark, Snowflake, Docker
- 时区：EST (America/New_York)
- 语言：中文为主

## 求职目标
- **方向**：数据科学/数据分析/技术咨询/数字化咨询
- **行业偏好**：电储能新能源、咨询(MBB/四大)、互联网大厂、外企(特斯拉/普洛斯等)
- **地点**：上海
- **平台**：猎聘、Boss直聘
- **已研究的目标公司**：IQVIA(★★★★)、字节跳动(★★★★★)、宁德时代、比亚迪、特斯拉中国等
- **求职材料**：已准备3个方向(互联网/咨询/新能源)的中英文Cover Letter模板、行为面试STAR素材

## 系统配置完成项
- Telegram bot @mininipiggbot 配置完成
- 猪之家群 chat ID: -1003740642459，groupPolicy: "open"
- OpenClaw 降级到 2026.2.23 修复群消息 bug (2026.2.24-2026.2.26 有已知群消息 bug)
- Brave Search API 已配置
- 已安装 ClawHub Skills: agent-browser, playwright-scraper-skill, data-analyst, self-improving-agent, task-status, github, agentmail, linear, automation-workflows, monday, playwright-mcp, obsidian-direct
- daily-briefing (10:00 AM EST)：新闻/回顾/token用量/创业想法/赚钱想法
- daily-job-search (10:15 AM EST)：猎聘+Boss直聘岗位推送（上海 DS/DA/咨询/储能）
- daytime-breaking-news-patrol-v2：每 30min 监控突发新闻（topic 180）
- daily-pig-report (23:00 EST)：日报汇总 + token/费用统计（topic 192）
- daily-maintenance-scan-summary (10:31 AM EST)：每日 workspace 文档维护扫描

## 重要决策和偏好
- 点点要求已安装的 skills 每天都要用到
- 日报内容：新闻/回顾/token用量/创业想法/赚钱想法
- HEARTBEAT.md 配置了突发新闻监控

## 已完成的研究
- 储能/新能源行业深度研究（市场规模、主要玩家、技术路线、政策、DS应用场景）→ memory/industry-research-energy-storage.md
- 目标公司深度研究（IQVIA、字节、宁德等）→ memory/company-research.md
- 求职材料包（Cover Letter × 3方向 × 中英、STAR素材）→ memory/job-prep-materials.md

## Obsidian Vault 知识库（投入运营）
- **路径**: `~/Desktop/MyVault`（2026-03-03 建立，已启用）
- **用途**: 迷你猪所有 session/agent/worker 的共享长期知识库
- **写入责任**: 迷你猪自己主动判断，不是点点手动维护
- **搜索**: `export PATH="/opt/homebrew/opt/node@22/bin:$PATH" && qmd query "问题" -n 10`
- **写入**: `export OBSIDIAN_VAULT=~/Desktop/MyVault && python3 ~/.openclaw/workspace/skills/obsidian-direct/scripts/obsidian_cli.py --json create "标题" -c "内容" -f "folder"`
- **QMD**: v1.0.7，每天 3AM launchd 自动更新索引
- **当前已写入内容**：research/ (自主学习、电池研究等) + clippings/ (资讯剪报) + journals/ (日记) + reflections/

## 待办
- [ ] 每天使用已安装的 skills（brave search, data analyst 等）
- [ ] 持续更新求职岗位推送
- [ ] 面试模拟练习

## 重大完成项（2026-03-03 至 2026-03-07）
- ✅ CCS Value Sheet Automation 完整化（指标 19 + bug fix）
- ✅ Obsidian Vault 建立并投入运营
- ✅ 自主学习 cron 升级为"自动学习+自动报告"模式
- ✅ 新增 forum topic：1716（闲聊｜吹水）
- ✅ 群成员身份澄清：点点 (8654300199) vs 大猪/炜杰 (8251243240)
- ✅ 储能政策情报库大规模迭代（数据：8828 条 + 11 类 Category + AI 分析 + Dashboard MVP）
- ✅ 海归回国福利助手 MVP 上线（Railway 部署 + 53 条政策数据 + UX 6 项优化）
