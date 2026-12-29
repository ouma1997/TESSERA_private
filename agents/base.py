"""Minimal generic base class for modal agents with skills and numeric messaging."""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.error
from abc import ABC, abstractmethod
from contextlib import closing
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config import SNAPSHOT_DB
from core.llm import LLMResponse, LocalQwenClient
from core.pankgraph import PanKgraphClient
from core.schema import NumericMessage, sha256_json
from core.skills import SkillDoc, SkillIndex, load_skills_for_modality


def read_snapshot_table(table_name: str, db_path: Path = SNAPSHOT_DB) -> pd.DataFrame:
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn, index_col="donor_id")


class ModalAgent(ABC):
    """Shared interface: domain skills, local feature table, kNN numeric messages, optional LLM."""

    modality: str = "base"
    model_version: str = "v0.1"
    status: str = "active"

    def __init__(
        self,
        db_path: Path = SNAPSHOT_DB,
        llm_client: LocalQwenClient | None = None,
        kg_client: PanKgraphClient | None = None,
        attach_skills: bool = True,
    ) -> None:
        self.db_path = Path(db_path)
        self.llm = llm_client
        self.kg = kg_client or PanKgraphClient()
        self.skills: list[SkillDoc] = (
            load_skills_for_modality(self.modality) if attach_skills else []
        )
        self.skill_index = SkillIndex() if attach_skills else None
        self.last_skill_context = {}
        self._mu: pd.Series | None = None
        self._sd: pd.Series | None = None

    def lookup_kg_gene(self, symbol: str, limit: int = 10) -> dict[str, Any]:
        """Query PanKgraph KG for external biological context around a gene symbol."""
        return self.kg.gene_context(symbol, limit=limit)

    @abstractmethod
    def load(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Return (numeric_features, metadata_and_qc) indexed by canonical donor_id."""

    def fit_scaler(self, features: pd.DataFrame, train_donors: list[str] | tuple[str, ...]) -> None:
        tr = features.loc[features.index.intersection(train_donors)]
        self._mu = tr.mean()
        self._sd = tr.std().replace(0, 1.0)

    def standardize(self, features: pd.DataFrame) -> np.ndarray:
        if self._mu is None or self._sd is None:
            raise RuntimeError(f"{self.modality}: fit_scaler() must be called before standardize()")
        z = (features[self._mu.index] - self._mu) / self._sd
        return z.fillna(0.0).to_numpy(dtype=float)

    def build_neighbor_message(
        self,
        features: pd.DataFrame,
        query_donor: str,
        ref_donors: list[str] | tuple[str, ...],
        receiver: str,
        k: int = 5,
        question: str = "",
    ) -> NumericMessage:
        """Phase-1 numeric communication: donor-level distance ranking in standardized local space."""
        valid_refs = [d for d in ref_donors if d in features.index and d != query_donor]
        if query_donor not in features.index or not valid_refs:
            raise ValueError(
                f"{self.modality}: insufficient donors for neighbor message ({query_donor})"
            )
        cols = list(features.columns)
        q_row = features.loc[query_donor, cols]
        r_mat = features.loc[valid_refs, cols]
        missing_mask = {c: bool(pd.isna(q_row[c])) for c in cols}

        q_vec = self.standardize(features.loc[[query_donor], cols])[0]
        r_vecs = self.standardize(r_mat)
        # Observed-dimension-aware RMS distance so missing values do not look like zero.
        obs_q = np.isfinite(q_row.to_numpy(dtype=float))
        obs_r = np.isfinite(r_mat.to_numpy(dtype=float))
        joint = obs_r & obs_q[None, :]
        sq_diff = ((r_vecs - q_vec[None, :]) ** 2) * joint
        n_shared = joint.sum(axis=1)
        dists = np.where(
            n_shared > 0, np.sqrt(sq_diff.sum(axis=1) / np.maximum(n_shared, 1)), np.inf
        )

        order = np.argsort(dists)[:k]
        order = order[np.isfinite(dists[order])]
        top_refs = tuple(valid_refs[i] for i in order)
        payload = {
            "query_donor": query_donor,
            "neighbors": [
                {
                    "donor_id": valid_refs[i],
                    "dist": round(float(dists[i]), 4),
                    "n_shared": int(n_shared[i]),
                }
                for i in order
            ],
            "features_used": cols,
        }
        uncertainty = {
            "n_observed_query": float(obs_q.sum()),
            "n_features_total": float(len(cols)),
            "mean_shared_dims": float(n_shared[order].mean()) if len(order) else 0.0,
        }
        msg_id = f"nm_{self.modality}_{sha256_json(payload)[:10]}"
        return NumericMessage(
            msg_id=msg_id,
            sender=self.modality,
            receiver=receiver,
            object_level="donor",
            match_granularity="same_donor",
            model_version=self.model_version,
            reference_entity_ids=top_refs,
            payload_type="knn_rank",
            payload=payload,
            uncertainty=uncertainty,
            missing_mask=missing_mask,
            question=question,
            evidence_refs=(f"{self.db_path.name}:{self.modality}",),
        )

    def reason(self, prompt: str, context: dict[str, Any] | None = None) -> LLMResponse:
        if self.llm is None:
            raise RuntimeError(f"{self.modality}: no LocalQwenClient configured")
        sys_parts = [
            f"You are the {self.modality} agent in the Pancreas Agent system.",
            "Report observations, missingness, conflicts, and falsifiable next checks plainly.",
            "Never treat missing data as negative or zero.",
        ]
        user_msg = (
            prompt
            if context is None
            else f"{prompt}\n\nContext JSON:\n{json.dumps(context, allow_nan=False)}"
        )
        self.last_skill_context = {}
        for compact in (False, True):
            system = list(sys_parts)
            if self.skill_index:
                text, receipt = self.skill_index.context(self.skills, user_msg, compact=compact)
                system.append(text)
                self.last_skill_context = receipt
            try:
                response = self.llm.chat(
                    [
                        {"role": "system", "content": "\n\n".join(system)},
                        {"role": "user", "content": user_msg},
                    ]
                )
                self.last_skill_context["prompt_tokens"] = response.raw_usage.get("prompt_tokens")
                return response
            except urllib.error.HTTPError as err:
                if compact or not self.skills or err.code not in (400, 413, 422):
                    raise
                detail = err.read().decode(errors="replace")
                if err.code != 413 and not re.search(
                    r"context.{0,40}(length|exceed|limit|window|size)|too many tokens|prompt too long",
                    detail,
                    re.I,
                ):
                    raise
