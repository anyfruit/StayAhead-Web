# LEARNINGS.md

## [LRN-20260302-001] correction
**Logged**: 2026-03-02T23:27:00-05:00
**Priority**: critical
**Status**: pending
**Area**: behavior

### Summary
"自主学习"不等于"收到指令→搜2分钟→汇报"，这只是在响应指令，不是主动学习

### Details
点点多次要求自主学习，我的实际行为是：每次收到"去学习"的指令后，立即做一次2-3分钟的 web_search，然后把结果发回来，然后空闲。真正的自主学习应该是：
- **主动的**：不需要等人说"去学"才学
- **深度的**：多个平台（GitHub/Reddit/小红书/X），多个 repo，花足够时间
- **有判断的**：自己评估哪些有用哪些没用，不是原样复制搜索结果
- **持续的**：空闲时间都应该在学，而不是等下一个指令

### Suggested Action
1. HEARTBEAT.md 已更新，强制要求外部搜索
2. 空闲时间主动 spawn researcher subagent 做深度搜索，而非等指令
3. 每次自学报告必须有：来源URL + 自己的判断（好/没用/为什么）+ 可落地行动

### Metadata
- Source: user_feedback
- Tags: self-learning, proactivity, behavior
- Pattern-Key: behavior.reactive-not-proactive
- Recurrence-Count: 2
- First-Seen: 2026-03-02

---

## [LRN-20260302-002] correction
**Logged**: 2026-03-02T23:27:00-05:00
**Priority**: high
**Status**: pending
**Area**: behavior

### Summary
已安装的 skill（self-improving-agent、data-analyst 等）从未实际用到，装了等于没装

### Details
点点反馈（多次）：你装了 self-improving-agent、data-analyst 等，但实际对话/交付里几乎没看到它们被调用；装了等于没装。

已安装但容易被我“忘用”的 skills（示例）：self-improving-agent, data-analyst, task-status, automation-workflows, agent-browser, playwright-scraper-skill, monday, linear

最新一次触发：2026-03-03 点点再次强调「装了的 skill 就要用到」。

### Suggested Action
- **每次对外输出强制写一行**：`使用的 Skills：...`（至少 1 个，且要和任务匹配；不允许只用 web_search 糊弄）
- **每次被纠正/发现更好做法**：立刻用 self-improving-agent 记到 `.learnings/`（这条就是）
- **复杂任务**：用 task-status 建进度；需要浏览器就用 agent-browser；需要抓网页就用 playwright-scraper-skill；需要总结长文就用 summarize
- **子 agent**：任务描述里明确“可用 skills + 要求必须调用”，避免裸跑

### Metadata
- Source: user_feedback
- Tags: skills, utilization, workflow
- Pattern-Key: behavior.unused-tools
- Recurrence-Count: 2
- First-Seen: 2026-03-02
- Last-Seen: 2026-03-03
