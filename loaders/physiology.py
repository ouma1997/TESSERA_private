"""Read-only islet physiology loader (UPenn, Vanderbilt, Ca2+, OCR kept center-separated)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from config import SNAPSHOT_DB

PHYS_VIEWS: dict[str, tuple[str, ...]] = {
    "penn": ("ins_g167_mean", "ins_kcl_peak", "gcg_g167_mean"),
    "vandy": ("v_ins_g167_mean", "v_ins_kcl_peak"),
    "calcium": ("ca_g167_ratio", "ca_kcl_ratio"),
    "ocr": ("ocr_mean",),
}


def _read_table(table: str, db_path: Path = SNAPSHOT_DB) -> pd.DataFrame:
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn, index_col="donor_id")


def load_physiology_frame(db_path: Path = SNAPSHOT_DB) -> tuple[pd.DataFrame, pd.DataFrame]:
    donors = _read_table("donors", db_path)[["coarse_dx", "sex"]]
    penn = _read_table("upenn_perifusion", db_path)
    vandy_raw = _read_table("vanderbilt_perifusion", db_path)
    vandy_ok = (vandy_raw[["unit_bug", "tag_sex_mismatch", "tag_dx_mismatch", "label_glitch"]] == 0).all(axis=1)
    vandy = vandy_raw[vandy_ok].add_prefix("v_")
    ca = _read_table("calcium_summary", db_path).query("ca_n_runs_clean > 0 and ca_has_dup_flag == 0")
    ocr = _read_table("ocr_summary", db_path).query("ocr_has_issue == 0")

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
    return meta[feat_cols].astype(float).copy(), meta
