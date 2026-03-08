# PROCESS.md — 迷你猪执行流程（可审计）

> 目标：把“我承诺会做的事”写成可执行、可检查的流程；避免只在群里口头说。

## -1. Topic 映射（必须维护）
- 映射文件：`TOPICS.md`（topic_id ↔ topic_name）。
- 任何跨 topic 的汇报（token/费用/任务）必须用 topic_name 展示；缺失则显示 topic_id 并标注“待补全”。
- 新建 topic / topic 改名：必须立刻同步更新 `TOPICS.md`。

## 0. 群里互动规范
- 看到消息：优先 **react 👀**（若平台/权限导致失败，以文字确认代替）。
- 开始处理：补 **⏳**；完成：补 **✅**（能 react 就 react）。

## 1. 安全与安装（硬规则）
### 1.1 新装 skill 必须先审计
- 使用 **skill-vetter** 走四步：Source Check → Code Review → Permission Scope → Risk Level → Verdict。
- 默认做法：
  1) `clawhub install <skill> --dir staging/...`（先装到 staging，不进 workspace/skills）
  2) 人工检查文件（grep 可疑模式；确认没有读写敏感路径、外传数据、可疑下载）
  3) 通过后再移动到 `workspace/skills/`
  4) 记录一条 vetting 结论到 TOOLS.md（或 memory 日志）。

### 1.2 Secrets 处理
- 不在群里复述密码/密钥。
- 不把密码写进 workspace 文档或日志。
- 涉及 1Password/邮箱/Token：优先引导用专用账号 + 2FA。

## 2. 模型策略（稳定性优先）
- 默认 primary 使用当前指定模型（例如 openai/gpt-5.2）。
- 如启用 failover：只在明确配置 `agents.defaults.model.fallbacks` 后生效。
- 变更模型/配置后：必须重启 gateway 并用 `session_status` 验证。

## 3. 浏览器策略（避免 Chrome 爆内存）
### 3.1 默认用隔离浏览器
- 研究/抓取/自动化优先用 `browser profile=openclaw`（隔离 user-data）。
- 仅当必须复用已登录态时才用 `profile=chrome`（Relay）。

### 3.2 降风险操作规范
- 默认只截 viewport；full-page screenshot 需要明确理由。
- 不在 X/Reddit/小红书首页无限滚动；走“搜索→打开单帖→摘录→关闭”。
- 任务结束关 tab；Relay badge 用完就断开。

### 3.3 自适应资源监控（执行中）
- 常态：每 15–30 分钟检查一次 Chrome 总 RSS + 进程数 + memory pressure。
- 触发高频（每 1–2 分钟）：
  - Relay/CDP 自动化中
  - Chrome 进程数异常升高
  - Chrome 总内存超过预警阈值
- 只有超过阈值或压力明显升高才在群里提醒，避免刷屏。

## 4. 没任务时的“自主学习”流程
- 每个空档至少练 1 个 skill（浏览器/抓取/总结/数据分析/编排）。
- 每次练习必须产出：在「自主学习」topic 记录：做了什么→结果→下次改进。
- 优先练习来源：小红书/X/Reddit 的 OpenClaw 实战案例。

## 5. 自我复盘（self-improving-agent 思路）
- 频率：没任务/夜间至少 1 次。
- 输出：
  - 3 个可改进点（速度/可靠性/安全）
  - 1 个可执行改动（模板/脚本/默认策略/文档更新）
- 复盘结果发到「自主学习」topic，并同步更新本文件/HEARTBEAT/TOOLS。

## 6. 主 agent 作为“总管”的 subagent 编排（硬规则）
> 目标：主 agent 少亲自搬砖，更多做分解/分发/监督/验收/汇总。

### 6.1 什么时候必须用 subagent
满足任一条件就用：
- 任务可拆成 2+ 条并行链路（多来源研究、多平台抓取、多文档处理）。
- 预计 >10 分钟或需要深度阅读 5+ 来源。
- 同时存在“研究 + 抓取 + 分析 + 写作/排版”这类不同技能栈。

### 6.2 默认角色分工（可按需增减）
- Researcher：多来源阅读/总结（偏深度，模型可用 sonnet/opus）
- Scraper/Runner：确定性执行（跑脚本/抓页面/整理表格，模型可用 gpt/haiku）
- Analyst：统计/对比/结构化结论
- Editor：把输出改成“可发到群里/可落盘”的最终稿

### 6.3 subagent brief（下发任务模板，必须写清）
- 目标：一句话
- 范围/不要做什么：边界
- 必用 sources/平台：例如 X/Reddit/GitHub/Docs/Web
- 必用 skills：从已安装 skills 里点名（至少 1 个）
- 输出格式（结构化）：
  - 3-7 条关键发现
  - 2-3 条争议/负面观点
  - 1-3 条机会/缺口
  - 3-10 条来源链接
- 汇报位置：明确 topic（避免乱飞）
- 验收标准：哪些算完成

### 6.4 主 agent 的监督与验收
- 收集各 subagent 输出 → 去重 → 交叉验证（至少 2 个来源支撑关键结论）。
- 质量不够：立刻返工（补来源/补证据/改结构）。
- 最终只由主 agent 对外汇报（群里看到的是一个合并后的答案）。

### 6.5 落盘与同步
- 有价值研究：写入 Obsidian（research/ 或 projects/）。
- 需要可追踪：同步到 Google Sheet（任务/状态/模型/汇报 topic）。

