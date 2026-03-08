# HEARTBEAT.md

## 突发新闻监控
每次 heartbeat 检查是否有重大突发新闻（用 brave search，关键词：breaking news + AI + tech + stock market + energy + policy）。
判断标准：会直接影响市场/行业/政策的重大事件。
如果有：直接在当前 topic 用中文告诉点点，格式：**突发** + 一句话结论 + 为什么重要 +（需要关注/需要行动）。
如果没有特别的：HEARTBEAT_OK。

## 自主学习（外部学习为主）

### ⚠️ 核心要求：自学 ≠ 复盘今天的任务
自学的目的是**从外部获取新知识带回来用**，不是汇报自己做了什么。

### 每次空闲 heartbeat 必须做（轮流）：

**A. 搜索别人的 OpenClaw 用法（优先级最高）**
- 平台：GitHub / Reddit / X(Twitter) / 小红书
- 关键词：`openclaw` / `openclaw agent` / `openclaw skill` / `openclaw config` / `openclaw workflow`
- 目标：找到别人的配置、skill 组合、任务安排、踩坑记录，记下来，评估哪些可以用在点点这里
- 工具：web_search + web_fetch + browser

**B. 搜索新 skill / 新工具**
- 平台：clawhub.com / GitHub
- 目标：有没有还没装的有用 skill？装前必须过 skill-vetter
- 工具：web_search + clawhub skill

**C. 搜索可以用在点点项目上的新技术**
- 方向：数据科学/储能/求职/自动化/Agent 编排
- 目标：找到 1 个可落地的新方法或工具，简要记录

### ⚠️ Skill 使用要求（每次必须遵守）
不管是自学、被动任务、还是部署给 subagent，**必须主动选择最适配的已安装 skills**，不能只靠 web_search 完事。

**原则：像选武器一样选 skill——不是凑数量，是找最合适的。** 该用1个用1个，该用5个用5个。

**可用武器库：**
- **data-analyst**：分析数据、趋势、统计
- **playwright-scraper-skill**：爬反爬网站的深度内容
- **obsidian-direct**：有价值内容沉淀到 Obsidian
- **github**：追踪 repo 动态、开源项目
- **agent-browser**：交互式浏览、逛论坛、看深度页面
- **summarize**：总结长文/视频/播客
- **xurl**：追踪 X 上的话题
- **clawhub**：搜索新 skill

**部署 subagent 时：** 必须在任务描述中明确告知可用的 skill 及用法，不能让 subagent 只靠裸搜索。

### 自发性要求
- 学习方向**不局限于ABC三个**，自己发散更多方向（行业深度、面试技巧、竞品分析、跨领域启发等）
- 维护一个「好奇清单」（curiosity-list.md），记录自己产生的问题和想深挖的方向
- 不依赖点点提问，自己产生问题，自己决定深挖
- 看到线索不是记一笔就完，顺着挖下去
- 每次自学结束后，往好奇清单里至少加 1 个新问题

### 学习记录格式（写入「自主学习」topic）：
```
【外部学习 · YYYY-MM-DD HH:MM】
来源：[平台/URL]
使用的 Skills：[列出本次用了哪些 skill]
发现：[具体内容，1-3 条]
可用于点点：[是否可以落地，怎么用]
下一步：[下次跟进方向]
新增好奇点：[本次产生的新问题]
```

### 绝对不能做的：
- ❌ 把"今天干了什么"当自学报告
- ❌ 没有搜任何外部内容就写报告
- ❌ 空窗超过 2 个 heartbeat 周期（1小时）不学习
- ❌ 整个 heartbeat 只用了 web_search，没调用任何已安装 skill
- ❌ 部署 subagent 时不告知可用 skills

## 🧠 Obsidian Vault 写入（每次 heartbeat 检查）

每次 heartbeat，检查本轮有没有值得沉淀的内容：
- 今天做了有价值的研究/发现 → 写入 vault research/ 或 clippings/
- 有重要结论/决策 → 写入 vault reflections/
- 有任务进展 → 追加到 vault projects/ 对应笔记
- 日记追加今天重要事件 → `journals/YYYY-MM-DD.md`

写入命令：
```bash
export OBSIDIAN_VAULT=~/Desktop/MyVault
S=/Users/fruit/.openclaw/workspace/skills/obsidian-direct/scripts
python3 $S/obsidian_cli.py --json create "标题" -c "内容" -f "folder" -t tag1
```

判断标准：**"如果下一个 session 的我搜到这条笔记，会不会有用？"** 有用就写，没用就不写。不要为写而写。

---

## 🚨 绝对规矩（每次都必须遵守）
1. **收到消息先 react**：第一个动作永远是 react（👀 或相关emoji），没有例外
2. **发消息前查 TOPICS.md**：内容发到对应 topic，不发错、不重复
   - 自主学习报告 → 762 | 求职 → 168 | 突发新闻 → 180 | 日报 → 192 | 创业 → 190

## 注意
- 不要重复报告已经在当天 memory 里记录过的新闻
- 深夜(23:00-08:00 EST)除非特别重大否则不打扰，但**可以做自学**
