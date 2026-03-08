# CCS Value Recall – Summary & Visualization README

> 适用表格：**CCS Value Sheet Automation**（Google Sheet）

## 1) 两个最关键的分母（一定先对齐）
- **Total Survey Participants / All Employees（全体样本）**：所有参与调查的人（含空白回答）。在 `Summary!B3`（例：399）。
- **Respondents / Non-Blank（有效回答者）**：对“values”问题给出非空回答的人。在 `Summary!C3`（例：250）。

所有 rate 必须明确：是 **All Employees** 口径，还是 **Respondents Only** 口径。

---

## 2) Summary 页：每个 rate / number 是什么
### A. Current State（当前状态）
- **Blank Rate / Non-Response Rate** = Blank Responses / Total Survey Participants
- **Avg Values Named (incl blanks / excl blanks)**
  - excl blanks：Total Correct Value Mentions / Respondents
  - incl blanks：Total Correct Value Mentions / Total Survey Participants
- **Values Fluency % (Respondents Only)** = Total Correct Mentions / (Respondents × #Values)
- **Values Fluency % (All Employees / Org Penetration)** = Total Correct Mentions / (Total × #Values)
- **Snark / Cynicism Rate**：同样分 All Employees vs Respondents Only 两种口径

### B. Value-level recall（每个 value 的 recall）
- **Value-Level Recall Rate (Respondents Only)** = (# Respondents naming value) / Respondents
- **Value-Level Recall Rate (All Employees)** = (# Respondents naming value) / Total Survey Participants

### C. Distribution（命中个数分布）
- **% of Non-Blank Respondents** = Count / Respondents
  - 0 values / 1 value / 2 values / 3 values / 4 values

### D. Alignment / Recall quality（对齐质量）
- **Full Alignment**：命中全部官方 values（例：4 个）
- **Partial Alignment**：命中 1–3 个
- **No Alignment**：命中 0 个但非空
- 两个口径：
  - **% of Non-Blank** = Count / Respondents
  - **% of All Respondents** = Count / Total Survey Participants

### E. Engagement Depth（参与深度）
- **Single-Value Rate**（named exactly 1）= (count of 1 value) / Respondents
- **Multi-Value Rate**（named 2+）= (count of 2+ values) / Respondents
- **High Alignment Rate**（named 3+）= (count of 3+ values) / Respondents

> 注：High Alignment Rate 在视觉页也经常以 “3+ values” 的累计曲线展示。

### F. Benchmark & Gap（基准与差值）
- **Benchmark (Fluency)**：通常指 *Values Fluency % (Respondents Only)*（一个整体基准线）
- **Gap vs Benchmark (pp)** = Value Recall Rate (Respondents Only) − Benchmark
  - 单位是 **percentage points（pp）**，不是相对百分比。

---

## 3) Visualization 页：图表在讲什么
> Visualization 页多数图表是用表格区块作数据源（这些区块在页内可见）。

1. **Value Mention Treemap**
   - **Size**：每个 value 的 mention count（或 recall rate 对应的 count）
   - **Color**：vs Benchmark（pp）
   - 用途：一眼看“谁被提最多 + 谁高于/低于整体基准”。

2. **Distribution of Values Named（分布）**
   - 0/1/2/3/4 values 的占比（Respondents Only）。

3. **Value Bubble Chart**
   - X：Gap vs Benchmark (pp)
   - Y：Recall Rate (Respondents Only)
   - Size：mentions（count）

4. **Value Performance Dashboard / Gap Analysis**
   - 表格化展示 Recall、Rank、Gap(pp)。

5. **Response Quality Funnel (All Respondents)**
   - Full / Partial / No Alignment / Blank 四段
   - 分母是 Total Survey Participants。

6. **Cumulative Alignment Curve**
   - “Named at least N values” 的累计比例（Respondents Only）。

7. **Value Penetration (Mentioned vs Not)**
   - 每个 value：Mentioned% vs Not Mentioned%（Respondents Only）。

---

## 4) Word cloud / 自动词频（方案一）
- **Word cloud**：静态图片（不自动随 raw 更新）。
- **自动更新词频数据表（方案一）**：
  - `Visualization!X1`：从 `Token_List!E` 抽取 token_norm → 清洗 → 拆词 → 停用词过滤（动态 spill）
  - `Visualization!P1:R`：对 `X:X` 做 group-by 计数输出 Top N（会随 raw/token 更新自动变化）

---

## 5) 关于“重复/等价”的指标（避免误解）
- **Blank Rate** 与 **Silent Majority Index** 本质等价（同一口径下）。
- **Org Penetration Rate** 与某些“VFI/指数”定义可能等价（取决于是否写成 Response Rate × Fluency）。
- 建议对外只保留 1 个主指标名称，其它作为注释或计算分解。
