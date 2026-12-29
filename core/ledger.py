"""Lean bi-temporal claim ledger (SQLite WAL+FTS5 + SHA-256 hash-chained JSONL)."""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .schema import (
    CLAIM_STATUSES,
    ClaimProposal,
    canon_json,
    cap_effective_trust,
    check_tag_prefix_consistency,
    sha256_json,
    sha256_text,
)

DDL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 30000;

CREATE TABLE IF NOT EXISTS donor_manifest (
    manifest_row_id TEXT PRIMARY KEY,
    donor_id        TEXT NOT NULL,
    cohort          TEXT NOT NULL,
    release_ver     TEXT NOT NULL,
    diagnosis       TEXT NOT NULL,
    covariates_json TEXT NOT NULL,
    flags_json      TEXT NOT NULL,
    source_sha256   TEXT NOT NULL,
    valid_from      TEXT NOT NULL,
    valid_to        TEXT,
    recorded_at     TEXT NOT NULL,
    invalidated_at  TEXT,
    superseded_by   TEXT REFERENCES donor_manifest(manifest_row_id)
);
CREATE INDEX IF NOT EXISTS idx_dm_scope ON donor_manifest(cohort, donor_id, release_ver, valid_to);

CREATE TABLE IF NOT EXISTS runs (
    run_id           TEXT PRIMARY KEY,
    step             TEXT NOT NULL,
    script_sha256    TEXT NOT NULL,
    input_sha256     TEXT NOT NULL,
    output_sha256    TEXT,
    unit_of_analysis TEXT NOT NULL CHECK (unit_of_analysis IN ('donor','site_cohort','n4_slice','synthetic')),
    n_donors         INTEGER NOT NULL,
    donor_ids_json   TEXT NOT NULL,
    status           TEXT NOT NULL CHECK (status IN ('ok','insufficient_power','failed','paused')),
    recorded_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    claim_id          TEXT PRIMARY KEY,
    cohort_release    TEXT NOT NULL,
    slot_key          TEXT NOT NULL,
    subject_entity    TEXT NOT NULL,
    predicate         TEXT NOT NULL,
    value_json        TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN (
                          'tentative','supported','replicated_cross_site',
                          'contested','discordant','null_negative',
                          'needs_recheck','superseded','retracted'
                      )),
    origin_tier       INTEGER NOT NULL CHECK (origin_tier IN (0, 1, 2, 3)),
    effective_trust   REAL NOT NULL CHECK (effective_trust >= 0.0 AND effective_trust <= 1.0),
    receipt_run_id    TEXT REFERENCES runs(run_id),
    source_root_id    TEXT NOT NULL DEFAULT '',
    donor_ids_json    TEXT NOT NULL,
    falsification_ref TEXT NOT NULL,
    valid_from        TEXT NOT NULL,
    valid_to          TEXT,
    recorded_at       TEXT NOT NULL,
    invalidated_at    TEXT,
    superseded_by     TEXT REFERENCES claims(claim_id)
);
CREATE INDEX IF NOT EXISTS idx_claims_slot ON claims(slot_key, cohort_release, invalidated_at);

CREATE TABLE IF NOT EXISTS claim_edges (
    edge_id       TEXT PRIMARY KEY,
    src_id        TEXT NOT NULL,
    dst_claim_id  TEXT NOT NULL REFERENCES claims(claim_id),
    edge_type     TEXT NOT NULL CHECK (edge_type IN (
                      'supports','contradicts','null_result',
                      'derived_from','depends_on_manifest','supersedes'
                  )),
    tag_prefix    TEXT CHECK (tag_prefix IN (NULL,'INT:','LIT:','RAW:')),
    evidence_hash TEXT NOT NULL,
    recorded_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ce_src ON claim_edges(src_id, edge_type);

CREATE VIRTUAL TABLE IF NOT EXISTS claims_fts USING fts5(
    claim_id UNINDEXED, slot_key, subject_entity, predicate, value_json, tokenize='porter'
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class BiTemporalClaimLedger:
    """Append-only JSONL-backed SQLite claim ledger with cascade recheck and donor isolation."""

    def __init__(
        self, db_path: pathlib.Path, jsonl_path: pathlib.Path, reset: bool = False
    ) -> None:
        self.db_path = pathlib.Path(db_path)
        self.jsonl_path = pathlib.Path(jsonl_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        if reset:
            for suffix in ("", "-wal", "-shm"):
                p = pathlib.Path(str(self.db_path) + suffix)
                if p.exists():
                    p.unlink()
            if self.jsonl_path.exists():
                self.jsonl_path.unlink()

        self.conn = sqlite3.connect(self.db_path, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(DDL)
        self._prev_hash, self._event_seq, self._claim_seq, self._edge_seq, self._dm_seq = (
            self._load_counters()
        )

    def _max_seq(self, table: str, col: str, prefix: str) -> int:
        rows = self.conn.execute(
            f"SELECT {col} FROM {table} WHERE {col} LIKE ?", (f"{prefix}%",)
        ).fetchall()
        return max(
            (int(str(v)[len(prefix) :]) for (v,) in rows if str(v)[len(prefix) :].isdigit()),
            default=0,
        )

    def _load_counters(self) -> tuple[str, int, int, int, int]:
        prev_hash, evt_seq = "0" * 64, 0
        if self.jsonl_path.exists() and self.jsonl_path.stat().st_size > 0:
            with self.jsonl_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        prev_hash = json.loads(line)["event_hash"]
                        evt_seq += 1
        return (
            prev_hash,
            evt_seq,
            self._max_seq("claims", "claim_id", "clm_"),
            self._max_seq("claim_edges", "edge_id", "edg_"),
            self._max_seq("donor_manifest", "manifest_row_id", "dm_"),
        )

    def _append_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._event_seq += 1
        body = {"event_id": f"evt_{self._event_seq:06d}", "prev_hash": self._prev_hash, **payload}
        event_hash = sha256_json(body)
        full = {**body, "event_hash": event_hash}
        with self.jsonl_path.open("a", encoding="utf-8") as fh:
            fh.write(canon_json(full) + "\n")
        self._prev_hash = event_hash
        return full

    def record_run(
        self,
        run_id: str,
        step: str,
        script_sha256: str,
        input_sha256: str,
        output_sha256: str | None,
        unit_of_analysis: str,
        donor_ids: list[str] | tuple[str, ...],
        status: str = "ok",
        recorded_at: str | None = None,
    ) -> str:
        unique_donors = sorted(set(donor_ids))
        p = {
            "run_id": run_id,
            "step": step,
            "script_sha256": script_sha256,
            "input_sha256": input_sha256,
            "output_sha256": output_sha256,
            "unit_of_analysis": unit_of_analysis,
            "n_donors": len(unique_donors),
            "donor_ids": unique_donors,
            "status": status,
            "recorded_at": recorded_at or _now_iso(),
        }
        return self._apply_run(p, replay=False)

    def _apply_run(self, p: dict[str, Any], replay: bool = False) -> str:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            self.conn.execute(
                "INSERT OR REPLACE INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    p["run_id"],
                    p["step"],
                    p["script_sha256"],
                    p["input_sha256"],
                    p.get("output_sha256"),
                    p["unit_of_analysis"],
                    int(p["n_donors"]),
                    canon_json(sorted(set(p["donor_ids"]))),
                    p["status"],
                    p["recorded_at"],
                ),
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        if not replay:
            self._append_event({"op": "RECORD_RUN", **p})
        return p["run_id"]

    def upsert_manifest(
        self,
        donor_id: str,
        cohort: str,
        release_ver: str,
        diagnosis: str,
        covariates: dict[str, Any],
        flags: dict[str, Any],
        source_sha256: str,
        valid_from: str,
        recorded_at: str | None = None,
    ) -> tuple[str, int]:
        self._dm_seq += 1
        p = {
            "manifest_row_id": f"dm_{self._dm_seq:06d}",
            "donor_id": donor_id,
            "cohort": cohort,
            "release_ver": release_ver,
            "diagnosis": diagnosis,
            "covariates": covariates,
            "flags": flags,
            "source_sha256": source_sha256,
            "valid_from": valid_from,
            "recorded_at": recorded_at or _now_iso(),
        }
        return self._apply_manifest(p, replay=False)

    def _apply_manifest(self, p: dict[str, Any], replay: bool = False) -> tuple[str, int]:
        self.conn.execute("BEGIN IMMEDIATE")
        cascaded = 0
        try:
            row_id = p["manifest_row_id"]
            old_ids = [
                r[0]
                for r in self.conn.execute(
                    "SELECT manifest_row_id FROM donor_manifest "
                    "WHERE cohort = ? AND donor_id = ? AND valid_to IS NULL AND invalidated_at IS NULL",
                    (p["cohort"], p["donor_id"]),
                ).fetchall()
            ]
            self.conn.execute(
                "INSERT INTO donor_manifest VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL)",
                (
                    row_id,
                    p["donor_id"],
                    p["cohort"],
                    p["release_ver"],
                    p["diagnosis"],
                    canon_json(p["covariates"]),
                    canon_json(p["flags"]),
                    p["source_sha256"],
                    p["valid_from"],
                    p["recorded_at"],
                ),
            )
            for old_id in old_ids:
                self.conn.execute(
                    "UPDATE donor_manifest SET valid_to = ?, invalidated_at = ?, superseded_by = ? "
                    "WHERE manifest_row_id = ?",
                    (p["valid_from"], p["recorded_at"], row_id, old_id),
                )
            if old_ids:
                cascaded = self._cascade_recheck(old_ids)
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        if not replay:
            self._append_event({"op": "UPSERT_MANIFEST", **p})
        return row_id, cascaded

    def _cascade_recheck(self, root_ids: list[str]) -> int:
        if not root_ids:
            return 0
        ph = ",".join("?" for _ in root_ids)
        rows = self.conn.execute(
            f"""
            WITH RECURSIVE dep(cid) AS (
                SELECT dst_claim_id FROM claim_edges
                WHERE src_id IN ({ph}) AND edge_type IN ('derived_from','depends_on_manifest','supersedes')
                UNION
                SELECT e.dst_claim_id FROM claim_edges e
                JOIN dep d ON e.src_id = d.cid
                WHERE e.edge_type IN ('derived_from','depends_on_manifest')
            )
            SELECT DISTINCT cid FROM dep
            """,
            root_ids,
        ).fetchall()
        count = 0
        for (cid,) in rows:
            cur = self.conn.execute(
                "UPDATE claims SET status = 'needs_recheck' "
                "WHERE claim_id = ? AND invalidated_at IS NULL "
                "AND status NOT IN ('superseded','retracted','needs_recheck')",
                (cid,),
            )
            count += cur.rowcount
        return count

    def commit_claim(
        self,
        prop: ClaimProposal,
        recorded_at: str | None = None,
        depends_on: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        self._claim_seq += 1
        claim_id = f"clm_{self._claim_seq:06d}"
        self._edge_seq += 1
        dedup_eid = f"edg_{self._edge_seq:06d}"
        ts = recorded_at or _now_iso()
        ehash = prop.evidence_hash or sha256_text(
            canon_json({"slot": prop.slot_key, "val": prop.value, "src": prop.source_id})
        )
        src_root = prop.source_root_id or prop.source_id or prop.receipt_run_id or claim_id

        edges: list[list[Any]] = []
        if prop.receipt_run_id:
            self._edge_seq += 1
            edges.append(
                [
                    f"edg_{self._edge_seq:06d}",
                    prop.receipt_run_id,
                    claim_id,
                    "derived_from",
                    "INT:",
                    ehash,
                ]
            )
        for dep_id in depends_on:
            self._edge_seq += 1
            etype = "depends_on_manifest" if dep_id.startswith("dm_") else "derived_from"
            tp = "RAW:" if etype == "depends_on_manifest" else "INT:"
            edges.append([f"edg_{self._edge_seq:06d}", dep_id, claim_id, etype, tp, ehash])

        p = {
            "claim_id": claim_id,
            "dedup_edge_id": dedup_eid,
            "cohort_release": prop.cohort_release,
            "slot_key": prop.slot_key,
            "subject_entity": prop.subject_entity,
            "predicate": prop.predicate,
            "value": prop.value,
            "status": prop.status,
            "origin_tier": prop.origin_tier,
            "requested_score": prop.requested_score,
            "donor_ids": sorted(set(prop.donor_ids)),
            "falsification_ref": prop.falsification_ref,
            "valid_from": prop.valid_from,
            "receipt_run_id": prop.receipt_run_id,
            "release_upgrade": prop.release_upgrade,
            "supersedes_claim_ids": list(prop.supersedes_claim_ids),
            "source_id": prop.source_id,
            "source_root_id": src_root,
            "evidence_hash": ehash,
            "tag_prefix": prop.tag_prefix,
            "edge_type": prop.edge_type,
            "recorded_at": ts,
            "edges": edges,
        }
        return self._apply_claim(p, replay=False)

    def _apply_claim(self, p: dict[str, Any], replay: bool = False) -> dict[str, Any]:
        check_tag_prefix_consistency(p["edge_type"], p.get("tag_prefix"))
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            receipt_id = p.get("receipt_run_id")
            origin_tier = int(p["origin_tier"])
            status = p["status"]
            if status not in CLAIM_STATUSES:
                raise ValueError(f"Invalid claim status: {status}")

            receipt_valid = False
            if receipt_id:
                receipt_valid = (
                    self.conn.execute(
                        "SELECT 1 FROM runs WHERE run_id = ?", (receipt_id,)
                    ).fetchone()
                    is not None
                )
            if not receipt_valid:
                receipt_id, origin_tier, status = None, 3, "tentative"

            eff_trust = cap_effective_trust(origin_tier, float(p["requested_score"]))
            val_json = canon_json(p["value"])

            open_rows = self.conn.execute(
                "SELECT claim_id, value_json, status FROM claims "
                "WHERE slot_key = ? AND cohort_release = ? AND invalidated_at IS NULL "
                "AND status NOT IN ('superseded','retracted')",
                (p["slot_key"], p["cohort_release"]),
            ).fetchall()

            disagreements = [r for r in open_rows if r["value_json"] != val_json]
            exact_same = [r for r in open_rows if r["value_json"] == val_json]

            if exact_same and not disagreements and not p.get("release_upgrade"):
                existing_cid = exact_same[0]["claim_id"]
                self.conn.execute(
                    "INSERT INTO claim_edges VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        p["dedup_edge_id"],
                        p.get("source_id") or receipt_id or existing_cid,
                        existing_cid,
                        p["edge_type"],
                        p.get("tag_prefix"),
                        p["evidence_hash"],
                        p["recorded_at"],
                    ),
                )
                self.conn.execute("COMMIT")
                out = {
                    "op": "DEDUP_SUPPORT",
                    "claim_id": existing_cid,
                    "status": exact_same[0]["status"],
                    "contested": False,
                    "cascaded": 0,
                }
                if not replay:
                    self._append_event(
                        {
                            **p,
                            "op": "DEDUP_SUPPORT",
                            "claim_id": existing_cid,
                            "effective_trust": eff_trust,
                        }
                    )
                return out

            claim_id = p["claim_id"]
            cascaded = 0
            superseded_ids: list[str] = []
            contested_ids: list[str] = []
            if disagreements:
                allow_upgrade = (
                    bool(p.get("release_upgrade")) and receipt_valid and origin_tier <= 1
                )
                explicit_targets = set(p.get("supersedes_claim_ids", ()))
                for r in disagreements:
                    old_cid = r["claim_id"]
                    if allow_upgrade and (not explicit_targets or old_cid in explicit_targets):
                        superseded_ids.append(old_cid)
                    else:
                        if r["status"] not in ("contested", "needs_recheck"):
                            self.conn.execute(
                                "UPDATE claims SET status = 'contested' WHERE claim_id = ?",
                                (old_cid,),
                            )
                        contested_ids.append(old_cid)
                        if status not in ("tentative", "null_negative", "discordant"):
                            status = "contested"

            self.conn.execute(
                "INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL)",
                (
                    claim_id,
                    p["cohort_release"],
                    p["slot_key"],
                    p["subject_entity"],
                    p["predicate"],
                    val_json,
                    status,
                    origin_tier,
                    eff_trust,
                    receipt_id,
                    p.get("source_root_id", ""),
                    canon_json(sorted(set(p["donor_ids"]))),
                    p["falsification_ref"],
                    p["valid_from"],
                    p["recorded_at"],
                ),
            )
            for old_cid in superseded_ids:
                self.conn.execute(
                    "UPDATE claims SET valid_to = ?, invalidated_at = ?, status = 'superseded', superseded_by = ? "
                    "WHERE claim_id = ?",
                    (p["valid_from"], p["recorded_at"], claim_id, old_cid),
                )
            self.conn.execute(
                "INSERT INTO claims_fts (claim_id, slot_key, subject_entity, predicate, value_json) VALUES (?, ?, ?, ?, ?)",
                (claim_id, p["slot_key"], p["subject_entity"], p["predicate"], val_json),
            )

            edge_rows = list(p["edges"])
            for old_cid in superseded_ids:
                edge_rows.append(
                    [
                        f"{claim_id}_sup_{old_cid}",
                        old_cid,
                        claim_id,
                        "supersedes",
                        "RAW:",
                        p["evidence_hash"],
                    ]
                )
            for old_cid in contested_ids:
                edge_rows.append(
                    [
                        f"{claim_id}_con_{old_cid}",
                        claim_id,
                        old_cid,
                        "contradicts",
                        p.get("tag_prefix"),
                        p["evidence_hash"],
                    ]
                )
            for eid, src_id, dst_cid, etype, tp, ehash in edge_rows:
                self.conn.execute(
                    "INSERT INTO claim_edges VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (eid, src_id, dst_cid, etype, tp, ehash, p["recorded_at"]),
                )
            if superseded_ids:
                cascaded = self._cascade_recheck(superseded_ids)
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

        op_label = "SUPERSEDE" if superseded_ids else ("CONTEST" if contested_ids else "ASSERT")
        if not replay:
            self._append_event(
                {
                    **p,
                    "op": op_label,
                    "status": status,
                    "origin_tier": origin_tier,
                    "effective_trust": eff_trust,
                    "receipt_run_id": receipt_id,
                    "superseded_ids": superseded_ids,
                    "contested_ids": contested_ids,
                }
            )
        return {
            "op": op_label,
            "claim_id": claim_id,
            "status": status,
            "origin_tier": origin_tier,
            "effective_trust": eff_trust,
            "contested": bool(contested_ids),
            "superseded_ids": superseded_ids,
            "contested_ids": contested_ids,
            "cascaded": cascaded,
        }

    def get_ranked_conflict_pack(
        self,
        slot_key: str,
        cohort_release: str,
        exclude_donors: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT claim_id, slot_key, subject_entity, predicate, value_json, status, "
            "origin_tier, effective_trust, receipt_run_id, source_root_id, donor_ids_json, "
            "valid_from, valid_to, recorded_at, falsification_ref "
            "FROM claims WHERE slot_key = ? AND cohort_release = ? AND invalidated_at IS NULL "
            "AND status NOT IN ('superseded','retracted') "
            "ORDER BY effective_trust DESC, origin_tier ASC, recorded_at DESC",
            (slot_key, cohort_release),
        ).fetchall()
        out = []
        for r in rows:
            donors = set(json.loads(r["donor_ids_json"]))
            if exclude_donors and (donors & exclude_donors):
                continue
            d = dict(r)
            d["value"] = json.loads(d.pop("value_json"))
            d["donor_ids"] = sorted(donors)
            d.pop("donor_ids_json", None)
            out.append(d)
        return out

    def count_independent_sources(self, slot_key: str, cohort_release: str) -> int:
        pack = self.get_ranked_conflict_pack(slot_key, cohort_release)
        return len({c["source_root_id"] or c["claim_id"] for c in pack})

    def search_fts(
        self,
        query: str,
        cohort_release: str,
        max_origin_tier: int = 2,
        exclude_donors: set[str] | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT c.claim_id, c.slot_key, c.subject_entity, c.predicate, c.value_json, "
            "c.status, c.origin_tier, c.effective_trust, c.donor_ids_json, bm25(claims_fts) AS rank "
            "FROM claims_fts f JOIN claims c ON f.claim_id = c.claim_id "
            "WHERE claims_fts MATCH ? AND c.cohort_release = ? "
            "AND c.origin_tier <= ? AND c.invalidated_at IS NULL "
            "AND c.status NOT IN ('superseded','retracted') "
            "ORDER BY rank ASC LIMIT ?",
            (query, cohort_release, max_origin_tier, limit),
        ).fetchall()
        out = []
        for r in rows:
            donors = set(json.loads(r["donor_ids_json"]))
            if exclude_donors and (donors & exclude_donors):
                continue
            d = dict(r)
            d["value"] = json.loads(d.pop("value_json"))
            d["donor_ids"] = sorted(donors)
            d.pop("donor_ids_json", None)
            out.append(d)
        return out

    def verify_hash_chain(self) -> tuple[bool, int]:
        prev, count = "0" * 64, 0
        if not self.jsonl_path.exists():
            return True, 0
        with self.jsonl_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                claimed = rec.pop("event_hash")
                if rec.get("prev_hash") != prev or sha256_json(rec) != claimed:
                    return False, count
                prev = claimed
                count += 1
        return True, count

    def rebuild_from_jsonl(self, target_db: pathlib.Path) -> pathlib.Path:
        ok, _ = self.verify_hash_chain()
        if not ok:
            raise RuntimeError("Refusing to rebuild from tampered JSONL hash chain")
        rebuilt = BiTemporalClaimLedger(target_db, self.jsonl_path, reset=False)
        try:
            with self.jsonl_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    ev = json.loads(line)
                    if ev["op"] == "RECORD_RUN":
                        rebuilt._apply_run(ev, replay=True)
                    elif ev["op"] == "UPSERT_MANIFEST":
                        rebuilt._apply_manifest(ev, replay=True)
                    elif ev["op"] in ("ASSERT", "CONTEST", "SUPERSEDE", "DEDUP_SUPPORT"):
                        rebuilt._apply_claim(ev, replay=True)
        finally:
            rebuilt.close()
        return pathlib.Path(target_db)

    def close(self) -> None:
        self.conn.close()
