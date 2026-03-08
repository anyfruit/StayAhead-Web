# StayAhead — Data Template / Data Dictionary (Mock v1)

## 1. Datasets
This project includes three datasets that share the same feature schema.

### 1.1 Training Data (Labeled)
- `train_mock_2024-01-01_labeled.xlsx` (snapshot: 2024-01-01)
- `train_mock_2024-07-01_labeled.xlsx` (snapshot: 2024-07-01)
- Same feature columns, plus a target column: `leave_in_6m`

### 1.2 Scoring Data (Unlabeled)
- `score_mock_2025-07-01_unlabeled.xlsx` (snapshot: 2025-07-01)
- Same feature columns as training, but **without** `leave_in_6m`

---

## 2. Observation Unit (What each row represents)
Each row represents an **employee snapshot**: one `employee_id` observed at one `snapshot_date`, with the corresponding features.

- `snapshot_date` is the feature cut-off date (a point-in-time snapshot), **not** a hire/termination date.
- Training data comes from **multiple snapshot dates** (currently: 2024-01-01 and 2024-07-01) to improve generalization across cycles, policy changes, and distribution shift.

---

## 3. Target Definition (Training only)
### 3.1 `leave_in_6m` (binary label)
- **Meaning**: `1` if the employee leaves the company within **6 months after** `snapshot_date`; otherwise `0`.
- **Includes**: voluntary + involuntary exits.
- **Explicitly excludes**:
  - **Internal transfer** (still employed by the company) → not considered leaving
  - **Leave of Absence (LOA/absence)** → not considered leaving

**Recommended implementation (ETL / label generation rule)**
- If a termination / end-of-employment event occurs in `(snapshot_date, snapshot_date + 6 months]` → `leave_in_6m = 1`
- Else → `leave_in_6m = 0`

---

## 4. Schema (Columns)
### 4.1 Training (14 columns)
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class, leave_in_6m`

### 4.2 Scoring (13 columns)
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class`

---

## 5. Data Dictionary (Field definitions + Priority)
Priority:
- **Top** = required / correctness-critical for training & scoring
- **Medium** = strongly recommended; missingness will hurt performance/interpretability
- **Low** = optional; often for slicing/explainability and may have higher privacy risk

### Top Priority
- **snapshot_date** (datetime): snapshot cut-off date used for time splits, backtesting, drift monitoring, and to prevent leakage.
- **employee_id** (string): unique employee identifier (can be hashed, but must support joins/deduping).
- **employment_status** (string): employment status (e.g., Active). Define the full set of allowed values.
- **leave_in_6m** (0/1; training only): label (see Section 3).

### Medium Priority
- **level** (string): job level (e.g., Entry to Mid IC, Senior IC).
- **base_pay** (float): base pay (define currency, annualization, and whether bonus/stock is included).
- **performance_score** (string): performance rating (e.g., Meets, Below). Define full rating scale and ordering if applicable.
- **tenure_years** (float): tenure in years.
- **tenure_group** (string): tenure bucket (e.g., 1-3 years, 10+ years). Must be consistent with `tenure_years`.
- **work_arrangement** (string): Hybrid/Remote/Onsite.
- **department** (string): department name.
- **pay_class** (string): pay type (Salaried/Hourly).

### Low Priority (optional; may be more privacy-sensitive)
- **primary_address_city** (string): city (define whether this is work location, home address, or contract location).
- **manager_name** (string): manager name (higher privacy risk). Prefer `manager_id_hash` or org hierarchy fields for modeling.

---

## 6. Training snapshots (Important note)
Training data is built from **multiple time snapshots** (currently: 2024-01-01 and 2024-07-01).

**More snapshots are better** (ideally monthly/quarterly) because they:
1. Capture seasonality and compensation/performance cycles
2. Capture policy & org changes that cause distribution shift
3. Improve production generalization and stability
4. Enable time-based validation (closer to real-world deployment)

---

## 7. Minimal data quality checks (Suggested)
- `employee_id + snapshot_date` must be unique (otherwise define dedup/aggregation rules)
- `leave_in_6m ∈ {0,1}` and appears only in training
- Categorical fields should have an `Unknown` fallback; new categories should be tracked
- Define masking/access control for PII fields (employee_id / manager_name)
