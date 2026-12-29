"""Minimal stdlib client for the public read-only PanKgraph openCypher API.

Docs: https://pankgraph.org/docs/KG_API
Endpoint: POST https://api.pankgraph.org/12/14/26/query (no API key required).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import PANKGRAPH_API_URL, PANKGRAPH_TIMEOUT

from .schema import ClaimProposal, assert_deidentified_egress


@dataclass(frozen=True)
class PanKgraphResponse:
    keys: tuple[str, ...]
    records: list[dict[str, Any]]
    truncated: bool
    max_records: int
    release_id: str


class PanKgraphClient:
    """Read-only client for PanKgraph KG with privacy egress guard and tier-2 claim export."""

    def __init__(
        self,
        api_url: str = PANKGRAPH_API_URL,
        timeout: int = PANKGRAPH_TIMEOUT,
    ) -> None:
        self.api_url = api_url
        self.timeout = timeout

    def query(self, cypher: str, parameters: dict[str, Any] | None = None) -> PanKgraphResponse:
        params = parameters or {}
        payload = {"query": cypher, "parameters": params}
        # External API: always block local-only markers and PHI fields.
        assert_deidentified_egress(payload, allow_local_host=False)

        req = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"PanKgraph API HTTP {exc.code}: {detail}") from exc

        return PanKgraphResponse(
            keys=tuple(data.get("keys", ())),
            records=list(data.get("records", [])),
            truncated=bool(data.get("truncated", False)),
            max_records=int(data.get("max_records", 1000)),
            release_id=str(data.get("release_id", "")),
        )

    def get_gene(self, symbol: str) -> dict[str, Any] | None:
        res = self.query(
            "MATCH (g:Gene {name:$symbol}) RETURN g.id AS id, g.name AS name, g.chr AS chr LIMIT 1",
            {"symbol": symbol},
        )
        if not res.records:
            return None
        return {**res.records[0], "release_id": res.release_id}

    @staticmethod
    def _cap_limit(limit: int) -> int:
        return max(1, min(1000, int(limit)))

    def gene_relation_summary(self, symbol: str, limit: int = 25) -> PanKgraphResponse:
        lim = self._cap_limit(limit)
        return self.query(
            "MATCH (g:Gene {name:$symbol})-[r]-(n) "
            "RETURN type(r) AS rel, labels(n) AS nbr_labels, count(*) AS count "
            f"ORDER BY count DESC LIMIT {lim}",
            {"symbol": symbol},
        )

    def gene_t1d_degs(self, symbol: str, limit: int = 20) -> PanKgraphResponse:
        lim = self._cap_limit(limit)
        return self.query(
            "MATCH (g:Gene {name:$symbol})-[r:T1D_DEG_IN]-(c:Cell) "
            "RETURN c.id AS cell_id, c.name AS cell_name, "
            "r.up_or_down_regulation AS direction, r.log2fc AS log2fc, "
            "r.p_adj AS p_adj, r.data_source AS data_source, r.data_version AS data_version "
            f"LIMIT {lim}",
            {"symbol": symbol},
        )

    def gene_markers(self, symbol: str, limit: int = 20) -> PanKgraphResponse:
        lim = self._cap_limit(limit)
        return self.query(
            "MATCH (g:Gene {name:$symbol})-[:MARKER_GENE_OF]-(c:Cell) "
            f"RETURN DISTINCT c.id AS cell_id, c.name AS cell_name LIMIT {lim}",
            {"symbol": symbol},
        )

    def gene_disease_links(self, symbol: str, limit: int = 20) -> PanKgraphResponse:
        lim = self._cap_limit(limit)
        return self.query(
            "MATCH (g:Gene {name:$symbol})-[:EFFECTOR_GENE_OF]-(d:disease) "
            f"RETURN DISTINCT d.id AS disease_id, d.name AS disease_name LIMIT {lim}",
            {"symbol": symbol},
        )

    def gene_pathways(
        self, symbol: str, kind: str = "Reactome_pathway", limit: int = 20
    ) -> PanKgraphResponse:
        if kind not in ("Reactome_pathway", "GO_term"):
            raise ValueError(f"Unsupported pathway label: {kind}")
        lim = self._cap_limit(limit)
        return self.query(
            f"MATCH (g:Gene {{name:$symbol}})-[:FUNCTION_ANNOTATION]-(p:{kind}) "
            f"RETURN DISTINCT p.id AS id, p.name AS name LIMIT {lim}",
            {"symbol": symbol},
        )

    def gene_context(self, symbol: str, limit: int = 10) -> dict[str, Any]:
        """Bundle gene metadata, cell markers, T1D DEGs, disease links, and Reactome pathways."""
        gene = self.get_gene(symbol)
        if gene is None:
            return {"symbol": symbol, "found": False}
        t1d_degs = self.gene_t1d_degs(symbol, limit=limit)
        markers = self.gene_markers(symbol, limit=limit)
        diseases = self.gene_disease_links(symbol, limit=limit)
        pathways = self.gene_pathways(symbol, kind="Reactome_pathway", limit=limit)
        return {
            "symbol": symbol,
            "found": True,
            "release_id": gene["release_id"],
            "gene": {k: v for k, v in gene.items() if k != "release_id"},
            "t1d_degs": t1d_degs.records,
            "marker_cells": markers.records,
            "disease_links": diseases.records,
            "reactome_pathways": pathways.records,
        }

    def to_claim_proposal(
        self,
        cohort_release: str,
        symbol: str,
        predicate: str,
        value: dict[str, Any],
        release_id: str,
        valid_from: str,
        donor_ids: tuple[str, ...] = (),
    ) -> ClaimProposal:
        """Wrap PanKgraph KG output as a tier-2 (LIT:) claim proposal."""
        return ClaimProposal(
            cohort_release=cohort_release,
            slot_key=f"pankgraph:{symbol}:{predicate}",
            subject_entity=symbol,
            predicate=predicate,
            value=value,
            status="tentative",
            origin_tier=2,
            requested_score=0.60,
            donor_ids=donor_ids,
            falsification_ref=f"verify_against_local_assay_and_pankgraph_{release_id}",
            valid_from=valid_from,
            source_id=f"pankgraph:{release_id}",
            source_root_id=f"pankgraph:{release_id}",
            tag_prefix="LIT:",
            edge_type="supports",
        )
