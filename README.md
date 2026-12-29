# TESSERA

**Communicating AI agents learn a shared biological language of human disease**

[中文说明](docs/local-notes.zh.md) · [Research loop](research.py) · [Evaluation](eval/) · [Apache 2.0](LICENSE)

TESSERA studies whether two agents can discover biological relationships by exchanging numerical evidence, challenging each other's explanations, and remembering failed investigations. The first application pairs clinical measurements with human pancreatic islet physiology.

The title describes the research goal. This prototype learns interpretable linear projections between measurements. It has not established causal mechanisms or longitudinal disease progression.

## Research plan

The current prototype covers M1–M2. We want to test whether agents can learn a common biological concept, estimate it independently from each modality and transfer it to unseen donors. Each proposed coordinate must explain both why the concept exists and how a particular donor received a score.

- [Start here for Claude or Gemini · 中文](docs/research-handoff.zh.md) gives the scientific rationale, scope limits, stage tests and a reproducible synthetic figure. The current assignment covers M3 only.
- [Architecture and evidence model · 中文](docs/architecture.zh.md) follows a coordinate back to its observations, analysis code, figures and competing interpretations.
- [M3–M10 roadmap · 中文](docs/roadmap.zh.md) defines the experiments and criteria for advancing.
- [M3 implementation brief](docs/m3-evidence.md) is the next contributor task. Start with one reproducible clinical–physiology analysis.

## Run an offline experiment

Use Python 3.11 or later with SQLite FTS5. From the repository root, run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python research.py --demo --out runs/demo --steps 4
python research.py --demo --out runs/demo --steps 4 --freeze
python -m unittest discover -s tests -v
```

The demo generates paired synthetic features in memory and selects actions by deterministic ranking. It uses no donor files, model server, network requests or external skills. The second invocation reads the first four trials, explores four more questions and freezes the experiment before scoring held-out examples. Choose a new output directory for another run. Tests requiring private resources skip automatically when those resources are absent.

Inspect `runs/demo/trace.json` for decisions and `runs/demo/audit.csv` for held-out scores. The artificial correlations exercise the code paths and carry no biological meaning.

## How a research round works

```mermaid
flowchart LR
    A[Local observations] --> B[Select a question]
    B --> C[Send ranks on paired discovery samples]
    C --> D[Peer fits a direction]
    D --> E[Validate and challenge]
    E --> F[Record result and provenance]
    F --> B
    E -->|Survives review| G[Update shared coordinates]
    G --> B
```

The clinical and physiology agents alternate as question owners. The owner ranks candidate measurements by coverage, tail behavior and novelty. Its peer tries to predict the selected measurement's rank using a chosen block of local features. The owner then requests a stress test, such as dropping the largest loading or trimming extreme training ranks.

A retained direction adds a coordinate to the peer's local space. The shared table keeps the observed rank, the peer estimate and their difference separate. Missing measurements remain missing. Failed trials stay available for review. The planner can use prior results or run with retrieval disabled via `--no-memory`.

| Component | Implementation |
|---|---|
| Modality adapters and numerical messages | [agents/](agents/) |
| Question selection and challenge policies | [agents/explorer.py](agents/explorer.py) |
| Evidence history, dependencies and replay | [core/ledger.py](core/ledger.py) |
| Local method retrieval and citation checks | [core/skills.py](core/skills.py) |
| Optional external knowledge queries | [core/pankgraph.py](core/pankgraph.py) |
| Donor-level controls, permutations and evaluation | [eval/](eval/) |

## Local research setup

The [TESSERA pancreas skills](pancreas_analysis_skills/README.md) ship with both the source tree and the wheel. Search the seven skill bodies, fourteen references and five inventories offline with `python -m core.skills "Vanderbilt glucose perifusion"`. The two QC scripts require local assay and clinical inputs. The bundle contains method documentation and code only. Some examples have been masked and paths made portable. To resume an older run, select the original bundle with `TESSERA_SKILLS_DIR` so its content hash matches the recorded one.

The clinical and physiology adapters are active. Single-cell RNA, spatial, IHC and WGS adapters are placeholders. Real-data experiments require separately provisioned resources. Keep the snapshot, clinical documents, assay workbooks, model weights and generated evidence local.

| Environment variable | Purpose |
|---|---|
| `TESSERA_PROJECT_ROOT` | Local project containing `00.dataset/`. Defaults to the parent of this checkout. |
| `TESSERA_SNAPSHOT_DB` | Read-only clinical and physiology SQLite snapshot. |
| `TESSERA_SKILLS_DIR` | Optional override for the bundled methods. Point it to a directory containing `manifest.json`. |
| `PANCREAS_PORT` | Local OpenAI-compatible server port for the official model configured in [config.py](config.py). Defaults to 8003. |
| `PANCREAS_OUT` | Parent output directory for the evaluation suite. |

With the snapshot available, omit `--demo` to run the ranking policy. Add `--llm` to enable local Qwen planning. The latter also requires original QC inputs. Run `bash reproduce.sh` for the full local benchmark, including raw-file audits, repeated splits, memory ablations and a frozen evaluation.

The optional PanKgraph client sends requests to an external endpoint only when called. Restrict queries to public terms. Its field checks cannot detect all identifying information. Keep research traces, ledgers, plots and donor-level tables out of Git.

## Interpreting results

Validation donors inform which directions survive review. Test donors are scored after freezing. Memory-enabled exploration excludes previously attempted endpoints, so greater coverage alone does not demonstrate improved reasoning. Compare against direct feature fusion, shuffled messages and the ranking policy. Independent cohorts are needed to establish generalization.

Licensed under the [Apache License 2.0](LICENSE).
