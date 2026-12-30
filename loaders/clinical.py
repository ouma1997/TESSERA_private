"""Read-only clinical discovery loader and synthetic fixture."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

from config import SNAPSHOT_DB, SYSTEM_ROOT
from core.harness import sha256_file

CLINICAL_COLS = (
    "age_years",
    "male",
    "bmi",
    "cold_ischemia_hours",
    "weighted_purity_pct",
    "islet_viability_percent",
    "c_peptide_ng_ml",
    "hba1c",
)
PARTITION = SYSTEM_ROOT / "runs" / "m3" / "local" / "partition.json"


def _read_table(table: str, db_path: Path = SNAPSHOT_DB) -> pd.DataFrame:
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn, index_col="donor_id")


def load_clinical_frame(db_path: Path = SNAPSHOT_DB, *, exclude_conflicts: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    donors = _read_table("donors", db_path)
    donors["male"] = donors["sex"].map({"Male": 1.0, "Female": 0.0})
    if exclude_conflicts:
        conflicts = _read_table("pdf_excel_conflicts", db_path)
        for donor_id, row in conflicts.iterrows():
            if donor_id in donors.index and row["field"] in donors.columns:
                donors.loc[donor_id, row["field"]] = np.nan
        if "HPAP-192" in donors.index:
            donors = donors.drop(index="HPAP-192")
    donors = donors.sort_index()
    return donors[list(CLINICAL_COLS)].astype(float).copy(), donors


def discovery_ids() -> list[str]:
    splits = json.loads(PARTITION.read_text(encoding="utf-8"))
    ids = splits["discovery"]
    held = set(splits["validation"] + splits["test"])
    if (
        splits["seed"] != 1228
        or splits["db_sha"] != sha256_file(SNAPSHOT_DB)
        or len(ids) != len(set(ids))
        or held.intersection(ids)
    ):
        raise ValueError("Unverified discovery partition")
    return ids


def synthetic_clinical(seed: int = 1228, n: int = 160) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    factors = rng.normal(size=(n, 3))
    values = factors @ rng.normal(size=(3, len(CLINICAL_COLS))) + rng.normal(size=(n, len(CLINICAL_COLS))) * 0.4
    values[rng.random(values.shape) < 0.08] = np.nan
    return pd.DataFrame(values, columns=CLINICAL_COLS)


def load_dataset(*, real: bool = False) -> tuple[bytes, str]:
    if real:
        frame = load_clinical_frame()[0].loc[discovery_ids()]
        scope = (
            "Clinical discovery set. One row per donor. Original numeric scales, "
            "no disease labels, no longitudinal measurements. Missing values are unknown."
        )
    else:
        frame = synthetic_clinical()
        scope = "Synthetic software fixture. All columns are arbitrary unitless numbers."
    task = (
        scope
        + " Fields: "
        + ", ".join(frame.columns)
        + ". Explore one pattern of variation of your choice. Use visual evidence to decide "
        "what to check numerically. If there is prior work, investigate an unresolved point "
        "or correct a weakness. Report only descriptive exploratory evidence."
    )
    return frame.to_csv(index=False).encode("utf-8"), task
