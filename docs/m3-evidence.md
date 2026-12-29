# M3 implementation brief · Scientific evidence infrastructure

**Status** — Planned. This is a self-contained task for a contributor or coding agent working from the TESSERA repository root. [Architecture](architecture.zh.md) · [Roadmap](roadmap.zh.md) · [Current usage](../README.md)

See the [research handoff](research-handoff.zh.md) for the paired analysis, scope limits, failure tests and figure requirements.

## Outcome

Implement one reproducible Clinical × Physiology investigation. A reviewer starting from an insight must be able to locate the exact statistic or figure behind it, inspect the underlying observations and selection rules locally, and rerun the analysis in a clean output directory. A reviewer starting from a changed input must be able to list affected downstream results.

Keep M1/M2 working. Leave existing experiments untouched. Defer the full concept ontology, shared embedding, new modality adapters and communication redesign. Store references that future concept versions and donor estimates can use.

## First inspect the implementation

1. Read [research.py](../research.py), especially partitioning, run and claim creation, resume and freeze. Inspect [the agents](../agents/), [skills](../core/skills.py) and [tests](../tests/).
2. Review [core/schema.py](../core/schema.py) for ClaimProposal, NumericMessage, ConceptSpec and hashing helpers. Map the proposed records to [BiTemporalClaimLedger](../core/ledger.py), its runs, claims, dependencies, recheck logic and JSONL events. Identify which identifiers are local to one ledger.
3. Before coding, document the proposed changes and rationale, including backward compatibility, atomic writes and recovery. Prefer extending SQLite and filesystem artifacts. Avoid a second independent record of claim history. If adding event types, test reconstruction from old and new logs.

## Record contracts

Use stable, unambiguous references across runs, including ledger scope where needed. Pin dependencies to exact revisions. One experiment may have many attempts, each with its own execution ID. Preserve historical records and link corrections to the superseded revision.

| Record | Required information |
|---|---|
| DatasetReference | Source release, content hash, schema, fields and units, QC, filters, exclusions, split and restricted local manifest reference |
| ResearchQuestion | Author, question, motivation, prior work and intended evaluation |
| Hypothesis | Proposed explanation, alternatives and a check that could weaken it |
| Experiment | Question, optional hypothesis, design, endpoints, sampling unit, analysis plan, controls and evaluation stage |
| ExecutionRecord | Experiment, run, actor, actual command, executed source and dependency hashes, parameters, environment, seeds, inputs, skill receipts, timestamps, status, logs and output digests |
| Evidence | Successful execution, endpoint, statistic or structured observation, exact result locator, method, sample size, uncertainty when applicable, limitations and evaluation split |
| FigureArtifact | Execution, panel or series, figure file, plotting input table, transformation and plotting code, parameters, units, hashes and linked evidence |
| Insight | Interpretation, scope, alternatives, author and explicitly linked evidence. Store unsupported ideas as hypotheses |
| Dependency | Typed, directed link with pinned endpoints and rationale. Distinguish support, challenge, derivation, illustration and revision |
| ValidationRecord | What was checked, protocol, data independence, comparator, tolerances, result and reviewer or process |

Support many-to-many links. An insight may cite several results or individual panels, and the same result may support one interpretation while challenging another. Preserve the common source when counting independent evidence. A negative result is evidence. A crashed process is a failed execution. Keep both searchable.

## Build in this order

1. **Capture one execution.** Begin with a deterministic synthetic case using the existing demo. Record actual inputs, transformations and the exact code used, including locally modified or generated analysis code. A commit ID alone cannot identify an uncommitted change. Record relevant package versions without collecting secrets.
2. **Produce a reviewable result.** Generate statistics, a labeled plot, the actual plotting table and a short interpretation with limitations. Expose a query or report from insight to evidence, execution, code and data. Include the reverse query from an input to its dependent objects. Do not require a plot for a failed attempt.
3. **Integrate with the research loop.** Attach the execution and evidence references to the relevant run and claim. Preserve discovery, adaptive validation and frozen audit boundaries. Prevent audit results and restricted identifiers from entering the next planning context. Record the model, prompts and returned decisions locally where authorized if a planner is used.
4. **Implement replay and review.** Verify the manifest and hashes before rerunning trusted analysis code. Write a new attempt without overwriting the original. Compare numerical outputs within documented tolerances and regenerate plots from their recorded data. Report missing resources and mismatches explicitly. Distinguish ledger reconstruction, deterministic analysis replay using recorded choices and fresh model sampling.
5. **Exercise a local case.** Use the existing authorized snapshot and an available clinical and physiology pair. Document coverage, units, quality checks and alternatives. A null association is acceptable. Keep real inputs, donor lists, figures, outputs and logs local under ignored paths. Use synthetic data for repository fixtures and CI.
6. **Assess legacy data.** Inspect an existing M2 run read-only. Map available fields from partition.json, skill_sources.json, memory.jsonl, trace.json, frozen.json and audit.csv when present. Report which records can be linked, which can be rerun and which are incomplete. Mark missing code, figures or execution details unknown. A new reconstruction gets a new identity.

A possible local layout follows. Use the existing run directory as the parent and keep all attempts separate.

```text
runs/<run>/experiments/<experiment>/<execution>/
  question.md             hypothesis.json
  data_manifest.json      parameters.json
  environment.json        provenance.json
  code/                   execution.log
  results/statistics.json results/figure_data.csv
  figures/association.pdf figures/association.png
  interpretation.md       limitations.md
```

## Acceptance tests and delivery

- [ ] Follow a synthetic insight to a specific statistic and figure panel, then to its plotting table, selection rules, code, source fingerprints and split. Reject dangling links.
- [ ] Link one insight to supporting and opposing evidence. Reuse one evidence item across insights without double counting independent sources.
- [ ] Preserve failed attempts, null findings and corrected interpretations. Interrupted writes cannot expose a partial result as complete.
- [ ] Replay a deterministic analysis in a new location. Compare statistics and plotting values. Check labels and units. Report missing or altered artifacts. PDF metadata may vary across environments.
- [ ] Change an input or code revision. Identify direct and transitive dependents for review, preserving unaffected branches and original frozen records.
- [ ] Resume an existing run and rebuild a ledger from JSONL without losing provenance or leaking test results. Run `python -B -m unittest discover -s tests -v` and report skips.
- [ ] Deliver code, automated tests, design notes, exact commands for synthetic generation, inspection and replay, a reproducibility report, a local example, an M2 migration assessment and remaining limitations. Document which checks actually ran. Confirm that the Git diff contains no private inputs or generated real-data artifacts.
