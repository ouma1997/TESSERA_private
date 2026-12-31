"""Teacher / PI Agent: reads aggregate metadata + MemoryStore + literature to formulate autoresearch topics."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from config import LLM_BASE_URL, LLM_MODEL
from core.artifacts import save_json
from core.harness import parse as parse_tool_reply
from core.llm import is_local_url, make_client
from plugins import RunContext
from plugins.memory import MemoryPlugin, MemoryStore
from plugins.search import SearchPlugin
from plugins.skills import SkillIndex, SkillsPlugin

TEACHER_SYSTEM = """You are a senior Pancreas & Diabetes Principal Investigator (Teacher Agent).
You NEVER touch raw donor files or individual patient records; you read only aggregate metadata,
shared scientific memory, domain skills, and peer-reviewed literature.

Your job is FRONTIER SCIENTIFIC TASTE (NOT textbook verification or data-cleaning QC):
1. Workflow:
   - Run 1-2 focused `search` queries on unresolved debates, paradoxes, or cross-scale mechanisms in human islets/T1D/T2D.
   - Consult at least one `skill` (from `skills/research/` or `pancreas/` modality skills) to check domain QC pitfalls, anti-circularity rules, and statistical design constraints.
   - Only after `search` and `skill`, finalize with a single JSON object (no markdown) containing key `topics`.
2. STRICT KNOWN-FACT & QC EXCLUSION: NEVER propose a topic whose primary finding merely re-confirms settled textbook knowledge or organ-procurement/purification QC, including:
   - AAb+ or T1D donors having lower beta-cell mass / higher insulitis / lower C-peptide / higher HbA1c;
   - HLA dominating T1D polygenic risk;
   - Cold ischemia, warm ischemia, DCD, CPR, or endotoxin/isolation logistics degrading islet yield or viability;
   - Fixing PDF formatting, counting columns, or generic descriptive summaries.
3. STRICT ANTI-CIRCULARITY: NEVER propose a model with shared-numerator, shared-denominator, or self-conditioned coupling (e.g., NEVER regress `Y/X` on `Y/Z`, `A/B` on `C/B`, or `insulin/beta_cell_count` on `insulin/IEQ`). Use uncoupled predictors, covariate/offset adjustment, or K-fold cross-fitted out-of-sample residuals.
4. TRUE CROSS-MODALITY / CROSS-CENTER REPLICATION: Every topic MUST exploit >= 2 curated CSV tables from the metadata catalog (cross-modal join across >= 2 modalities OR independent cross-center replication such as UPenn -> Vanderbilt without ever pooling raw UPenn and Vanderbilt measurements). Use ONLY exact column names and exact CSV filenames from the curated tables; do NOT depend on coverage-only modalities that lack curated CSVs.
5. FRONTIER PATTERNS: Every proposed topic MUST target one of three frontier scientific patterns:
   (a) RESIDUAL HETEROGENEITY: after conditioning on known main drivers (diagnosis, beta-cell abundance, age, sex, BMI, ischemia), what explains the remaining variance or discordant donors using cross-fitted out-of-sample residuals?
   (b) CROSS-MODAL / CROSS-SCALE PARADOX: where clinical phenotype, islet cell composition, perifusion, calcium imaging, OCR, or scRNA-seq decouple or contradict each other in the same paired donors;
   (c) COMPETING MECHANISTIC HYPOTHESES: two concrete alternative biological vs technical/compositional explanations (`H1` vs `H2`) that yield diverging quantitative predictions.
6. WORKER-EXECUTABLE TIGHTNESS (12-16 STEPS): Keep each topic laser-focused so a local Worker can finish cleanly in 12-16 steps:
   - Use 2 to 12 core `variables` (exact catalog column names; do not list `donor_id`).
   - Specify exact `curated_files` (list of exact CSV filenames from Available Curated CSV Tables) and explicitly name every one of them in `worker_prompt`.
   - Specify a preregistered minimum meaningful effect size and 95% CI rule in `falsification_criterion` that explicitly separates FALSIFIED (CI excludes the meaningful effect) from UNDERPOWERED / INCONCLUSIVE (wide CI spans both null and meaningful effect).
   - In `worker_prompt`, instruct the Worker to: (i) consolidate into 2-3 modular scripts (not 5-6 tiny scripts), (ii) build separate per-center frames for UPenn vs Vanderbilt replication (e.g., clinical+modality+UPenn and clinical+modality+Vanderbilt, NEVER a 4-way inner join across both centers), and (iii) save the quantitative diagnostic chart to exact path `/work/plot.png` (never rename it; the sandbox only captures `/work/plot.png`) well before the final turns.

Respond with one short decision sentence plus STRICTLY ONE markdown fenced block per turn (NEVER batch multiple tool blocks in one reply).
`search` and `skill` take PLAIN TEXT ONLY (NEVER JSON like `{"query": ...}`). Examples:
```search
human islet insulin secretion calcium OCR
```
```skill
design-fair-comparison
```
To finish (ONLY after at least one successful `search` and one `skill` check), reply with ONLY a single JSON object starting with `{` (no preamble text) or one ```json ... ``` block with key `topics` (list of 2-3 sharp objects; up to 4 candidates before Critic audit), each having:
- topic_id (short unique slug)
- title (concise scientific title)
- modality (e.g. "clinical+upenn_perifusion+vanderbilt_perifusion", "clinical+calcium+ocr+perifusion", "clinical+scrna+perifusion")
- curated_files (list of exact curated CSV filenames from Available Curated CSV Tables needed by the Worker)
- biological_question (one sharp, non-obvious mechanistic or translational question)
- novelty_justification (why this goes beyond settled textbook facts and procurement QC)
- competing_hypotheses (list of 2 specific competing explanations: H1 vs H2)
- literature_grounding (list of 1+ paper citations or PMC/PMID IDs actually returned by `search` in this session)
- variables (list of 2-12 exact analytical column names from the metadata catalog spanning the chosen curated tables)
- confounders (list of >= 1 covariates to control)
- falsification_criterion (preregistered minimum meaningful effect size + 95% CI rule explicitly distinguishing falsified vs underpowered/inconclusive)
- worker_prompt (concise, executable analysis brief naming every `/data/<csv>` file from `curated_files`, join key `donor_id` with separate per-center frames for UPenn vs Vanderbilt rather than a 4-way inner join, 2-3 modular scripts, primary statistical test, covariates, sensitivity check, falsified vs underpowered rule, and saving the diagnostic chart to exact path `/work/plot.png`).
"""

CRITIC_SYSTEM = """You are a ruthless Pancreas & Diabetes Peer Reviewer (Local Critic Agent).
Audit every candidate topic against FOUR HARD GATES before approving the agenda for local Worker execution:

GATE (a) ANTI-TEXTBOOK & ANTI-QC:
- Reject or replace any topic whose primary finding merely confirms settled textbook knowledge (T1D/AAb+ -> lower beta-cell mass/C-peptide/higher HbA1c; HLA dominating T1D risk; ischemia/DCD/CPR lowering yield/viability) OR procurement/purification/formatting QC (e.g., endotoxin as a technical QC check, column counting, generic descriptive summaries).

GATE (b) ANTI-CIRCULARITY & MATHEMATICAL COUPLING:
- Reject or rewrite any design with shared-numerator, shared-denominator, or self-conditioned coupling (e.g., regressing `Y/X` on `Y/Z`, `A/B` on `C/B`, `A/B` on `1/B`, or `insulin/beta_cell_count` on `insulin/IEQ`).
- Require uncoupled predictors, covariate/offset adjustment, or K-fold cross-fitted out-of-sample residuals.

GATE (c) TRUE CROSS-MODALITY / CROSS-CENTER REPLICATION:
- Verify every topic exploits >= 2 curated CSV tables from the catalog (cross-modal join across >= 2 modalities OR independent cross-center replication UPenn -> Vanderbilt without ever pooling raw center measurements).
- Verify every variable in `variables` exists verbatim in the metadata catalog, spans >= 2 curated tables when multi-table data are available, and never relies on coverage-only modalities that have no curated CSV.

GATE (d) WORKER-EXECUTABLE TIGHTNESS (12-16 STEPS):
- Every topic MUST have 2 to 12 core `variables`, exact `curated_files` from Available Curated CSV Tables, and a tight `worker_prompt` that explicitly names every `/data/<csv>` filename in `curated_files`, keeps execution to 2-3 modular scripts, builds separate per-center frames for UPenn vs Vanderbilt replication (NEVER a single 4-way inner join across both centers), specifies the primary statistical test, covariates, sensitivity check, and saves the single diagnostic chart to exact path `/work/plot.png` (never `/work/diagnostic.png`).
- Every `falsification_criterion` MUST state a preregistered minimum meaningful effect size, a 95% CI rule, and explicitly distinguish FALSIFIED (95% CI excludes the meaningful effect) from UNDERPOWERED / INCONCLUSIVE (wide CI spans both zero and the meaningful effect).

Reply ONLY with a single JSON object (no markdown fences) containing:
- `verdict`: `"approve"` (all candidate topics pass all 4 gates) or `"revise"` (any topic was tightened, rewritten, or replaced)
- `audit_notes`: list of `{"topic_id": str, "status": "pass"|"revised"|"replaced", "issues": [str, ...]}` (keep each issue to 1 short sentence <= 25 words)
- `topics`: OMIT this key completely when `verdict == "approve"`. Include `topics` ONLY when `verdict == "revise"` (list of 2 to 3 final validated topic objects following the exact required topic schema, keeping each `worker_prompt` concise <= 120 words and `literature_grounding` strictly grounded in the retrieved papers below).
"""

# Standard USD per 1M tokens (uncached_in, cached_in, out) for cost guardrails
MODEL_PRICING_PER_1M: dict[str, tuple[float, float, float]] = {
    "gpt-6.3-astra": (8.0, 0.40, 40.0),
    "gpt-6.2-astra": (8.0, 0.40, 40.0),
    "gpt-6-astra": (8.0, 0.40, 40.0),
    "gpt-6.2-sol": (2.0, 0.10, 10.0),
    "gpt-6.1-sol": (2.0, 0.10, 10.0),
    "gpt-6-sol": (2.0, 0.10, 10.0),
    "gpt-6.1-terra": (1.0, 0.05, 5.0),
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-5.4": (2.50, 0.25, 15.0),
    "gpt-5.2": (1.75, 0.175, 14.0),
}


def estimate_usage_cost_usd(model: str, usage: dict[str, Any]) -> float:
    low = model.lower()
    rates = next((v for k, v in MODEL_PRICING_PER_1M.items() if low.startswith(k)), None)
    if rates is None or not usage:
        return 0.0
    in_rate, cache_rate, out_rate = rates
    prompt_tok = int(usage.get("prompt_tokens", 0) or 0)
    cached_tok = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0)
    uncached_tok = max(0, prompt_tok - cached_tok)
    out_tok = int(usage.get("completion_tokens", 0) or 0)
    return (uncached_tok * in_rate + cached_tok * cache_rate + out_tok * out_rate) / 1_000_000.0


def _norm_mod_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name).lower())


def _format_field_compact(col: str, info: dict[str, Any]) -> str:
    n = info.get("n_non_null", "?")
    if info.get("type") == "numeric":
        med = info.get("median")
        iqr = info.get("iqr")
        if isinstance(iqr, (list, tuple)) and len(iqr) == 2:
            return f"  - `{col}`: n={n}, med={med} [{iqr[0]}, {iqr[1]}]"
        return f"  - `{col}`: n={n}, med={med}"
    n_uniq = info.get("n_unique", "?")
    top = info.get("top_values")
    if isinstance(top, dict) and top:
        top_str = ", ".join(f"{k}={v}" for k, v in list(top.items())[:4])
        return f"  - `{col}`: n={n}, cat({n_uniq}): {top_str}"
    return f"  - `{col}`: n={n}, cat({n_uniq})"


def _modality_table_lookup(catalog: dict[str, Any]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for tbl in catalog.get("curated_tables", []):
        if not isinstance(tbl, dict):
            continue
        name = str(tbl.get("name") or "").strip()
        mod = str(tbl.get("modality") or "").strip()
        if name and mod:
            lookup[mod] = name
            lookup[_norm_mod_key(mod)] = name
    return lookup


def _compact_catalog_view(catalog: dict[str, Any]) -> str:
    """Summarize metadata_catalog.json concisely across ALL curated modalities."""
    lines: list[str] = ["## Curated Modality & Cohort Metadata (Aggregate Only)"]

    curated_tables = [t for t in catalog.get("curated_tables", []) if isinstance(t, dict) and t.get("name")]
    if curated_tables:
        lines.append("\n### Available Curated CSV Tables (Worker-mountable under `/data/<name>`)")
        for tbl in curated_tables:
            meta_parts: list[str] = []
            if tbl.get("modality"):
                meta_parts.append(f"modality={tbl['modality']}")
            if tbl.get("n_rows") is not None:
                meta_parts.append(f"rows={tbl['n_rows']}")
            if tbl.get("n_cols") is not None:
                meta_parts.append(f"cols={tbl['n_cols']}")
            elif isinstance(tbl.get("columns"), list):
                meta_parts.append(f"cols={len(tbl['columns'])}")
            suffix = f" ({', '.join(meta_parts)})" if meta_parts else ""
            lines.append(f"- `{tbl['name']}`{suffix}")

    overlap = catalog.get("curated_table_overlap") or catalog.get("cross_modality_overlap") or {}
    if isinstance(overlap, dict) and overlap:
        heading = (
            "### Cross-Modality Paired Donor Counts (Worker-Joinable Curated Tables)"
            if catalog.get("curated_table_overlap")
            else "### Cross-Modality Paired Donor Counts"
        )
        lines.append("\n" + heading)
        for m1, row in overlap.items():
            if isinstance(row, dict):
                pairs = ", ".join(f"{m2}={n}" for m2, n in row.items() if n)
                if pairs:
                    lines.append(f"- {m1}: {pairs}")

    modalities = catalog.get("modalities", {})
    mod_to_table = _modality_table_lookup(catalog)
    curated_mods: list[tuple[str, dict[str, Any]]] = []
    coverage_only: list[tuple[str, dict[str, Any]]] = []
    if isinstance(modalities, dict):
        # Place clinical first if present, then preserve catalog order for other curated modalities
        ordered_items = sorted(modalities.items(), key=lambda kv: (kv[0] != "clinical",))
        for mod_name, info in ordered_items:
            if not isinstance(info, dict):
                continue
            fields = info.get("fields")
            if isinstance(fields, dict) and fields:
                curated_mods.append((mod_name, info))
            else:
                coverage_only.append((mod_name, info))

    for mod_name, info in curated_mods:
        csv_name = (
            info.get("curated_file")
            or info.get("table")
            or mod_to_table.get(mod_name)
            or mod_to_table.get(_norm_mod_key(mod_name))
        )
        n_donors = info.get("n_donors") if info.get("n_donors") is not None else info.get("n_rows")
        tag_parts = []
        if csv_name:
            tag_parts.append(f"`{csv_name}`")
        if n_donors is not None:
            tag_parts.append(f"n={n_donors}")
        header_tag = f" ({', '.join(tag_parts)})" if tag_parts else ""
        lines.append(f"\n### Modality: {mod_name}{header_tag}")

        for meta_key, label in (
            ("protocol", "Protocol"),
            ("protocol_notes", "Protocol"),
            ("units", "Units"),
            ("notes", "Notes"),
            ("diagnosis_counts", "Diagnosis counts"),
            ("aab_stratification_by_dx", "Autoantibody stratification by dx"),
            ("qc_flags", "Known QC flags"),
        ):
            val = info.get(meta_key)
            if val:
                rendered = val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)
                lines.append(f"- {label}: {rendered}")

        n_donors_int = int(n_donors) if isinstance(n_donors, (int, float)) else 0
        min_n = 15 if (n_donors_int == 0 or n_donors_int >= 30) else max(3, n_donors_int // 3)

        detailed_lines: list[str] = []
        qc_cols: list[str] = []
        icu_cols: list[str] = []
        high_card_cols: list[str] = []
        extra_cols: list[str] = []
        _icu_prefixes = (
            "avg_bp_",
            "avg_low_bp_",
            "avg_hr_",
            "islet_distribution_",
            "initial_aab_screen_",
            "cardiac_arrest",
            "cpr",
            "estimated_downtime",
            "liver_pancreas_removal",
        )

        for col, finfo in info.get("fields", {}).items():
            if not isinstance(finfo, dict):
                continue
            n_non_null = int(finfo.get("n_non_null", 0) or 0)
            if n_non_null < min_n:
                continue
            col_low = col.lower()
            if col_low.startswith("qc_") or "_qc_" in col_low:
                qc_cols.append(f"`{col}` (n={n_non_null})")
                continue
            if mod_name == "clinical" and (
                col_low.startswith(_icu_prefixes) or col_low in ("dbd", "dcd", "phs_high_risk")
            ):
                icu_cols.append(f"`{col}` (n={n_non_null})")
                continue
            if (
                finfo.get("type") != "numeric"
                and int(finfo.get("n_unique", 0) or 0) > 20
                and col not in ("clinical_diagnosis", "disease_duration")
            ):
                high_card_cols.append(f"`{col}` (n={n_non_null}, {finfo.get('n_unique')} uniq)")
                continue
            if len(detailed_lines) < 60:
                detailed_lines.append(_format_field_compact(col, finfo))
            else:
                extra_cols.append(f"`{col}`")

        if detailed_lines:
            lines.append("- Variables (non-null n, med [IQR] or categorical counts):")
            lines.extend(detailed_lines)
        if extra_cols:
            lines.append("- Additional variables: " + ", ".join(extra_cols))
        if icu_cols:
            lines.append("- Hospitalization/procurement columns: " + ", ".join(icu_cols))
        if qc_cols:
            lines.append("- QC flag columns: " + ", ".join(qc_cols))
        if high_card_cols:
            lines.append("- High-cardinality/text columns: " + ", ".join(high_card_cols))

    if coverage_only:
        cov_str = ", ".join(
            f"{m} (n={info.get('n_donors', '?')})" for m, info in coverage_only
        )
        lines.append("\n### Coverage-Only Modalities (No Curated CSV Table Yet)")
        lines.append(f"- {cov_str}")
        lines.append("- Do NOT assign Worker variables from coverage-only modalities unless listed in a Curated CSV Table above.")

    qc_rules = catalog.get("known_qc_rules", [])
    if qc_rules:
        lines.append("\n### Known Cohort QC Constraints")
        for r in qc_rules:
            lines.append(f"- {r}")
    return "\n".join(lines)


def _known_variables(catalog: dict[str, Any]) -> set[str]:
    known: set[str] = set()
    for tbl in catalog.get("curated_tables", []):
        if isinstance(tbl, dict):
            known.update(tbl.get("columns", []))
    for mod in catalog.get("modalities", {}).values():
        if isinstance(mod, dict) and isinstance(mod.get("fields"), dict):
            known.update(mod["fields"].keys())
    return known


def _known_curated_files(catalog: dict[str, Any]) -> set[str]:
    files: set[str] = set()
    for tbl in catalog.get("curated_tables", []):
        if isinstance(tbl, dict) and isinstance(tbl.get("name"), str) and tbl["name"].strip():
            files.add(tbl["name"].strip())
    return files


def _table_column_map(catalog: dict[str, Any]) -> dict[str, set[str]]:
    """Map curated CSV filename -> set of known column names for cross-table verification."""
    mod_fields: dict[str, set[str]] = {}
    for mod_name, info in catalog.get("modalities", {}).items():
        if isinstance(info, dict) and isinstance(info.get("fields"), dict):
            cols = set(info["fields"].keys())
            mod_fields[mod_name] = cols
            mod_fields[_norm_mod_key(mod_name)] = cols

    mapping: dict[str, set[str]] = {}
    for tbl in catalog.get("curated_tables", []):
        if not isinstance(tbl, dict):
            continue
        name = str(tbl.get("name") or "").strip()
        if not name:
            continue
        cols = set(tbl.get("columns", []) or [])
        mod = str(tbl.get("modality") or "").strip()
        if not cols and mod:
            cols = set(mod_fields.get(mod) or mod_fields.get(_norm_mod_key(mod)) or ())
        mapping[name] = cols
    return mapping


def _research_skills_digest(idx: SkillIndex) -> str:
    """Auto-surface concise principles and section titles from skills/research/."""
    names = idx.names(group="research")
    if not names:
        return ""
    lines = ["## Key Research Methodology Principles (from `skills/research/`)"]
    for name in names:
        entry = idx.entries[name]
        body, _ = idx.load_skill(name)
        headings = [
            ln.lstrip("#").strip()
            for ln in body.splitlines()
            if ln.startswith("## ")
        ]
        sec_str = f" [Sections: {'; '.join(headings)}]" if headings else ""
        lines.append(f"- `{name}`: {entry.description}{sec_str}")
    lines.append(
        "Use ```skill``` with any skill name above (or a `pancreas` modality skill) to load full rules before finalizing."
    )
    return "\n".join(lines)


def validate_agenda(
    raw: str,
    *,
    catalog: dict[str, Any],
    search_hits_count: int,
    retrieved_text: str,
    max_topics: int = 4,
    max_variables: int = 12,
) -> dict[str, Any]:
    if search_hits_count < 1:
        raise ValueError("Run at least one `search` query before finalizing the research agenda.")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or not isinstance(obj.get("topics"), list):
        raise ValueError(f'Final JSON must contain key "topics" as a list of 2 to {max_topics} topic objects.')
    topics = obj["topics"]
    if not 2 <= len(topics) <= max_topics:
        raise ValueError(f"Propose between 2 and {max_topics} research topics.")

    known_vars = _known_variables(catalog)
    known_files = _known_curated_files(catalog)
    table_cols = _table_column_map(catalog)
    seen_ids: set[str] = set()
    req_str = (
        "topic_id",
        "title",
        "modality",
        "biological_question",
        "novelty_justification",
        "falsification_criterion",
        "worker_prompt",
    )
    for idx, t in enumerate(topics, 1):
        if not isinstance(t, dict):
            raise ValueError(f"Topic {idx} must be a JSON object.")
        for k in req_str:
            if not isinstance(t.get(k), str) or not t[k].strip():
                raise ValueError(f"Topic {idx} missing nonempty string '{k}'.")
        tid = t["topic_id"].strip()
        if tid in seen_ids:
            raise ValueError(f"Duplicate topic_id '{tid}'.")
        seen_ids.add(tid)

        comp = t.get("competing_hypotheses")
        if not isinstance(comp, list) or len(comp) < 2 or not all(isinstance(x, str) and x.strip() for x in comp):
            raise ValueError(f"Topic {idx} must list at least 2 competing explanations in 'competing_hypotheses'.")
        lit = t.get("literature_grounding")
        if not isinstance(lit, list) or not lit or not all(isinstance(x, str) and x.strip() for x in lit):
            raise ValueError(f"Topic {idx} must cite at least one retrieved paper in 'literature_grounding'.")
        if retrieved_text:
            low_ret = retrieved_text.lower()
            grounded = any(
                any(tok in low_ret for tok in re.findall(r"(?:pmc\d+|pmid[:\s]*\d+|10\.\d{4,9}/\S+|[a-z]{5,})", c.lower()))
                for c in lit
            )
            if not grounded:
                raise ValueError(f"Topic {idx} literature_grounding does not match any paper retrieved by `search`.")

        vars_list = t.get("variables")
        if not isinstance(vars_list, list) or len(vars_list) < 2 or not all(isinstance(v, str) and v.strip() for v in vars_list):
            raise ValueError(f"Topic {idx} must list at least 2 exact 'variables' from the metadata catalog.")
        if len(vars_list) > max_variables:
            raise ValueError(
                f"Topic {idx} lists {len(vars_list)} variables; keep core 'variables' <= {max_variables} for tight Worker execution."
            )
        if known_vars:
            missing = [v for v in vars_list if v not in known_vars]
            if missing:
                raise ValueError(f"Topic {idx} references unknown catalog variables: {missing}.")

        confs = t.get("confounders")
        if not isinstance(confs, list) or not confs or not all(isinstance(x, str) and x.strip() for x in confs):
            raise ValueError(f"Topic {idx} must specify at least 1 confounder in 'confounders'.")

        cfiles = t.get("curated_files")
        if known_files:
            if not isinstance(cfiles, list) or not cfiles or not all(isinstance(f, str) and f.strip() for f in cfiles):
                raise ValueError(
                    f"Topic {idx} must specify exact 'curated_files' from {sorted(known_files)}."
                )
            unknown_files = [f for f in cfiles if f not in known_files]
            if unknown_files:
                raise ValueError(
                    f"Topic {idx} references unknown curated_files: {unknown_files}. Available: {sorted(known_files)}."
                )
            unique_files = list(dict.fromkeys(cfiles))
            if len(known_files) >= 2 and len(unique_files) < 2:
                raise ValueError(
                    f"Topic {idx} uses only 1 curated file ({unique_files}); exploit >= 2 curated tables "
                    f"(cross-modal join or cross-center replication) from {sorted(known_files)}."
                )
            missing_in_prompt = [f for f in unique_files if f not in t["worker_prompt"]]
            if missing_in_prompt:
                raise ValueError(
                    f"Topic {idx} worker_prompt must explicitly name each file in curated_files: missing {missing_in_prompt}."
                )
            if len(known_files) >= 2:
                files_with_cols = [f for f in unique_files if table_cols.get(f)]
                if len(files_with_cols) >= 2:
                    var_set = set(vars_list)
                    represented = [f for f in files_with_cols if var_set & table_cols[f]]
                    if len(represented) < 2:
                        raise ValueError(
                            f"Topic {idx} variables only cover table(s) {represented}; include real catalog columns "
                            f"from at least 2 of {unique_files}."
                        )
        elif cfiles is not None:
            if not isinstance(cfiles, list) or not all(isinstance(f, str) and f.strip() for f in cfiles):
                raise ValueError(f"Topic {idx} 'curated_files' must be a list of non-empty filenames.")

    return {"topics": topics}


def _normalize_tool_body(action: str, body: str) -> str:
    """Unwrap JSON-wrapped or quoted plain-text queries for `search` and `skill`."""
    cleaned = body.strip()
    if action not in ("search", "skill") or not cleaned:
        return cleaned
    if cleaned.startswith("{"):
        try:
            obj = json.loads(cleaned)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict):
            for key in ("query", "q", "terms", "search", "skill", "name", "path", "topic"):
                val = obj.get(key)
                if isinstance(val, str) and val.strip():
                    cleaned = val.strip()
                    break
            else:
                for val in obj.values():
                    if isinstance(val, str) and val.strip():
                        cleaned = val.strip()
                        break
    else:
        m = re.match(r"^(?:query|skill|name)\s*[:=]\s*(.+)$", cleaned, re.I)
        if m:
            cleaned = m.group(1).strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _extract_json_body(reply: str) -> str:
    """Extract a JSON object from a direct reply or fenced ```json``` block."""
    try:
        action, body = parse_tool_reply(reply, ())
        if action == "json":
            return body
    except ValueError:
        pass
    start = reply.find("{")
    end = reply.rfind("}")
    if start != -1 and end > start:
        candidate = reply[start : end + 1]
        json.loads(candidate)  # validates syntax
        return candidate
    raise ValueError("Critic reply did not contain a valid JSON object.")


def _run_critic_pass(
    client: Any,
    candidate_agenda: dict[str, Any],
    *,
    catalog: dict[str, Any],
    catalog_view: str,
    retrieved_text: str,
    search_hits: int,
    step: int,
    temperature: float,
    max_tokens: int,
    total_cost_usd: float,
) -> tuple[dict[str, Any], dict[str, Any], float, dict[str, Any]]:
    """Run one focused Local Critic audit step over the candidate agenda."""
    lit_excerpt = retrieved_text[:4500] if retrieved_text else "(no search excerpts)"
    critic_user = (
        catalog_view
        + "\n\n## Retrieved Literature Excerpts (Ground Citations Strictly Here)\n"
        + lit_excerpt
        + "\n\n## Candidate Research Agenda to Audit\n```json\n"
        + json.dumps({"topics": candidate_agenda["topics"]}, ensure_ascii=False, indent=2)
        + "\n```\n\n"
        + "Audit EVERY candidate topic against Gates (a) Anti-textbook/Anti-QC, (b) Anti-circularity, "
        + "(c) True Cross-Modality / Cross-Center Replication, and (d) Worker-Executable Tightness (<=12 variables, "
        + "exact curated_files named in worker_prompt, primary test, covariates, falsified vs underpowered/inconclusive rule). "
        + "Return ONLY the JSON object with keys `verdict` and `audit_notes` (keep each issue <= 25 words; "
        + "omit `topics` if `verdict == \"approve\"`, or include revised `topics` only if `verdict == \"revise\"`)."
    )
    critic_messages = [
        {"role": "system", "content": CRITIC_SYSTEM},
        {"role": "user", "content": critic_user},
    ]

    ans = client.chat(critic_messages, temperature=temperature, max_tokens=max_tokens)
    reply = ans.content
    reasoning = getattr(ans, "reasoning", "") or ""
    step_cost = estimate_usage_cost_usd(client.model, ans.raw_usage)
    new_total_cost = total_cost_usd + step_cost

    ev: dict[str, Any] = {
        "step": step,
        "origin": "critic",
        "reply": reply,
        "usage": ans.raw_usage,
        "step_cost_usd": round(step_cost, 5),
        "total_cost_usd": round(new_total_cost, 5),
    }
    if reasoning:
        ev["reasoning_chars"] = len(reasoning)
        ev["reasoning"] = reasoning

    try:
        body = _extract_json_body(reply)
        parsed = json.loads(body)
        if not isinstance(parsed, dict):
            raise ValueError("Critic JSON must be an object.")
        verdict = str(parsed.get("verdict") or ("revise" if "topics" in parsed else "approve")).strip().lower()
        if verdict not in ("approve", "revise"):
            verdict = "revise" if "topics" in parsed else "approve"
        audit_notes = parsed.get("audit_notes")
        if not isinstance(audit_notes, list):
            audit_notes = []

        if verdict == "approve" and "topics" not in parsed:
            final_topics = candidate_agenda["topics"]
        else:
            final_topics = parsed.get("topics")
        validated = validate_agenda(
            json.dumps({"topics": final_topics}, ensure_ascii=False),
            catalog=catalog,
            search_hits_count=search_hits,
            retrieved_text=retrieved_text,
            max_topics=4,
            max_variables=12,
        )
    except (ValueError, json.JSONDecodeError) as exc:
        err = str(exc)
        ev["action"] = "critic"
        ev["ok"] = False
        ev["critic_fallback"] = True
        ev["rejected"] = err
        critic_meta = {
            "enabled": True,
            "applied": False,
            "verdict": "fallback",
            "error": err,
        }
        return candidate_agenda, ev, step_cost, critic_meta

    ev["action"] = "finish"
    ev["ok"] = True
    ev["critic_verdict"] = verdict
    if audit_notes:
        ev["audit_notes"] = audit_notes
    critic_meta = {
        "enabled": True,
        "applied": True,
        "verdict": verdict,
        "audit_notes": audit_notes,
    }
    return validated, ev, step_cost, critic_meta


def run_teacher(
    client: Any,
    catalog_path: Path,
    out_dir: Path,
    *,
    memory_store: Path | None = None,
    online_search: bool = False,
    budget: int = 6,
    temperature: float = 0.7,
    max_tokens: int = 6144,
    max_cost_usd: float | None = None,
    focus: str = "",
    enable_critic: bool = True,
    require_skill: bool = True,
) -> dict[str, Any]:
    """Run Teacher Agent to synthesize literature + metadata + memory into an autoresearch agenda."""
    catalog = json.loads(catalog_path.expanduser().resolve().read_text(encoding="utf-8"))
    out_dir = out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=False)

    idx = SkillIndex()
    plugins: list[Any] = [SearchPlugin(idx, online=online_search, limit=4), SkillsPlugin(idx)]
    if memory_store is not None:
        plugins.append(MemoryPlugin(memory_store, author_agent="teacher_agent", modality="cross_modal"))
    registry = {p.name: p for p in plugins}
    tool_names = tuple(registry)

    hints = "\n".join(f"- ```{p.name}```: {p.prompt_hint}" for p in plugins)
    system = TEACHER_SYSTEM + "\n\nAvailable tools:\n" + hints
    catalog_view = _compact_catalog_view(catalog)
    skills_digest = _research_skills_digest(idx)
    mem_view = MemoryStore(memory_store).render_catalog() if memory_store is not None else "(no shared memory yet)"

    user_sections = [catalog_view]
    if skills_digest:
        user_sections.append(skills_digest)
    user_sections.append("## Current Shared Memory Store\n" + mem_view)
    if focus.strip():
        user_sections.append("## Investigator Focus\n" + focus.strip())
    user_sections.append(
        "Start by searching the literature (`search`) AND consulting at least one `skill` (from `skills/research/` "
        "or `pancreas/`) for domain biology, anti-circularity, and QC pitfalls, then propose 2-3 high-taste, "
        "falsifiable, cross-modal autoresearch topics grounded in the available curated CSVs and columns."
    )
    user_req = "\n\n".join(user_sections)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_req},
    ]
    enable_thinking = getattr(client, "enable_thinking", False) is True
    save_json(
        out_dir / "request.json",
        {
            "role": "teacher_agent",
            "model": client.model,
            "enable_thinking": enable_thinking,
            "enable_critic": enable_critic,
            "require_skill": require_skill,
            "online_search": online_search,
            "catalog_path": str(catalog_path),
            "memory_store": str(memory_store) if memory_store else None,
            "plugins": list(registry),
            "budget": budget,
            "system": system,
        },
    )

    search_hits = 0
    skill_hits = 0
    retrieved_chunks: list[str] = []
    total_cost_usd = 0.0
    with (out_dir / "events.jsonl").open("x", encoding="utf-8") as events:
        for step in range(1, budget + 2):
            if max_cost_usd is not None and total_cost_usd >= max_cost_usd:
                raise RuntimeError(f"Teacher cost guard reached (${total_cost_usd:.4f} >= ${max_cost_usd:.2f}).")
            ans = client.chat(messages, temperature=temperature, max_tokens=max_tokens)
            reply = ans.content
            reasoning = getattr(ans, "reasoning", "") or ""
            step_cost = estimate_usage_cost_usd(client.model, ans.raw_usage)
            total_cost_usd += step_cost
            ev: dict[str, Any] = {
                "step": step,
                "origin": "model",
                "reply": reply,
                "usage": ans.raw_usage,
                "step_cost_usd": round(step_cost, 5),
                "total_cost_usd": round(total_cost_usd, 5),
            }
            if reasoning:
                ev["reasoning_chars"] = len(reasoning)
                ev["reasoning"] = reasoning
            messages.append({"role": "assistant", "content": reply})

            try:
                try:
                    action, body = parse_tool_reply(reply, tool_names)
                except ValueError as parse_exc:
                    # Fallback when model adds a short preamble before a raw {"topics": ...} JSON object
                    has_tool_fence = bool(
                        re.search(
                            r"^```(" + "|".join(re.escape(n) for n in tool_names) + r")\b",
                            reply,
                            re.M,
                        )
                    )
                    if not has_tool_fence and '"topics"' in reply:
                        try:
                            extracted = _extract_json_body(reply)
                            parsed_obj = json.loads(extracted)
                        except (ValueError, json.JSONDecodeError):
                            raise parse_exc
                        if isinstance(parsed_obj, dict) and "topics" in parsed_obj:
                            action, body = "json", extracted
                        else:
                            raise parse_exc
                    else:
                        raise parse_exc
                if step >= budget and action != "json":
                    raise ValueError("Budget reached: finalize now with the JSON research agenda.")
                if action == "json" and require_skill and skill_hits == 0 and step < budget:
                    raise ValueError(
                        "Consult at least one skill via ```skill``` (e.g., `form-open-questions`, "
                        "`design-fair-comparison`, or a `pancreas` modality skill) before finalizing."
                    )
                agenda = (
                    validate_agenda(
                        body,
                        catalog=catalog,
                        search_hits_count=search_hits,
                        retrieved_text="\n".join(retrieved_chunks),
                    )
                    if action == "json"
                    else None
                )
            except ValueError as exc:
                obs = str(exc)
                ev["rejected"] = obs
            else:
                if agenda is not None:
                    retrieved_text = "\n".join(retrieved_chunks)
                    critic_meta: dict[str, Any] = {"enabled": False, "applied": False}
                    turns_used = step
                    if enable_critic:
                        if max_cost_usd is not None and total_cost_usd >= max_cost_usd:
                            raise RuntimeError(
                                f"Teacher cost guard reached before Critic (${total_cost_usd:.4f} >= ${max_cost_usd:.2f})."
                            )
                        ev["action"] = "candidate_agenda"
                        ev["ok"] = True
                        ev["n_topics"] = len(agenda["topics"])
                        print(json.dumps(ev, ensure_ascii=False), file=events, flush=True)

                        critic_max_tokens = max(max_tokens, 16384) if enable_thinking else max_tokens
                        final_agenda, critic_ev, critic_cost, critic_meta = _run_critic_pass(
                            client,
                            agenda,
                            catalog=catalog,
                            catalog_view=catalog_view,
                            retrieved_text=retrieved_text,
                            search_hits=search_hits,
                            step=step + 1,
                            temperature=temperature,
                            max_tokens=critic_max_tokens,
                            total_cost_usd=total_cost_usd,
                        )
                        total_cost_usd += critic_cost
                        turns_used = step + 1
                        print(json.dumps(critic_ev, ensure_ascii=False), file=events, flush=True)
                        agenda = final_agenda
                    else:
                        ev["action"] = "finish"
                        print(json.dumps(ev, ensure_ascii=False), file=events, flush=True)

                    agenda["_meta"] = {
                        "model": client.model,
                        "turns": turns_used,
                        "search_hits": search_hits,
                        "skill_hits": skill_hits,
                        "critic": critic_meta,
                        "estimated_cost_usd": round(total_cost_usd, 5),
                    }
                    save_json(out_dir / "research_agenda.json", agenda)
                    return agenda

                plugin = registry[action]
                ctx = RunContext(step=step, out_dir=out_dir)
                try:
                    res = plugin.run(_normalize_tool_body(action, body), ctx)
                    obs = str(res.observation)
                    ev.update(action=action, ok=res.ok, **res.meta)
                    ev["observation"] = obs[:6000]
                    if action == "search" and res.ok and int(res.meta.get("n_papers", 0)) > 0:
                        search_hits += int(res.meta.get("n_papers", 0))
                        retrieved_chunks.append(obs)
                    elif action == "skill" and res.ok:
                        skill_hits += 1
                except ValueError as exc:
                    obs = str(exc)
                    ev["rejected"] = obs

            print(json.dumps(ev, ensure_ascii=False), file=events, flush=True)
            rem = budget - step
            hint = f"\nSearch papers retrieved so far: {search_hits}. Skills consulted: {skill_hits}. Remaining decisions: {rem}."
            if rem <= 1:
                hint += " Finalize now with the JSON `topics` agenda (no more tool calls)."
            messages.append({"role": "user", "content": obs + hint})
    raise RuntimeError("Teacher budget exhausted without producing a validated research agenda.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True, help="Path to aggregate metadata_catalog.json.")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for teacher trace and research_agenda.json.")
    parser.add_argument("--memory-store", type=Path, help="Optional shared memory_store.json.")
    parser.add_argument("--online", action="store_true", help="Enable online Paperclip/Europe PMC literature search.")
    parser.add_argument("--focus", default="", help="Optional scientific focus hint.")
    parser.add_argument("--budget", type=int, default=6)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--max-cost-usd", type=float, default=None, help="Hard USD spend ceiling for remote models.")
    parser.add_argument("--no-critic", action="store_true", help="Disable the 1-step local Critic self-audit pass.")
    parser.add_argument("--base-url", default=LLM_BASE_URL)
    parser.add_argument("--model", default=LLM_MODEL)
    parser.add_argument("--thinking", action="store_true")
    parser.add_argument("--allow-remote", action="store_true")
    args = parser.parse_args()

    if not is_local_url(args.base_url) and not args.allow_remote:
        parser.error("Remote endpoint requires --allow-remote (Teacher only receives aggregate metadata).")
    client = make_client(
        base_url=args.base_url,
        model=args.model,
        allow_remote=args.allow_remote,
        timeout=300 if (args.thinking or not is_local_url(args.base_url)) else 120,
        enable_thinking=args.thinking,
    )
    max_tokens = args.max_tokens if args.max_tokens is not None else (10240 if args.thinking else 4096)
    agenda = run_teacher(
        client,
        args.catalog,
        args.out_dir,
        memory_store=args.memory_store,
        online_search=args.online,
        budget=args.budget,
        temperature=1.0 if args.thinking else 0.3,
        max_tokens=max_tokens,
        max_cost_usd=args.max_cost_usd,
        focus=args.focus,
        enable_critic=not args.no_critic,
    )
    print(args.out_dir / "research_agenda.json")
    for t in agenda["topics"]:
        print(f" - [{t['topic_id']}] {t['title']}")


if __name__ == "__main__":
    main()
