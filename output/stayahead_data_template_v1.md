# StayAhead — Data Template / Data Dictionary（Mock v1）

## 1. 数据集说明（Datasets）
本项目包含 3 份结构一致的数据集：

### 1.1 Training Data（Labeled，用于训练）
- `train_mock_2024-01-01_labeled.xlsx`（snapshot：2024-01-01）
- `train_mock_2024-07-01_labeled.xlsx`（snapshot：2024-07-01）
- 共同特征列一致，并包含 target 列：`leave_in_6m`

### 1.2 Scoring Data（Unlabeled，用于预测/打分）
- `score_mock_2025-07-01_unlabeled.xlsx`（snapshot：2025-07-01）
- 与 training 特征列一致，但不包含 `leave_in_6m`

---

## 2. Observation Unit（每行代表什么）
每一行代表：某个 **employee_id** 在某个 **snapshot_date** 的“员工快照特征”。

- **snapshot_date** 是特征的截取时点（snapshot），不是入职日/离职日。
- training 数据来自不同时间段的快照（2024-01-01 & 2024-07-01），用于提升模型在不同周期/政策/组织状态下的泛化能力。

---

## 3. Target 定义（仅 training 存在）
### 3.1 `leave_in_6m`（binary label）
- **含义**：员工在 `snapshot_date` 后 **6 个月内离开公司** → 1，否则 → 0
- **离职范围**：主动 + 被动都算（voluntary + involuntary 全包含）
- **不算离职（明确排除）**：
  - **内部转岗/内部调动（internal transfer）**：不算
  - **Leave of Absence（LOA/absence）**：不算

**推荐实现规则（写在数据生成/ETL里）**：
- 若在 `(snapshot_date, snapshot_date + 6 months]` 内发生 termination（EoR 结束/离开公司）→ `leave_in_6m=1`
- 否则 `leave_in_6m=0`

---

## 4. Schema（字段清单）
### 4.1 Training（14 columns）
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class, leave_in_6m`

### 4.2 Scoring（13 columns）
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class`

---

## 5. Data Dictionary（变量说明 + Priority）
> Priority：Top（必需）/ Medium（强建议）/ Low（可选或偏展示/合规敏感）

### Top Priority
- **snapshot_date**（datetime）：快照日期（特征截取时点）。用于时间切分、回测、漂移监控、避免泄露。
- **employee_id**（string）：员工唯一 ID（可脱敏/哈希，但必须可 join / 可去重）。
- **employment_status**（string）：员工状态（例：Active）。需定义完整枚举和值域。
- **leave_in_6m**（0/1；training only）：目标变量：6 个月内离职（口径见第 3 节）。

### Medium Priority
- **level**（string）：职级（例：Entry to Mid IC / Senior IC）。
- **base_pay**（float）：基础薪酬（需明确币种、是否 annualized、是否含 bonus/stock）。
- **performance_score**（string）：绩效评级（例：Meets / Below）。建议明确评级全集与排序关系（如有）。
- **tenure_years**（float）：司龄年数。
- **tenure_group**（string）：司龄分桶（例：1-3 years / 10+ years）。需与 tenure_years 一致。
- **work_arrangement**（string）：办公方式（Hybrid/Remote/Onsite）。
- **department**（string）：部门。
- **pay_class**（string）：薪酬类型（Salaried/Hourly）。

### Low Priority（解释/切片/合规敏感）
- **primary_address_city**（string）：城市信息（需明确口径：工作地/居住地/合同地）。
- **manager_name**（string）：经理姓名（PII 风险较高）。建议最终用 `manager_id_hash` 或组织层级替代。

---

## 6. Training Snapshot 强调（必须写在 doc 里）
Training 数据是不同时间段的 snapshot（当前：2024-01-01、2024-07-01）。

**结论：snapshot 越多越好**（建议至少月度/季度），因为：
1. 覆盖季节性与绩效/调薪周期
2. 覆盖政策变化与组织变化导致的分布漂移
3. 提升上线预测的泛化与稳定性
4. 支持时间滚动验证（更接近真实生产）

---

## 7. 最小验收/质量规则（建议）
- `employee_id + snapshot_date` 必须唯一；否则定义去重/聚合规则
- `leave_in_6m ∈ {0,1}` 且只出现在 training
- 类别字段建议有 Unknown 兜底；新类别要可追踪
- 对 PII 字段（employee_id/manager_name）定义脱敏/访问控制
