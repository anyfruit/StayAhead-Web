"""Production-ish pipeline wrapper adapted from the original Streamlit pipeline.

Key changes vs original:
- No matplotlib / PNG chart writing.
- Scoring returns chart-ready aggregates as JSON.
- Still writes artifacts and CSV outputs (per-user isolation handled by storage.py).

Public functions:
- train_and_save(train_dfs, artifact_dir) -> meta dict
- score_and_save(score_df, artifact_dir, score_out_dir) -> (scored_df, action_df, chart_data, debug, paths)
"""

import json
import time
import joblib
import numpy as np
import pandas as pd
from pathlib import Path

from xgboost import XGBClassifier
import xgboost as xgb

from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_recall_curve


TARGET_COL = "leave_in_6m"
ID_COLS = ["employee_id"]

TEST_SIZE = 0.30
RANDOM_STATE = 42

N_ESTIMATORS = 600
LEARNING_RATE = 0.05
MAX_DEPTH = 4

MAX_CAT_LEVELS = 50
MIN_LEVEL_FREQ = 20

ACTION_TOP_N = 50

VALUE_COLS = {
    "base_pay": "base_pay",
    "level": "level",
    "performance_score": "performance_score",
    "tenure_years": "tenure_years",
}

LEVEL_COL_FOR_CHART = "level"
DEPT_COL_FOR_CHART = "department"


def stamp(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def _group_rare_levels(series: pd.Series, max_levels: int, min_freq: int) -> pd.Series:
    s = series.fillna("Unknown").astype(str)
    vc = s.value_counts(dropna=False)

    if vc.shape[0] > max_levels:
        top_levels = vc.head(max_levels).index
        s = s.where(s.isin(top_levels), other="__RARE__")
    else:
        rare_levels = vc[vc < min_freq].index
        if len(rare_levels) > 0:
            s = s.where(~s.isin(rare_levels), other="__RARE__")
    return s


def prepare_X_y(df: pd.DataFrame, target_col: str, id_cols: list):
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found.")

    y = df[target_col].astype(int)
    X_raw = df.drop(columns=id_cols + [target_col], errors="ignore").copy()

    num_cols = X_raw.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = [c for c in X_raw.columns if c not in num_cols]

    for c in num_cols:
        X_raw[c] = pd.to_numeric(X_raw[c], errors="coerce")
        med = X_raw[c].median()
        if pd.isna(med):
            med = 0.0
        X_raw[c] = X_raw[c].fillna(med)

    for c in cat_cols:
        X_raw[c] = _group_rare_levels(X_raw[c], MAX_CAT_LEVELS, MIN_LEVEL_FREQ)

    X = pd.get_dummies(X_raw, drop_first=True)
    return X, y, list(X.columns)


def train_model(X_train, y_train):
    neg, pos = int((y_train == 0).sum()), int((y_train == 1).sum())
    scale_pos_weight = neg / max(pos, 1)

    model = XGBClassifier(
        n_estimators=N_ESTIMATORS,
        learning_rate=LEARNING_RATE,
        max_depth=MAX_DEPTH,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=RANDOM_STATE,
        n_jobs=-1,
        tree_method="hist",
    )
    model.fit(X_train, y_train)
    return model, scale_pos_weight, {"neg": neg, "pos": pos}


def best_threshold_by_f1(y_true, y_prob):
    prec, rec, thr = precision_recall_curve(y_true, y_prob)
    if len(thr) == 0:
        return 0.5
    f1s = 2 * (prec * rec) / (prec + rec + 1e-12)
    best_idx = int(np.nanargmax(f1s[1:]))
    return float(thr[best_idx])


def build_X_for_scoring(score_df: pd.DataFrame, train_cols: list) -> pd.DataFrame:
    X_raw = score_df.drop(columns=ID_COLS + [TARGET_COL], errors="ignore").copy()

    num_cols_s = X_raw.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols_s = [c for c in X_raw.columns if c not in num_cols_s]

    for c in num_cols_s:
        X_raw[c] = pd.to_numeric(X_raw[c], errors="coerce")
        med = X_raw[c].median()
        if pd.isna(med):
            med = 0.0
        X_raw[c] = X_raw[c].fillna(med)

    for c in cat_cols_s:
        X_raw[c] = _group_rare_levels(X_raw[c], MAX_CAT_LEVELS, MIN_LEVEL_FREQ)

    X = pd.get_dummies(X_raw, drop_first=True)
    return X.reindex(columns=train_cols, fill_value=0)


def to_title_label(x: str) -> str:
    s = str(x).strip()
    if not s:
        return s
    if s.isupper():
        return s
    return " ".join([w[:1].upper() + w[1:].lower() if w else w for w in s.split()])


def clean_display_name(name: str):
    s = str(name).strip()
    if s.startswith("Trans "):
        s = s[len("Trans ") :]
    if s.startswith("Trans_"):
        s = s[len("Trans_") :]

    low = s.lower().strip()
    if "snapshot" in low:
        return None

    if low == "primary" or low.startswith("primary ") or low.startswith("primary_") or "primary address" in low:
        return to_title_label("Location")

    if low in {"base", "base_pay", "base pay"}:
        return to_title_label("Base Pay")

    if "manager" in low and "name" in low:
        return to_title_label("Management")

    if "pay class" in low:
        return to_title_label("Pay Class")

    if "primary address city" in low or "primary address state" in low:
        return to_title_label("Location")

    if low.endswith(" city") or low.endswith(" state") or low in {"city", "state"}:
        return to_title_label("Location")

    return to_title_label(s)


def _format_value(val):
    if pd.isna(val):
        return "Unknown"
    if isinstance(val, (int, float, np.integer, np.floating)):
        if abs(val) < 1:
            return f"{val:.3f}"
        if abs(val) >= 1000:
            return f"{val:,.0f}"
        return f"{val:.2f}"
    s = str(val).strip()
    return s if s else "Unknown"


def get_top_drivers_with_direction(model, X_aligned: pd.DataFrame, raw_df: pd.DataFrame, top_n: int = 3):
    booster = model.get_booster()
    dm = xgb.DMatrix(X_aligned, feature_names=X_aligned.columns.tolist())
    contrib = booster.predict(dm, pred_contribs=True)
    contrib = contrib[:, :-1]

    feature_names = X_aligned.columns.tolist()

    base_map = {}
    for j, f in enumerate(feature_names):
        b = f.split("_", 1)[0] if "_" in f else f
        base_map.setdefault(b, []).append(j)

    base_keys = list(base_map.keys())
    idx_lists = [base_map[k] for k in base_keys]
    raw_cols = set(raw_df.columns)

    drivers_name, drivers_reason = [], []

    for i in range(contrib.shape[0]):
        row = contrib[i]
        scores = []
        for k, idxs in zip(base_keys, idx_lists):
            signed_sum = float(row[idxs].sum())
            scores.append((k, signed_sum, abs(signed_sum)))
        scores.sort(key=lambda x: x[2], reverse=True)

        top_names, top_reasons = [], []
        for k, signed_sum, _abs in scores:
            disp = clean_display_name(k)
            if not disp:
                continue

            direction = "↑" if signed_sum > 0 else ("↓" if signed_sum < 0 else "→")
            dir_text = "higher risk" if signed_sum > 0 else ("lower risk" if signed_sum < 0 else "neutral")

            val = None
            if k in raw_cols:
                val = raw_df.iloc[i][k]
            else:
                for c in (f"Trans {k}", f"Trans_{k}"):
                    if c in raw_cols:
                        val = raw_df.iloc[i][c]
                        break

            if val is None:
                pref = f"{k}_"
                dcols = [c for c in X_aligned.columns if c.startswith(pref)]
                if dcols:
                    sub = X_aligned.iloc[i][dcols]
                    best_col = sub.idxmax()
                    if "_" in best_col:
                        val = best_col.split("_", 1)[1]

            val_str = _format_value(val)
            top_names.append(disp)
            top_reasons.append(f"{disp}={val_str} ({direction} {dir_text})")

            if len(top_names) >= top_n:
                break

        drivers_name.append("; ".join(top_names))
        drivers_reason.append("; ".join(top_reasons))

    return drivers_name, drivers_reason


def assign_risk_bands_hml(prob: pd.Series):
    p = pd.to_numeric(prob, errors="coerce").fillna(0).clip(0, 1)
    t_high = float(p.quantile(0.80))
    t_med = float(p.quantile(0.50))

    def band(x):
        if x >= t_high:
            return "High"
        if x >= t_med:
            return "Medium"
        return "Low"

    meta = {
        "high_threshold": t_high,
        "medium_threshold": t_med,
        "rule": "High=top20%, Medium=next30%, Low=bottom50%",
    }
    return p.map(band), meta


def build_level_coefficient_market_aligned(level_series: pd.Series):
    s = level_series.fillna("Unknown").astype(str).str.strip()

    mapping = {
        "Entry": 0.50,
        "Senior IC": 1.00,
        "Manager / Director": 1.50,
        "VP / SVP": 2.00,
        "C-Suite": 2.50,
        "Unknown": 1.00,
        "__RARE__": 1.00,
    }

    def _map_one(x: str) -> str:
        lx = str(x).strip().lower()
        if lx in ["entry", "junior", "associate", "entry to mid ic", "mid ic", "ic1", "ic2", "analyst", "coordinator"]:
            return "Entry"
        if "senior" in lx and ("ic" in lx or "individual" in lx or lx.startswith("ic")):
            return "Senior IC"
        if any(k in lx for k in ["manager", "mgr", "director", "lead", "head of team", "people lead"]):
            return "Manager / Director"
        if any(k in lx for k in ["vp", "svp", "evp", "vice president", "senior vice president"]):
            return "VP / SVP"
        if any(k in lx for k in ["c-suite", "c suite", "ceo", "cfo", "coo", "cto", "chief"]):
            return "C-Suite"
        return "Unknown"

    canon = s.apply(_map_one)
    coef = canon.map(mapping).fillna(1.00).astype(float)
    return coef, {"mapping_used": mapping}


def build_holistic_adjustment(perf_series: pd.Series, tenure_years: pd.Series):
    n = len(perf_series)
    adj = pd.Series(1.0, index=range(n), dtype=float)

    p = perf_series.fillna("Unknown").astype(str).str.strip().str.lower()
    perf_delta = pd.Series(0.0, index=p.index)
    perf_delta[p == "exceeds"] = 0.10
    perf_delta[p == "meets"] = 0.00
    perf_delta[p == "below"] = -0.10

    t = pd.to_numeric(tenure_years, errors="coerce").fillna(0).clip(lower=0)
    tenure_delta = pd.Series(0.0, index=t.index)
    tenure_delta[(t >= 5)] = 0.10
    tenure_delta[(t >= 3) & (t < 5)] = 0.05
    tenure_delta[(t < 1)] = -0.05

    adj = (adj + perf_delta + tenure_delta).clip(0.85, 1.15)
    return adj, {"bounds": {"min": 0.85, "max": 1.15}}


def compute_impact(score_df: pd.DataFrame, value_cols: dict):
    base_pay = pd.to_numeric(score_df.get(value_cols["base_pay"], 0), errors="coerce").fillna(0).clip(lower=0)
    level_coef, _ = build_level_coefficient_market_aligned(score_df.get(value_cols["level"], "Unknown"))
    holistic_adj, _ = build_holistic_adjustment(
        score_df.get(value_cols["performance_score"], "Unknown"),
        score_df.get(value_cols["tenure_years"], 0),
    )
    return base_pay * level_coef * holistic_adj


def train_and_save(train_dfs: list[pd.DataFrame], artifact_dir: Path) -> dict:
    artifact_dir = Path(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    df = pd.concat(train_dfs, ignore_index=True)
    df.columns = df.columns.str.strip()

    if "employment_status" in df.columns:
        df["employment_status"] = df["employment_status"].fillna("").astype(str)
        df = df[df["employment_status"].str.lower() == "active"].copy()

    X, y, train_cols = prepare_X_y(df, TARGET_COL, ID_COLS)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE
    )

    model, spw, bal = train_model(X_train, y_train)
    y_test_prob = model.predict_proba(X_test)[:, 1]
    best_thr = best_threshold_by_f1(y_test, y_test_prob)

    joblib.dump(model, artifact_dir / "xgb_model.joblib")
    (artifact_dir / "train_columns.json").write_text(json.dumps(train_cols, indent=2))
    (artifact_dir / "best_threshold.json").write_text(json.dumps({"best_threshold": best_thr}, indent=2))

    meta = {
        "best_threshold": float(best_thr),
        "n_rows": int(len(df)),
        "n_features": int(X.shape[1]),
        "positive_rate": float(y.mean()),
        "scale_pos_weight": float(spw),
        "class_balance": bal,
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "model_params": {
            "n_estimators": N_ESTIMATORS,
            "learning_rate": LEARNING_RATE,
            "max_depth": MAX_DEPTH,
            "subsample": 0.85,
            "colsample_bytree": 0.85,
        },
    }
    (artifact_dir / "training_meta.json").write_text(json.dumps(meta, indent=2))
    return meta


def _chart_risk_distribution(df: pd.DataFrame):
    order = ["High", "Medium", "Low"]
    counts = df["risk_band"].value_counts().reindex(order).fillna(0).astype(int)
    return {"labels": order, "values": counts.tolist()}


def _chart_driver_word_cloud(score_df: pd.DataFrame, top_n: int = 30):
    """Count frequency of each driver name across all employees."""
    if "top_drivers" not in score_df.columns:
        return []
    from collections import Counter
    counter: Counter = Counter()
    for row in score_df["top_drivers"].dropna():
        for d in str(row).split(";"):
            d = d.strip()
            if d:
                counter[d] += 1
    if not counter:
        return []
    items = counter.most_common(top_n)
    max_v = items[0][1]
    return [{"text": t, "value": v, "weight": round(v / max_v, 3)} for t, v in items]


def _chart_dept_risk_heatmap(score_df: pd.DataFrame):
    """Cross-tab: department × risk band, returns cells for heatmap."""
    if DEPT_COL_FOR_CHART not in score_df.columns or "risk_band" not in score_df.columns:
        return {"departments": [], "bands": [], "cells": []}
    bands = ["High", "Medium", "Low"]
    ct = (
        score_df.groupby([DEPT_COL_FOR_CHART, "risk_band"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=bands, fill_value=0)
    )
    ct = ct[ct.sum(axis=1) > 0]
    ct["_total"] = ct.sum(axis=1)
    ct = ct.sort_values("_total", ascending=False).drop(columns="_total").head(15)
    max_val = int(ct.values.max()) if ct.size > 0 else 1
    cells = []
    for dept in ct.index:
        for band in bands:
            v = int(ct.loc[dept, band])
            cells.append({"dept": str(dept), "band": band, "value": v,
                          "weight": round(v / max_val, 3) if max_val > 0 else 0})
    return {"departments": [str(d) for d in ct.index.tolist()], "bands": bands, "cells": cells, "max": max_val}


def _chart_global_feature_importance(model, trained_cols: list, top_n: int = 15):
    """Global feature importance from the XGBoost model (gain-based)."""
    try:
        booster = model.get_booster()
        scores = booster.get_score(importance_type="gain")
        items = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]
        max_v = items[0][1] if items else 1
        result = []
        for feat, gain in items:
            label = clean_display_name(feat.split("_", 1)[0] if "_" in feat else feat) or feat
            result.append({"feature": label, "raw_feature": feat, "gain": round(gain, 3),
                           "weight": round(gain / max_v, 3)})
        return result
    except Exception:
        return []


def _chart_risk_score_histogram(score_df: pd.DataFrame, bins: int = 10):
    """Histogram of pred_prob_leave_6m (0-1 in equal bins)."""
    if "pred_prob_leave_6m" not in score_df.columns:
        return {"labels": [], "values": []}
    probs = score_df["pred_prob_leave_6m"].dropna().clip(0, 1)
    edges = [i / bins for i in range(bins + 1)]
    labels = [f"{edges[i]:.1f}–{edges[i+1]:.1f}" for i in range(bins)]
    values = [int(((probs >= edges[i]) & (probs < edges[i + 1])).sum()) for i in range(bins)]
    # include right edge in last bin
    values[-1] += int((probs == 1.0).sum())
    return {"labels": labels, "values": values}


def _chart_avg_value_by_group(action_df: pd.DataFrame, group_col: str, top_k: int = 15):
    if group_col not in action_df.columns or action_df.empty:
        return {"labels": [], "values": [], "group_col": group_col}

    g = (
        action_df.groupby(group_col, as_index=False)
        .agg(avg_preserved_value_potential=("preserved_value_potential", "mean"), n_employees=("preserved_value_potential", "size"))
        .sort_values("avg_preserved_value_potential", ascending=False)
        .head(top_k)
    )
    return {
        "group_col": group_col,
        "labels": g[group_col].astype(str).tolist(),
        "values": g["avg_preserved_value_potential"].round(2).tolist(),
        "n": g["n_employees"].astype(int).tolist(),
    }


def score_and_save(score_df: pd.DataFrame, artifact_dir: Path, score_out_dir: Path):
    artifact_dir = Path(artifact_dir)
    score_out_dir = Path(score_out_dir)
    score_out_dir.mkdir(parents=True, exist_ok=True)

    score_df = score_df.copy()
    score_df.columns = score_df.columns.str.strip()

    if "employment_status" in score_df.columns:
        score_df["employment_status"] = score_df["employment_status"].fillna("").astype(str)
        score_df = score_df[score_df["employment_status"].str.lower() == "active"].copy()

    trained_model = joblib.load(artifact_dir / "xgb_model.joblib")
    trained_cols = json.loads((artifact_dir / "train_columns.json").read_text())
    best_thr_loaded = float(json.loads((artifact_dir / "best_threshold.json").read_text()).get("best_threshold", 0.5))

    X_score_aligned = build_X_for_scoring(score_df, trained_cols)

    score_df["pred_prob_leave_6m"] = trained_model.predict_proba(X_score_aligned)[:, 1]
    score_df["pred_leave_flag"] = (score_df["pred_prob_leave_6m"] >= best_thr_loaded).astype(int)

    try:
        d_name, d_reason = get_top_drivers_with_direction(
            model=trained_model, X_aligned=X_score_aligned, raw_df=score_df, top_n=3
        )
        score_df["top_drivers"] = d_name
        score_df["top_drivers_reason"] = d_reason
    except Exception as e:
        stamp(f"Driver extraction skipped: {e}")
        score_df["top_drivers"] = ""
        score_df["top_drivers_reason"] = ""

    score_df["risk_band"], band_meta = assign_risk_bands_hml(score_df["pred_prob_leave_6m"])
    score_df["high_risk_pool_flag"] = (score_df["risk_band"] == "High").astype(int)

    score_df["impact"] = compute_impact(score_df, VALUE_COLS)
    score_df["preserved_value_potential"] = score_df["pred_prob_leave_6m"].clip(0, 1) * score_df["impact"].clip(lower=0)

    pool = score_df[score_df["high_risk_pool_flag"] == 1].copy()
    pool = pool.sort_values("preserved_value_potential", ascending=False).reset_index(drop=True)
    action_df = pool.head(min(int(ACTION_TOP_N), len(pool))).copy()
    action_df["action_rank"] = np.arange(1, len(action_df) + 1)

    scored_path = score_out_dir / "scored_all_with_value_and_riskbands.csv"
    action_path = score_out_dir / "action_list.csv"
    score_df.to_csv(scored_path, index=False)
    action_df.to_csv(action_path, index=False)

    debug = {
        "best_threshold_loaded": best_thr_loaded,
        "risk_band_meta": band_meta,
        "metric_notes": {
            "impact_score": "Directional and comparative indicator; not an accounting replacement cost.",
            "preserved_value_potential": "Directional prioritization signal (risk probability × impact score); not guaranteed savings.",
        },
    }
    (score_out_dir / "value_layer_debug.json").write_text(json.dumps(debug, indent=2))

    chart_data = {
        "risk_distribution":        _chart_risk_distribution(score_df),
        "avg_by_level":             _chart_avg_value_by_group(action_df, LEVEL_COL_FOR_CHART, top_k=20),
        "avg_by_department":        _chart_avg_value_by_group(action_df, DEPT_COL_FOR_CHART, top_k=15),
        # ── new rich charts ──
        "driver_word_cloud":        _chart_driver_word_cloud(score_df),
        "dept_risk_heatmap":        _chart_dept_risk_heatmap(score_df),
        "global_feature_importance": _chart_global_feature_importance(trained_model, trained_cols),
        "risk_score_histogram":     _chart_risk_score_histogram(score_df),
        # overall stats
        "summary": {
            "total_employees": int(len(score_df)),
            "high_risk_count": int((score_df["risk_band"] == "High").sum()),
            "high_risk_pct": round(float((score_df["risk_band"] == "High").mean() * 100), 1),
            "avg_attrition_prob": round(float(score_df["pred_prob_leave_6m"].mean()), 3),
        },
    }

    paths = {
        "scored_csv": str(scored_path),
        "action_csv": str(action_path),
        "debug_json": str(score_out_dir / "value_layer_debug.json"),
    }

    return score_df, action_df, chart_data, debug, paths
