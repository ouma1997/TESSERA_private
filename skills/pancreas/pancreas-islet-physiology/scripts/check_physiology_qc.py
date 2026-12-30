#!/usr/bin/env python3
"""Read-only QC checker for HPAP extracted islet physiology files.

Checks four assays under an extracted `hpapdata/` root (or explicit assay dirs):
1. UPenn Perifusion (`.csv`): UTF-8 BOM, header variant (1-row vs 2-row),
   trailing blank rows, `t=20..159` vs `t=20..160`, `dt=1.0 min`, empty hormone
   cells, content completeness, verbatim `"Amino acid Mixure"` typo, missing AAM
   during glucose/IBMX steps, and alignment with `calc_and_csv_perifusion.R`
   hard-coded row indices (`6:10`, `11:41`, `37:41`, `42:61`, `57:61`, `62:81`,
   `77:81`, `82:101`, `117:121`, `122:nrow(df)`).
2. Vanderbilt Perifusion (`.xlsx`): sheet set (flags missing `Insulin Results`),
   fraction grid (`50`, `dt=3 min`, `t=3..150`), `"C3:C13"` and `"*"` label
   glitches, lower-limit floor clamping (repeated exact min >= 3 times), and
   `pg/mL == pg/100 IEQs/min` unit bug.
3. Oxygen Consumption Rate / OCR (`.xlsx`): `Sheet1`-only / missing
   `Variable Factors`, header/unit blanks, `dt=0.1667 min` (10 s) grid,
   non-numeric/error/note strings in data rows, and `Variable Factors` unit
   inconsistency.
4. Calcium Imaging (`.xlsx`): filename pattern, sheet name, R2 `340/380`
   autofill bug (`340/381`, etc.), R3 starting region index, `Condition`
   spelling/event variants, missing KCl/washout or repeated G3, and pairwise
   duplicate numeric traces (both exact and rounding-level `<= 1e-6`).

Uses Python stdlib `zipfile` + streaming `xml.parsers.expat` only, avoiding
`xml.etree.ElementTree.iterparse` segfaults seen on Python 3.13.
Strictly read-only on all input directories.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import xml.parsers.expat
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


DONOR_RE = re.compile(r"(HPAP-\d+)", re.IGNORECASE)
CELL_REF_RE = re.compile(r"^([A-Z]+)(\d+)$")
XML_NS_RE = re.compile(r"^\{[^}]+\}")

UPENN_SUBDIR = Path("Islet Studies/Islet physiology studies/Perifusions")
VAND_SUBDIR = Path(
    "Islet Studies/Islet physiology studies/Islets to Vanderbilt/Islet perifusion at Vanderbilt"
)
OCR_SUBDIR = Path("Islet Studies/Islet physiology studies/Oxygen consumption")
CA_SUBDIR = Path("Islet Studies/Islet physiology studies/Calcium imaging")

# Hard-coded 1-based data-row windows from faryabiLab/hpapdata-utils/calc_and_csv_perifusion.R
R_WINDOWS = {
    "aam": ((6, 10), (11, 41)),
    "Glu3": ((37, 41), (42, 61)),
    "G16.7": ((57, 61), (62, 81)),
    "ibmx": ((77, 81), (82, 101)),
    "kcl": ((117, 121), (122, None)),
}


def strip_ns(tag: str) -> str:
    return XML_NS_RE.sub("", tag)


def col_to_idx(col_letters: str) -> int:
    idx = 0
    for ch in col_letters:
        idx = idx * 26 + (ord(ch) - 64)
    return idx - 1


def donor_from_path(path: Path) -> str:
    m = DONOR_RE.search(path.name) or DONOR_RE.search(str(path))
    return m.group(1).upper() if m else path.stem


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.upper() in {"NA", "N/A", "NAN", "NULL", "NONE", "-"}:
        return None
    try:
        x = float(s)
        return x if math.isfinite(x) else None
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Streaming XLSX reader (zipfile + xml.parsers.expat)
# ---------------------------------------------------------------------------

def _read_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    names = set(zf.namelist())
    ss_name = None
    for cand in ("xl/sharedStrings.xml", "xl/sharedstrings.xml"):
        if cand in names:
            ss_name = cand
            break
    if ss_name is None:
        return []

    strings: list[str] = []
    in_si = False
    in_t = False
    in_rph = False
    buf: list[str] = []

    def start(name: str, attrs: dict[str, str]) -> None:
        nonlocal in_si, in_t, in_rph, buf
        tag = strip_ns(name)
        if tag == "si":
            in_si = True
            buf = []
        elif tag == "rPh":
            in_rph = True
        elif tag == "t" and in_si and not in_rph:
            in_t = True

    def end(name: str) -> None:
        nonlocal in_si, in_t, in_rph
        tag = strip_ns(name)
        if tag == "t":
            in_t = False
        elif tag == "rPh":
            in_rph = False
        elif tag == "si":
            strings.append("".join(buf))
            in_si = False

    def char_data(data: str) -> None:
        if in_si and in_t and not in_rph:
            buf.append(data)

    parser = xml.parsers.expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = char_data
    with zf.open(ss_name) as fh:
        parser.ParseFile(fh)
    return strings


def _read_workbook_sheets(zf: zipfile.ZipFile) -> list[tuple[str, str]]:
    """Return list of (sheet_name, zip_entry_path) in workbook order."""
    rels: dict[str, str] = {}
    rel_path = "xl/_rels/workbook.xml.rels"
    if rel_path in zf.namelist():
        def rel_start(name: str, attrs: dict[str, str]) -> None:
            if strip_ns(name) == "Relationship":
                rid = attrs.get("Id", "")
                target = attrs.get("Target", "").lstrip("/")
                if not target.startswith("xl/"):
                    target = f"xl/{target}"
                rels[rid] = target

        p = xml.parsers.expat.ParserCreate()
        p.StartElementHandler = rel_start
        with zf.open(rel_path) as fh:
            p.ParseFile(fh)

    sheets: list[tuple[str, str]] = []
    if "xl/workbook.xml" in zf.namelist():
        def wb_start(name: str, attrs: dict[str, str]) -> None:
            if strip_ns(name) == "sheet":
                sname = attrs.get("name", "")
                rid = attrs.get("r:id", "")
                if not rid:
                    for k, v in attrs.items():
                        if k.endswith(":id") or k == "id":
                            rid = v
                            break
                target = rels.get(rid, "")
                if sname and target:
                    sheets.append((sname, target))

        p = xml.parsers.expat.ParserCreate()
        p.StartElementHandler = wb_start
        with zf.open("xl/workbook.xml") as fh:
            p.ParseFile(fh)
    return sheets


def read_xlsx_sheet_rows(
    zf: zipfile.ZipFile,
    entry: str,
    shared: list[str],
    max_rows: int | None = None,
) -> list[dict[int, str]]:
    """Parse worksheet into list of row dicts {0-based col_idx: str_value}."""
    rows: list[dict[int, str]] = []
    cur_row: dict[int, str] | None = None
    cur_row_num = 0
    cur_col = 0
    cur_type = ""
    in_v = False
    in_is = False
    in_t = False
    buf: list[str] = []
    stop_flag = False

    def start(name: str, attrs: dict[str, str]) -> None:
        nonlocal cur_row, cur_row_num, cur_col, cur_type, in_v, in_is, in_t, buf
        if stop_flag:
            return
        tag = strip_ns(name)
        if tag == "row":
            r_attr = attrs.get("r")
            cur_row_num = int(r_attr) if r_attr and r_attr.isdigit() else cur_row_num + 1
            if max_rows is not None and cur_row_num > max_rows:
                return
            while len(rows) < cur_row_num - 1:
                rows.append({})
            cur_row = {}
            cur_col = -1
        elif tag == "c" and cur_row is not None:
            ref = attrs.get("r", "")
            m = CELL_REF_RE.match(ref)
            if m:
                cur_col = col_to_idx(m.group(1))
            else:
                cur_col += 1
            cur_type = attrs.get("t", "")
            buf = []
        elif tag == "v" and cur_row is not None:
            in_v = True
            buf = []
        elif tag == "is" and cur_row is not None:
            in_is = True
            buf = []
        elif tag == "t" and in_is and cur_row is not None:
            in_t = True

    def end(name: str) -> None:
        nonlocal cur_row, in_v, in_is, in_t, stop_flag
        if stop_flag:
            return
        tag = strip_ns(name)
        if tag == "v":
            in_v = False
            if cur_row is not None:
                raw = "".join(buf)
                if cur_type == "s":
                    try:
                        idx = int(raw)
                        cur_row[cur_col] = shared[idx] if 0 <= idx < len(shared) else raw
                    except ValueError:
                        cur_row[cur_col] = raw
                elif cur_type == "b":
                    cur_row[cur_col] = "TRUE" if raw == "1" else "FALSE"
                else:
                    cur_row[cur_col] = raw
        elif tag == "t" and in_is:
            in_t = False
        elif tag == "is":
            in_is = False
            if cur_row is not None:
                cur_row[cur_col] = "".join(buf)
        elif tag == "row":
            if cur_row is not None:
                rows.append(cur_row)
                cur_row = None
            if max_rows is not None and cur_row_num >= max_rows:
                stop_flag = True

    def char_data(data: str) -> None:
        if not stop_flag and (in_v or (in_is and in_t)):
            buf.append(data)

    parser = xml.parsers.expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = char_data
    with zf.open(entry) as fh:
        # Read chunks so we can stop early when max_rows is reached
        while not stop_flag:
            chunk = fh.read(65536)
            if not chunk:
                parser.Parse(b"", True)
                break
            parser.Parse(chunk, False)
    return rows


def row_get(row: dict[int, str], col: int) -> str:
    return row.get(col, "").strip()


# ---------------------------------------------------------------------------
# 1. UPenn Perifusion QC
# ---------------------------------------------------------------------------

def _classify_upenn_stimulus(label: str) -> str:
    low = label.lower()
    if "no stimul" in low or low == "":
        return "none"
    if "kcl" in low:
        return "kcl"
    if "ibmx" in low:
        return "ibmx"
    if "16.7" in low:
        return "g16.7"
    if "3 mm" in low or "3mm" in low:
        return "g3"
    if "amino acid" in low or "aam" in low:
        return "aam"
    return f"other:{label}"


def check_upenn_file(path: Path) -> dict[str, Any]:
    donor = donor_from_path(path)
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))

    issues: list[str] = []
    warnings: list[str] = []
    if has_bom:
        warnings.append("utf8_bom")

    if not rows:
        return {"donor": donor, "file": str(path), "issues": ["empty_file"], "warnings": warnings}

    r0 = [c.strip() for c in rows[0]]
    r1 = [c.strip() for c in rows[1]] if len(rows) > 1 else []
    r0_join = " | ".join(r0)
    r1_join = " | ".join(r1)

    if "ng/100 islets/min" in r1_join.lower() or "insulin release," in r0_join.lower():
        header_variant = "2-row"
        data_rows = rows[2:]
        has_double_space_ins = any("Insulin Content  (ng/islet)" in c for c in r0 + r1)
    elif "ng/100 islets/min" in r0_join.lower():
        header_variant = "1-row"
        data_rows = rows[1:]
        has_double_space_ins = any("Insulin Content  (ng/islet)" in c for c in rows[0])
    else:
        header_variant = "unknown"
        data_rows = rows[1:]
        has_double_space_ins = False
        issues.append(f"unknown_header:{r0[:4]}")

    trailing_blank = 0
    while data_rows and all(not c.strip() for c in data_rows[-1]):
        trailing_blank += 1
        data_rows.pop()
    if trailing_blank:
        warnings.append(f"trailing_blank_rows:{trailing_blank}")

    times: list[float] = []
    stim_classes: list[str] = []
    mixure_typo_rows = 0
    empty_ins_rows: list[str] = []
    empty_gcg_rows: list[str] = []
    missing_aam_steps: list[str] = []
    content_present = {"dna": False, "ins": False, "gcg": False}

    for i, r in enumerate(data_rows, start=1):
        t_val = parse_float(r[0]) if len(r) > 0 else None
        stim = r[1].strip() if len(r) > 1 else ""
        ins = parse_float(r[2]) if len(r) > 2 else None
        gcg = parse_float(r[3]) if len(r) > 3 else None

        if t_val is not None:
            times.append(t_val)
        scls = _classify_upenn_stimulus(stim)
        stim_classes.append(scls)

        if "mixure" in stim.lower():
            mixure_typo_rows += 1
        if scls in {"g3", "g16.7", "ibmx"} and "amino" not in stim.lower() and "aam" not in stim.lower():
            missing_aam_steps.append(scls)

        t_lbl = str(int(t_val)) if t_val is not None and t_val.is_integer() else f"row{i}"
        if ins is None:
            empty_ins_rows.append(t_lbl)
        if gcg is None:
            empty_gcg_rows.append(t_lbl)

        if len(r) > 4 and parse_float(r[4]) is not None:
            content_present["dna"] = True
        if len(r) > 5 and parse_float(r[5]) is not None:
            content_present["ins"] = True
        if len(r) > 6 and parse_float(r[6]) is not None:
            content_present["gcg"] = True

    t_min = min(times) if times else None
    t_max = max(times) if times else None
    dts = [round(times[i + 1] - times[i], 4) for i in range(len(times) - 1)]
    non_unit_dt = [dt for dt in dts if abs(dt - 1.0) > 1e-3]

    if t_min == 20.0 and t_max == 159.0:
        warnings.append("time_20_to_159")
    elif t_min != 20.0 or t_max != 160.0:
        warnings.append(f"unexpected_time_range:{t_min}..{t_max}")
    if non_unit_dt:
        issues.append(f"non_1min_dt_count:{len(non_unit_dt)}")

    if mixure_typo_rows:
        warnings.append("typo_amino_acid_mixure")
    if missing_aam_steps:
        warnings.append("missing_aam_in:" + ",".join(sorted(set(missing_aam_steps))))
    if empty_ins_rows:
        warnings.append(f"empty_ins_rows:{','.join(empty_ins_rows[:5])}(n={len(empty_ins_rows)})")
    if empty_gcg_rows:
        warnings.append(f"empty_gcg_rows:{','.join(empty_gcg_rows[:5])}(n={len(empty_gcg_rows)})")

    # Verify R hard-coded window alignment against parsed stimulus labels
    r_expected = {
        "aam": ("none", "aam"),
        "Glu3": ("aam", "g3"),
        "G16.7": ("g3", "g16.7"),
        "ibmx": ("g16.7", "ibmx"),
        "kcl": ("none", "kcl"),
    }
    window_mismatches: list[str] = []
    n_data = len(stim_classes)
    for phase, ((b0, b1), (t0, t1)) in R_WINDOWS.items():
        t_end = n_data if t1 is None else t1
        if b1 > n_data or t_end > n_data:
            window_mismatches.append(f"{phase}:out_of_range")
            continue
        exp_b, exp_t = r_expected[phase]
        obs_b = set(stim_classes[b0 - 1 : b1])
        obs_t = set(stim_classes[t0 - 1 : t_end])
        if obs_b != {exp_b} or obs_t != {exp_t}:
            window_mismatches.append(f"{phase}:base={sorted(obs_b)},test={sorted(obs_t)}")
    if window_mismatches:
        issues.append("r_window_mismatch:" + ";".join(window_mismatches))

    return {
        "donor": donor,
        "file": str(path),
        "has_bom": has_bom,
        "header_variant": header_variant,
        "has_double_space_ins_header": has_double_space_ins,
        "n_data_rows": n_data,
        "trailing_blank_rows": trailing_blank,
        "t_min": t_min,
        "t_max": t_max,
        "content_present": content_present,
        "missing_aam_steps": sorted(set(missing_aam_steps)),
        "has_mixure_typo": mixure_typo_rows > 0,
        "r_window_mismatches": window_mismatches,
        "issues": issues,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 2. Vanderbilt Perifusion QC
# ---------------------------------------------------------------------------

def check_vanderbilt_file(path: Path) -> dict[str, Any]:
    donor = donor_from_path(path)
    issues: list[str] = []
    warnings: list[str] = []
    sheet_names: list[str] = []
    label_glitches: list[str] = []
    clamps: list[str] = []
    unit_bugs: list[str] = []
    fraction_counts: dict[str, int] = {}
    has_ieq_prepost = False

    with zipfile.ZipFile(path, "r") as zf:
        shared = _read_shared_strings(zf)
        sheets = _read_workbook_sheets(zf)
        sheet_map = dict(sheets)
        sheet_names = [s for s, _ in sheets]

        if "Insulin Results" not in sheet_map:
            issues.append("missing_sheet:Insulin Results")
        if "Glucagon Results" not in sheet_map:
            issues.append("missing_sheet:Glucagon Results")
        if "Graphs" not in sheet_map:
            warnings.append("missing_sheet:Graphs")

        for sname in ("Insulin Results", "Glucagon Results"):
            if sname not in sheet_map:
                continue
            rows = read_xlsx_sheet_rows(zf, sheet_map[sname], shared, max_rows=80)
            if not rows:
                issues.append(f"empty_sheet:{sname}")
                continue

            conc_vals: list[float] = []
            ieq_vals: list[float] = []
            times: list[float] = []
            equal_pairs = 0
            pos_pairs = 0

            for r_idx, row in enumerate(rows, start=1):
                joined = " ".join(v for v in row.values())
                if "preperi" in joined.lower() or "postperi" in joined.lower():
                    has_ieq_prepost = True
                if r_idx < 3:
                    continue
                fr_num = parse_float(row_get(row, 0))
                t_val = parse_float(row_get(row, 1))
                stim = row_get(row, 2)
                if fr_num is None or t_val is None:
                    # Reached footer/summary block
                    continue
                times.append(t_val)
                if "C3:C13" in stim:
                    label_glitches.append(f"{sname}@t={t_val:g}:{stim}")
                if stim.endswith("*"):
                    label_glitches.append(f"{sname}@t={t_val:g}:{stim}")

                c_val = parse_float(row_get(row, 3))
                ieq_val = parse_float(row_get(row, 4))
                if c_val is not None:
                    conc_vals.append(c_val)
                if ieq_val is not None:
                    ieq_vals.append(ieq_val)
                if c_val is not None and ieq_val is not None and c_val > 0 and ieq_val > 0:
                    pos_pairs += 1
                    if abs(c_val - ieq_val) <= 1e-6:
                        equal_pairs += 1

            fraction_counts[sname] = len(times)
            if len(times) != 50:
                warnings.append(f"{sname}_n_fractions:{len(times)}")
            if times:
                dts = [round(times[i + 1] - times[i], 3) for i in range(len(times) - 1)]
                if any(abs(dt - 3.0) > 1e-3 for dt in dts):
                    warnings.append(f"{sname}_non_3min_dt")

            if conc_vals:
                sorted_vals = sorted(conc_vals)
                median_v = sorted_vals[len(sorted_vals) // 2]
                val_counts = Counter(round(x, 6) for x in conc_vals)
                low_repeats = sorted(
                    ((v, c) for v, c in val_counts.items() if c >= 3 and v >= 0 and v <= median_v),
                    key=lambda vc: (-vc[1], vc[0]),
                )
                if low_repeats:
                    top_v, top_c = low_repeats[0]
                    clamps.append(f"{sname}:val={top_v:g}(n={top_c},min={sorted_vals[0]:g})")

            if pos_pairs >= 3 and equal_pairs == pos_pairs:
                unit_bugs.append(f"{sname}:conc_equals_per_100IEQ_min(n={pos_pairs})")

    if label_glitches:
        warnings.append(f"label_glitches:{len(label_glitches)}")
    if clamps:
        warnings.append("floor_clamp:" + ";".join(clamps))
    if unit_bugs:
        issues.append("unit_bug:" + ";".join(unit_bugs))

    return {
        "donor": donor,
        "file": str(path),
        "sheets": sheet_names,
        "fraction_counts": fraction_counts,
        "label_glitches": label_glitches,
        "clamps": clamps,
        "unit_bugs": unit_bugs,
        "has_ieq_prepost": has_ieq_prepost,
        "issues": issues,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 3. Oxygen Consumption Rate (OCR) QC
# ---------------------------------------------------------------------------

def check_ocr_file(path: Path) -> dict[str, Any]:
    donor = donor_from_path(path)
    issues: list[str] = []
    warnings: list[str] = []
    sheet_names: list[str] = []
    header_anomalies: list[str] = []
    cell_anomalies: list[str] = []
    var_factors: dict[str, str] = {}
    n_data = 0
    t_min: float | None = None
    t_max: float | None = None
    bad_dt = 0

    with zipfile.ZipFile(path, "r") as zf:
        shared = _read_shared_strings(zf)
        sheets = _read_workbook_sheets(zf)
        sheet_map = dict(sheets)
        sheet_names = [s for s, _ in sheets]

        if "Calculations" in sheet_map:
            data_sheet = "Calculations"
        elif "Sheet1" in sheet_map:
            data_sheet = "Sheet1"
            issues.append("sheet1_only_no_variable_factors")
        else:
            data_sheet = sheet_names[0] if sheet_names else ""
            issues.append(f"unexpected_sheets:{sheet_names}")

        if "Variable Factors" not in sheet_map and data_sheet != "Sheet1":
            issues.append("missing_sheet:Variable Factors")

        if "Variable Factors" in sheet_map:
            vf_rows = read_xlsx_sheet_rows(zf, sheet_map["Variable Factors"], shared, max_rows=20)
            for row in vf_rows:
                k = row_get(row, 0)
                v = row_get(row, 1)
                if k:
                    var_factors[k] = v
                    if "flow rate" in k.lower() and v and not re.search(r"[µuμ]l/min", v, re.I):
                        warnings.append(f"flow_rate_unit_missing:{v}")

        if data_sheet:
            rows = read_xlsx_sheet_rows(zf, sheet_map[data_sheet], shared)
            if len(rows) >= 2:
                r0 = rows[0]
                r1 = rows[1]
                for c in range(4):
                    h0 = row_get(r0, c)
                    h1 = row_get(r1, c)
                    if not h0:
                        header_anomalies.append(f"blank_header_col{c+1}")
                    if not h1:
                        header_anomalies.append(f"blank_unit_col{c+1}({h0 or 'blank'})")
            times: list[float] = []
            for r_idx, row in enumerate(rows[2:], start=3):
                if not row:
                    continue
                vals = [row_get(row, c) for c in range(4)]
                if all(v == "" for v in vals):
                    continue
                n_data += 1
                t_val = parse_float(vals[0])
                if t_val is not None:
                    times.append(t_val)
                elif vals[0]:
                    cell_anomalies.append(f"R{r_idx}C1:{vals[0][:40]}")
                for c in (1, 2, 3):
                    s = vals[c]
                    if s and parse_float(s) is None:
                        cell_anomalies.append(f"R{r_idx}C{c+1}:{s[:50]}")
            if times:
                t_min = min(times)
                t_max = max(times)
                for i in range(len(times) - 1):
                    dt = times[i + 1] - times[i]
                    if abs(dt - (1.0 / 6.0)) > 0.01:
                        bad_dt += 1

    if header_anomalies:
        issues.append("header_anomalies:" + ",".join(header_anomalies))
    if cell_anomalies:
        issues.append(f"non_numeric_data_cells:{len(cell_anomalies)}")
    if bad_dt:
        warnings.append(f"non_10s_dt_count:{bad_dt}")

    return {
        "donor": donor,
        "file": str(path),
        "sheets": sheet_names,
        "n_data_rows": n_data,
        "t_min": t_min,
        "t_max": t_max,
        "header_anomalies": header_anomalies,
        "cell_anomalies": cell_anomalies[:10],
        "n_cell_anomalies": len(cell_anomalies),
        "var_factors": var_factors,
        "issues": issues,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 4. Calcium Imaging QC + Duplicate-Trace Detection
# ---------------------------------------------------------------------------

def _norm_ca_condition(label: str) -> str:
    low = re.sub(r"\s+", " ", label.strip().lower())
    if not low:
        return "blank"
    if "pause" in low or "resume" in low:
        return "pause"
    if "10 second" in low or low == "10s":
        return "10s_event"
    if "kcl" in low:
        return "kcl"
    if "16.7" in low:
        return "g16.7+aam" if "aam" in low else "g16.7_no_aam"
    if "3mm" in low or "3 mm" in low or "g3" in low:
        return "g3+aam" if ("aam" in low or "g3," in low) else "g3_other"
    if "4mm glucose" in low or "4 mm glucose" in low:
        return "g4_anomaly"
    if "no substrat" in low:
        return "no_substrate"
    if "amino acid" in low or "aam" in low:
        return "aam"
    return f"other:{label[:30]}"


def check_calcium_files(paths: list[Path], dup_tol: float = 1e-6) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    # Keep numeric matrices in memory only for duplicate checking
    traces: list[tuple[str, str, int, list[list[float | None]]]] = []
    condition_counter: Counter[str] = Counter()
    sheet_counter: Counter[str] = Counter()
    filename_patterns: Counter[str] = Counter()

    for path in paths:
        donor = donor_from_path(path)
        if "_Run" in path.name:
            filename_patterns["_RunN_"] += 1
        elif "-Run" in path.name:
            filename_patterns["-RunN_"] += 1
        else:
            filename_patterns["other"] += 1

        issues: list[str] = []
        warnings: list[str] = []
        header_issues: list[str] = []
        seq_blocks: list[str] = []
        n_regions = 0
        first_region = ""
        sheet_name = ""
        cond_raw_seen: set[str] = set()
        matrix: list[list[float | None]] = []

        with zipfile.ZipFile(path, "r") as zf:
            shared = _read_shared_strings(zf)
            sheets = _read_workbook_sheets(zf)
            if not sheets:
                records.append({"donor": donor, "file": str(path), "issues": ["no_sheets"], "warnings": []})
                continue
            sheet_name, entry = sheets[0]
            sheet_counter[sheet_name] += 1
            if len(sheets) > 1:
                warnings.append(f"multi_sheet:{len(sheets)}")

            rows = read_xlsx_sheet_rows(zf, entry, shared)
            if len(rows) < 4:
                records.append({"donor": donor, "file": str(path), "issues": ["too_few_rows"], "warnings": []})
                continue

            r1 = rows[1]
            r2 = rows[2]
            max_col = max(max(r2.keys(), default=1), max(r1.keys(), default=1))
            region_cols = [c for c in range(2, max_col + 1) if row_get(r2, c)]
            n_regions = len(region_cols)
            first_region = row_get(r2, region_cols[0]) if region_cols else ""
            if first_region and not re.match(r"^region\s*1$", first_region, re.I):
                header_issues.append(f"first_region:{first_region}")

            r1_labels = [row_get(r1, c) for c in region_cols]
            bad_ratios = [x for x in r1_labels if x and x != "340/380"]
            if bad_ratios:
                header_issues.append(f"ratio_label_autofill:{bad_ratios}")

            prev_blk = None
            for row in rows[3:]:
                t_raw = parse_float(row_get(row, 0))
                cond = row_get(row, 1)
                if cond:
                    condition_counter[cond] += 1
                    cond_raw_seen.add(cond)
                    blk = _norm_ca_condition(cond)
                    if blk not in {"blank", "pause", "10s_event"} and blk != prev_blk:
                        seq_blocks.append(blk)
                        prev_blk = blk
                    if any(tok in cond.lower() for tok in ("mimx", "mixure", "substrat", "clicked button", "pause", "4mm glucose")):
                        if cond.lower() != "no substrate":
                            warnings.append(f"condition_anomaly:{cond[:45]}")
                    if blk == "g16.7_no_aam":
                        warnings.append("g16.7_omits_aam")

                if t_raw is None and not cond:
                    continue
                vals = [parse_float(row_get(row, c)) for c in region_cols]
                if any(v is not None for v in vals):
                    matrix.append(vals)

        if header_issues:
            issues.extend(header_issues)
        if not seq_blocks or seq_blocks[-1] != "kcl":
            warnings.append("missing_final_kcl")
        if "kcl" in seq_blocks and len(seq_blocks) >= 2 and seq_blocks[-1] == "kcl" and seq_blocks[-2] != "no_substrate":
            warnings.append("missing_pre_kcl_washout")
        if seq_blocks.count("g3+aam") > 1:
            warnings.append("repeated_g3_block")

        records.append({
            "donor": donor,
            "file": str(path),
            "sheet": sheet_name,
            "n_regions": n_regions,
            "first_region": first_region,
            "n_rows": len(matrix),
            "seq_blocks": seq_blocks,
            "issues": issues,
            "warnings": sorted(set(warnings)),
        })
        traces.append((donor, path.name, n_regions, matrix))

    # Pairwise duplicate-trace QC across all loaded files
    duplicates: list[dict[str, Any]] = []
    # Group by n_regions to match region columns identically without missing shifted row lengths
    by_nreg: dict[int, list[int]] = defaultdict(list)
    for idx, (_, _, n_reg, mat) in enumerate(traces):
        if n_reg >= 1 and len(mat) >= 50:
            by_nreg[n_reg].append(idx)

    for n_reg, idxs in by_nreg.items():
        for a_pos in range(len(idxs)):
            ia = idxs[a_pos]
            da, fa, _, ma = traces[ia]
            for b_pos in range(a_pos + 1, len(idxs)):
                ib = idxs[b_pos]
                db, fb, _, mb = traces[ib]
                min_r = min(len(ma), len(mb))
                if min_r < 50:
                    continue
                # Fast early-exit probes across rows 0, min_r//2, min_r-1 col 0
                ok_probe = True
                for pr in (0, min_r // 4, min_r // 2, (3 * min_r) // 4, min_r - 1):
                    va, vb = ma[pr][0], mb[pr][0]
                    if va is not None and vb is not None and abs(va - vb) > dup_tol:
                        ok_probe = False
                        break
                if not ok_probe:
                    continue

                overlap = 0
                matched = 0
                max_diff = 0.0
                first_val: float | None = None
                has_variance = False
                mismatch = False
                for r in range(min_r):
                    ra = ma[r]
                    rb = mb[r]
                    for c in range(n_reg):
                        va, vb = ra[c], rb[c]
                        if va is not None and vb is not None:
                            overlap += 1
                            if first_val is None:
                                first_val = va
                            elif abs(va - first_val) > 1e-4:
                                has_variance = True
                            d = abs(va - vb)
                            if d > dup_tol:
                                mismatch = True
                                break
                            matched += 1
                            if d > max_diff:
                                max_diff = d
                    if mismatch:
                        break
                if not mismatch and overlap >= 100 and has_variance:
                    duplicates.append({
                        "donor_a": da,
                        "file_a": fa,
                        "rows_a": len(ma),
                        "donor_b": db,
                        "file_b": fb,
                        "rows_b": len(mb),
                        "n_regions": n_reg,
                        "overlap_cells": overlap,
                        "matched_cells": matched,
                        "max_abs_diff": max_diff,
                        "scope": "within_donor" if da == db else "cross_donor",
                    })

    return {
        "n_files": len(paths),
        "n_donors": len({r["donor"] for r in records}),
        "filename_patterns": dict(filename_patterns),
        "sheet_names": dict(sheet_counter),
        "n_distinct_conditions": len(condition_counter),
        "duplicates": duplicates,
        "records": records,
    }


# ---------------------------------------------------------------------------
# Discovery & CLI
# ---------------------------------------------------------------------------

def discover_files(
    root: Path | None,
    subdir: Path,
    override: Path | None,
    ext: str,
) -> list[Path]:
    if override is not None:
        return sorted(p for p in override.rglob(f"*{ext}") if p.is_file() and not p.name.startswith("~$"))
    if root is None:
        return []
    found: list[Path] = []
    # Support both hpapdata/<DONOR>/<subdir> and direct folder layout
    for donor_dir in sorted(root.iterdir()):
        if not donor_dir.is_dir():
            continue
        target = donor_dir / subdir
        if target.is_dir():
            found.extend(p for p in sorted(target.glob(f"*{ext}")) if p.is_file() and not p.name.startswith("~$"))
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only QC auditor for HPAP islet physiology data.")
    ap.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Path to extracted hpapdata/ directory (containing HPAP-XXX/ folders).",
    )
    ap.add_argument("--upenn-dir", type=Path, default=None, help="Override directory for UPenn Perifusion CSVs.")
    ap.add_argument("--vanderbilt-dir", type=Path, default=None, help="Override directory for Vanderbilt Perifusion XLSX.")
    ap.add_argument("--ocr-dir", type=Path, default=None, help="Override directory for OCR XLSX.")
    ap.add_argument("--calcium-dir", type=Path, default=None, help="Override directory for Calcium Imaging XLSX.")
    ap.add_argument("--dup-tol", type=float, default=1e-6, help="Max abs diff for Calcium duplicate-trace detection.")
    ap.add_argument("--json-out", type=Path, default=None, help="Optional path to write full JSON QC report.")
    ap.add_argument("--strict", action="store_true", help="Exit with code 1 if any critical issues are found.")
    args = ap.parse_args()

    if not any([args.root, args.upenn_dir, args.vanderbilt_dir, args.ocr_dir, args.calcium_dir]):
        ap.error("Provide --root or at least one assay directory override.")

    report: dict[str, Any] = {}
    critical_count = 0

    # 1. UPenn Perifusion
    upenn_files = discover_files(args.root, UPENN_SUBDIR, args.upenn_dir, ".csv")
    if upenn_files:
        upenn_res = [check_upenn_file(p) for p in upenn_files]
        bom_donors = [r["donor"] for r in upenn_res if r.get("has_bom")]
        hdr_counts = Counter(r.get("header_variant", "unknown") for r in upenn_res)
        t159_donors = [r["donor"] for r in upenn_res if r.get("t_max") == 159.0]
        mixure_n = sum(1 for r in upenn_res if r.get("has_mixure_typo"))
        no_aam_donors = [r["donor"] for r in upenn_res if r.get("missing_aam_steps")]
        trail_blank = [r["donor"] for r in upenn_res if r.get("trailing_blank_rows", 0) > 0]
        win_bad = [r["donor"] for r in upenn_res if r.get("r_window_mismatches")]
        issue_n = sum(len(r["issues"]) for r in upenn_res)
        critical_count += issue_n
        report["upenn_perifusion"] = {
            "n_files": len(upenn_res),
            "bom_count": len(bom_donors),
            "header_variants": dict(hdr_counts),
            "t_20_to_159_count": len(t159_donors),
            "t_20_to_159_donors": t159_donors,
            "mixure_typo_files": mixure_n,
            "missing_aam_donors": no_aam_donors,
            "trailing_blank_donors": trail_blank,
            "r_window_mismatch_donors": win_bad,
            "content_counts": {
                k: sum(1 for r in upenn_res if r.get("content_present", {}).get(k))
                for k in ("dna", "ins", "gcg")
            },
            "details": upenn_res,
        }
        print(f"[UPenn Perifusion] files={len(upenn_res)} headers={dict(hdr_counts)} bom={len(bom_donors)}")
        print(f"  t=20..159={len(t159_donors)} mixure_typo={mixure_n} missing_aam={no_aam_donors} trailing_blank={trail_blank}")
        print(f"  r_window_mismatch={win_bad} content_populated={report['upenn_perifusion']['content_counts']}")

    # 2. Vanderbilt Perifusion
    vand_files = discover_files(args.root, VAND_SUBDIR, args.vanderbilt_dir, ".xlsx")
    if vand_files:
        vand_res = [check_vanderbilt_file(p) for p in vand_files]
        miss_ins = [r["donor"] for r in vand_res if "missing_sheet:Insulin Results" in r["issues"]]
        c3c13 = [r["donor"] for r in vand_res if any("C3:C13" in g for g in r["label_glitches"])]
        star_lbl = [r["donor"] for r in vand_res if any(g.endswith("*") for g in r["label_glitches"])]
        unit_bad = [r["donor"] for r in vand_res if r["unit_bugs"]]
        clamped = [(r["donor"], r["clamps"]) for r in vand_res if r["clamps"]]
        critical_count += sum(len(r["issues"]) for r in vand_res)
        report["vanderbilt_perifusion"] = {
            "n_files": len(vand_res),
            "missing_insulin_sheet": miss_ins,
            "c3_c13_donors": c3c13,
            "asterisk_label_donors": star_lbl,
            "unit_bug_donors": unit_bad,
            "floor_clamped_count": len(clamped),
            "floor_clamped_sample": clamped[:15],
            "details": vand_res,
        }
        print(f"[Vanderbilt Perifusion] files={len(vand_res)} missing_insulin={miss_ins}")
        print(f"  C3:C13_files={len(c3c13)} asterisk_labels={star_lbl} unit_bugs={unit_bad} floor_clamped={len(clamped)}")
        for d, cinfo in clamped[:10]:
            print(f"    clamp {d}: {cinfo}")

    # 3. OCR
    ocr_files = discover_files(args.root, OCR_SUBDIR, args.ocr_dir, ".xlsx")
    if ocr_files:
        ocr_res = [check_ocr_file(p) for p in ocr_files]
        s1_only = [r["donor"] for r in ocr_res if "sheet1_only_no_variable_factors" in r["issues"]]
        hdr_bad = [(r["donor"], r["header_anomalies"]) for r in ocr_res if r["header_anomalies"]]
        cell_bad = [(r["donor"], r["cell_anomalies"]) for r in ocr_res if r["n_cell_anomalies"] > 0]
        critical_count += sum(len(r["issues"]) for r in ocr_res)
        report["ocr"] = {
            "n_files": len(ocr_res),
            "sheet1_only_donors": s1_only,
            "header_anomaly_donors": hdr_bad,
            "non_numeric_cell_donors": cell_bad,
            "details": ocr_res,
        }
        print(f"[OCR] files={len(ocr_res)} sheet1_only={s1_only}")
        print(f"  header_anomalies={hdr_bad}")
        print(f"  non_numeric_cells={[(d, len(c), c[:2]) for d, c in cell_bad]}")

    # 4. Calcium Imaging
    ca_files = discover_files(args.root, CA_SUBDIR, args.calcium_dir, ".xlsx")
    if ca_files:
        ca_res = check_calcium_files(ca_files, dup_tol=args.dup_tol)
        hdr_bad = [(r["donor"], Path(r["file"]).name, r["issues"]) for r in ca_res["records"] if r["issues"]]
        critical_count += len(hdr_bad) + len(ca_res["duplicates"])
        report["calcium_imaging"] = ca_res
        print(
            f"[Calcium Imaging] files={ca_res['n_files']} donors={ca_res['n_donors']} "
            f"distinct_conditions={ca_res['n_distinct_conditions']}"
        )
        print(f"  filename_patterns={ca_res['filename_patterns']}")
        print(f"  header_issues={hdr_bad}")
        print(f"  duplicate_traces={len(ca_res['duplicates'])}")
        for dup in ca_res["duplicates"]:
            print(
                f"    DUP ({dup['scope']}): {dup['donor_a']}/{dup['file_a']} (r={dup['rows_a']}) vs "
                f"{dup['donor_b']}/{dup['file_b']} (r={dup['rows_b']}) "
                f"matched={dup['matched_cells']}/{dup['overlap_cells']} max_diff={dup['max_abs_diff']:.3e}"
            )

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Wrote JSON report to {args.json_out}")

    return 1 if (args.strict and critical_count > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
