import json
import re
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

import h5py
import numpy as np
import openpyxl
import pandas as pd

from plugins.curator import (
    DONOR_ID_RE,
    assert_catalog_privacy,
    build_metadata_catalog,
)


def _write_clinical_xlsx(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        [
            {
                "donor_ID": "HPAP-001",
                "rrid": "SAMN0001",
                "unos_ID": "UNOS1",
                "past_clinical_record": "Private note HPAP-001",
                "date_of_birth": "1980-01-01",
                "clinical_diagnosis": "Non-diabetic",
                "age_years": 30,
                "weight_kg": 70.0,
                "height_cm": 175.0,
                "bmi": 22.86,
                "hba1c": 5.3,
                "c_peptide_ng_ml": 2.4,
                "aab_gada": "Negative",
                "aab_ia_2": "Negative",
                "aab_iaa": "Negative",
                "aab_znt8": "Negative",
                "cold_ischemia_time_DDHHMMSS": "0:08:30:00",
                "total_islet_yield_IEQ": 200000,
                "ieq_per_gram_pancreas": 2500,
                "pancreas_weight_trimmed_grams": 80.0,
            },
            {
                "donor_ID": "HPAP-002",
                "rrid": "SAMN0002",
                "unos_ID": "UNOS2",
                "past_clinical_record": "Private note HPAP-002",
                "date_of_birth": "1985-05-05",
                "clinical_diagnosis": "Non-diabetic",
                "age_years": 35,
                "weight_kg": 80.0,
                "height_cm": 170.0,
                "bmi": 4.0,  # placeholder BMI -> flags mismatch & placeholder
                "hba1c": 5.5,
                "c_peptide_ng_ml": 1.8,
                "aab_gada": "Positive",
                "aab_ia_2": "Negative",
                "aab_iaa": "Negative",
                "aab_znt8": "Negative",
                "cold_ischemia_time_DDHHMMSS": "0:10:00:00",
                "total_islet_yield_IEQ": 150000,
                "ieq_per_gram_pancreas": 2000,
                "pancreas_weight_trimmed_grams": 75.0,
            },
            {
                "donor_ID": "HPAP-003",
                "rrid": "SAMN0003",
                "unos_ID": "UNOS3",
                "past_clinical_record": "Private note HPAP-003",
                "date_of_birth": "1990-02-02",
                "clinical_diagnosis": "Non-diabetic",
                "age_years": 28,
                "weight_kg": 65.0,
                "height_cm": 168.0,
                "bmi": 23.03,
                "hba1c": 5.1,
                "c_peptide_ng_ml": 2.1,
                "aab_gada": "Positive",
                "aab_ia_2": "Positive",
                "aab_iaa": "Negative",
                "aab_znt8": "Negative",
                "cold_ischemia_time_DDHHMMSS": "0:09:00:00",
                "total_islet_yield_IEQ": 180000,
                "ieq_per_gram_pancreas": 2250,
                "pancreas_weight_trimmed_grams": 80.0,
            },
            {
                "donor_ID": "HPAP-004",
                "rrid": "SAMN0004",
                "unos_ID": "UNOS4",
                "past_clinical_record": "Private note HPAP-004",
                "date_of_birth": "1995-03-03",
                "clinical_diagnosis": "Rare_Dx_Singleton",  # count=1, must NOT appear in catalog
                "age_years": 24,
                "weight_kg": 60.0,
                "height_cm": 165.0,
                "bmi": 22.04,
                "hba1c": 7.8,
                "c_peptide_ng_ml": 0.2,
                "aab_gada": "Positive",
                "aab_ia_2": "Positive",
                "aab_iaa": "Positive",
                "aab_znt8": "Negative",
                "cold_ischemia_time_DDHHMMSS": "0:12:00:00",
                "total_islet_yield_IEQ": 90000,
                "ieq_per_gram_pancreas": 1000,
                "pancreas_weight_trimmed_grams": 90.0,
            },
        ]
    )
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="donor", index=False)


def _write_upenn_csv(
    hpapdata: Path,
    donor: str,
    *,
    ins_scale: float = 1.0,
    glu_floor: bool = False,
    dna: float = 5.0,
    ins_content: float = 20.0,
    unit_row: bool = False,
) -> None:
    p = hpapdata / donor / "Islet Studies" / "Islet physiology studies" / "Perifusions" / f"{donor}_Perifusion_data.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "Time (min)",
        "Stimulus",
        "Insulin Release (ng/100 islets/min)" if not unit_row else "Insulin Release,",
        "Glucagon Release (pg/100 islets/min)" if not unit_row else "Glucagon Release",
        "DNA content (ng/islet)" if not unit_row else "DNA content",
        "Insulin Content  (ng/islet)" if not unit_row else "Insulin Content",
        "Glucagon Content (pg/islet)" if not unit_row else "Glucagon Content",
    ]
    rows = []
    if unit_row:
        rows.append(["", "", "(ng/100 islets/min)", "(pg/100 islets/min)", "(ng/islet)", "(ng/islet)", "(pg/islet)"])
    schedule = [
        (20, 29, "No Stimuli", 0.2, 20.0),
        (30, 50, "Amino acid Mixure, 4 mM", 0.4, 80.0),
        (61, 75, "Amino acid Mixure, 4 mM + Glucose, 3 mM", 0.5, 60.0),
        (81, 95, "Amino acid Mixure, 4 mM + Glucose, 16.7 mM", 2.0, 25.0),
        (101, 115, "Amino acid Mixure, 4 mM + Glucose, 16.7 mM + IBMX, 0.1 mM", 3.5, 40.0),
        (121, 130, "No Stimuli", 0.6, 30.0),
        (141, 155, "KCl, 30 mM", 4.0, 120.0),
    ]
    first = True
    for t0, t1, stim, ins_base, glu_base in schedule:
        for t in range(t0, t1 + 1):
            ins_v = round(ins_base * ins_scale + (0.01 * (t - t0) if ins_scale > 0 else 0.0), 5)
            glu_v = 2.0 if (glu_floor and stim.endswith("16.7 mM")) else round(glu_base, 3)
            rows.append([
                float(t),
                stim,
                ins_v,
                glu_v,
                dna if first else "",
                ins_content if first else "",
                500.0 if first else "",
            ])
            first = False
    pd.DataFrame(rows, columns=header).to_csv(p, index=False)


def _write_vanderbilt_xlsx(hpapdata: Path, donor: str, *, glu_floor: bool = False) -> None:
    p = (
        hpapdata
        / donor
        / "Islet Studies"
        / "Islet physiology studies"
        / "Islets to Vanderbilt"
        / "Islet perifusion at Vanderbilt"
        / f"{donor}_Perifusion-data.xlsx"
    )
    p.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws_g = wb.active
    ws_g.title = "Graphs"
    ws_g.append(["Charts"])

    ws_ins = wb.create_sheet("Insulin Results")
    ws_ins.append(["Fraction", "Time (min)", "Stimulus", "Insulin (ng/mL)", "Insulin (ng/100 IEQs/min)", "Insulin (% content/min)"])
    ws_glu = wb.create_sheet("Glucagon Results")
    ws_glu.append(["Fraction", "Time (min)", "Stimulus", "Glucagon (pg/mL)", "Glucagon (pg/100 IEQs/min)", "Glucagon (% content/min)"])

    blocks = [
        (1, 3, f"5.6 mM Glu, ND-30yM-{donor}", 0.5, 0.25, 0.05, 40.0, 15.0, 0.02),
        (4, 9, "16.7 mM Glu", 3.0, 1.50, 0.30, 20.0 if glu_floor else 22.0, 8.0, 0.01),
        (10, 12, "5.6 mM Glu", 0.6, 0.30, 0.06, 35.0, 14.0, 0.02),
        (13, 15, "16.7 mM Glu + 100 uM IBMX", 5.0, 2.50, 0.50, 45.0, 18.0, 0.03),
        (16, 18, "1.7mM Glu + 1 uM Epinephrine/HCl", 0.3, 0.15, 0.03, 120.0, 50.0, 0.08),
        (19, 21, "5.6 mM Glu + 20 mM KCl", 4.0, 2.00, 0.40, 90.0, 35.0, 0.05),
    ]
    for f0, f1, stim, ic, ii, ip, gc, gi, gp in blocks:
        for frac in range(f0, f1 + 1):
            t_min = frac * 3
            gc_val = gc if (glu_floor and gc <= 20.0) else round(gc + 0.5 * (frac - f0), 2)
            ws_ins.append([frac, t_min, stim if frac == f0 else stim.split(",")[0], ic, ii, ip])
            ws_glu.append([frac, t_min, stim if frac == f0 else stim.split(",")[0], gc_val, gi, gp])

    ws_ins.append([None, None, None, "Insulin ng/mL", "Content (ng)", "Content (ng/IEQ)"])
    ws_ins.append([None, None, f"Islet extract, ND-{donor}", 5000.0, 1000.0, 5.0])
    ws_ins.append([None, "Preperi IEQ", 250.0, None, None, None])

    ws_glu.append([None, None, None, "Glucagon (pg/mL)", "Content (pg)", "Content (pg/IEQ)"])
    ws_glu.append([None, None, f"Islet extract, ND-{donor}", 500000.0, 100000.0, 500.0])
    ws_glu.append([None, "Preperi IEQ", 250.0, None, None, None])
    wb.save(p)


def _write_calcium_xlsx(hpapdata: Path, donor: str, run_num: int, *, shift: float = 0.0) -> None:
    p = (
        hpapdata
        / donor
        / "Islet Studies"
        / "Islet physiology studies"
        / "Calcium imaging"
        / f"{donor}_Calcium-imaging-Whole-islets_Run{run_num}_data.xlsx"
    )
    p.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Islet {run_num}"
    ws.append([None, None, "Background Corrected", "Background Corrected"])
    ws.append([None, None, "340/380", "340/380"])
    ws.append(["Time Stamp", "Condition", "Region 1", "Region 2"])
    # Initial basal No Substrate (~0.8) -> AAM (0.9) -> G3 (1.0) -> G16.7 (1.5) -> Washout No Substrate (1.1) -> KCl (2.0)
    seq = [
        ("No Substrate", 0.80, 0.82),
        (None, 0.81, 0.83),
        ("Pause", 0.80, 0.82),
        ("Amino Acid Mix 4mM (AAM)", 0.90, 0.92),
        ("3mM Glucose + AAM", 1.00, 1.05),
        ("16.7mM Glucose + AAM", 1.50, 1.60),
        ("10 seconds", 1.52, 1.62),
        ("No Substrate", 1.10, 1.12),
        ("KCl, 30mM", 2.00, 2.10),
        (None, 2.05, 2.15),
    ]
    for i, (cond, r1, r2) in enumerate(seq):
        ws.append([f"00:{i:02d}:00", cond, r1 + shift, r2 + shift])
    wb.save(p)


def _write_ocr_xlsx(hpapdata: Path, donor: str, *, scale: float = 1.0, no_azide: bool = False) -> None:
    p = (
        hpapdata
        / donor
        / "Islet Studies"
        / "Islet physiology studies"
        / "Oxygen consumption"
        / f"{donor}_Oxygen-consumption_data.xlsx"
    )
    p.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Calculations"
    ws.append(["Time", "Inflow PO2", "Outflow PO2", "Calculated OCR"])
    ws.append(["(min)", "(Torr)", "(Torr)", "(nmol/min/100 islets)"])
    for t in range(0, 195, 2):
        if t <= 40:
            ocr = 0.20 * scale
        elif t <= 100:
            ocr = 0.25 * scale
        elif t <= 130:
            ocr = 0.32 * scale
        elif t <= 160:
            ocr = 0.45 * scale
        else:
            ocr = (0.19 if no_azide else 0.08) * scale
        ws.append([float(t), 130.0, 105.0, round(ocr, 5)])
    vf = wb.create_sheet("Variable Factors")
    vf.append(["Number of Islets", 1000])
    vf.append(["Flow Rate", "55 uL/min"])
    vf.append(["Average Inflow PO2", 130.5])
    wb.save(p)


def _write_scrna_h5ad(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Build legacy AnnData obs/__categories layout matching HPAP public scRNA h5ad
    donors = ["HPAP001", "HPAP002", "HPAP003"]
    cell_types = ["beta cell", "alpha cell", "delta cell", "acinar cell", "duct epithelial cell"]
    assays = ["10x 3' v2", "10x 3' v3"]
    dstates = ["Control", "AAB"]

    d_codes, ct_codes, a_codes, ds_codes = [], [], [], []
    # HPAP001: 600 cells (300 beta, 150 alpha, 50 delta, 100 acinar) -> high endocrine
    # HPAP002: 400 cells (40 beta, 20 alpha, 10 delta, 250 acinar, 80 ductal) -> low cells & low endocrine QC
    # HPAP003: 700 cells (200 beta, 200 alpha, 50 delta, 150 acinar, 100 ductal)
    spec = [
        (0, 1, 0, [300, 150, 50, 100, 0]),
        (1, 0, 1, [40, 20, 10, 250, 80]),
        (2, 1, 1, [200, 200, 50, 150, 100]),
    ]
    for di, ai, dsi, counts in spec:
        for cti, cnt in enumerate(counts):
            d_codes.extend([di] * cnt)
            ct_codes.extend([cti] * cnt)
            a_codes.extend([ai] * cnt)
            ds_codes.extend([dsi] * cnt)

    with h5py.File(path, "w") as f:
        obs = f.create_group("obs")
        obs.create_dataset("donor_id", data=np.array(d_codes, dtype=np.int8))
        obs.create_dataset("cell_type", data=np.array(ct_codes, dtype=np.int8))
        obs.create_dataset("assay", data=np.array(a_codes, dtype=np.int8))
        obs.create_dataset("disease_state", data=np.array(ds_codes, dtype=np.int8))
        cats = obs.create_group("__categories")
        dt = h5py.string_dtype(encoding="utf-8")
        cats.create_dataset("donor_id", data=np.array(donors, dtype=object), dtype=dt)
        cats.create_dataset("cell_type", data=np.array(cell_types, dtype=object), dtype=dt)
        cats.create_dataset("assay", data=np.array(assays, dtype=object), dtype=dt)
        cats.create_dataset("disease_state", data=np.array(dstates, dtype=object), dtype=dt)
        var = f.create_group("var")
        var.create_dataset("_index", data=np.array(["INS", "GCG", "SST"], dtype=object), dtype=dt)


def _write_pancdb_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, ids in [
            ("PancDB_CODEX_metadata_2024-01-01.xlsx", ["HPAP-001", "HPAP-002", "HPAP-003", "HPAP-004"]),
            ("PancDB_scRNA-seq_metadata_2024-01-01.xlsx", ["HPAP-001", "HPAP-002", "HPAP-003", "HPAP-004"]),
        ]:
            buf = BytesIO()
            pd.DataFrame({"HPAP ID": ids}).to_excel(buf, index=False)
            zf.writestr(name, buf.getvalue())


class CuratorMultiModalTests(unittest.TestCase):
    def test_privacy_assertion_rejects_donor_ids(self) -> None:
        assert_catalog_privacy({"modalities": {"clinical": {"n_donors": 10}}})
        with self.assertRaisesRegex(RuntimeError, "Privacy violation"):
            assert_catalog_privacy({"modalities": {"clinical": {"leak": "HPAP-042"}}})
        with self.assertRaisesRegex(RuntimeError, "Privacy violation"):
            assert_catalog_privacy({"nested": [{"x": "prefix HPAP007 suffix"}]})

    def test_multimodal_curation_separation_qc_and_privacy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "dataset"
            out = root / "curated"

            _write_clinical_xlsx(ds / "04.Clinical" / "Donor_Summary_222.xlsx")
            hpapdata = ds / "05.Islet_Physiology" / "extracted" / "hpapdata"

            # UPenn: HPAP-001 & HPAP-002 have IDENTICAL insulin traces -> duplicate flag; HPAP-003 has glu floor + DNA outlier
            _write_upenn_csv(hpapdata, "HPAP-001", ins_scale=1.0, dna=5.0, unit_row=False)
            _write_upenn_csv(hpapdata, "HPAP-002", ins_scale=1.0, dna=6.0, unit_row=True)
            _write_upenn_csv(hpapdata, "HPAP-003", ins_scale=1.5, glu_floor=True, dna=30.0, unit_row=True)

            # Vanderbilt: strictly separate table; HPAP-001 & HPAP-003 (HPAP-003 has glucagon floor clamp at 20 pg/mL)
            _write_vanderbilt_xlsx(hpapdata, "HPAP-001", glu_floor=False)
            _write_vanderbilt_xlsx(hpapdata, "HPAP-003", glu_floor=True)

            # Calcium: HPAP-001 (2 runs), HPAP-002 (1 run -> single_run flag)
            _write_calcium_xlsx(hpapdata, "HPAP-001", run_num=1, shift=0.0)
            _write_calcium_xlsx(hpapdata, "HPAP-001", run_num=2, shift=0.2)
            _write_calcium_xlsx(hpapdata, "HPAP-002", run_num=1, shift=0.1)

            # OCR: HPAP-001 & HPAP-002 duplicate traces; HPAP-003 no azide drop
            _write_ocr_xlsx(hpapdata, "HPAP-001", scale=1.0, no_azide=False)
            _write_ocr_xlsx(hpapdata, "HPAP-002", scale=1.0, no_azide=False)
            _write_ocr_xlsx(hpapdata, "HPAP-003", scale=1.4, no_azide=True)

            # scRNA-seq h5ad
            _write_scrna_h5ad(ds / "01.ST_sc" / "sc_datasets" / "scRNA_seq_T1D_T2D_public_HPAP.h5ad")

            # PancDB metadata zip
            _write_pancdb_zip(ds / "PancDB_metadata.zip")

            cat_path, cat = build_metadata_catalog(ds, out)
            self.assertTrue(cat_path.is_file())

            # 1. HARD PRIVACY INVARIANT: 0 HPAP donor IDs & 0 PHI strings / rare singletons in catalog JSON
            raw_json = cat_path.read_text(encoding="utf-8")
            self.assertEqual(DONOR_ID_RE.findall(raw_json), [])
            self.assertNotIn("SAMN0001", raw_json)
            self.assertNotIn("UNOS1", raw_json)
            self.assertNotIn("Private note", raw_json)
            self.assertNotIn("Rare_Dx_Singleton", raw_json)

            # 2. All 6 curated CSVs created separately
            expected_tables = {
                "clinical_clean.csv",
                "upenn_perifusion.csv",
                "vanderbilt_perifusion.csv",
                "calcium_imaging.csv",
                "ocr_summary.csv",
                "scrna_donor_summary.csv",
            }
            for fname in expected_tables:
                self.assertTrue((out / fname).is_file(), f"Missing curated CSV: {fname}")
            self.assertEqual({t["name"] for t in cat["curated_tables"]}, expected_tables)

            # 3. Multi-modal field dictionaries present for every curated modality + CODEX preserved from zip
            for mod_key in (
                "clinical",
                "UPenn_Perifusion",
                "Vanderbilt_Perifusion",
                "Calcium-Imaging",
                "Oxygen-Consumption",
                "scRNA-seq",
            ):
                self.assertIn(mod_key, cat["modalities"])
                self.assertIn("fields", cat["modalities"][mod_key])
                self.assertGreater(len(cat["modalities"][mod_key]["fields"]), 8)
                self.assertNotIn("donor_id", cat["modalities"][mod_key]["fields"])
            self.assertIn("CODEX", cat["modalities"])
            self.assertEqual(cat["modalities"]["CODEX"]["n_donors"], 4)

            # 4. Separate UPenn vs Vanderbilt columns (zero collision) & accurate QC flags
            upenn_df = pd.read_csv(out / "upenn_perifusion.csv")
            vand_df = pd.read_csv(out / "vanderbilt_perifusion.csv")
            self.assertEqual(len(upenn_df), 3)
            self.assertEqual(len(vand_df), 2)
            shared_non_id = (set(upenn_df.columns) & set(vand_df.columns)) - {"donor_id"}
            self.assertEqual(shared_non_id, set())

            # UPenn QC flags: 2 duplicate ins traces (HPAP-001/002), 1 DNA outlier, 1 glu floor clamp
            self.assertEqual(cat["modalities"]["UPenn_Perifusion"]["qc_flags"]["duplicate_ins_trace"], 2)
            self.assertEqual(cat["modalities"]["UPenn_Perifusion"]["qc_flags"]["dna_outlier_lt1_or_gt20"], 1)
            self.assertEqual(cat["modalities"]["UPenn_Perifusion"]["qc_flags"]["glu_floor_clamp"], 1)
            # UPenn basal (0.2) kept distinct from washout (0.6)
            row1 = upenn_df.set_index("donor_id").loc["HPAP-001"]
            self.assertLess(row1["upenn_ins_basal_mean"], 0.35)
            self.assertGreater(row1["upenn_ins_washout_mean"], 0.55)

            # Vanderbilt QC & extract content
            self.assertEqual(cat["modalities"]["Vanderbilt_Perifusion"]["qc_flags"]["glu_floor_clamp_lod"], 1)
            vrow1 = vand_df.set_index("donor_id").loc["HPAP-001"]
            self.assertAlmostEqual(vrow1["vand_ins_content_ng_per_ieq"], 5.0, places=3)
            self.assertAlmostEqual(vrow1["vand_glu_content_pg_per_ieq"], 500.0, places=1)
            self.assertAlmostEqual(vrow1["vand_ins_gsis_index"], 6.0, places=2)

            # 5. Calcium Imaging separates basal vs washout & aggregates across 2 runs
            ca_df = pd.read_csv(out / "calcium_imaging.csv").set_index("donor_id")
            self.assertEqual(int(ca_df.loc["HPAP-001", "ca_n_runs"]), 2)
            self.assertEqual(int(ca_df.loc["HPAP-001", "ca_n_rois_total"]), 4)
            self.assertLess(ca_df.loc["HPAP-001", "ca_basal_mean"], ca_df.loc["HPAP-001", "ca_washout_mean"])
            self.assertGreater(ca_df.loc["HPAP-001", "ca_high_glu_delta"], 0.6)
            self.assertEqual(cat["modalities"]["Calcium-Imaging"]["qc_flags"]["single_run_only"], 1)

            # 6. OCR bioenergetics & QC flags
            ocr_df = pd.read_csv(out / "ocr_summary.csv").set_index("donor_id")
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_n_islets"], 1000.0, places=1)
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_flow_rate_ul_min"], 55.0, places=1)
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_avg_inflow_po2_torr"], 130.5, places=1)
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_basal_mean"], 0.20, places=3)
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_fccp_max_mean"], 0.45, places=3)
            self.assertAlmostEqual(ocr_df.loc["HPAP-001", "ocr_spare_capacity"], 0.25, places=3)
            self.assertEqual(cat["modalities"]["Oxygen-Consumption"]["qc_flags"]["duplicate_ocr_trace"], 2)
            self.assertEqual(cat["modalities"]["Oxygen-Consumption"]["qc_flags"]["no_azide_drop_ge85pct_basal"], 1)

            # 7. scRNA-seq donor summary & QC flags
            sc_df = pd.read_csv(out / "scrna_donor_summary.csv").set_index("donor_id")
            self.assertEqual(len(sc_df), 3)
            self.assertAlmostEqual(sc_df.loc["HPAP-001", "scrna_frac_beta"], 0.5, places=3)
            self.assertAlmostEqual(sc_df.loc["HPAP-001", "scrna_endo_frac_beta"], 0.6, places=3)
            self.assertAlmostEqual(sc_df.loc["HPAP-001", "scrna_beta_to_alpha_ratio"], 2.0, places=3)
            self.assertEqual(cat["modalities"]["scRNA-seq"]["qc_flags"]["low_cells_lt500"], 1)
            self.assertEqual(cat["modalities"]["scRNA-seq"]["qc_flags"]["low_endocrine_frac_lt20pct"], 1)
            self.assertEqual(cat["modalities"]["scRNA-seq"]["n_donors_pancdb_metadata"], 4)

            # 8. Overlap matrices populated accurately
            self.assertEqual(cat["curated_table_overlap"]["UPenn_Perifusion"]["Vanderbilt_Perifusion"], 2)
            self.assertEqual(cat["curated_table_overlap"]["clinical"]["scRNA-seq"], 3)


if __name__ == "__main__":
    unittest.main()
