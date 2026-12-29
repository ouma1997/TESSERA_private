"""Clinical modality agent (reads local clinical snapshot with conflict/QC hygiene)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import ModalAgent, read_snapshot_table

CLINICAL_CONTEXT_COLS = (
    "age_years",
    "male",
    "bmi",
    "cold_ischemia_hours",
    "weighted_purity_pct",
    "islet_viability_percent",
)
CLINICAL_CORE_COLS = ("c_peptide_ng_ml", "hba1c")
CLINICAL_LOG_COLS = ("c_peptide_ng_ml", "hba1c")


class ClinicalAgent(ModalAgent):
    """Handles donor clinical metadata, PDF/Excel conflicts, and AAb staging fields."""

    modality = "clinical"
    model_version = "clinical-v0.1"

    def load(
        self, log_transform: bool = True, exclude_conflicts: bool = True
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        donors = read_snapshot_table("donors", self.db_path)
        donors["male"] = donors["sex"].map({"Male": 1.0, "Female": 0.0})

        if exclude_conflicts:
            conflicts = read_snapshot_table("pdf_excel_conflicts", self.db_path)
            for donor_id, row in conflicts.iterrows():
                if donor_id in donors.index and row["field"] in donors.columns:
                    donors.loc[donor_id, row["field"]] = np.nan
            if "HPAP-192" in donors.index:
                donors = donors.drop(index="HPAP-192")

        donors = donors.sort_index()
        feat_cols = list(CLINICAL_CONTEXT_COLS + CLINICAL_CORE_COLS)
        x = donors[feat_cols].astype(float).copy()
        if log_transform:
            for col in CLINICAL_LOG_COLS:
                pos = x[col] > 0
                x.loc[pos, col] = np.log(x.loc[pos, col])
                x.loc[~pos & x[col].notna(), col] = np.nan
        return x, donors

    def summarize_qc(self) -> dict[str, int | list[str]]:
        donors = read_snapshot_table("donors", self.db_path)
        conflicts = read_snapshot_table("pdf_excel_conflicts", self.db_path)
        cross = read_snapshot_table("cross_source_conflicts", self.db_path)
        return {
            "n_donors_total": int(len(donors)),
            "n_missing_rrid": int(donors["missing_rrid"].sum()) if "missing_rrid" in donors else 0,
            "n_cytof_all_zero": int(donors["cytof_all_zero"].sum())
            if "cytof_all_zero" in donors
            else 0,
            "n_pdf_excel_conflicts": int(len(conflicts)),
            "n_cross_source_conflicts": int(len(cross)),
            "dx_counts": donors["coarse_dx"].value_counts(dropna=False).to_dict(),
        }
