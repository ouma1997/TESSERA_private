"""Core protocol and data structures for TESSERA-Bench (incremental memory & convergence)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

import numpy as np
import pandas as pd


class Competency(StrEnum):
    """Five evaluation axes extending MemoryAgentBench (ICLR 2026) for scientific discovery."""

    AR = "accurate_retrieval"         # Recall exact prior findings/QC facts across waves
    TTL = "test_time_learning"        # Reuse a learned QC/method rule on unseen batches
    LRU = "long_range_understanding"  # Integrate cross-wave/cross-modal mechanisms
    CR = "conflict_resolution"        # Evidence-weighted supersession (not blind last-write)
    ABST = "abstention"               # Refuse to overclaim on noise / underpowered slices
    DRC = "digital_representation"    # Convergent donor-level representation on held-out data


@dataclass(frozen=True)
class Wave:
    """One incremental evidence wave ingested sequentially (inject-once, query-many)."""

    wave_id: str
    order: int
    modality: str
    description: str
    table: pd.DataFrame
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Probe:
    """One deterministic, code-verified evaluation probe."""

    probe_id: str
    competency: Competency
    after_wave: str
    question: str
    expected: dict[str, Any]
    kind: str  # "numeric", "categorical", "boolean", "direction", "abstain"
    tolerance: float = 0.1
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProbeResult:
    probe_id: str
    competency: str
    after_wave: str
    passed: bool
    score: float
    predicted: Any
    expected: dict[str, Any]
    detail: str = ""


@dataclass
class WaveConvergence:
    wave_id: str
    order: int
    heldout_r2: float
    heldout_spearman: float
    drift_from_prev: float | None
    active_memories: int
    superseded_memories: int
    contradiction_rate: float


@dataclass
class ScoreCard:
    adapter: str
    suite: str
    by_competency: dict[str, float]
    overall_probe_score: float
    drc_score: float
    probes: list[ProbeResult]
    convergence: list[WaveConvergence]
    meta: dict[str, Any] = field(default_factory=dict)


class MemoryAdapter(Protocol):
    """Minimal interface for any memory backend or live TESSERA agent under test."""

    name: str

    def reset(self) -> None: ...

    def ingest(self, wave: Wave) -> None:
        """Absorb one sequential evidence wave and update internal memory / state."""
        ...

    def query(self, probe: Probe) -> dict[str, Any]:
        """Answer a probe using only accumulated memory (and any probe-local unseen batch)."""
        ...

    def predict_heldout(self, heldout_observed: pd.DataFrame, target_col: str) -> np.ndarray:
        """Predict a held-out modality target from the current digital representation."""
        ...

    def representation_matrix(self, donor_frame: pd.DataFrame) -> np.ndarray:
        """Export a 2D donor-level digital representation matrix (n_donors x d) for drift checks."""
        ...

    def stats(self) -> dict[str, Any]:
        """Return memory hygiene counters: active_memories, superseded_memories, contradiction_rate."""
        ...
