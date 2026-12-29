"""Physiology modality agent (UPenn, Vanderbilt, OCR, Ca2+ kept center-separated)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import ModalAgent, read_snapshot_table

PHYS_VIEWS: dict[str, tuple[str, ...]] = {
    "penn": ("ins_g167_mean", "ins_kcl_peak", "gcg_g167_mean"),
    "vandy": ("v_ins_g167_mean", "v_ins_kcl_peak"),
    "calcium": ("ca_g167_ratio", "ca_kcl_ratio"),
    "ocr": ("ocr_mean",),
}
PHYS_LOG_COLS = (
    "ins_g167_mean",
    "ins_kcl_peak",
    "gcg_g167_mean",
    "v_ins_g167_mean",
    "v_ins_kcl_peak",
)


class PhysiologyAgent(ModalAgent):
    """Handles UPenn/Vanderbilt dynamic perifusion, OCR, and Ca2+ with QC quarantine."""

    modality = "physiology"
    model_version = "physiology-v0.1"

    def load(self, log_transform: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
        donors = read_snapshot_table("donors", self.db_path)[["coarse_dx", "sex"]]

        penn = read_snapshot_table("upenn_perifusion", self.db_path)
        vandy_raw = read_snapshot_table("vanderbilt_perifusion", self.db_path)
        vandy_qc_ok = (
            vandy_raw[["unit_bug", "tag_sex_mismatch", "tag_dx_mismatch", "label_glitch"]] == 0
        ).all(axis=1)
        vandy = vandy_raw[vandy_qc_ok].add_prefix("v_")

        ca_raw = read_snapshot_table("calcium_summary", self.db_path)
        ca = ca_raw.query("ca_n_runs_clean > 0 and ca_has_dup_flag == 0")

        ocr_raw = read_snapshot_table("ocr_summary", self.db_path)
        ocr = ocr_raw.query("ocr_has_issue == 0")

        meta = donors.copy()
        for frame, cols in (
            (penn, list(PHYS_VIEWS["penn"])),
            (vandy, list(PHYS_VIEWS["vandy"]) + ["v_floor_clamp_ins"]),
            (ca, list(PHYS_VIEWS["calcium"])),
            (ocr, list(PHYS_VIEWS["ocr"])),
        ):
            meta = meta.join(frame[cols], validate="one_to_one")

        if "HPAP-192" in meta.index:
            meta = meta.drop(index="HPAP-192")
        meta = meta.sort_index()

        feat_cols = [c for cols in PHYS_VIEWS.values() for c in cols]
        x = meta[feat_cols].astype(float).copy()
        if log_transform:
            for col in PHYS_LOG_COLS:
                pos = x[col] > 0
                x.loc[pos, col] = np.log(x.loc[pos, col])
                x.loc[~pos & x[col].notna(), col] = np.nan
        return x, meta

    def summarize_qc(self) -> dict[str, int]:
        vandy = read_snapshot_table("vanderbilt_perifusion", self.db_path)
        ca = read_snapshot_table("calcium_summary", self.db_path)
        ocr = read_snapshot_table("ocr_summary", self.db_path)
        penn = read_snapshot_table("upenn_perifusion", self.db_path)
        return {
            "n_penn": int(len(penn)),
            "n_vandy_total": int(len(vandy)),
            "n_vandy_quarantined": int(
                (vandy[["unit_bug", "tag_sex_mismatch", "tag_dx_mismatch", "label_glitch"]] != 0)
                .any(axis=1)
                .sum()
            ),
            "n_ca_total": int(len(ca)),
            "n_ca_dup_flagged": int(ca["ca_has_dup_flag"].sum()),
            "n_ocr_total": int(len(ocr)),
            "n_ocr_issue": int(ocr["ocr_has_issue"].sum()),
        }
