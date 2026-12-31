---
name: scientific-coding-workflow
description: Enforce modular /work/*.py scripts, read/edit patching, verbatim memory grounding, and quantitative diagnostic plots. Use for every local data-analysis coding run.
---

# Scientific Coding Workflow

Execute analyses as clean, reproducible Python scripts in `/work/` rather than long ephemeral bash one-liners.

## Turn-by-Turn Milestone Map and `/work/*.py` Pacing

Consolidate 12–16 step episodes into **1–2 modular scripts** — prefer a single well-structured `/work/analyze.py` (with separate `prep()`, `model()`, and `plot()` functions) that builds separate center frames, runs stats, prints verbatim summaries, and saves **`/work/plot.png`** in one run (or at most `/work/analyze.py` + `/work/plot.py`). Avoid 3+ chained scripts passing intermediate `.parquet` files, which multiply schema mismatches and delay plotting.
- **Turn 1**: load needed `skill` (1 call).
- **Turn 2**: inspect all mounted CSVs in ONE compact command (print `shape` and target columns only — never `df.info()` on 80-column tables).
- **Turns 3–6**: write and execute `/work/analyze.py` in the same `bash` turn. Build **separate** per-center frames (`primary` = modality + clinical + UPenn; `replication` = modality + clinical + Vanderbilt); NEVER run a single 4-way inner join across both centers that needlessly drops donors. Parse left-censored `<` strings with explicit censoring flags.
- **Turns 7–9**: generate and inspect **`/work/plot.png`** **by Turn 9 (no later than `budget - 3`; never wait until Turn 12–13)**.
- **Turns 10–13**: apply targeted `read`/`edit` fixes on `/work/*.py` (bundle related fixes into one `edit`, or rewrite+run a short script in one `bash` turn when `<= 5` turns remain) and stage `memory` drafts.
- **Turn <= budget**: return final JSON with `memory_drafts` citing the `/work/plot.png` step.

## Sandbox, Pandas, and Privacy Hygiene

- **Never pipe Python through `| grep`, `| head`, or `| tail`** — pipes swallow nonzero exit codes and hide crashes. Use `python3 -W ignore /work/analyze.py` instead.
- Read spilled logs at `.logs/step-N.txt` relative to `/work` (never `/logs/step-N.txt` without the leading dot).
- Filter valid numeric rows with `df[cols].apply(pd.to_numeric, errors="coerce").notna().all(axis=1)` — NEVER call `np.isfinite(df[cols])` on mixed/Arrow/string DataFrames.
- Never print individual donor IDs (`HPAP-*`), raw rows, or PHI in console output, plots, or memory notes.

## Verbatim Evidence Lines and Memory Drafts

- Print compact, single-line aggregate summaries with exact `n`, effect estimate, `95% CI` (or IQR), p-value, and verdict (e.g., `SUMMARY_UPENN: n=68 beta_std=0.31 95CI=[0.08,0.51] p=0.0096 verdict=supported`).
- Copy one exact numeric console line verbatim into `evidence` (final JSON) and `evidence_quote` (each memory draft).
- Stage structured `memory` drafts (via the `memory` tool `propose` op or `memory_drafts` in finish JSON) for verified findings, inconclusive results, and QC lessons, linked to verified `steps`, exact `evidence_quote`, and `work_files` (`["analyze.py"]` or `["analyze.py", "plot.py"]`).

## Quantitative Diagnostic `plot.png` Discipline

Forbid decorative, generic, or empty plots (no 3D charts, rainbow palettes, or blank panels). Save the figure to exact **`/work/plot.png`** (never `/work/diagnostic.png`), testing a concrete quantitative claim:
- Cross-fitted residual vs observed response (slope, `n`, `95% CI` band).
- Cross-center replication (UPenn vs Vanderbilt standardized effects with `95% CI` bars and preregistered minimum effect threshold).
- Spatial permutation null histogram vs observed statistic (vertical line, empirical p-value, donor `n`).
- Show explicit physical units on axes, exact `n` per panel, and censoring counts.
