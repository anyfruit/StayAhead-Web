# StayAhead — Data Template / Data Dictionary (Mock v2, English)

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
- Training data should contain **multiple snapshot dates** (currently: 2024-01-01 and 2024-07-01) to improve generalization across cycles, policy changes, and distribution shift.

---

## 3. Required Fields & Schema
**All fields are required and important**.

- For **Training (Labeled)**: all 14 columns below are required.
- For **Scoring (Unlabeled)**: the same columns are required **except** `leave_in_6m`.

### 3.1 Training schema (14 columns)
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class, leave_in_6m`

### 3.2 Scoring schema (13 columns)
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, tenure_group, work_arrangement, department, primary_address_city, manager_name, pay_class`

**Schema constraint:** the 13 shared fields must match by **name, meaning, and value conventions** between training and scoring.

---

## 4. Target Definition (Training only)
### 4.1 `leave_in_6m` (binary label)
- **Meaning**: `1` if the employee leaves the company within **6 months after** `snapshot_date`; otherwise `0`.
- **Includes**: voluntary + involuntary exits.
- **Explicitly excludes**:
  - **Internal transfer** (still employed by the company) → not considered leaving
  - **Leave of Absence (LOA/absence)** → not considered leaving

**Recommended implementation (ETL / label generation rule)**
- If a termination / end-of-employment event occurs in `(snapshot_date, snapshot_date + 6 months]` → `leave_in_6m = 1`
- Else → `leave_in_6m = 0`

---

## 5. Data Dictionary (Field definitions)
### 5.1 `snapshot_date` (datetime)
- Definition: snapshot cut-off date for feature extraction.
- Notes: used for time splits, backtesting, and drift monitoring.

### 5.2 `employee_id` (string)
- Definition: unique employee identifier.
- Notes: can be hashed/pseudonymized, but must support joins and deduping.

### 5.3 `employment_status` (string)
- Definition: employment status at snapshot.
- Example values (from mock): `Active`.

### 5.4 `level` (string)
- Definition: job level at snapshot.
- Example values (from mock): `Entry to Mid IC`, `Senior IC`.

### 5.5 `base_pay` (float)
- Definition: base pay.
- Required clarifications: currency; whether annualized; whether bonuses/stock are excluded.

### 5.6 `performance_score` (string)
- Definition: performance rating.
- Example values (from mock): `Meets`, `Below`.
- Notes: define full rating scale and ordering if applicable.

### 5.7 `tenure_years` (float)
- Definition: tenure in years at snapshot.

### 5.8 `tenure_group` (string)
- Definition: tenure bucket.
- Example values (from mock): `1-3 years`, `10+ years`.
- Notes: must be consistent with `tenure_years`.

### 5.9 `work_arrangement` (string)
- Definition: work arrangement.
- Example values (from mock): `Hybrid`, `Remote`, `Onsite`.

### 5.10 `department` (string)
- Definition: department name.

### 5.11 `primary_address_city` (string)
- Definition: city.
- Required clarification: whether this is work location, home address city, or contract location.

### 5.12 `manager_name` (string)
- Definition: manager name at snapshot.
- Notes (privacy/compliance): may require masking / controlled access; keep the field but define handling rules.

### 5.13 `pay_class` (string)
- Definition: pay type.
- Example values (from mock): `Salaried`, `Hourly`.

### 5.14 `leave_in_6m` (0/1; training only)
- Definition: label described in Section 4.

---

## 6. Snapshot Coverage (Important note)
Training data is built from **multiple time snapshots** (currently: 2024-01-01 and 2024-07-01).

**More snapshots are better** (ideally monthly/quarterly) because they:
1. Capture seasonality and compensation/performance cycles
2. Capture policy & org changes that drive distribution shift
3. Improve production generalization and stability
4. Enable time-based validation (closer to real deployment)

---

## 7. Minimal data quality checks (Suggested)
- `employee_id + snapshot_date` must be unique (otherwise define dedup/aggregation rules)
- In training, `leave_in_6m ∈ {0,1}`
- Define an explicit strategy for unseen categorical values at scoring time
- Define masking/access control rules for privacy-sensitive fields (e.g., `manager_name`)
