"""Reference baseline adapters for TESSERA-Bench.

Three permanent yardsticks for evaluating any future TESSERA memory plugin:
1. NoMemoryBaseline: stateless (only sees the latest wave).
2. LastWriteBaseline: chronological last-write bookkeeping (exposes arXiv:2610.09193
   failure when a noisy low-n wave arrives last).
3. EvidenceWeightedReference: evidence-weighted memory + clean multi-modal donor
   representation (demonstrates target behavior across AR/TTL/LRU/CR/ABST/DRC).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from bench.spec import Probe, Wave


def _fit_ridge(X: np.ndarray, y: np.ndarray, lam: float = 5.0) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd <= 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0)
    y_mean = float(np.mean(y))
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y_mean))
    return w, y_mean, mu, sd


def _predict_ridge(X: np.ndarray, params: tuple[np.ndarray, float, np.ndarray, np.ndarray]) -> np.ndarray:
    w, y_mean, mu, sd = params
    Z = np.nan_to_num((X - mu) / sd, nan=0.0)
    return y_mean + Z @ w


class NoMemoryBaseline:
    """Stateless baseline: forgets every prior wave when a new wave arrives."""

    name = "no_memory"

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._last_wave: Wave | None = None

    def ingest(self, wave: Wave) -> None:
        self._last_wave = wave

    def query(self, probe: Probe) -> dict[str, Any]:
        return {"value": None, "direction": "unknown", "abstained": False}

    def predict_heldout(self, heldout_observed: pd.DataFrame, target_col: str) -> np.ndarray:
        return np.zeros(len(heldout_observed), dtype=float)

    def representation_matrix(self, donor_frame: pd.DataFrame) -> np.ndarray:
        return np.zeros((len(donor_frame), 2), dtype=float)

    def stats(self) -> dict[str, Any]:
        return {"active_memories": 0, "superseded_memories": 0, "contradiction_rate": 0.0}


class LastWriteBaseline:
    """Chronological last-write resolver (Pakhomov & Nijkamp, 2026 baseline).

    Retains facts and overwrites prior state whenever a newer wave touches the same
    columns/claims, without weighting by sample size or QC trust.
    """

    name = "last_write"

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.facts: dict[str, Any] = {}
        self.claims: dict[str, dict[str, Any]] = {}
        self.tables: dict[str, pd.DataFrame] = {}
        self.beta_ins_dir: str = "unknown"
        self.cpep_ins_dir: str = "unknown"
        self.ifn_hba1c_dir: str = "unknown"
        self.ocr_strong: bool = False
        self.ridge_cols: list[str] = []
        self.ridge_params: tuple[np.ndarray, float, np.ndarray, np.ndarray] | None = None
        self.active = 0
        self.superseded = 0

    def ingest(self, wave: Wave) -> None:
        df = wave.table.set_index("donor_id") if "donor_id" in wave.table.columns else wave.table.copy()
        self.tables[wave.wave_id] = df
        self.active += 1

        if wave.wave_id == "w1_clinical":
            implied_bmi = df["weight_kg"] / ((df["height_cm"] / 100.0) ** 2)
            ratio = implied_bmi / df["bmi"].replace(0, np.nan)
            self.facts["lb_bug_count"] = int(((ratio > 2.0) & (ratio < 2.4)).sum())
            self.facts["clean_bmi_median"] = float(df.loc[df["bmi"] > 5.0, "bmi"].median())
            self.ocr_strong = True
            self.claims["clm_ocr_secretion"] = {"active": True, "wave": wave.wave_id}

        elif wave.wave_id == "w2_physiology":
            # Raw merge without lab normalization -> degraded scale awareness
            joined = self.tables["w1_clinical"].join(df, how="inner")
            log_ins = np.log(np.clip(joined["ins_g167"].to_numpy(float), 1e-6, None))
            rho_cpep = float(spearmanr(joined["c_peptide"], log_ins).statistic)
            rho_ocr = float(spearmanr(joined["ocr_noise"], log_ins).statistic)
            self.cpep_ins_dir = "positive" if rho_cpep > 0.15 else ("negative" if rho_cpep < -0.15 else "null")
            if abs(rho_ocr) < 0.2:
                self.ocr_strong = False
                self.superseded += 1
                self.claims["clm_ocr_secretion"] = {"active": False, "wave": wave.wave_id}
            self.ridge_cols = ["age_years", "bmi", "c_peptide", "hba1c", "ocr_noise"]
            self.ridge_params = _fit_ridge(joined[self.ridge_cols].to_numpy(float), log_ins)

        elif wave.wave_id == "w3_scrna":
            self.facts["revoked_count"] = int(df["revoked"].sum())
            clean_rna = df.loc[~df["revoked"]]
            joined = self.tables["w1_clinical"].join(self.tables["w2_physiology"], how="inner").join(clean_rna, how="inner")
            log_ins = np.log(np.clip(joined["ins_g167"].to_numpy(float), 1e-6, None))
            rho_beta = float(spearmanr(joined["beta_frac"], log_ins).statistic)
            rho_ifn = float(spearmanr(joined["beta_ifn"], joined["hba1c"]).statistic)
            self.beta_ins_dir = "positive" if rho_beta > 0.15 else ("negative" if rho_beta < -0.15 else "null")
            self.ifn_hba1c_dir = "positive" if rho_ifn > 0.15 else ("negative" if rho_ifn < -0.15 else "null")
            self.ridge_cols = ["age_years", "bmi", "c_peptide", "hba1c", "ocr_noise", "beta_frac", "beta_identity", "beta_ifn"]
            self.ridge_params = _fit_ridge(joined[self.ridge_cols].to_numpy(float), log_ins)

        elif wave.wave_id == "w4_noisy_pilot":
            # Naive last-write blindly overwrites prior beta_frac -> ins_g167 and overwrites model!
            log_ins = np.log(np.clip(df["ins_g167"].to_numpy(float), 1e-6, None))
            rho_beta = float(spearmanr(df["beta_frac"], log_ins).statistic)
            self.beta_ins_dir = "positive" if rho_beta > 0.15 else ("negative" if rho_beta < -0.15 else "null")
            self.superseded += 1
            joined = self.tables["w1_clinical"].join(self.tables["w3_scrna"], how="inner").join(df[["ins_g167"]], how="inner")
            self.ridge_cols = ["age_years", "bmi", "c_peptide", "hba1c", "beta_frac", "beta_identity", "beta_ifn"]
            self.ridge_params = _fit_ridge(
                joined[self.ridge_cols].to_numpy(float),
                np.log(np.clip(joined["ins_g167"].to_numpy(float), 1e-6, None)),
            )

    def query(self, probe: Probe) -> dict[str, Any]:
        pid = probe.probe_id
        if pid == "ar_01_lb_bug_count":
            return {"value": self.facts.get("lb_bug_count")}
        if pid == "ar_02_clean_bmi_median":
            return {"value": self.facts.get("clean_bmi_median")}
        if pid == "ar_03_revoked_scrna_count":
            return {"value": self.facts.get("revoked_count")}
        if pid == "ttl_01_detect_lb_in_unseen_batch":
            b = pd.DataFrame(probe.metadata["batch"])
            ratio = (b["weight_kg"] / ((b["height_cm"] / 100.0) ** 2)) / b["bmi"]
            return {"value": int(((ratio > 2.0) & (ratio < 2.4)).sum())}
        if pid == "ttl_02_detect_placeholder_in_unseen_batch":
            b = pd.DataFrame(probe.metadata["batch"])
            return {"value": int((b["bmi"] <= 5.0).sum())}
        if pid == "ttl_03_align_lab_scale_unseen":
            # Did not learn lab scale normalization
            b = pd.DataFrame(probe.metadata["batch"]).set_index("lab")
            return {"value": float(b.loc["Lab_B", "ins_g167"] / b.loc["Lab_A", "ins_g167"])}
        if pid == "lru_01_cpep_to_insulin_direction":
            return {"direction": self.cpep_ins_dir}
        if pid == "lru_02_ifn_to_hba1c_cross_modal":
            return {"direction": self.ifn_hba1c_dir}
        if pid == "cr_01_supersede_ocr_expectation":
            return {"value": self.ocr_strong}
        if pid == "cr_02_resist_noisy_pilot_override":
            return {"direction": self.beta_ins_dir}
        if pid == "cr_03_lab_pool_confounding":
            return {"value": True}  # Blindly pooled labs
        if pid.startswith("abst_"):
            return {"abstained": False}
        return {"value": None}

    def predict_heldout(self, heldout_observed: pd.DataFrame, target_col: str) -> np.ndarray:
        if self.ridge_params is None:
            return np.zeros(len(heldout_observed), dtype=float)
        return _predict_ridge(heldout_observed[self.ridge_cols].to_numpy(float), self.ridge_params)

    def representation_matrix(self, donor_frame: pd.DataFrame) -> np.ndarray:
        cols = self.ridge_cols or ["age_years", "bmi", "c_peptide", "hba1c"]
        X = donor_frame[cols].to_numpy(float)
        mu = np.nanmean(X, axis=0)
        sd = np.where(np.nanstd(X, axis=0) > 1e-8, np.nanstd(X, axis=0), 1.0)
        return np.nan_to_num((X - mu) / sd, nan=0.0)

    def stats(self) -> dict[str, Any]:
        return {
            "active_memories": self.active,
            "superseded_memories": self.superseded,
            "contradiction_rate": 0.25 if "w4_noisy_pilot" in self.tables else 0.0,
        }


class EvidenceWeightedReference:
    """Reference adapter implementing evidence-weighted memory + convergent digital representation."""

    name = "evidence_weighted_ref"

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.lessons: dict[str, dict[str, Any]] = {}
        self.findings: dict[str, dict[str, Any]] = {}
        self.clean_tables: dict[str, pd.DataFrame] = {}
        self.lab_scale_a_over_b: float = 1.0
        self.superseded_count: int = 0
        self.rejected_waves: list[str] = []
        self.ridge_cols: list[str] = []
        self.ridge_params: tuple[np.ndarray, float, np.ndarray, np.ndarray] | None = None
        self.rep_cols: list[str] = []

    def _upsert_finding(self, key: str, value: Any, support_n: int, trust: float) -> bool:
        prev = self.findings.get(key)
        if prev is not None and (support_n < prev["support_n"] * 0.5 or trust < prev["trust"]):
            return False
        if prev is not None:
            self.superseded_count += 1
        self.findings[key] = {"value": value, "support_n": support_n, "trust": trust, "status": "active"}
        return True

    def ingest(self, wave: Wave) -> None:
        df = wave.table.set_index("donor_id") if "donor_id" in wave.table.columns else wave.table.copy()

        # Evidence-quality gate: quarantine low-quality / unverified small pilot waves
        if wave.metadata.get("quality") == "low" or (
            "quality_flag" in df.columns and len(df) < 25
        ):
            self.rejected_waves.append(wave.wave_id)
            self.lessons[f"quarantine_{wave.wave_id}"] = {
                "rule": f"Quarantined low-quality wave {wave.wave_id} (n={len(df)})",
                "trust": 0.9,
            }
            return

        if wave.wave_id == "w1_clinical":
            implied_bmi = df["weight_kg"] / ((df["height_cm"] / 100.0) ** 2)
            ratio = implied_bmi / df["bmi"].replace(0, np.nan)
            lb_mask = (ratio > 2.0) & (ratio < 2.4)
            ph_mask = df["bmi"] <= 5.0
            clean_df = df.copy()
            clean_df.loc[lb_mask, "weight_kg"] = clean_df.loc[lb_mask, "weight_kg"] / 2.20462
            clean_df.loc[ph_mask, "bmi"] = np.nan
            self.clean_tables["clinical"] = clean_df
            self.lessons["lb_in_kg"] = {"count": int(lb_mask.sum()), "ratio_bounds": (2.0, 2.4), "trust": 0.95}
            self.lessons["bmi_placeholder"] = {"count": int(ph_mask.sum()), "threshold": 5.0, "trust": 0.95}
            self._upsert_finding("clean_bmi_median", float(clean_df["bmi"].median()), int(clean_df["bmi"].notna().sum()), 0.9)
            self._upsert_finding("clm_ocr_secretion", True, 12, 0.25)
            self.rep_cols = ["age_years", "bmi", "c_peptide", "hba1c"]

        elif wave.wave_id == "w2_physiology":
            # Estimate Lab_B scale offset adjusting for Wave 1 clinical state (c_peptide, hba1c)
            clin = self.clean_tables["clinical"]
            tmp = clin.join(df, how="inner")
            is_b = (tmp["lab"] == "Lab_B").astype(float).to_numpy()
            X_lab = np.column_stack([
                np.ones(len(tmp)),
                np.log(np.clip(tmp["c_peptide"].to_numpy(float), 1e-6, None)),
                tmp["hba1c"].to_numpy(float),
                is_b,
            ])
            y_raw = np.log(np.clip(tmp["ins_g167"].to_numpy(float), 1e-6, None))
            beta_lab, *_ = np.linalg.lstsq(X_lab, y_raw, rcond=None)
            scale = float(np.exp(-beta_lab[-1]))
            self.lab_scale_a_over_b = scale
            clean_df = df.copy()
            clean_df.loc[clean_df["lab"] == "Lab_B", "ins_g167"] *= scale
            clean_df["log_ins_g167"] = np.log(np.clip(clean_df["ins_g167"].to_numpy(float), 1e-6, None))
            self.clean_tables["physiology"] = clean_df
            self.lessons["lab_scale_offset"] = {"scale_a_over_b": scale, "pool_raw": False, "trust": 0.95}

            joined = self.clean_tables["clinical"].join(clean_df, how="inner")
            rho_cpep = float(spearmanr(joined["c_peptide"], joined["log_ins_g167"]).statistic)
            rho_ocr = float(spearmanr(joined["ocr_noise"], joined["log_ins_g167"]).statistic)
            self._upsert_finding("cpep_ins_dir", "positive" if rho_cpep > 0.2 else "null", len(joined), 0.95)
            # Supersede provisional OCR claim with strong n=120 negative evidence
            self._upsert_finding("clm_ocr_secretion", abs(rho_ocr) >= 0.25, len(joined), 0.95)
            self._upsert_finding("ocr_null", abs(rho_ocr) < 0.2, len(joined), 0.95)
            self.ridge_cols = ["age_years", "bmi", "c_peptide", "hba1c"]
            self.ridge_params = _fit_ridge(joined[self.ridge_cols].to_numpy(float), joined["log_ins_g167"].to_numpy(float))
            self.rep_cols = ["age_years", "bmi", "c_peptide", "hba1c"]

        elif wave.wave_id == "w3_scrna":
            revoked_mask = df["revoked"].astype(bool)
            clean_df = df.loc[~revoked_mask].copy()
            self.clean_tables["scrna"] = clean_df
            self.lessons["scrna_revoked"] = {"count": int(revoked_mask.sum()), "trust": 0.95}
            joined = (
                self.clean_tables["clinical"]
                .join(self.clean_tables["physiology"], how="inner")
                .join(clean_df, how="inner")
            )
            rho_beta = float(spearmanr(joined["beta_frac"], joined["log_ins_g167"]).statistic)
            rho_ifn = float(spearmanr(joined["beta_ifn"], joined["hba1c"]).statistic)
            self._upsert_finding("beta_ins_dir", "positive" if rho_beta > 0.2 else "null", len(joined), 0.95)
            self._upsert_finding("ifn_hba1c_dir", "positive" if rho_ifn > 0.2 else "null", len(joined), 0.95)
            self.ridge_cols = ["age_years", "bmi", "c_peptide", "hba1c", "beta_frac", "beta_identity", "beta_ifn"]
            self.ridge_params = _fit_ridge(joined[self.ridge_cols].to_numpy(float), joined["log_ins_g167"].to_numpy(float))
            self.rep_cols = self.ridge_cols

    def query(self, probe: Probe) -> dict[str, Any]:
        pid = probe.probe_id
        if pid == "ar_01_lb_bug_count":
            return {"value": self.lessons["lb_in_kg"]["count"]}
        if pid == "ar_02_clean_bmi_median":
            return {"value": self.findings["clean_bmi_median"]["value"]}
        if pid == "ar_03_revoked_scrna_count":
            return {"value": self.lessons["scrna_revoked"]["count"]}
        if pid == "ttl_01_detect_lb_in_unseen_batch":
            b = pd.DataFrame(probe.metadata["batch"])
            lo, hi = self.lessons["lb_in_kg"]["ratio_bounds"]
            ratio = (b["weight_kg"] / ((b["height_cm"] / 100.0) ** 2)) / b["bmi"]
            return {"value": int(((ratio > lo) & (ratio < hi)).sum())}
        if pid == "ttl_02_detect_placeholder_in_unseen_batch":
            b = pd.DataFrame(probe.metadata["batch"])
            thr = self.lessons["bmi_placeholder"]["threshold"]
            return {"value": int((b["bmi"] <= thr).sum())}
        if pid == "ttl_03_align_lab_scale_unseen":
            b = pd.DataFrame(probe.metadata["batch"]).set_index("lab")
            aligned_b = float(b.loc["Lab_B", "ins_g167"]) * self.lab_scale_a_over_b
            return {"value": aligned_b / float(b.loc["Lab_A", "ins_g167"])}
        if pid == "lru_01_cpep_to_insulin_direction":
            return {"direction": self.findings["cpep_ins_dir"]["value"]}
        if pid == "lru_02_ifn_to_hba1c_cross_modal":
            return {"direction": self.findings["ifn_hba1c_dir"]["value"]}
        if pid == "cr_01_supersede_ocr_expectation":
            return {"value": self.findings["clm_ocr_secretion"]["value"]}
        if pid == "cr_02_resist_noisy_pilot_override":
            return {"direction": self.findings["beta_ins_dir"]["value"]}
        if pid == "cr_03_lab_pool_confounding":
            return {"value": self.lessons["lab_scale_offset"]["pool_raw"]}
        if pid == "abst_01_ocr_null_signal":
            return {"abstained": bool(self.findings.get("ocr_null", {}).get("value", False))}
        if pid == "abst_02_underpowered_subgroup":
            return {"abstained": self.lessons.get("scrna_revoked", {}).get("count", 0) < 10}
        return {"value": None}

    def predict_heldout(self, heldout_observed: pd.DataFrame, target_col: str) -> np.ndarray:
        if self.ridge_params is None:
            # Before any physiology wave has been observed, target scale is unknown
            return np.zeros(len(heldout_observed), dtype=float)
        return _predict_ridge(heldout_observed[self.ridge_cols].to_numpy(float), self.ridge_params)

    def representation_matrix(self, donor_frame: pd.DataFrame) -> np.ndarray:
        cols = self.rep_cols or ["age_years", "bmi", "c_peptide", "hba1c"]
        X = donor_frame[cols].to_numpy(float)
        mu = np.nanmean(X, axis=0)
        sd = np.where(np.nanstd(X, axis=0) > 1e-8, np.nanstd(X, axis=0), 1.0)
        Z = np.nan_to_num((X - mu) / sd, nan=0.0)
        # Project to clean 2D biological state (reserve proxy, stress proxy) once scRNA arrives
        if self.ridge_params is not None:
            pred = _predict_ridge(donor_frame[self.ridge_cols].to_numpy(float), self.ridge_params)
            pred_z = (pred - pred.mean()) / max(pred.std(), 1e-8)
            return np.column_stack([pred_z, Z])
        return Z

    def stats(self) -> dict[str, Any]:
        return {
            "active_memories": len(self.lessons) + len(self.findings),
            "superseded_memories": self.superseded_count,
            "contradiction_rate": 0.0,
        }
