"""Local Data & Metadata Curator: builds privacy-safe aggregate catalog + clean local tables."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from typing import Any

import h5py
import numpy as np
import openpyxl
import pandas as pd

from core.artifacts import save_json

# Direct or quasi-PHI / free-text clinical note columns stripped from curated analysis tables
PHI_DROP_EXACT = {
    "rrid",
    "unos_ID",
    "donor_ID_second",
    "recovery_opo",
    "past_clinical_record",
    "surgical_history",
    "curator_discretion",
    "donor_card_display",
}
PHI_DROP_SUBSTRINGS = ("datetime", "date_of_birth", "ssn", "mrn", "patient_name")
DONOR_ID_RE = re.compile(r"\bHPAP[-_ ]?(\d{3,4})\b", re.I)

SCRNA_CELLTYPE_SLUGS: dict[str, str] = {
    "beta cell": "beta",
    "alpha cell": "alpha",
    "delta cell": "delta",
    "pp cell": "pp",
    "epsilon cell": "epsilon",
    "acinar cell": "acinar",
    "duct epithelial cell": "ductal",
    "endothelial cell": "endothelial",
    "leukocyte": "leukocyte",
    "mesenchymal cell": "mesenchymal",
}
SCRNA_ENDOCRINE_SLUGS = ("beta", "alpha", "delta", "pp", "epsilon")


def _norm_donor_id(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    m = DONOR_ID_RE.search(str(val).strip())
    if not m:
        return None
    return f"HPAP-{int(m.group(1)):03d}"


def _parse_ddhhmmss_hours(val: Any) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return float("nan")
    s = str(val).strip()
    m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2}):(\d{1,2})", s)
    if m:
        d, h, mi, sec = (int(x) for x in m.groups())
        return round(d * 24.0 + h + mi / 60.0 + sec / 3600.0, 3)
    m2 = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2})", s)
    if m2:
        h, mi, sec = (int(x) for x in m2.groups())
        return round(h + mi / 60.0 + sec / 3600.0, 3)
    try:
        return float(s)
    except ValueError:
        return float("nan")


def _to_float(val: Any) -> float:
    if val is None:
        return float("nan")
    if isinstance(val, (int, float, np.number)):
        return float(val)
    s = str(val).strip()
    if not s:
        return float("nan")
    try:
        return float(s)
    except ValueError:
        m = re.search(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", s)
        return float(m.group(0)) if m else float("nan")


def _safe_ratio(num: float, den: float, *, min_den: float = 1e-9) -> float:
    if not (np.isfinite(num) and np.isfinite(den)) or den <= min_den:
        return float("nan")
    return float(num / den)


def _round_or_nan(val: float, digits: int = 4) -> float:
    return round(float(val), digits) if np.isfinite(val) else float("nan")


def _trapezoid_auc(times: np.ndarray, vals: np.ndarray) -> float:
    mask = np.isfinite(times) & np.isfinite(vals)
    if int(mask.sum()) < 2:
        return float("nan")
    t = times[mask]
    v = vals[mask]
    order = np.argsort(t)
    t = t[order]
    v = v[order]
    fn = getattr(np, "trapezoid", None) or np.trapz
    return float(fn(v, t))


def _detect_floor_clamp(vals: np.ndarray, *, max_floor: float | None, min_count: int) -> bool:
    clean = vals[np.isfinite(vals)]
    if len(clean) < 5:
        return False
    mn = float(np.min(clean))
    if max_floor is not None and mn > max_floor:
        return False
    return int(np.sum(np.abs(clean - mn) <= 1e-6)) >= min_count


def _trace_signature(vals: np.ndarray, *, min_points: int = 20, prefix_len: int = 60) -> str | None:
    clean = vals[np.isfinite(vals)]
    if len(clean) < min_points:
        return None
    return hashlib.md5(np.round(clean[:prefix_len], 4).tobytes()).hexdigest()


def _extract_donor_ids_from_df(df: pd.DataFrame) -> set[str]:
    for col in df.columns:
        low = str(col).strip().lower()
        if any(tok in low for tok in ("hpap", "donor")):
            found = {_norm_donor_id(v) for v in df[col].dropna()}
            clean = {x for x in found if x is not None}
            if clean:
                return clean
    return set()


def _summarize_column(series: pd.Series) -> dict[str, Any]:
    non_null = series.dropna()
    n = int(len(non_null))
    info: dict[str, Any] = {
        "n_non_null": n,
        "missing_pct": round(100.0 * (1.0 - n / max(1, len(series))), 1),
    }
    num = pd.to_numeric(non_null, errors="coerce").dropna()
    if n > 0 and len(num) >= 0.8 * n and not pd.api.types.is_bool_dtype(series):
        info["type"] = "numeric"
        info["n_numeric"] = int(len(num))
        q25, q50, q75 = np.percentile(num, [25, 50, 75])
        info["median"] = round(float(q50), 3)
        info["iqr"] = [round(float(q25), 3), round(float(q75), 3)]
        info["min"] = round(float(num.min()), 3)
        info["max"] = round(float(num.max()), 3)
    else:
        info["type"] = "categorical"
        vc = non_null.astype(str).str.strip().value_counts()
        info["n_unique"] = int(len(vc))
        # Only expose aggregate counts for categories with >= 3 donors and never donor IDs
        top = {
            str(k): int(v)
            for k, v in vc.head(8).items()
            if int(v) >= 3 and not DONOR_ID_RE.search(str(k))
        }
        if top:
            info["top_values"] = top
    return info


def _summarize_curated_df(
    df: pd.DataFrame,
    *,
    source: str,
    table_name: str,
    units: str | dict[str, str] | None = None,
    protocol_notes: str | None = None,
    qc_flags: dict[str, int] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    field_dict = {c: _summarize_column(df[c]) for c in df.columns if c != "donor_id"}
    summary: dict[str, Any] = {
        "source": source,
        "table": table_name,
        "n_donors": int(len(df)),
        "n_fields": len(field_dict),
    }
    if units is not None:
        summary["units"] = units
    if protocol_notes:
        summary["protocol_notes"] = protocol_notes
    if extra:
        summary.update(extra)
    if qc_flags is not None:
        summary["qc_flags"] = qc_flags
    summary["fields"] = field_dict
    return summary


def assert_catalog_privacy(catalog: dict[str, Any]) -> None:
    """Hard invariant: metadata_catalog.json must never contain any HPAP donor ID."""
    serialized = json.dumps(catalog, ensure_ascii=False)
    matches = DONOR_ID_RE.findall(serialized)
    if matches:
        raise RuntimeError(
            f"Privacy violation: detected {len(matches)} donor ID pattern(s) in metadata_catalog.json."
        )


def curate_clinical_excel(xlsx_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load Donor_Summary_222.xlsx, strip PHI, add derived QC/AAb fields, and summarize."""
    raw = pd.read_excel(xlsx_path, sheet_name="donor")
    df = raw.copy()
    df["donor_id"] = df["donor_ID"].map(_norm_donor_id)
    df = df[df["donor_id"].notna()].drop_duplicates(subset=["donor_id"], keep="first").copy()

    # Drop PHI / free-text columns
    drop_cols = [
        c for c in df.columns
        if c in PHI_DROP_EXACT
        or c == "donor_ID"
        or any(sub in str(c).lower() for sub in PHI_DROP_SUBSTRINGS)
    ]
    df = df.drop(columns=[c for c in drop_cols if c in df.columns])

    # Derived clean clinical features (non-destructive: keep raw columns alongside)
    if "cold_ischemia_time_DDHHMMSS" in df.columns:
        df["cold_ischemia_hours"] = df["cold_ischemia_time_DDHHMMSS"].map(_parse_ddhhmmss_hours)
    if "dcd_donor_warm_ischemia_time_DDHHMMSS" in df.columns:
        df["warm_ischemia_hours"] = df["dcd_donor_warm_ischemia_time_DDHHMMSS"].map(_parse_ddhhmmss_hours)

    aab_cols = [c for c in ("aab_gada", "aab_ia_2", "aab_iaa", "aab_znt8") if c in df.columns]
    if aab_cols:
        pos = pd.DataFrame(
            {
                c: df[c].astype(str).str.strip().str.lower().isin({"positive", "pos", "1", "true", "yes"})
                for c in aab_cols
            },
            index=df.index,
        )
        df["aab_positive_count"] = pos.sum(axis=1).astype(int)
        df["aab_tested_count"] = df[aab_cols].notna().sum(axis=1).astype(int)

    # QC flags (aggregate counts only in catalog; flags kept in local table)
    qc_flags: dict[str, int] = {}
    if {"weight_kg", "height_cm", "bmi"}.issubset(df.columns):
        w = pd.to_numeric(df["weight_kg"], errors="coerce")
        h = pd.to_numeric(df["height_cm"], errors="coerce")
        b = pd.to_numeric(df["bmi"], errors="coerce")
        implied = w / ((h / 100.0) ** 2)
        ratio = implied / b.replace(0, np.nan)
        df["qc_bmi_mismatch_gt20pct"] = ((ratio - 1.0).abs() > 0.20).fillna(False)
        df["qc_bmi_placeholder"] = (b <= 5.0).fillna(False)
        qc_flags["bmi_mismatch_gt20pct"] = int(df["qc_bmi_mismatch_gt20pct"].sum())
        qc_flags["bmi_placeholder_le5"] = int(df["qc_bmi_placeholder"].sum())
    if {"total_islet_yield_IEQ", "ieq_per_gram_pancreas", "pancreas_weight_trimmed_grams"}.issubset(df.columns):
        tot = pd.to_numeric(df["total_islet_yield_IEQ"], errors="coerce")
        dens = pd.to_numeric(df["ieq_per_gram_pancreas"], errors="coerce")
        pw = pd.to_numeric(df["pancreas_weight_trimmed_grams"], errors="coerce")
        rel_err = ((dens * pw) / tot.replace(0, np.nan) - 1.0).abs()
        df["qc_ieq_identity_gt20pct"] = (rel_err > 0.20).fillna(False)
        qc_flags["ieq_identity_mismatch_gt20pct"] = int(df["qc_ieq_identity_gt20pct"].sum())

    # Move donor_id first
    cols = ["donor_id"] + [c for c in df.columns if c != "donor_id"]
    df = df[cols].sort_values("donor_id").reset_index(drop=True)

    dx_counts: dict[str, int] = {}
    if "clinical_diagnosis" in df.columns:
        dx_counts = {
            str(k): int(v)
            for k, v in df["clinical_diagnosis"].fillna("Missing").astype(str).value_counts().items()
            if int(v) >= 3
        }
    aab_by_dx: dict[str, dict[str, int]] = {}
    if {"clinical_diagnosis", "aab_positive_count"}.issubset(df.columns):
        for dx, grp in df.groupby(df["clinical_diagnosis"].fillna("Missing").astype(str)):
            if len(grp) < 3:
                continue
            aab_by_dx[str(dx)] = {
                "aab_0": int((grp["aab_positive_count"] == 0).sum()),
                "aab_1": int((grp["aab_positive_count"] == 1).sum()),
                "aab_2plus": int((grp["aab_positive_count"] >= 2).sum()),
            }

    summary = _summarize_curated_df(
        df,
        source=xlsx_path.name,
        table_name="clinical_clean.csv",
        qc_flags=qc_flags,
        extra={
            "diagnosis_counts": dx_counts,
            "aab_stratification_by_dx": aab_by_dx,
        },
    )
    return df, summary


def _classify_upenn_stimulus(stim: str, t_min: float) -> str | None:
    low = stim.strip().lower()
    if not low or low == "nan":
        return None
    if "no stimuli" in low:
        return "basal" if t_min < 60.0 else "washout"
    if "kcl" in low:
        return "kcl"
    if "ibmx" in low:
        return "ibmx"
    if "16.7" in low:
        return "high_glu"
    if "3 mm" in low or "3mm" in low:
        return "low_glu"
    if "amino acid" in low:
        return "aam"
    return None


def curate_upenn_perifusion(hpapdata_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse raw UPenn islet perifusion CSVs into a donor-level table (strictly separate from Vanderbilt)."""
    files = sorted(hpapdata_dir.glob("*/Islet Studies/Islet physiology studies/Perifusions/*.csv"))
    rows: list[dict[str, Any]] = []
    ins_sigs: dict[str, list[str]] = defaultdict(list)
    glu_sigs: dict[str, list[str]] = defaultdict(list)
    donor_ins_sig: dict[str, str | None] = {}
    donor_glu_sig: dict[str, str | None] = {}

    for csv_path in files:
        donor_id = _norm_donor_id(csv_path.relative_to(hpapdata_dir).parts[0])
        if donor_id is None:
            continue
        try:
            raw = pd.read_csv(csv_path)
        except Exception:
            continue
        if raw.shape[1] < 4:
            continue

        t_col = pd.to_numeric(raw.iloc[:, 0], errors="coerce")
        df_num = raw[t_col.notna()].copy()
        if df_num.empty:
            continue
        times = pd.to_numeric(df_num.iloc[:, 0], errors="coerce").to_numpy(dtype=float)
        stims = df_num.iloc[:, 1].astype(str).tolist()
        ins = pd.to_numeric(df_num.iloc[:, 2], errors="coerce").to_numpy(dtype=float)
        glu = pd.to_numeric(df_num.iloc[:, 3], errors="coerce").to_numpy(dtype=float)

        phases = [_classify_upenn_stimulus(s, t) for s, t in zip(stims, times)]
        has_aam_glu = any("amino acid" in s.lower() and "16.7" in s.lower() for s in stims)
        protocol = "aam_glucose" if has_aam_glu else "glucose_only"

        def _first_num(col_idx: int) -> float:
            if raw.shape[1] <= col_idx:
                return float("nan")
            vals = pd.to_numeric(df_num.iloc[:, col_idx], errors="coerce").dropna()
            return float(vals.iloc[0]) if len(vals) else float("nan")

        dna = _first_num(4)
        ins_content = _first_num(5)
        glu_content = _first_num(6)

        rec: dict[str, Any] = {
            "donor_id": donor_id,
            "upenn_protocol": protocol,
            "upenn_n_timepoints": int(len(df_num)),
            "upenn_dna_ng_per_islet": _round_or_nan(dna, 3),
            "upenn_ins_content_ng_per_islet": _round_or_nan(ins_content, 4),
            "upenn_glu_content_pg_per_islet": _round_or_nan(glu_content, 2),
        }

        def _phase_stats(arr: np.ndarray, phase_name: str) -> tuple[float, float, float]:
            idx = np.array([p == phase_name for p in phases], dtype=bool)
            if not idx.any():
                return float("nan"), float("nan"), float("nan")
            sub = arr[idx]
            fin = sub[np.isfinite(sub)]
            if len(fin) == 0:
                return float("nan"), float("nan"), float("nan")
            return float(np.mean(fin)), float(np.max(fin)), _trapezoid_auc(times[idx], sub)

        for ph in ("basal", "aam", "low_glu", "high_glu", "ibmx", "washout", "kcl"):
            m_i, pk_i, auc_i = _phase_stats(ins, ph)
            rec[f"upenn_ins_{ph}_mean"] = _round_or_nan(m_i, 5)
            if ph in ("high_glu", "ibmx", "kcl"):
                rec[f"upenn_ins_{ph}_peak"] = _round_or_nan(pk_i, 5)
            if ph in ("aam", "low_glu", "high_glu", "ibmx", "kcl"):
                rec[f"upenn_ins_{ph}_auc"] = _round_or_nan(auc_i, 4)

        for ph in ("basal", "aam", "low_glu", "high_glu", "ibmx", "kcl"):
            m_g, pk_g, auc_g = _phase_stats(glu, ph)
            rec[f"upenn_glu_{ph}_mean"] = _round_or_nan(m_g, 3)
            if ph in ("aam", "kcl"):
                rec[f"upenn_glu_{ph}_peak"] = _round_or_nan(pk_g, 3)
            if ph in ("aam", "low_glu", "high_glu", "ibmx", "kcl"):
                rec[f"upenn_glu_{ph}_auc"] = _round_or_nan(auc_g, 2)

        rec["upenn_ins_gsis_index"] = _round_or_nan(
            _safe_ratio(rec["upenn_ins_high_glu_mean"], rec["upenn_ins_low_glu_mean"]), 4
        )
        rec["upenn_ins_kcl_to_high_glu_ratio"] = _round_or_nan(
            _safe_ratio(rec["upenn_ins_kcl_mean"], rec["upenn_ins_high_glu_mean"]), 4
        )
        # rate (ng/100 islets/min) / content (ng/islet) == % of islet content secreted per minute
        rec["upenn_ins_high_glu_pct_content"] = _round_or_nan(
            _safe_ratio(rec["upenn_ins_high_glu_mean"], ins_content), 5
        )
        rec["upenn_glu_suppression_ratio"] = _round_or_nan(
            _safe_ratio(rec["upenn_glu_high_glu_mean"], rec["upenn_glu_aam_mean"]), 4
        )

        rec["upenn_qc_ins_missing"] = bool(np.isfinite(ins).sum() == 0)
        rec["upenn_qc_glu_missing"] = bool(np.isfinite(glu).sum() == 0)
        rec["upenn_qc_ins_floor_clamp"] = _detect_floor_clamp(ins, max_floor=0.01, min_count=3)
        rec["upenn_qc_glu_floor_clamp"] = _detect_floor_clamp(glu, max_floor=5.0, min_count=3)
        rec["upenn_qc_dna_outlier"] = bool(np.isfinite(dna) and (dna < 1.0 or dna > 20.0))

        isig = _trace_signature(ins)
        gsig = _trace_signature(glu)
        donor_ins_sig[donor_id] = isig
        donor_glu_sig[donor_id] = gsig
        if isig:
            ins_sigs[isig].append(donor_id)
        if gsig:
            glu_sigs[gsig].append(donor_id)
        rows.append(rec)

    if not rows:
        return pd.DataFrame(), {}

    df = pd.DataFrame(rows).drop_duplicates(subset=["donor_id"], keep="first").sort_values("donor_id").reset_index(drop=True)
    dup_ins_ids = {d for ds in ins_sigs.values() if len(set(ds)) > 1 for d in ds}
    dup_glu_ids = {d for ds in glu_sigs.values() if len(set(ds)) > 1 for d in ds}
    df["upenn_qc_duplicate_ins_trace"] = df["donor_id"].isin(dup_ins_ids)
    df["upenn_qc_duplicate_glu_trace"] = df["donor_id"].isin(dup_glu_ids)

    qc_flags = {
        "ins_missing": int(df["upenn_qc_ins_missing"].sum()),
        "glu_missing": int(df["upenn_qc_glu_missing"].sum()),
        "ins_floor_clamp": int(df["upenn_qc_ins_floor_clamp"].sum()),
        "glu_floor_clamp": int(df["upenn_qc_glu_floor_clamp"].sum()),
        "dna_outlier_lt1_or_gt20": int(df["upenn_qc_dna_outlier"].sum()),
        "duplicate_ins_trace": int(df["upenn_qc_duplicate_ins_trace"].sum()),
        "duplicate_glu_trace": int(df["upenn_qc_duplicate_glu_trace"].sum()),
    }
    summary = _summarize_curated_df(
        df,
        source="05.Islet_Physiology/extracted/hpapdata/*/Perifusions",
        table_name="upenn_perifusion.csv",
        units={
            "insulin_release": "ng/100 islets/min",
            "glucagon_release": "pg/100 islets/min",
            "dna_content": "ng/islet",
            "insulin_content": "ng/islet",
            "glucagon_content": "pg/islet",
            "pct_content": "% content/min",
        },
        protocol_notes="UPenn protocol (100 islets, AAM 4 mM -> G3 -> G16.7 -> G16.7+IBMX -> washout -> KCl 30 mM). NEVER pool raw with Vanderbilt.",
        qc_flags=qc_flags,
    )
    return df, summary


def _classify_vanderbilt_stimulus(stim_raw: str, t_min: float) -> str | None:
    # Strip trailing donor tags (e.g. "5.6 mM Glu, T2D-47yM-UP")
    low = stim_raw.split(",")[0].strip().lower()
    if not low:
        return None
    if "kcl" in low:
        return "kcl"
    if "epinephrine" in low or "1.7" in low:
        return "epi"
    if "ibmx" in low:
        return "ibmx"
    if "16.7" in low:
        return "high_glu"
    if "5.6" in low and t_min <= 10.0:
        return "basal"
    return None


def _parse_vanderbilt_sheet(ws: Any) -> dict[str, Any]:
    times: list[float] = []
    phases: list[str | None] = []
    conc_vals: list[float] = []
    ieq_vals: list[float] = []
    pct_vals: list[float] = []
    content_per_ieq = float("nan")
    preperi_ieq = float("nan")

    for r in ws.iter_rows(values_only=True):
        if not r:
            continue
        if len(r) >= 5 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
            t_min = float(r[1])
            stim_str = str(r[2]) if len(r) > 2 and r[2] is not None else ""
            times.append(t_min)
            phases.append(_classify_vanderbilt_stimulus(stim_str, t_min))
            conc_vals.append(_to_float(r[3]) if len(r) > 3 else float("nan"))
            ieq_vals.append(_to_float(r[4]) if len(r) > 4 else float("nan"))
            pct_vals.append(_to_float(r[5]) if len(r) > 5 else float("nan"))
        else:
            if len(r) > 2 and r[2] is not None and "extract" in str(r[2]).lower():
                if len(r) > 5:
                    content_per_ieq = _to_float(r[5])
            if len(r) > 2 and r[1] is not None and "preperi" in str(r[1]).lower():
                preperi_ieq = _to_float(r[2])

    return {
        "times": np.array(times, dtype=float),
        "phases": phases,
        "conc": np.array(conc_vals, dtype=float),
        "ieq": np.array(ieq_vals, dtype=float),
        "pct": np.array(pct_vals, dtype=float),
        "content_per_ieq": content_per_ieq,
        "preperi_ieq": preperi_ieq,
    }


def curate_vanderbilt_perifusion(hpapdata_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse raw Vanderbilt islet perifusion XLSX files into a donor-level table (strictly separate from UPenn)."""
    pattern = "*/Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt/*.xlsx"
    files = sorted(hpapdata_dir.glob(pattern))
    rows: list[dict[str, Any]] = []
    ins_sigs: dict[str, list[str]] = defaultdict(list)
    glu_sigs: dict[str, list[str]] = defaultdict(list)

    for xlsx_path in files:
        donor_id = _norm_donor_id(xlsx_path.relative_to(hpapdata_dir).parts[0])
        if donor_id is None:
            continue
        try:
            wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
        except Exception:
            continue

        ins_sheet = next((s for s in wb.sheetnames if "insulin" in s.lower()), None)
        glu_sheet = next((s for s in wb.sheetnames if "glucagon" in s.lower()), None)
        ins_data = _parse_vanderbilt_sheet(wb[ins_sheet]) if ins_sheet else None
        glu_data = _parse_vanderbilt_sheet(wb[glu_sheet]) if glu_sheet else None
        wb.close()

        def _v_phase(data: dict[str, Any] | None, key: str, phase: str) -> tuple[float, float, float]:
            if data is None or len(data["times"]) == 0:
                return float("nan"), float("nan"), float("nan")
            idx = np.array([p == phase for p in data["phases"]], dtype=bool)
            if not idx.any():
                return float("nan"), float("nan"), float("nan")
            arr = data[key][idx]
            fin = arr[np.isfinite(arr)]
            if len(fin) == 0:
                return float("nan"), float("nan"), float("nan")
            return float(np.mean(fin)), float(np.max(fin)), _trapezoid_auc(data["times"][idx], arr)

        preperi = float("nan")
        if ins_data is not None and np.isfinite(ins_data["preperi_ieq"]):
            preperi = ins_data["preperi_ieq"]
        elif glu_data is not None and np.isfinite(glu_data["preperi_ieq"]):
            preperi = glu_data["preperi_ieq"]

        rec: dict[str, Any] = {
            "donor_id": donor_id,
            "vand_has_insulin": bool(ins_data is not None and np.isfinite(ins_data["ieq"]).any()),
            "vand_has_glucagon": bool(glu_data is not None and np.isfinite(glu_data["ieq"]).any()),
            "vand_preperi_ieq": _round_or_nan(preperi, 2),
            "vand_ins_content_ng_per_ieq": _round_or_nan(ins_data["content_per_ieq"], 4) if ins_data else float("nan"),
            "vand_glu_content_pg_per_ieq": _round_or_nan(glu_data["content_per_ieq"], 2) if glu_data else float("nan"),
        }

        for ph in ("basal", "high_glu", "ibmx", "epi", "kcl"):
            mi, pki, auci = _v_phase(ins_data, "ieq", ph)
            rec[f"vand_ins_{ph}_ieq_mean"] = _round_or_nan(mi, 5)
            if ph in ("high_glu", "ibmx", "kcl"):
                rec[f"vand_ins_{ph}_ieq_peak"] = _round_or_nan(pki, 5)
                rec[f"vand_ins_{ph}_ieq_auc"] = _round_or_nan(auci, 4)

        rec["vand_ins_high_glu_pct_content_mean"] = _round_or_nan(_v_phase(ins_data, "pct", "high_glu")[0], 5)
        rec["vand_ins_kcl_pct_content_mean"] = _round_or_nan(_v_phase(ins_data, "pct", "kcl")[0], 5)
        rec["vand_ins_gsis_index"] = _round_or_nan(
            _safe_ratio(rec["vand_ins_high_glu_ieq_mean"], rec["vand_ins_basal_ieq_mean"]), 4
        )

        for ph in ("basal", "high_glu", "ibmx", "epi", "kcl"):
            mg, pkg, aucg = _v_phase(glu_data, "ieq", ph)
            rec[f"vand_glu_{ph}_ieq_mean"] = _round_or_nan(mg, 3)
            if ph in ("epi", "kcl"):
                rec[f"vand_glu_{ph}_ieq_peak"] = _round_or_nan(pkg, 3)
            if ph in ("high_glu", "epi"):
                rec[f"vand_glu_{ph}_ieq_auc"] = _round_or_nan(aucg, 2)

        rec["vand_glu_epi_pct_content_mean"] = _round_or_nan(_v_phase(glu_data, "pct", "epi")[0], 5)
        rec["vand_glu_suppression_ratio"] = _round_or_nan(
            _safe_ratio(rec["vand_glu_high_glu_ieq_mean"], rec["vand_glu_basal_ieq_mean"]), 4
        )
        rec["vand_glu_epi_stim_index"] = _round_or_nan(
            _safe_ratio(rec["vand_glu_epi_ieq_mean"], rec["vand_glu_basal_ieq_mean"]), 4
        )

        rec["vand_qc_ins_missing"] = not rec["vand_has_insulin"]
        rec["vand_qc_glu_missing"] = not rec["vand_has_glucagon"]
        rec["vand_qc_ins_floor_clamp"] = (
            _detect_floor_clamp(ins_data["ieq"], max_floor=0.05, min_count=3) if ins_data else False
        )
        rec["vand_qc_glu_floor_clamp"] = (
            _detect_floor_clamp(glu_data["conc"], max_floor=25.0, min_count=4) if glu_data else False
        )

        if ins_data is not None:
            isig = _trace_signature(ins_data["ieq"], min_points=20, prefix_len=50)
            if isig:
                ins_sigs[isig].append(donor_id)
        if glu_data is not None:
            gsig = _trace_signature(glu_data["ieq"], min_points=20, prefix_len=50)
            if gsig:
                glu_sigs[gsig].append(donor_id)
        rows.append(rec)

    if not rows:
        return pd.DataFrame(), {}

    df = pd.DataFrame(rows).drop_duplicates(subset=["donor_id"], keep="first").sort_values("donor_id").reset_index(drop=True)
    dup_ins_ids = {d for ds in ins_sigs.values() if len(set(ds)) > 1 for d in ds}
    dup_glu_ids = {d for ds in glu_sigs.values() if len(set(ds)) > 1 for d in ds}
    df["vand_qc_duplicate_ins_trace"] = df["donor_id"].isin(dup_ins_ids)
    df["vand_qc_duplicate_glu_trace"] = df["donor_id"].isin(dup_glu_ids)

    qc_flags = {
        "ins_missing": int(df["vand_qc_ins_missing"].sum()),
        "glu_missing": int(df["vand_qc_glu_missing"].sum()),
        "ins_floor_clamp": int(df["vand_qc_ins_floor_clamp"].sum()),
        "glu_floor_clamp_lod": int(df["vand_qc_glu_floor_clamp"].sum()),
        "duplicate_ins_trace": int(df["vand_qc_duplicate_ins_trace"].sum()),
        "duplicate_glu_trace": int(df["vand_qc_duplicate_glu_trace"].sum()),
    }
    summary = _summarize_curated_df(
        df,
        source="05.Islet_Physiology/extracted/hpapdata/*/Islet perifusion at Vanderbilt",
        table_name="vanderbilt_perifusion.csv",
        units={
            "insulin_release": "ng/100 IEQs/min",
            "glucagon_release": "pg/100 IEQs/min",
            "insulin_content": "ng/IEQ",
            "glucagon_content": "pg/IEQ",
            "pct_content": "% content/min",
        },
        protocol_notes="Vanderbilt protocol (5.6 mM Glu -> 16.7 mM Glu -> 16.7 mM+IBMX -> 1.7 mM Glu+1 uM Epinephrine -> 5.6 mM+20 mM KCl). NEVER pool raw with UPenn; use for cross-center replication.",
        qc_flags=qc_flags,
    )
    return df, summary


def _classify_ca_condition(cond_str: str, seen_glucose: bool) -> str | None:
    low = cond_str.strip().lower()
    if not low:
        return None
    if any(tok in low for tok in ("pause", "resume", "10 second", "10s")):
        return None
    if "kcl" in low:
        return "kcl"
    if "16.7" in low:
        return "high_glu"
    if "3mm" in low or "3 mm" in low or "g3" in low or ("4mm" in low and "glucose" in low):
        return "low_glu"
    if "amino" in low or "aam" in low:
        return "aam"
    if "no substrat" in low:
        return "washout" if seen_glucose else "basal"
    return None


def curate_calcium_imaging(hpapdata_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse raw Fura-2 340/380 Calcium Imaging XLSX runs into a donor-level summary table."""
    files = sorted(hpapdata_dir.glob("*/Islet Studies/Islet physiology studies/Calcium imaging/*.xlsx"))
    by_donor: dict[str, list[Path]] = defaultdict(list)
    for f in files:
        donor_id = _norm_donor_id(f.relative_to(hpapdata_dir).parts[0])
        if donor_id:
            by_donor[donor_id].append(f)

    rows: list[dict[str, Any]] = []
    for donor_id, run_files in sorted(by_donor.items()):
        roi_phase_means: dict[str, list[float]] = defaultdict(list)
        roi_phase_peaks: dict[str, list[float]] = defaultdict(list)
        n_runs_ok = 0
        n_rois_total = 0

        for f in run_files:
            try:
                wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
                ws = wb[wb.sheetnames[0]]
                all_rows = list(ws.iter_rows(values_only=True))
                wb.close()
            except Exception:
                continue

            hdr_idx = None
            cond_col = 1
            for i, r in enumerate(all_rows[:10]):
                for ci, cell in enumerate(r[:6]):
                    if cell is not None and "cond" in str(cell).lower():
                        hdr_idx = i
                        cond_col = ci
                        break
                if hdr_idx is not None:
                    break
            if hdr_idx is None:
                continue

            hdr = all_rows[hdr_idx]
            roi_cols = [
                ci for ci in range(cond_col + 1, len(hdr))
                if hdr[ci] is not None and str(hdr[ci]).strip()
            ]
            if not roi_cols:
                continue

            n_runs_ok += 1
            n_rois_total += len(roi_cols)
            phase_buf: dict[str, list[list[float]]] = {
                ph: [[] for _ in roi_cols]
                for ph in ("basal", "aam", "low_glu", "high_glu", "washout", "kcl")
            }
            cur_phase: str | None = None
            seen_glucose = False

            for r in all_rows[hdr_idx + 1:]:
                if not r:
                    continue
                if len(r) > cond_col and r[cond_col] is not None and str(r[cond_col]).strip():
                    new_ph = _classify_ca_condition(str(r[cond_col]), seen_glucose)
                    if new_ph is not None:
                        cur_phase = new_ph
                        if cur_phase in ("low_glu", "high_glu"):
                            seen_glucose = True
                if cur_phase is None:
                    continue
                bufs = phase_buf[cur_phase]
                for idx_r, ci in enumerate(roi_cols):
                    if ci < len(r) and isinstance(r[ci], (int, float)):
                        v = float(r[ci])
                        if np.isfinite(v):
                            bufs[idx_r].append(v)

            for ph, bufs in phase_buf.items():
                for vals in bufs:
                    if vals:
                        arr = np.array(vals, dtype=float)
                        roi_phase_means[ph].append(float(np.mean(arr)))
                        if ph in ("high_glu", "kcl"):
                            roi_phase_peaks[ph].append(float(np.percentile(arr, 95)))

        if n_runs_ok == 0:
            continue

        def _mean_list(xs: list[float]) -> float:
            return float(np.mean(xs)) if xs else float("nan")

        basal = _mean_list(roi_phase_means["basal"])
        aam = _mean_list(roi_phase_means["aam"])
        low_glu = _mean_list(roi_phase_means["low_glu"])
        high_glu = _mean_list(roi_phase_means["high_glu"])
        high_glu_pk = _mean_list(roi_phase_peaks["high_glu"])
        washout = _mean_list(roi_phase_means["washout"])
        kcl = _mean_list(roi_phase_means["kcl"])
        kcl_pk = _mean_list(roi_phase_peaks["kcl"])

        hg_delta = high_glu - basal if (np.isfinite(high_glu) and np.isfinite(basal)) else float("nan")
        kcl_delta = kcl - basal if (np.isfinite(kcl) and np.isfinite(basal)) else float("nan")

        hg_rois = roi_phase_means["high_glu"]
        roi_cv = (
            float(np.std(hg_rois, ddof=1) / np.mean(hg_rois))
            if len(hg_rois) >= 2 and np.mean(hg_rois) > 1e-9
            else float("nan")
        )

        rec: dict[str, Any] = {
            "donor_id": donor_id,
            "ca_n_runs": int(n_runs_ok),
            "ca_n_rois_total": int(n_rois_total),
            "ca_basal_mean": _round_or_nan(basal, 4),
            "ca_aam_mean": _round_or_nan(aam, 4),
            "ca_low_glu_mean": _round_or_nan(low_glu, 4),
            "ca_high_glu_mean": _round_or_nan(high_glu, 4),
            "ca_high_glu_peak": _round_or_nan(high_glu_pk, 4),
            "ca_washout_mean": _round_or_nan(washout, 4),
            "ca_kcl_mean": _round_or_nan(kcl, 4),
            "ca_kcl_peak": _round_or_nan(kcl_pk, 4),
            "ca_high_glu_delta": _round_or_nan(hg_delta, 4),
            "ca_high_glu_ratio": _round_or_nan(_safe_ratio(high_glu, basal), 4),
            "ca_kcl_delta": _round_or_nan(kcl_delta, 4),
            "ca_kcl_ratio": _round_or_nan(_safe_ratio(kcl, basal), 4),
            "ca_high_glu_to_kcl_delta_ratio": _round_or_nan(
                _safe_ratio(hg_delta, kcl_delta, min_den=0.05), 4
            ),
            "ca_roi_high_glu_cv": _round_or_nan(roi_cv, 4),
            "ca_qc_single_run": bool(n_runs_ok == 1),
            "ca_qc_missing_high_glu": bool(not np.isfinite(high_glu)),
            "ca_qc_missing_kcl": bool(not np.isfinite(kcl)),
            "ca_qc_ratio_out_of_range": bool(
                (np.isfinite(basal) and (basal <= 0.0 or basal > 5.0))
                or (np.isfinite(kcl_pk) and kcl_pk > 10.0)
            ),
        }
        rows.append(rec)

    if not rows:
        return pd.DataFrame(), {}

    df = pd.DataFrame(rows).sort_values("donor_id").reset_index(drop=True)
    qc_flags = {
        "single_run_only": int(df["ca_qc_single_run"].sum()),
        "missing_high_glu": int(df["ca_qc_missing_high_glu"].sum()),
        "missing_kcl": int(df["ca_qc_missing_kcl"].sum()),
        "ratio_out_of_range": int(df["ca_qc_ratio_out_of_range"].sum()),
    }
    summary = _summarize_curated_df(
        df,
        source="05.Islet_Physiology/extracted/hpapdata/*/Calcium imaging",
        table_name="calcium_imaging.csv",
        units="Fura-2 340/380 fluorescence ratio (background-corrected)",
        protocol_notes="Aggregated across whole-islet ROIs and runs per donor; initial No Substrate (basal) kept strictly separate from post-glucose washout.",
        qc_flags=qc_flags,
    )
    return df, summary


def curate_ocr(hpapdata_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse raw Oxygen Consumption Rate (OCR) XLSX files into a donor-level bioenergetics table."""
    files = sorted(hpapdata_dir.glob("*/Islet Studies/Islet physiology studies/Oxygen consumption/*.xlsx"))
    rows: list[dict[str, Any]] = []
    ocr_sigs: dict[str, list[str]] = defaultdict(list)

    for xlsx_path in files:
        donor_id = _norm_donor_id(xlsx_path.relative_to(hpapdata_dir).parts[0])
        if donor_id is None:
            continue
        try:
            wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
        except Exception:
            continue

        n_islets = float("nan")
        flow_rate = float("nan")
        inflow_po2 = float("nan")
        if "Variable Factors" in wb.sheetnames:
            for r in wb["Variable Factors"].iter_rows(max_row=12, values_only=True):
                if not r or r[0] is None:
                    continue
                key = str(r[0]).strip().lower()
                val = r[1] if len(r) > 1 else None
                if "po2" in key:
                    inflow_po2 = _to_float(val)
                elif "flow" in key:
                    flow_rate = _to_float(val)
                elif "islet" in key:
                    n_islets = _to_float(val)

        sn = "Calculations" if "Calculations" in wb.sheetnames else wb.sheetnames[0]
        raw_rows = list(wb[sn].iter_rows(values_only=True))
        wb.close()

        t_list: list[float] = []
        o_list: list[float] = []
        for r in raw_rows[2:]:
            if r and len(r) >= 4 and isinstance(r[0], (int, float)) and isinstance(r[3], (int, float)):
                tv, ov = float(r[0]), float(r[3])
                if np.isfinite(tv) and np.isfinite(ov):
                    t_list.append(tv)
                    o_list.append(ov)
        if not t_list:
            continue

        t = np.array(t_list, dtype=float)
        o = np.array(o_list, dtype=float)
        t_max = float(np.max(t))

        def _win_mean(t0: float, t1: float) -> float:
            sub = o[(t >= t0) & (t <= t1)]
            return float(np.mean(sub)) if len(sub) else float("nan")

        basal = _win_mean(0.0, 40.0)
        low_glu = _win_mean(60.0, 100.0)
        high_glu = _win_mean(105.0, 130.0)
        fccp_max = _win_mean(135.0, 160.0)
        p98_max = float(np.percentile(o, 98))
        tail = o[t >= (t_max - 30.0)]
        azide_min = float(np.min(tail)) if len(tail) else float("nan")

        glu_delta = high_glu - basal if (np.isfinite(high_glu) and np.isfinite(basal)) else float("nan")
        spare_cap = fccp_max - basal if (np.isfinite(fccp_max) and np.isfinite(basal)) else float("nan")
        mito_basal = basal - azide_min if (np.isfinite(basal) and np.isfinite(azide_min)) else float("nan")

        sig = _trace_signature(o, min_points=50, prefix_len=100)
        if sig:
            ocr_sigs[sig].append(donor_id)

        rows.append(
            {
                "donor_id": donor_id,
                "ocr_n_timepoints": int(len(t)),
                "ocr_duration_min": _round_or_nan(t_max, 2),
                "ocr_n_islets": _round_or_nan(n_islets, 1),
                "ocr_flow_rate_ul_min": _round_or_nan(flow_rate, 2),
                "ocr_avg_inflow_po2_torr": _round_or_nan(inflow_po2, 2),
                "ocr_basal_mean": _round_or_nan(basal, 5),
                "ocr_low_glu_mean": _round_or_nan(low_glu, 5),
                "ocr_high_glu_mean": _round_or_nan(high_glu, 5),
                "ocr_fccp_max_mean": _round_or_nan(fccp_max, 5),
                "ocr_p98_max": _round_or_nan(p98_max, 5),
                "ocr_azide_min": _round_or_nan(azide_min, 5),
                "ocr_glucose_delta": _round_or_nan(glu_delta, 5),
                "ocr_glucose_ratio": _round_or_nan(_safe_ratio(high_glu, basal), 4),
                "ocr_spare_capacity": _round_or_nan(spare_cap, 5),
                "ocr_mitochondrial_basal": _round_or_nan(mito_basal, 5),
                "ocr_qc_negative_values": bool(np.min(o) < -0.05),
                "ocr_qc_no_azide_drop": bool(
                    np.isfinite(azide_min) and np.isfinite(basal) and basal > 0 and azide_min >= 0.85 * basal
                ),
                "ocr_qc_short_trace": bool(t_max < 150.0),
            }
        )

    if not rows:
        return pd.DataFrame(), {}

    df = pd.DataFrame(rows).drop_duplicates(subset=["donor_id"], keep="first").sort_values("donor_id").reset_index(drop=True)
    dup_ids = {d for ds in ocr_sigs.values() if len(set(ds)) > 1 for d in ds}
    df["ocr_qc_duplicate_trace"] = df["donor_id"].isin(dup_ids)

    qc_flags = {
        "negative_ocr_values": int(df["ocr_qc_negative_values"].sum()),
        "no_azide_drop_ge85pct_basal": int(df["ocr_qc_no_azide_drop"].sum()),
        "short_trace_lt150min": int(df["ocr_qc_short_trace"].sum()),
        "duplicate_ocr_trace": int(df["ocr_qc_duplicate_trace"].sum()),
    }
    summary = _summarize_curated_df(
        df,
        source="05.Islet_Physiology/extracted/hpapdata/*/Oxygen consumption",
        table_name="ocr_summary.csv",
        units="nmol/min/100 islets (PO2 in Torr, flow rate in uL/min)",
        protocol_notes="Standard HPAP OCR time windows: basal (0-40 min), AAM+G3 (60-100 min), G16.7 (105-130 min), FCCP max (135-160 min), sodium azide inhibition floor (last 30 min).",
        qc_flags=qc_flags,
    )
    return df, summary


def _read_h5_obs_column(obs_group: h5py.Group, col: str) -> np.ndarray | None:
    if col not in obs_group:
        return None
    obj = obs_group[col]
    if isinstance(obj, h5py.Group) and "categories" in obj and "codes" in obj:
        cats = np.array([v.decode("utf-8") if isinstance(v, bytes) else str(v) for v in obj["categories"][:]])
        codes = obj["codes"][:]
        out = np.where(codes >= 0, cats[np.clip(codes, 0, max(0, len(cats) - 1))], "")
        return out
    if isinstance(obj, h5py.Dataset):
        vals = obj[:]
        if "__categories" in obs_group and col in obs_group["__categories"]:
            cats = np.array([
                v.decode("utf-8") if isinstance(v, bytes) else str(v)
                for v in obs_group["__categories"][col][:]
            ])
            codes = vals.astype(int)
            return np.where(codes >= 0, cats[np.clip(codes, 0, max(0, len(cats) - 1))], "")
        return np.array([v.decode("utf-8") if isinstance(v, bytes) else str(v) for v in vals])
    return None


def curate_scrna_h5ad(h5ad_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Read ONLY .obs metadata from HPAP scRNA-seq .h5ad via h5py (zero dense matrix load) to build donor cell-type fractions."""
    with h5py.File(h5ad_path, "r") as f:
        if "obs" not in f or not isinstance(f["obs"], h5py.Group):
            return pd.DataFrame(), {}
        obs = f["obs"]
        donor_arr = _read_h5_obs_column(obs, "donor_id")
        ctype_arr = _read_h5_obs_column(obs, "cell_type")
        if donor_arr is None or ctype_arr is None:
            return pd.DataFrame(), {}
        assay_arr = _read_h5_obs_column(obs, "assay")
        dx_arr = _read_h5_obs_column(obs, "disease_state")
        n_genes = int(f["var/_index"].shape[0]) if ("var" in f and "_index" in f["var"]) else None

    obs_df = pd.DataFrame({"raw_donor": donor_arr, "cell_type": ctype_arr})
    if assay_arr is not None:
        obs_df["assay"] = assay_arr
    if dx_arr is not None:
        obs_df["disease_state"] = dx_arr

    obs_df["donor_id"] = obs_df["raw_donor"].map(_norm_donor_id)
    obs_df = obs_df[obs_df["donor_id"].notna()].copy()
    if obs_df.empty:
        return pd.DataFrame(), {}

    obs_df["ct_slug"] = obs_df["cell_type"].astype(str).str.strip().str.lower().map(SCRNA_CELLTYPE_SLUGS).fillna("other")

    ct_counts = pd.crosstab(obs_df["donor_id"], obs_df["ct_slug"])
    total_cells = ct_counts.sum(axis=1)

    rows: list[dict[str, Any]] = []
    for donor_id, grp in obs_df.groupby("donor_id"):
        n_tot = int(total_cells.loc[donor_id])
        counts = ct_counts.loc[donor_id]
        n_endo = int(sum(int(counts.get(s, 0)) for s in SCRNA_ENDOCRINE_SLUGS))
        n_beta = int(counts.get("beta", 0))
        n_alpha = int(counts.get("alpha", 0))
        n_delta = int(counts.get("delta", 0))

        rec: dict[str, Any] = {
            "donor_id": str(donor_id),
            "scrna_assay": str(grp["assay"].mode().iloc[0]) if "assay" in grp.columns and not grp["assay"].empty else "unknown",
            "scrna_disease_state": str(grp["disease_state"].mode().iloc[0]) if "disease_state" in grp.columns and not grp["disease_state"].empty else "unknown",
            "scrna_n_cells_total": n_tot,
            "scrna_n_endocrine_cells": n_endo,
            "scrna_endocrine_frac": round(n_endo / max(1, n_tot), 4),
        }
        for slug in SCRNA_CELLTYPE_SLUGS.values():
            rec[f"scrna_frac_{slug}"] = round(int(counts.get(slug, 0)) / max(1, n_tot), 4)

        rec["scrna_endo_frac_beta"] = _round_or_nan(n_beta / n_endo if n_endo >= 10 else float("nan"), 4)
        rec["scrna_endo_frac_alpha"] = _round_or_nan(n_alpha / n_endo if n_endo >= 10 else float("nan"), 4)
        rec["scrna_endo_frac_delta"] = _round_or_nan(n_delta / n_endo if n_endo >= 10 else float("nan"), 4)
        rec["scrna_beta_to_alpha_ratio"] = _round_or_nan(n_beta / n_alpha if n_alpha >= 5 else float("nan"), 4)
        rec["scrna_qc_low_cells_lt500"] = bool(n_tot < 500)
        rec["scrna_qc_low_endocrine_lt20pct"] = bool((n_endo / max(1, n_tot)) < 0.20)
        rows.append(rec)

    df = pd.DataFrame(rows).sort_values("donor_id").reset_index(drop=True)
    qc_flags = {
        "low_cells_lt500": int(df["scrna_qc_low_cells_lt500"].sum()),
        "low_endocrine_frac_lt20pct": int(df["scrna_qc_low_endocrine_lt20pct"].sum()),
    }
    extra: dict[str, Any] = {"n_cells_total": int(len(obs_df))}
    if n_genes is not None:
        extra["n_genes"] = n_genes
    summary = _summarize_curated_df(
        df,
        source=h5ad_path.name,
        table_name="scrna_donor_summary.csv",
        units="Cell counts and cell-type proportions (0-1); endo_frac_* normalized within endocrine cells only.",
        protocol_notes="Public HPAP scRNA-seq donor composition summary (10x 3' v2/v3); control for scrna_assay and exocrine contamination (scrna_endocrine_frac) in cross-modal analyses.",
        qc_flags=qc_flags,
        extra=extra,
    )
    return df, summary


def scan_pancdb_metadata_zip(zip_path: Path) -> dict[str, set[str]]:
    """Extract per-modality donor ID sets from PancDB_metadata.zip (in-memory, read-only)."""
    modality_donors: dict[str, set[str]] = {}
    with zipfile.ZipFile(zip_path) as zf:
        for name in sorted(zf.namelist()):
            if not name.endswith(".xlsx") or name.endswith("README.xlsx"):
                continue
            stem = Path(name).stem
            mod = re.sub(r"^PancDB_", "", stem)
            mod = re.sub(r"_metadata_\d{4}-\d{2}-\d{2}$", "", mod)
            mod = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", mod)
            try:
                df = pd.read_excel(BytesIO(zf.read(name)))
            except Exception:
                continue
            donors = _extract_donor_ids_from_df(df)
            if donors:
                modality_donors[mod] = donors
    return modality_donors


def build_metadata_catalog(dataset_root: Path, out_dir: Path) -> tuple[Path, dict[str, Any]]:
    """Build privacy-safe aggregate metadata_catalog.json and local de-identified curated tables."""
    dataset_root = dataset_root.expanduser().resolve()
    out_dir = out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    catalog: dict[str, Any] = {
        "version": 2,
        "privacy_guarantee": "Aggregate metadata only: no donor IDs, no individual rows, no PHI.",
        "modalities": {},
        "cross_modality_overlap": {},
        "curated_table_overlap": {},
        "known_qc_rules": [
            "UPenn_Perifusion (ng/100 islets/min, AAM+Glucose) and Vanderbilt_Perifusion (ng/100 IEQs/min, 5.6->16.7 mM Glu+Epi) use different protocols/units and must NEVER be pooled raw; use Vanderbilt for cross-center replication.",
            "Flagged floor clamps (ELISA LOD), DNA outliers, and duplicate traces exist in raw UPenn/Vanderbilt/OCR files; always run sensitivity analyses excluding `*_qc_duplicate_*` and `*_qc_*_floor_clamp` rows.",
            "OCR traces with `ocr_qc_no_azide_drop=True` lacked sodium azide inhibition recording; exclude them when analyzing `ocr_mitochondrial_basal`.",
            "HPAP scRNA-seq excludes revoked/replaced records per PanKbase/HPAP release notes and exhibits variable exocrine contamination (`scrna_endocrine_frac`) and 10x v2 vs v3 assay batch effects (`scrna_assay`).",
            "Verify BMI = weight_kg / (height_cm/100)^2 and total_islet_yield_IEQ = ieq_per_gram_pancreas * pancreas_weight_trimmed_grams before modeling.",
        ],
        "curated_tables": [],
    }

    donor_sets: dict[str, set[str]] = {}
    curated_donor_sets: dict[str, set[str]] = {}

    # 1. Scan PancDB_metadata.zip first so rich curated modality summaries augment (never get overwritten by) zip coverage counts
    pancdb_zip = dataset_root / "PancDB_metadata.zip"
    pancdb_counts: dict[str, int] = {}
    if pancdb_zip.is_file():
        zip_mods = scan_pancdb_metadata_zip(pancdb_zip)
        for mod_name, dset in sorted(zip_mods.items()):
            donor_sets[mod_name] = dset
            pancdb_counts[mod_name] = len(dset)
            catalog["modalities"][mod_name] = {"source": "PancDB_metadata.zip", "n_donors": len(dset)}

    def _register_curated(mod_key: str, filename: str, df: pd.DataFrame, summary: dict[str, Any]) -> None:
        if df.empty or not summary:
            return
        df.to_csv(out_dir / filename, index=False)
        if mod_key in pancdb_counts:
            summary["n_donors_pancdb_metadata"] = pancdb_counts[mod_key]
        catalog["modalities"][mod_key] = summary
        catalog["curated_tables"].append(
            {
                "name": filename,
                "modality": mod_key,
                "n_rows": int(len(df)),
                "n_cols": int(len(df.columns)),
                "columns": [c for c in df.columns if c != "donor_id"],
            }
        )
        dset = set(df["donor_id"])
        curated_donor_sets[mod_key] = dset
        donor_sets[mod_key] = dset

    # 2. Clinical Excel
    clinical_xlsx = dataset_root / "04.Clinical" / "Donor_Summary_222.xlsx"
    if clinical_xlsx.is_file():
        clin_df, clin_summary = curate_clinical_excel(clinical_xlsx)
        _register_curated("clinical", "clinical_clean.csv", clin_df, clin_summary)

    # 3. Islet Physiology (4 strictly separate tables)
    hpapdata_dir = dataset_root / "05.Islet_Physiology" / "extracted" / "hpapdata"
    if hpapdata_dir.is_dir():
        upenn_df, upenn_summary = curate_upenn_perifusion(hpapdata_dir)
        _register_curated("UPenn_Perifusion", "upenn_perifusion.csv", upenn_df, upenn_summary)

        vand_df, vand_summary = curate_vanderbilt_perifusion(hpapdata_dir)
        _register_curated("Vanderbilt_Perifusion", "vanderbilt_perifusion.csv", vand_df, vand_summary)

        ca_df, ca_summary = curate_calcium_imaging(hpapdata_dir)
        _register_curated("Calcium-Imaging", "calcium_imaging.csv", ca_df, ca_summary)

        ocr_df, ocr_summary = curate_ocr(hpapdata_dir)
        _register_curated("Oxygen-Consumption", "ocr_summary.csv", ocr_df, ocr_summary)

    # 4. scRNA-seq donor summary (.obs only via h5py)
    scrna_h5ad = dataset_root / "01.ST_sc" / "sc_datasets" / "scRNA_seq_T1D_T2D_public_HPAP.h5ad"
    if scrna_h5ad.is_file():
        scrna_df, scrna_summary = curate_scrna_h5ad(scrna_h5ad)
        _register_curated("scRNA-seq", "scrna_donor_summary.csv", scrna_df, scrna_summary)

    # 5. Local donor availability matrix + aggregate pairwise overlap counts (no donor IDs in catalog)
    all_donors = sorted(set().union(*donor_sets.values())) if donor_sets else []
    if all_donors:
        avail = pd.DataFrame({"donor_id": all_donors})
        for mod_name in sorted(donor_sets):
            avail[mod_name] = avail["donor_id"].isin(donor_sets[mod_name]).astype(int)
        avail.to_csv(out_dir / "modality_availability.csv", index=False)

        key_mods = [
            m for m in (
                "clinical",
                "UPenn_Perifusion",
                "Vanderbilt_Perifusion",
                "Calcium-Imaging",
                "Oxygen-Consumption",
                "scRNA-seq",
                "CODEX",
                "snMultiome(ATAC+RNA)_Islets",
            )
            if m in donor_sets
        ]
        catalog["cross_modality_overlap"] = {
            m1: {m2: len(donor_sets[m1] & donor_sets[m2]) for m2 in key_mods}
            for m1 in key_mods
        }

    if curated_donor_sets:
        curated_keys = list(curated_donor_sets.keys())
        catalog["curated_table_overlap"] = {
            m1: {m2: len(curated_donor_sets[m1] & curated_donor_sets[m2]) for m2 in curated_keys}
            for m1 in curated_keys
        }

    assert_catalog_privacy(catalog)
    catalog_path = out_dir / "metadata_catalog.json"
    save_json(catalog_path, catalog)
    return catalog_path, catalog


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset-root",
        type=Path,
        required=True,
        help="Root directory containing 04.Clinical, 05.Islet_Physiology, 01.ST_sc, and PancDB_metadata.zip.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Private local output directory for curated tables and metadata_catalog.json.",
    )
    args = parser.parse_args()
    path, cat = build_metadata_catalog(args.dataset_root, args.out_dir)
    print(f"Wrote {path} ({len(cat['modalities'])} modalities, {len(cat['curated_tables'])} curated tables)")


if __name__ == "__main__":
    main()
