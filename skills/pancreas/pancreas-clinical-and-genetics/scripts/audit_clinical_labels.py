#!/usr/bin/env python3
"""Read-only clinical metadata and GRS label auditor for HPAP/PANC-DB tables.

Uses stdlib zipfile + xml.parsers.expat (avoids Python 3.13 ET.iterparse crashes
on large multi-sheet Excel workbooks). Does not modify any input file.
"""

from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import pathlib
import re
import sys
import xml.parsers.expat
import zipfile
from typing import Dict, List, Optional, Tuple

DEFAULT_AAB_CUTOFFS: Dict[str, float] = {
    "GADA-65": 20.0,
    "IA-2": 5.0,
    "Insulin AAB": 0.01,
    "ZnT8": 0.02,
}

AAB_COLUMN_MAP: List[Tuple[str, str, str]] = [
    ("GADA-65", "aab_gada_level", "aab_gada"),
    ("IA-2", "aab_ia_2_level", "aab_ia_2"),
    ("Insulin AAB", "aab_iaa_level", "aab_iaa"),
    ("ZnT8", "aab_znt8_level", "aab_znt8"),
]

CYTOF_COUNT_COLS: List[str] = [
    "alpha_cell_count",
    "beta_cell_count",
    "delta_cell_count",
    "epsilon_cell_count",
    "pp_cell_count",
    "b_cell_count",
    "macrophage_count",
    "NK_cell_count",
    "t_cell_count",
    "total_immune_cells",
]

V400_EXPECTED_GROUPS: Dict[str, Tuple[str, str]] = {
    "HPAP-010": ("T2DM LADA?", "T1DM"),
    "HPAP-069": ("No Diabetes", "T2DM"),
    "HPAP-141": ("No Diabetes", "T1DM"),
    "HPAP-157": ("No Diabetes", "T2DM"),
    "HPAP-181": ("T2DM", "No Diabetes"),
}

HLA_CANONICAL_LOCI = {
    "A", "B", "C", "DQA1", "DQB1", "DPA1", "DPB1",
    "DR", "DRB1", "DRB3", "DRB4", "DRB5",
    "Bw4", "Bw6", "DR51", "DR52", "DR53",
}


def normalize_hpap_id(raw_id: str) -> str:
    """Normalize HPAP001 / hpap-1 / HPAP-001 to canonical HPAP-NNN."""
    s = (raw_id or "").strip().upper()
    m = re.match(r"^HPAP-?(\d+)$", s)
    if m:
        return f"HPAP-{int(m.group(1)):03d}"
    return s


def hpap_num(donor_id: str) -> Optional[int]:
    m = re.match(r"^HPAP-(\d+)$", normalize_hpap_id(donor_id))
    return int(m.group(1)) if m else None


def coarse_disease_group(label: str) -> str:
    """Collapse raw diagnosis strings to coarse group for cross-source checks."""
    s = (label or "").strip().lower()
    if not s:
        return "MISSING"
    if "no hx diab" in s or "no diabetes" in s or "control" in s:
        return "ND_OR_CONTROL"
    if "t1dm" in s or "t1d" in s:
        return "T1DM"
    if "t2dm" in s or "t2d" in s:
        return "T2DM"
    return f"OTHER:{label.strip()}"


def col_index_from_ref(ref: str) -> int:
    idx = 0
    for ch in ref:
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - 64)
        else:
            break
    return idx - 1


def _parse_shared_strings(zf: zipfile.ZipFile) -> List[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    strings: List[str] = []
    cur: Optional[List[str]] = None
    in_t = False
    in_rph = False

    def start(name: str, attrs: Dict[str, str]) -> None:
        nonlocal cur, in_t, in_rph
        local = name.split("}")[-1]
        if local == "si":
            cur = []
        elif local == "rPh":
            in_rph = True
        elif local == "t" and not in_rph and cur is not None:
            in_t = True

    def end(name: str) -> None:
        nonlocal cur, in_t, in_rph
        local = name.split("}")[-1]
        if local == "t":
            in_t = False
        elif local == "rPh":
            in_rph = False
        elif local == "si":
            strings.append("".join(cur or []))
            cur = None

    def data(text: str) -> None:
        if in_t and cur is not None:
            cur.append(text)

    parser = xml.parsers.expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = data
    with zf.open("xl/sharedStrings.xml") as fh:
        parser.ParseFile(fh)
    return strings


def _parse_sheet_targets(zf: zipfile.ZipFile) -> List[Tuple[str, str]]:
    rels: Dict[str, str] = {}

    def on_rel(name: str, attrs: Dict[str, str]) -> None:
        if name.split("}")[-1] == "Relationship":
            rels[attrs["Id"]] = attrs["Target"]

    p_rels = xml.parsers.expat.ParserCreate()
    p_rels.StartElementHandler = on_rel
    with zf.open("xl/_rels/workbook.xml.rels") as fh:
        p_rels.ParseFile(fh)

    sheets: List[Tuple[str, str]] = []

    def on_sheet(name: str, attrs: Dict[str, str]) -> None:
        if name.split("}")[-1] == "sheet":
            rid = attrs.get("r:id") or next(
                (v for k, v in attrs.items() if k.endswith(":id")), ""
            )
            target = rels[rid].lstrip("/")
            if not target.startswith("xl/"):
                target = f"xl/{target}"
            sheets.append((attrs["name"], target))

    p_wb = xml.parsers.expat.ParserCreate()
    p_wb.StartElementHandler = on_sheet
    with zf.open("xl/workbook.xml") as fh:
        p_wb.ParseFile(fh)
    return sheets


def read_xlsx_sheets(
    source: pathlib.Path | io.BytesIO, wanted: Optional[set[str]] = None
) -> Dict[str, Tuple[List[str], List[Dict[str, str]]]]:
    """Read specified sheets from an xlsx file/bytes using streaming expat."""
    result: Dict[str, Tuple[List[str], List[Dict[str, str]]]] = {}
    with zipfile.ZipFile(source, "r") as zf:
        shared = _parse_shared_strings(zf)
        for sheet_name, target in _parse_sheet_targets(zf):
            if wanted is not None and sheet_name not in wanted:
                continue
            rows: List[Dict[int, str]] = []
            cur_row: Optional[Dict[int, str]] = None
            cur_col: Optional[int] = None
            cur_type = ""
            next_col = 0
            in_v = False
            in_is_t = False
            buf: List[str] = []

            def start(name: str, attrs: Dict[str, str]) -> None:
                nonlocal cur_row, cur_col, cur_type, next_col, in_v, in_is_t, buf
                local = name.split("}")[-1]
                if local == "row":
                    cur_row = {}
                    next_col = 0
                elif local == "c":
                    ref = attrs.get("r", "")
                    cur_col = col_index_from_ref(ref) if ref else next_col
                    next_col = cur_col + 1
                    cur_type = attrs.get("t", "")
                    buf = []
                elif local == "v":
                    in_v = True
                    buf = []
                elif local == "t" and cur_type == "inlineStr":
                    in_is_t = True
                    buf = []

            def end(name: str) -> None:
                nonlocal cur_row, cur_col, in_v, in_is_t
                local = name.split("}")[-1]
                if local == "v":
                    in_v = False
                    raw = "".join(buf)
                    if cur_type == "s" and raw != "":
                        val = shared[int(raw)]
                    else:
                        val = raw
                    if cur_row is not None and cur_col is not None:
                        cur_row[cur_col] = val
                elif local == "t" and in_is_t:
                    in_is_t = False
                    if cur_row is not None and cur_col is not None:
                        cur_row[cur_col] = "".join(buf)
                elif local == "row":
                    if cur_row and any(v.strip() != "" for v in cur_row.values()):
                        rows.append(cur_row)
                    cur_row = None

            def data(text: str) -> None:
                if in_v or in_is_t:
                    buf.append(text)

            parser = xml.parsers.expat.ParserCreate()
            parser.StartElementHandler = start
            parser.EndElementHandler = end
            parser.CharacterDataHandler = data
            with zf.open(target) as fh:
                parser.ParseFile(fh)

            if not rows:
                result[sheet_name] = ([], [])
                continue
            max_col = max(rows[0].keys())
            headers = [rows[0].get(i, "").strip() for i in range(max_col + 1)]
            dict_rows: List[Dict[str, str]] = []
            for r in rows[1:]:
                dict_rows.append({headers[i]: r.get(i, "").strip() for i in range(len(headers))})
            result[sheet_name] = (headers, dict_rows)
    return result


def read_csv_rows(path: pathlib.Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        rows = [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]
    return headers, rows


def load_pancdb_donors(path: pathlib.Path) -> List[Dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".zip":
        with zipfile.ZipFile(path, "r") as outer:
            member = next(
                (n for n in outer.namelist() if n.endswith("PancDB_Donors.xlsx")), None
            )
            if not member:
                raise FileNotFoundError(f"PancDB_Donors.xlsx not found in {path}")
            data = outer.read(member)
        sheets = read_xlsx_sheets(io.BytesIO(data), wanted={"Donors"})
        return sheets.get("Donors", ([], []))[1]
    if suffix == ".xlsx":
        sheets = read_xlsx_sheets(path, wanted={"Donors"})
        if "Donors" in sheets:
            return sheets["Donors"][1]
        all_sheets = read_xlsx_sheets(path)
        return next(iter(all_sheets.values()))[1]
    _, rows = read_csv_rows(path)
    return rows


def parse_ratio(raw: str) -> Tuple[Optional[float], Optional[float]]:
    if not raw or "/" not in raw:
        return None, None
    left, right = raw.split("/", 1)
    try:
        num = float(left.strip())
    except ValueError:
        num = None
    try:
        den = float(right.strip())
    except ValueError:
        den = None
    return num, den


def parse_float(raw: str) -> Optional[float]:
    if raw is None or raw.strip() == "":
        return None
    try:
        return float(raw.strip())
    except ValueError:
        return None


def audit_tables(
    donor_headers: List[str],
    donor_rows: List[Dict[str, str]],
    cutoffs: Dict[str, float],
    confirmatory_rows: Optional[List[Dict[str, str]]] = None,
    hla_rows: Optional[List[Dict[str, str]]] = None,
    pancdb_rows: Optional[List[Dict[str, str]]] = None,
    grs_rows: Optional[List[Dict[str, str]]] = None,
    confirmatory_tol: float = 0.0051,
) -> Dict[str, object]:
    id_col = "donor_ID" if "donor_ID" in donor_headers else "DonorID"
    dx_col = "clinical_diagnosis" if "clinical_diagnosis" in donor_headers else "DiseaseStatus"

    donor_by_id: Dict[str, Dict[str, str]] = {}
    nums: List[int] = []
    for row in donor_rows:
        did = normalize_hpap_id(row.get(id_col, ""))
        if not did:
            continue
        donor_by_id[did] = row
        n = hpap_num(did)
        if n is not None:
            nums.append(n)

    missing_gaps: List[str] = []
    if nums:
        present = set(nums)
        missing_gaps = [f"HPAP-{i:03d}" for i in range(min(nums), max(nums) + 1) if i not in present]

    # Confirmatory results lookup (numeric assay results)
    conf_map: Dict[Tuple[str, str], float] = {}
    if confirmatory_rows:
        for r in confirmatory_rows:
            did = normalize_hpap_id(r.get("donor_ID", ""))
            aab = r.get("aab", "").strip()
            val = parse_float(r.get("results", ""))
            if did and aab and val is not None:
                conf_map[(did, aab)] = val

    denom_outliers: List[Dict[str, object]] = []
    flag_mismatches: List[Dict[str, object]] = []
    conf_mismatches: List[Dict[str, object]] = []
    control_aab_pos: List[Dict[str, object]] = []
    staging_counts: collections.Counter[str] = collections.Counter()
    dx_stage_counts: collections.Counter[str] = collections.Counter()

    has_aab_cols = all(lv in donor_headers and fl in donor_headers for _, lv, fl in AAB_COLUMN_MAP)
    if has_aab_cols:
        for did, row in sorted(donor_by_id.items()):
            dx = row.get(dx_col, "").strip()
            pos_list: List[str] = []
            any_data = False
            for aab_name, lv_col, fl_col in AAB_COLUMN_MAP:
                cutoff = cutoffs[aab_name]
                raw_lv = row.get(lv_col, "").strip()
                raw_fl = row.get(fl_col, "").strip()
                if raw_lv or raw_fl:
                    any_data = True
                num, den = parse_ratio(raw_lv)
                if den is not None and abs(den - cutoff) > 1e-9:
                    denom_outliers.append({
                        "donor_ID": did,
                        "aab": aab_name,
                        "raw_level": raw_lv,
                        "observed_denominator": den,
                        "expected_cutoff": cutoff,
                        "flag": raw_fl,
                    })
                if num is not None and raw_fl in ("0", "1"):
                    expected_fl = "1" if num >= cutoff else "0"
                    if raw_fl != expected_fl:
                        flag_mismatches.append({
                            "donor_ID": did,
                            "aab": aab_name,
                            "raw_level": raw_lv,
                            "observed_flag": raw_fl,
                            "expected_flag_gte_cutoff": expected_fl,
                            "cutoff": cutoff,
                        })
                if (did, aab_name) in conf_map and num is not None:
                    cval = conf_map[(did, aab_name)]
                    if abs(cval - num) > confirmatory_tol:
                        conf_mismatches.append({
                            "donor_ID": did,
                            "aab": aab_name,
                            "donor_numerator": num,
                            "confirmatory_result": cval,
                        })
                if raw_fl == "1":
                    pos_list.append(aab_name)

            n_pos = len(pos_list)
            cg = coarse_disease_group(dx)
            if not any_data:
                stage = "AAb_missing"
            elif cg == "ND_OR_CONTROL":
                if n_pos == 0:
                    stage = "ND_AAb_neg"
                elif n_pos == 1:
                    stage = "AAb+_single_in_control"
                    control_aab_pos.append({
                        "donor_ID": did, "clinical_diagnosis": dx, "n_pos": n_pos, "positive_aabs": pos_list
                    })
                else:
                    stage = "AAb+_multiple_in_control"
                    control_aab_pos.append({
                        "donor_ID": did, "clinical_diagnosis": dx, "n_pos": n_pos, "positive_aabs": pos_list
                    })
            else:
                stage = f"{cg}_nAAb={n_pos}"
            staging_counts[stage] += 1
            dx_stage_counts[f"{dx} | nAAb={n_pos if any_data else 'NA'}"] += 1

    # V4.0.0 reclassification verification
    v400_check: List[Dict[str, object]] = []
    v400_mismatches: List[str] = []
    for did, (old_dx, new_dx) in V400_EXPECTED_GROUPS.items():
        obs = donor_by_id.get(did, {}).get(dx_col, "MISSING").strip()
        ok = coarse_disease_group(obs) == coarse_disease_group(new_dx)
        if did in donor_by_id and not ok:
            v400_mismatches.append(did)
        v400_check.append({
            "donor_ID": did,
            "pre_v400": old_dx,
            "expected_post_v400": new_dx,
            "observed": obs,
            "matches_post_v400": ok,
        })

    # CyTOF zero-encoded missing check
    cytof_summary: Dict[str, object] = {"checked": False}
    if all(c in donor_headers for c in CYTOF_COUNT_COLS):
        all_zero_ids: List[str] = []
        all_blank_ids: List[str] = []
        nonzero_count = 0
        for did, row in sorted(donor_by_id.items()):
            vals = [row.get(c, "").strip() for c in CYTOF_COUNT_COLS]
            if all(v == "" for v in vals):
                all_blank_ids.append(did)
            elif all(v in ("0", "0.0", "") for v in vals) and any(v in ("0", "0.0") for v in vals):
                all_zero_ids.append(did)
            else:
                nonzero_count += 1
        cytof_summary = {
            "checked": True,
            "nonzero_donors": nonzero_count,
            "all_zero_encoded_missing_count": len(all_zero_ids),
            "all_zero_sample_ids": all_zero_ids[:15],
            "all_blank_count": len(all_blank_ids),
            "pre_hpap035_all_zero_count": sum(1 for d in all_zero_ids if (hpap_num(d) or 999) < 35),
        }

    # RRID and completeness check
    rrid_col = "rrid" if "rrid" in donor_headers else ("RRID#" if "RRID#" in donor_headers else "")
    missing_rrid = [
        did for did, row in sorted(donor_by_id.items())
        if not rrid_col or not row.get(rrid_col, "").strip()
    ]
    completeness = {}
    for col in ("c_peptide_ng_ml", "hba1c", "proinsulin", "prs_score", "score_sans_hla"):
        if col in donor_headers:
            completeness[col] = {
                "non_empty": sum(1 for r in donor_by_id.values() if r.get(col, "").strip() != ""),
                "total": len(donor_by_id),
            }

    # HLA checks
    hla_summary: Dict[str, object] = {"checked": False}
    if hla_rows:
        assay_counts = collections.Counter(r.get("assay_type", "").strip() for r in hla_rows)
        source_counts = collections.Counter(r.get("source_org", "").strip() for r in hla_rows)
        noncanonical_loci = collections.Counter(
            r.get("locus", "").strip()
            for r in hla_rows
            if r.get("locus", "").strip() not in HLA_CANONICAL_LOCI
        )
        hla_summary = {
            "checked": True,
            "rows": len(hla_rows),
            "unique_donors": len({normalize_hpap_id(r.get("donor_ID", "")) for r in hla_rows}),
            "assay_types": dict(assay_counts),
            "source_orgs": dict(source_counts),
            "noncanonical_loci": dict(noncanonical_loci),
        }

    # Cross-source: PancDB_Donors
    pancdb_conflicts: List[Dict[str, object]] = []
    pancdb_checked = False
    if pancdb_rows is not None:
        pancdb_checked = True
        for r in pancdb_rows:
            did = normalize_hpap_id(r.get("DonorID", r.get("donor_ID", "")))
            if did not in donor_by_id:
                continue
            drow = donor_by_id[did]
            pd_dx = r.get("DiseaseStatus", "").strip()
            ds_dx = drow.get(dx_col, "").strip()
            if coarse_disease_group(pd_dx) != coarse_disease_group(ds_dx):
                pancdb_conflicts.append({
                    "donor_ID": did, "field": "diagnosis", "donor_summary": ds_dx, "pancdb_donors": pd_dx
                })
            pd_rrid = r.get("RRID#", "").strip()
            ds_rrid = drow.get(rrid_col, "").strip() if rrid_col else ""
            if pd_rrid and ds_rrid and pd_rrid != ds_rrid:
                pancdb_conflicts.append({
                    "donor_ID": did, "field": "rrid", "donor_summary": ds_rrid, "pancdb_donors": pd_rrid
                })
            pd_sex = r.get("SampleSex", "").strip().lower()
            ds_sex = drow.get("sex", "").strip().lower()
            if pd_sex and ds_sex and pd_sex[0] != ds_sex[0]:
                pancdb_conflicts.append({
                    "donor_ID": did, "field": "sex", "donor_summary": drow.get("sex", ""), "pancdb_donors": r.get("SampleSex", "")
                })

    # Cross-source: GRS CSV
    grs_summary: Dict[str, object] = {"checked": False}
    if grs_rows is not None:
        grs_dx_conflicts: List[Dict[str, object]] = []
        source_counts = collections.Counter()
        pop_counts = collections.Counter()
        for r in grs_rows:
            did = normalize_hpap_id(r.get("IID", ""))
            source_counts[r.get("Source", "").strip() or "<EMPTY>"] += 1
            pop_counts[r.get("SuperPopulationClass", "").strip() or "<EMPTY>"] += 1
            if did in donor_by_id:
                g_dx = r.get("diagnosis", "").strip()
                d_dx = donor_by_id[did].get(dx_col, "").strip()
                if coarse_disease_group(g_dx) != coarse_disease_group(d_dx):
                    grs_dx_conflicts.append({
                        "donor_ID": did, "donor_summary": d_dx, "grs_csv_2024_04_09": g_dx
                    })
        n_total = len(grs_rows)
        n_eur = pop_counts.get("EUR", 0)
        grs_summary = {
            "checked": True,
            "rows": n_total,
            "source_counts": dict(source_counts),
            "superpopulation_counts": dict(pop_counts),
            "non_eur_fraction": round((n_total - n_eur) / n_total, 4) if n_total else None,
            "diagnosis_conflicts_vs_donor_summary": grs_dx_conflicts,
        }

    return {
        "n_donors": len(donor_by_id),
        "id_range": [min(donor_by_id), max(donor_by_id)] if donor_by_id else [],
        "missing_id_gaps": missing_gaps,
        "aab_cutoffs_used": cutoffs,
        "aab_columns_checked": has_aab_cols,
        "denominator_outliers": denom_outliers,
        "flag_vs_cutoff_mismatches": flag_mismatches,
        "confirmatory_numeric_mismatches": conf_mismatches,
        "control_donors_with_positive_aab_count": len(control_aab_pos),
        "control_donors_with_positive_aab": control_aab_pos,
        "staging_counts": dict(sorted(staging_counts.items())),
        "diagnosis_by_naab": dict(sorted(dx_stage_counts.items())),
        "v400_reclassification_check": v400_check,
        "v400_mismatches": v400_mismatches,
        "cytof_zero_missing": cytof_summary,
        "missing_rrid_count": len(missing_rrid),
        "missing_rrid_ids": missing_rrid,
        "field_completeness": completeness,
        "hla_summary": hla_summary,
        "pancdb_donors_checked": pancdb_checked,
        "pancdb_donors_conflicts": pancdb_conflicts,
        "grs_summary": grs_summary,
    }


def format_report(report: Dict[str, object]) -> str:
    lines: List[str] = []
    lines.append("=== HPAP Clinical & GRS Audit Report ===")
    id_range = report["id_range"]
    lines.append(f"Donors: {report['n_donors']} ({id_range[0]} .. {id_range[1]})" if id_range else "Donors: 0")
    lines.append(f"Missing ID gaps: {report['missing_id_gaps']}")
    lines.append(f"Missing RRIDs: {report['missing_rrid_count']}")
    if report["field_completeness"]:
        comp = ", ".join(f"{k}={v['non_empty']}/{v['total']}" for k, v in report["field_completeness"].items())
        lines.append(f"Completeness: {comp}")

    lines.append("\n[AAb Lookup & Staging]")
    lines.append(f"Cutoffs: {report['aab_cutoffs_used']}")
    lines.append(f"Flag vs (val >= cutoff) mismatches: {len(report['flag_vs_cutoff_mismatches'])}")
    for item in report["flag_vs_cutoff_mismatches"][:10]:
        lines.append(f"  FLAG MISMATCH: {item}")
    lines.append(f"Denominator outliers: {len(report['denominator_outliers'])}")
    for item in report["denominator_outliers"]:
        lines.append(
            f"  DENOM OUTLIER: {item['donor_ID']} {item['aab']} raw={item['raw_level']} "
            f"(expected /{item['expected_cutoff']}, flag={item['flag']})"
        )
    lines.append(f"Confirmatory numeric mismatches (>tol): {len(report['confirmatory_numeric_mismatches'])}")
    for item in report["confirmatory_numeric_mismatches"][:10]:
        lines.append(
            f"  CONF DIFF: {item['donor_ID']} {item['aab']} "
            f"donor={item['donor_numerator']} confirmatory={item['confirmatory_result']}"
        )
    lines.append(f"Control donors with >=1 positive AAb: {report['control_donors_with_positive_aab_count']}")
    for k, v in report["staging_counts"].items():
        lines.append(f"  {k}: {v}")

    lines.append("\n[V4.0.0 Diagnosis Reclassifications]")
    for row in report["v400_reclassification_check"]:
        status = "OK" if row["matches_post_v400"] else "MISMATCH"
        lines.append(
            f"  {row['donor_ID']}: {status} | observed='{row['observed']}' "
            f"(pre='{row['pre_v400']}' -> post='{row['expected_post_v400']}')"
        )

    cy = report["cytof_zero_missing"]
    lines.append("\n[CyTOF Zero-Encoded Missing Check]")
    if cy["checked"]:
        lines.append(
            f"  nonzero={cy['nonzero_donors']}, all_zero_encoded_missing={cy['all_zero_encoded_missing_count']} "
            f"(pre-HPAP-035: {cy['pre_hpap035_all_zero_count']}), all_blank={cy['all_blank_count']}"
        )
    else:
        lines.append("  skipped (CyTOF count columns absent)")

    hl = report["hla_summary"]
    if hl["checked"]:
        lines.append("\n[HLA Summary]")
        lines.append(f"  rows={hl['rows']}, donors={hl['unique_donors']}, assay_types={hl['assay_types']}, source_orgs={hl['source_orgs']}")
        lines.append(f"  noncanonical_loci={hl['noncanonical_loci']}")

    if report["pancdb_donors_checked"]:
        lines.append(f"\n[Cross-Source: PancDB_Donors] conflicts={len(report['pancdb_donors_conflicts'])}")
        for c in report["pancdb_donors_conflicts"][:15]:
            lines.append(f"  CONFLICT: {c}")

    gs = report["grs_summary"]
    if gs["checked"]:
        lines.append(
            f"\n[Cross-Source: GRS CSV] rows={gs['rows']}, source={gs['source_counts']}, "
            f"superpop={gs['superpopulation_counts']}, non_EUR={gs['non_eur_fraction']}, "
            f"dx_conflicts={len(gs['diagnosis_conflicts_vs_donor_summary'])}"
        )
        for c in gs["diagnosis_conflicts_vs_donor_summary"][:15]:
            lines.append(f"  GRS DX CONFLICT: {c}")

    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit HPAP clinical labels, AAb cutoffs, CyTOF zeros, HLA, and GRS cross-source conflicts.")
    parser.add_argument("--input", required=True, type=pathlib.Path, help="Path to Donor_Summary_222.xlsx or exported donor.csv")
    parser.add_argument("--aab-lookup", type=pathlib.Path, default=None, help="Optional exported aab_lookup.csv (when --input is CSV)")
    parser.add_argument("--confirmatory", type=pathlib.Path, default=None, help="Optional exported confirmatory_results.csv")
    parser.add_argument("--hla", type=pathlib.Path, default=None, help="Optional exported hla.csv")
    parser.add_argument("--pancdb-donors", type=pathlib.Path, default=None, help="Optional PancDB_Donors.xlsx, CSV, or PancDB_metadata.zip")
    parser.add_argument("--grs-csv", type=pathlib.Path, default=None, help="Optional grs_ancestry_04092024.csv")
    parser.add_argument("--confirmatory-tol", type=float, default=0.0051, help="Tolerance for comparing donor AAb numerator vs confirmatory_results (default 0.0051 ignores 2-decimal rounding)")
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional path to write full JSON report")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if flag-vs-cutoff or V4.0.0 mismatches are found")
    args = parser.parse_args(argv)

    cutoffs = dict(DEFAULT_AAB_CUTOFFS)
    conf_rows: Optional[List[Dict[str, str]]] = None
    hla_rows: Optional[List[Dict[str, str]]] = None

    if args.input.suffix.lower() == ".xlsx":
        sheets = read_xlsx_sheets(
            args.input,
            wanted={"donor", "aab_lookup", "confirmatory_results", "hla"},
        )
        if "donor" not in sheets:
            raise SystemExit(f"Sheet 'donor' not found in {args.input}")
        donor_headers, donor_rows = sheets["donor"]
        if "aab_lookup" in sheets:
            for r in sheets["aab_lookup"][1]:
                aab_name = r.get("aab", "").strip()
                cval = parse_float(r.get("cutoff", ""))
                if aab_name and cval is not None:
                    cutoffs[aab_name] = cval
        if "confirmatory_results" in sheets:
            conf_rows = sheets["confirmatory_results"][1]
        if "hla" in sheets:
            hla_rows = sheets["hla"][1]
    else:
        donor_headers, donor_rows = read_csv_rows(args.input)
        if args.aab_lookup:
            for r in read_csv_rows(args.aab_lookup)[1]:
                aab_name = r.get("aab", "").strip()
                cval = parse_float(r.get("cutoff", ""))
                if aab_name and cval is not None:
                    cutoffs[aab_name] = cval
        if args.confirmatory:
            conf_rows = read_csv_rows(args.confirmatory)[1]
        if args.hla:
            hla_rows = read_csv_rows(args.hla)[1]

    pancdb_rows = load_pancdb_donors(args.pancdb_donors) if args.pancdb_donors else None
    grs_rows = read_csv_rows(args.grs_csv)[1] if args.grs_csv else None

    report = audit_tables(
        donor_headers=donor_headers,
        donor_rows=donor_rows,
        cutoffs=cutoffs,
        confirmatory_rows=conf_rows,
        hla_rows=hla_rows,
        pancdb_rows=pancdb_rows,
        grs_rows=grs_rows,
        confirmatory_tol=args.confirmatory_tol,
    )
    print(format_report(report))

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.strict and (report["flag_vs_cutoff_mismatches"] or report["v400_mismatches"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
