# TESSERA

**Can modality-specific AI agents develop a shared biological language through communication and continuous learning, ultimately forming an explainable representation of human disease?**

TESSERA is a research project in human pancreas biology and diabetes (ND, AAb+, T1D, T2D). It builds toward a multi-agent system where each agent studies one biological modality, evolves its own memory and numerical representation, communicates across modalities, and refines explainable biological concepts over time.

---

## Scientific Vision

Paired human donor datasets span distinct biological scales: clinical phenotype, islet physiology (dynamic perifusion, Ca2+, OCR), single-cell RNA-seq, spatial transcriptomics, IHC histology, and whole-genome sequencing, alongside community cohorts (HPAP, nPOD, HumanIslets). Each modality observes only part of the underlying disease state.

TESSERA is built around four principles:

1. **Modality-specific agents with dual capability**
   Each agent combines symbolic scientific reasoning (hypotheses, domain skills, literature, code execution) with its own numerical representation space (`z_shared` and `z_private`) across donor, region, islet, and cell scales.

2. **Three levels of agent-to-agent communication**
   - *Semantic*: hypotheses, questions, and competing explanations.
   - *Evidence*: reproducible statistics, code, figures, and sample scopes that another agent can independently verify or refute.
   - *Representation*: shared entities, local neighborhoods, outliers, and latent directions exchanged across distinct numerical spaces.

3. **Hybrid biological language evolution**
   Representations keep interpreted concepts (`c_1, ..., c_K`) separate from unexplained latent variation (`u_1, ..., u_M`). Cross-modal disagreement is treated as a signal for discovery rather than noise to erase. When evidence conflicts (for example, transcript detection vs. protein staining vs. secretory function), agents split, revise, or reject concepts instead of forcing alignment.

4. **Evolving scientific memory and explainable disease modeling**
   Memory tracks three distinct layers: verified observations, revisable scientific beliefs (including failures and counterevidence), and procedural skills. Every concept dimension in the shared disease space must remain traceable to data provenance, code, uncertainty, and competing explanations. Semantic text similarity, biological state similarity, and belief state are evaluated separately.

```text
Modality Agents (Clinical · Physiology · scRNA · Spatial · IHC · WGS)
        │  semantic · evidence · numerical communication
        ▼
Evolving Scientific Memory (observations · beliefs & failures · skills)
        │  concept proposal · challenge · split / revise / reject
        ▼
Shared Biological Language & Explainable Disease Space  z = [c_1..c_K, u_1..u_M]
        │  unexplained variation & cross-modal discrepancies
        └───────────────────────► next investigation
```

---

## Current Implementation (Minimal Plugin Base)

The vision above is the long-term research target. This repository starts from a minimal, auditable foundation built on an **"everything is a plugin"** design, so new capabilities (memory evolution, local numerical models, additional modalities, inter-agent messaging) can be added one plugin at a time and tested independently.

### Repository Layout

- `core/llm.py` — `BaseChatClient` with two explicit subclasses: `LocalQwenClient` (loopback-only local Qwen/Seppia with `enable_thinking: False`) and `OpenAIClient` (OpenAI / remote OpenAI-compatible endpoints with Bearer auth and outbound privacy guards).
- `core/harness.py` — minimal DeepSeek-style agent loop speaking only the `Plugin` interface (`name`, `prompt_hint`, `run`).
- `plugins/bash_sandbox.py` — Linux Bubblewrap isolated bash + Python execution mounting any read-only inputs (`/data.csv` and/or `/data/*`), with resource limits and validated `plot.png` visual feedback.
- `plugins/skills.py` — unified progressive-disclosure lookup over `skills/research/` (4 general research methods) and `skills/pancreas/` (7 pancreas domain skills, QC scripts, references, and inventories).
- `plugins/search.py` — curated public-vocabulary literature search (all 3 local pancreas literature inventories by default; optional `--online` via Paperclip and Europe PMC, blocking free-text or donor-ID egress).
- `run.py` — generic CLI entry point accepting any `--input <file|dir>` (CSV, TSV, SQLite, H5AD, images, directories) with optional `--split` and `--drop-cols` hygiene.

### Privacy and Verification Rules

- Keep raw donor snapshots, clinical traces, plots, and donor-level outputs local (`~/.local/state/tessera/`); never commit private outputs to Git.
- Never leak diagnosis/autoantibody labels or held-out validation/test donors into unsupervised discovery or memory.
- Evaluate every new plugin against explicit controls (baseline models, donor-level splits, and falsification checks).

---

## Environment & Dependencies

TESSERA uses its dedicated `tessera` conda environment (Python 3.12). Both the host runner and the isolated Bubblewrap bash sandbox execute using the active environment's Python and libraries.

- **Python dependencies**: declared in [pyproject.toml](pyproject.toml), pinned in [requirements.txt](requirements.txt), and reproducible via [environment.yml](environment.yml).
  - Core: `numpy`, `pandas`, `scipy`, `scikit-learn`, `matplotlib`, `pillow`.
  - Omics/stats (available inside sandbox): `anndata`, `scanpy`, `h5py`, `statsmodels`, `seaborn`, `umap-learn`.
- **Linux system binaries** (required for `BashSandboxPlugin`): `/usr/bin/bwrap` (Bubblewrap >= 0.9), `/usr/bin/prlimit`, `/usr/bin/bash`.
- **Optional external tools**: `paperclip` CLI (only when running `SearchPlugin` with `--online`) and a local loopback OpenAI-compatible vision model on `PANCREAS_PORT` (default `8003`).

### Setup

```bash
# Recreate from scratch (if needed)
conda env create -f environment.yml
conda activate tessera
pip install --no-build-isolation --no-deps -e .
```

## Quick Start

```bash
conda activate tessera
python -B -m unittest discover -s tests -v

# Start local loopback vision model on PANCREAS_PORT (e.g., 18003), then:
export PANCREAS_PORT=18003
python -B run.py demo-01 --debug-fixture --skills --search
python -B run.py exp-01 --input /path/to/any_table.csv --split runs/m3/local/partition.json --modality clinical --skills --search
python -B run.py exp-02 --input /path/to/modality_a.h5ad --input /path/to/modality_b.csv --skills --search
```

Licensed under the [Apache 2.0 License](LICENSE).
