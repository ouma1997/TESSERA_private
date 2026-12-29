"""Canonical schemas, trust ceilings, privacy guards, and numeric message types."""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
from dataclasses import dataclass, field
from typing import Any

# 0 = raw local metadata/assay, 1 = deterministic script, 2 = DOI/external, 3 = LLM synthesis.
TIER_CEILING: dict[int, float] = {0: 1.00, 1: 0.90, 2: 0.60, 3: 0.30}

CLAIM_STATUSES = (
    "tentative",
    "supported",
    "replicated_cross_site",
    "contested",
    "discordant",
    "null_negative",
    "needs_recheck",
    "superseded",
    "retracted",
)

EDGE_TYPES = (
    "supports",
    "contradicts",
    "null_result",
    "derived_from",
    "depends_on_manifest",
    "supersedes",
)

TAG_PREFIXES = (None, "INT:", "LIT:", "RAW:")
OBJECT_LEVELS = ("cell", "neighborhood", "islet", "region", "donor")
PAYLOAD_TYPES = ("knn_rank", "local_direction", "prototype_dist", "distribution", "learned_code")
MATCH_GRANULARITIES = ("same_donor", "same_region", "adjacent_section", "registered_cell")

LOCAL_ONLY_PATH_MARKERS = (
    "02.wgs",
    "hpap_pdfs",
    "pancdb_clinical_pdfs",
    "fastq",
    "cram",
    "bam",
)

_HPAP_RE = re.compile(r"hpap[\s_-]*0*(\d+)", re.IGNORECASE)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class PrivacyEgressError(RuntimeError):
    """Raised when a local-only path or PHI field attempts outbound egress."""


def norm_hpap_id(raw: str) -> str:
    m = _HPAP_RE.search(raw or "")
    return f"HPAP-{int(m.group(1)):03d}" if m else (raw or "").strip()


def canon_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_text(canon_json(obj))


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cap_effective_trust(origin_tier: int, requested_score: float) -> float:
    if origin_tier not in TIER_CEILING:
        raise ValueError(f"Invalid origin_tier: {origin_tier}")
    return round(min(TIER_CEILING[origin_tier], max(0.0, min(1.0, float(requested_score)))), 4)


def assert_deidentified_egress(payload: Any, allow_local_host: bool = False) -> None:
    if allow_local_host:
        return
    blob = canon_json(payload).lower()
    for marker in LOCAL_ONLY_PATH_MARKERS:
        if marker in blob:
            raise PrivacyEgressError(f"Blocked local-only marker: {marker}")
    for phi_key in ('"unos_id"', '"ssn"', '"mrn"', '"date_of_birth"', '"patient_name"'):
        if phi_key in blob:
            raise PrivacyEgressError(f"Blocked PHI field: {phi_key}")


def strip_think_with_truncation_guard(text: str) -> tuple[str, bool]:
    raw = text or ""
    if "<think>" in raw.lower() and "</think>" not in raw.lower():
        return "", True
    return _THINK_RE.sub("", raw).strip(), False


def check_tag_prefix_consistency(edge_type: str, tag_prefix: str | None) -> None:
    if tag_prefix not in TAG_PREFIXES:
        raise ValueError(f"Invalid tag_prefix: {tag_prefix}")
    if edge_type == "depends_on_manifest" and tag_prefix not in (None, "RAW:"):
        raise ValueError(f"depends_on_manifest requires RAW: or None, got {tag_prefix}")
    if tag_prefix == "LIT:" and edge_type == "derived_from":
        raise ValueError("LIT: edge cannot be derived_from local computation")


@dataclass(frozen=True)
class ClaimProposal:
    """Typed claim admission payload shared by scripts and LLM agents."""

    cohort_release: str
    slot_key: str
    subject_entity: str
    predicate: str
    value: dict[str, Any]
    status: str
    origin_tier: int
    requested_score: float
    donor_ids: tuple[str, ...]
    falsification_ref: str
    valid_from: str
    receipt_run_id: str | None = None
    release_upgrade: bool = False
    supersedes_claim_ids: tuple[str, ...] = field(default_factory=tuple)
    source_id: str = ""
    source_root_id: str = ""
    evidence_hash: str = ""
    tag_prefix: str | None = "INT:"
    edge_type: str = "supports"


@dataclass(frozen=True)
class NumericMessage:
    """Structured cross-modal numeric message (never a bare unanchored vector)."""

    msg_id: str
    sender: str
    receiver: str
    object_level: str
    match_granularity: str
    model_version: str
    reference_entity_ids: tuple[str, ...]
    payload_type: str
    payload: dict[str, Any]
    uncertainty: dict[str, float] = field(default_factory=dict)
    missing_mask: dict[str, bool] = field(default_factory=dict)
    question: str = ""
    evidence_refs: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.object_level not in OBJECT_LEVELS:
            raise ValueError(f"Invalid object_level: {self.object_level}")
        if self.payload_type not in PAYLOAD_TYPES:
            raise ValueError(f"Invalid payload_type: {self.payload_type}")
        if self.match_granularity not in MATCH_GRANULARITIES:
            raise ValueError(f"Invalid match_granularity: {self.match_granularity}")


@dataclass(frozen=True)
class ConceptSpec:
    """Versioned disease-space concept (supports named, unnamed_shared, modality_private)."""

    concept_id: str
    version: str
    status: str  # named | unnamed_shared | modality_private
    object_level: str
    name: str | None = None
    parent_id: str | None = None
    measurable_modalities: tuple[str, ...] = field(default_factory=tuple)
    definition_evidence_refs: tuple[str, ...] = field(default_factory=tuple)
    validation_holdout_refs: tuple[str, ...] = field(default_factory=tuple)
    counterexample_refs: tuple[str, ...] = field(default_factory=tuple)
