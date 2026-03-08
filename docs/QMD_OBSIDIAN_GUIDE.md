# QMD Obsidian 语义搜索使用手册

## 系统概览

| 组件 | 路径/值 |
|------|---------|
| Vault 路径 | `~/Desktop/MyVault` |
| Staging 路径 | `~/.cache/qmd/obsidian_vault_staging` |
| QMD 二进制 | `/opt/homebrew/bin/qmd` (v1.0.7) |
| Node 版本 | v22 LTS (`/opt/homebrew/opt/node@22`) |
| 模型缓存 | `~/.cache/qmd/models/` |
| Nightly 脚本 | `~/.cache/qmd/nightly_update.sh` |
| launchd plist | `~/Library/LaunchAgents/com.minipig.qmd-nightly.plist` |
| 日志 | `~/.cache/qmd/cron.log` |
| Collection 名 | `obsidian` |

---

## 如何向迷你猪提问

直接用自然语言问，不需要任何特殊格式。例子：

- "上个月我关于缩略图设计做了什么决定？"
- "找我关于AI安全的笔记"
- "我在 PwC 项目里用了什么优化方法？"
- "我的论文现在进展到哪一步了？"
- "找所有提到 LSTM 的笔记"

---

## 迷你猪内部调用流程

当你问问题时，迷你猪按以下顺序执行：

```
1. qmd query "<你的问题>" -n 10 -c obsidian
   （混合搜索：BM25 + 向量语义 + LLM reranking，质量最高）

2. 若需要补充：qmd vsearch "<问题>" -n 5
   （纯语义向量搜索）

3. 若需要全文：qmd get "<文件路径>" --full
   （只对 Top 3-5 结果拉全文，避免 context 爆炸）
```

---

## 输出格式（固定）

```
Top Results（按相关度排序）

[1] path: reflections/career-direction-2026.md
    score: 93%
    excerpt:
      ## Thumbnail design decision
      After reviewing several portfolio options, I decided to go with a
      minimalist dark-mode thumbnail design...

[2] path: journals/2026-03-03.md
    score: 50%
    excerpt:
      ## Morning thoughts
      Thinking about how to structure my data science project pipeline...

Connections（多篇相关时）
  这两篇笔记构成一条决策链：career-direction 记录了缩略图的选型理由，
  journals/2026-03-03 显示这个决策影响了当天的 resume 准备工作。

Next Suggestions
  1. 你的 portfolio 里其他视觉设计决策是否一致？
  2. 目标公司（Tesla/PwC）对作品集格式有什么偏好？
```

---

## 笔记管理规则

### 新增笔记
直接在 `~/Desktop/MyVault/` 对应子目录下创建 `.md` 文件：
- `journals/` — 日记、日常记录（文件名格式：`YYYY-MM-DD.md`）
- `projects/` — 项目文档、进展记录
- `research/` — 研究笔记、论文阅读记录
- `clippings/` — 文章剪报、外部内容
- `meetings/` — 会议记录（格式：`YYYY-MM-DD-会议名.md`）
- `reflections/` — 思考、复盘、决策记录
- `Templates/` — 模板（**不参与索引**）

### 索引何时更新
- **自动**：每天凌晨 3:00 AM 自动 rsync + update + embed
- **手动立刻更新**：运行 `bash ~/.cache/qmd/nightly_update.sh`

---

## 排障清单

### ❌ qmd 命令找不到
```bash
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
which qmd
```
若还没有：`npm install -g @tobilu/qmd`（必须用 node@22，不能用 v25）

### ❌ 搜索返回空结果
```bash
qmd status          # 检查 collection 是否存在
qmd collection list # 确认 obsidian collection 文件数 > 0
ls ~/.cache/qmd/obsidian_vault_staging/  # 确认 staging 有文件
```
修复：手动跑 `bash ~/.cache/qmd/nightly_update.sh`

### ❌ 语义搜索（vsearch/query）不工作但关键词搜索正常
原因：embedding 未建立
```bash
qmd embed   # 重建所有 embedding
```

### ❌ launchd 定时任务不触发
```bash
launchctl list | grep qmd   # 应显示 com.minipig.qmd-nightly
# 若没有，重新载入：
launchctl load ~/Library/LaunchAgents/com.minipig.qmd-nightly.plist
# 查看日志：
cat ~/.cache/qmd/cron.log
cat ~/.cache/qmd/launchd_stderr.log
```

### ❌ 索引有内容但搜索结果不包含新笔记
原因：新文件没有同步到 staging
```bash
bash ~/.cache/qmd/nightly_update.sh  # 手动跑一次全流程
```

### ❌ embedding 建立很慢（2800+ 笔记时）
正常现象——首次 embed 需要几分钟到十几分钟（增量跑只处理新增文件，每次 <10 秒）
模型文件已缓存在 `~/.cache/qmd/models/`，不会重复下载

### ❌ 权限问题（macOS 沙箱）
OpenClaw 进程需要访问 Vault 目录时：
系统偏好设置 → 隐私与安全性 → 完全磁盘访问权限 → 添加 Terminal.app

---

## 手动验收命令

```bash
# 立刻手动跑一次 nightly job
bash ~/.cache/qmd/nightly_update.sh

# 查看索引状态
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
qmd status

# 测试语义搜索
qmd query "thumbnail design decision" -n 3
qmd query "AI agent security" -n 3
```
