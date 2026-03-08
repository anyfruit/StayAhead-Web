# StayAhead — Data Template / Data Dictionary (v4, English)

## 1. Data Required (Overview)
This project requires two datasets that share the same **core** feature schema:

### 1.1 Training Data (Labeled)
- Purpose: model training and evaluation.
- Structure: **multiple time snapshots** (recommended: monthly or quarterly snapshots).
- Columns: core shared fields **plus** a target column `leave_in_6m`.

### 1.2 Scoring Data (Unlabeled)
- Purpose: production/batch scoring (prediction).
- Structure: one snapshot per scoring run.
- Columns: the same core shared fields as training **excluding** `leave_in_6m`.

---

## 2. Observation Unit (What each row represents)
Each row represents an **employee snapshot**: one `employee_id` observed at one `snapshot_date`, with the corresponding features.

- `snapshot_date` is the feature cut-off date (a point-in-time snapshot), **not** a hire/termination date.
- Training should include **many snapshot dates** to improve generalization across seasonality, policy changes, and distribution shift.

---

## 3. Schema (Columns)
### 3.1 Core shared fields (required in BOTH training and scoring)
`snapshot_date, employee_id, employment_status, level, base_pay, performance_score, tenure_years, work_arrangement, department, primary_address_city, manager_name, pay_class`

### 3.2 Derived / optional fields
- `tenure_group` (optional): if not provided, it can be derived from `tenure_years`.

### 3.3 Training-only field
- `leave_in_6m` (required in training only)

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

### 5.2 `employee_id` (string)
- Definition: unique employee identifier.
- Notes: can be hashed/pseudonymized, but must support joins and deduping.

### 5.3 `employment_status` (string)
- Definition: employment status at snapshot.

### 5.4 `level` (string)
- Definition: job level at snapshot.

### 5.5 `base_pay` (float)
- Definition: base pay.
- Clarifications to specify: currency; whether annualized; whether bonuses/stock are excluded.

### 5.6 `performance_score` (numeric OR string)
- Definition: performance rating.
- Accepted formats:
  - numeric (preferred if available, e.g., 1–5)
  - string (e.g., Meets/Below) — can be mapped to numeric during preprocessing
- Notes: if a rating scale exists, provide the scale definition.

### 5.7 `tenure_years` (float)
- Definition: tenure in years at snapshot.

### 5.8 `tenure_group` (optional, derived)
- Definition: tenure bucket.
- If not provided, it will be derived from `tenure_years` during feature engineering.

### 5.9 `work_arrangement` (string)
- Definition: work arrangement (e.g., remote/hybrid/onsite).

### 5.10 `department` (string)
- Definition: department name.

### 5.11 `primary_address_city` (string)
- Definition: city.
- Clarification to specify: whether this is work location, home address city, or contract location.

### 5.12 `manager_name` (string)
- Definition: manager name at snapshot.
- Notes (privacy/compliance): may require masking / controlled access; keep the field but define handling rules.

### 5.13 `pay_class` (string)
- Definition: pay type (e.g., salaried/hourly).

### 5.14 `leave_in_6m` (0/1; training only)
- Definition: label described in Section 4.

---

## 6. Snapshot Coverage (Important note)
Training data should be built from **many time snapshots**.

**More snapshots are better** (ideally monthly/quarterly) because they:
1. Capture seasonality and compensation/performance cycles
2. Capture policy & org changes that drive distribution shift
3. Improve production generalization and stability
4. Enable time-based validation (closer to real deployment)
