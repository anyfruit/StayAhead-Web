# Prompts & Cron 汇总（手工留痕）

> 目的：把关键 cron 的 prompt 固化，方便迁移/复查。

最后更新：2026-03-03

## daily-pig-report（迷你猪日报｜topic 192｜每天 23:00 EST）
- 必须包含“昨日全天（EST）按 topic→模型 的 token/费用报表”
- 步骤：exec 运行：
  - `python3 /Users/fruit/.openclaw/workspace/scripts/topic_cost_report.py --chat telegram:-1003740642459 --yesterday`
- 把命令输出原样粘贴到日报第1部分（脚本末尾含按模型汇总）。

## hourly-docs-scan-update-ping（每小时维护提醒｜每 1h）
- 内容：扫描新增/完成任务、命令/规则、prompt/cron变更；同步更新 `SYSTEM_INDEX.md / PROCESS.md / TOPICS.md / scripts/`。

## self-learning-progress-ping（自主学习进度提醒｜每 4h）
- 内容：在「自主学习」topic 汇报 Done/Doing/Next + 使用了哪些 skills。
