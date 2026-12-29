"""Two-agent discovery. Never expose the final test partition to planning or memory."""

import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from agents import ClinicalAgent, PhysiologyAgent
from agents.explorer import (
    assess,
    challenge,
    curiosity,
    fit_direction,
    investigate,
    project,
    propose,
)
from config import SKILLS_DIR, SNAPSHOT_DB
from core.ledger import BiTemporalClaimLedger
from core.llm import LocalQwenClient
from core.schema import ClaimProposal, sha256_file, sha256_json
from core.skill_qc import run_audits
from core.splits import assert_no_donor_overlap
from core.synthetic import synthetic_frames


def partition(index, seed):
    ids = np.random.default_rng(seed).permutation(sorted(index))
    return [list(g) for g in np.split(ids, [int(0.6 * len(ids)), int(0.8 * len(ids))])]


def rank_against(series, reference):
    v = np.sort(reference.dropna().to_numpy())
    return (
        pd.Series(
            (np.searchsorted(v, series, "left") + np.searchsorted(v, series, "right") + 1)
            / (2 * len(v)),
            index=series.index,
        )
        .clip(upper=1)
        .where(series.notna())
    )


def history_from(ledger, release, forbidden):
    ok, _ = ledger.verify_hash_chain()
    if not ok:
        raise ValueError("Ledger integrity failure")
    rows = ledger.conn.execute(
        """SELECT claim_id,value_json FROM claims
        WHERE cohort_release=? AND predicate='direction_trial' AND invalidated_at IS NULL
        AND status IN ('tentative','null_negative') ORDER BY claim_id""",
        (release,),
    )
    records = []
    for cid, value in rows:
        record = json.loads(value)
        assert_no_donor_overlap(record["used_ids"], forbidden, context="research memory")
        records.append(dict(record, claim_id=cid))
    return records


def compact(records):
    return [
        dict(
            target=r["target"],
            block=r["action"]["choice"],
            accepted=r["accepted"],
            validation=r["validation"],
            executed="rank ridge from " + r["peer"] + " to " + r["target"],
            stress_test=r["challenge"]["choice"],
            outcome=r["challenge"]["status"],
        )
        for r in records
    ]


def run_round(agents, frames, train, val, records, use_memory=True):
    owner, peer = agents if len(records) % 2 == 0 else agents[::-1]
    a, b = owner.modality, peer.modality
    xa, xb = frames[a], frames[b]
    prior = records if use_memory else []
    memory = compact(prior)
    v = f"round_{len(records) + 1:02d}"
    learned = {
        r["target"]: project(xa.loc[train], r["reply"]["payload"]["direction"])
        for r in prior
        if r["accepted"] and r["peer"] == a
    }
    proposed = propose(owner, peer, xa.loc[train], memory, v, learned)
    if not proposed:
        return None
    ranking, plan, req = proposed
    t = plan["choice"]
    response = investigate(peer, owner, xb.loc[train], req, memory, v)
    if not response:
        return None
    action, reply = response
    cols = reply["payload"]["features"]
    # Only the sent training percentiles enter the peer's fit.
    ranks = pd.Series(req["payload"]["percentiles"])
    model = fit_direction(xb.loc[train, cols], ranks)
    reply["payload"]["direction"] = model
    reply["msg_id"] = sha256_json(reply["payload"])[:16]
    vy = rank_against(xa.loc[val, t], xa.loc[train, t])
    score = assess(xb.loc[val], vy, model)
    check = challenge(owner, t, action, model, xb.loc[train], ranks, xb.loc[val], vy, score)
    initial = bool(score["n"] >= 8 and score["r2"] is not None and score["r2"] > 0)
    accepted = initial and check["status"] == "survives"
    return dict(
        challenge=check,
        initial=initial,
        version=v,
        owner=a,
        peer=b,
        target=t,
        ranking=ranking,
        plan=plan,
        request=req,
        learned_axes=list(learned),
        cold_ranking=curiosity(xa.loc[train], []),
        action=action,
        reply=reply,
        validation=score,
        accepted=accepted,
        used_ids=train + val,
        decision="keep_exploratory_direction"
        if accepted
        else ("pending_recheck" if initial else "retain_failure_only"),
        previous_claims=[r["claim_id"] for r in prior],
    )


def export(out, frames, records, train, ids):
    """Keep observed and predicted coordinates separate; missing values stay missing."""
    spaces = {
        name: ((x.loc[ids] - x.loc[train].mean()) / x.loc[train].std())
        for name, x in frames.items()
    }
    shared = pd.DataFrame(index=pd.Index(ids, name="donor_id"))
    for r in records:
        if not r["accepted"]:
            continue
        model = r["reply"]["payload"]["direction"]
        target = r["target"]
        x = frames[r["owner"]][target]
        obs = rank_against(x.loc[ids], x.loc[train])
        pred = project(frames[r["peer"]].loc[ids], model)
        key = r["version"] + "_" + target
        spaces[r["peer"]]["inferred_" + key] = pred
        shared[key + "_observed"] = (obs - model["center"]) / model["scale"]
        shared[key + "_from_" + r["peer"]] = pred
        shared[key + "_residual"] = shared[key + "_observed"] - pred
    for name, table in {**spaces, "shared": shared}.items():
        table.to_csv(out / (name + "_space.csv"), index_label="donor_id")


def audit(frames, records, train, test, seed):
    """Frozen predictions on test, with the same evaluation rows for each comparator."""
    rows = []
    for r in records:
        t = r["target"]
        source = frames[r["peer"]]
        x = frames[r["owner"]][t]
        model = r["reply"]["payload"]["direction"]
        y = rank_against(x.loc[test], x.loc[train])
        xt = source.loc[test]
        y = y.where(project(xt, model).notna())
        ref = pd.Series(r["request"]["payload"]["percentiles"])
        full = fit_direction(source.loc[train], ref)
        rng = np.random.default_rng(seed)
        shuffled = []
        for _ in range(99):
            q = fit_direction(
                source.loc[train, list(model["weights"])],
                pd.Series(rng.permutation(ref), index=ref.index),
            )
            s = assess(xt, y, q)
            if s["r2"] is not None:
                shuffled.append(s["r2"])
        rows.append(
            dict(
                target=t,
                retained=r["accepted"],
                direction=r["peer"] + " -> " + r["owner"],
                validation_r2=r["validation"]["r2"],
                **assess(xt, y, model),
                all_features_r2=assess(xt, y, full)["r2"],
                shuffled_median=np.median(shuffled) if shuffled else None,
            )
        )
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--steps", type=int, default=4, help="additional questions")
    ap.add_argument("--seed", type=int, default=1228)
    ap.add_argument(
        "--no-memory",
        action="store_true",
        help="Do not retrieve earlier trials or update curiosity from learned axes",
    )
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--freeze", action="store_true", help="lock policy before scoring final donors")
    ap.add_argument(
        "--demo", action="store_true", help="Run on synthetic data with no external files or model"
    )
    args = ap.parse_args()
    if args.demo and args.llm:
        ap.error("--demo runs offline and cannot use --llm")
    if args.steps < 1:
        ap.error("--steps must be positive")
    if not args.demo and not SNAPSHOT_DB.is_file():
        ap.error("Set TESSERA_SNAPSHOT_DB or use --demo for synthetic data.")
    if not args.demo and not (SKILLS_DIR / "manifest.json").is_file():
        ap.error(f"Missing skills manifest in {SKILLS_DIR}. Check TESSERA_SKILLS_DIR.")
    out = args.out or (
        Path("runs/demo")
        if args.demo
        else Path(os.environ.get("PANCREAS_OUT", "runs/m2")) / "exploration"
    )
    out.mkdir(exist_ok=True, parents=True)
    if (out / "frozen.json").exists():
        raise RuntimeError("Frozen experiment. Use a new output directory for new research.")
    llm = LocalQwenClient() if args.llm else None
    if llm and not llm.is_available():
        raise RuntimeError("Requested official Qwen is unavailable")
    # The benchmark keeps donor-level QC files outside planner context.
    qc_receipt = None
    if llm:
        qc_path = Path(os.environ.get("PANCREAS_QC", out / "qc"))
        if not (qc_path / "receipts.json").exists():
            run_audits(qc_path)
        qc_receipt = json.loads((qc_path / "receipts.json").read_text())
        for key in ("clinical", "physiology"):
            info = qc_receipt[key]
            if (
                sha256_file(qc_path / info["report"]) != info["report_sha256"]
                or sha256_file(SKILLS_DIR / info["script"]) != info["script_sha256"]
            ):
                raise ValueError(
                    "QC receipt mismatch. Re-run python -m core.skill_qc in a new output directory."
                )
    if args.demo:
        agents = [
            cls(db_path=Path("synthetic"), attach_skills=False)
            for cls in (PhysiologyAgent, ClinicalAgent)
        ]
        frames = synthetic_frames(args.seed)
    else:
        agents = [PhysiologyAgent(llm_client=llm), ClinicalAgent(llm_client=llm)]
        frames = {agent.modality: agent.load()[0] for agent in agents}
    train, val, test = partition(frames["physiology"].dropna(how="all").index, args.seed)
    dbhash = (
        sha256_json({k: v.to_json() for k, v in frames.items()})
        if args.demo
        else sha256_file(SNAPSHOT_DB)
    )
    index = agents[0].skill_index
    settings = dict(
        protocol="synthetic_v1" if args.demo else "challenge_v4",
        qc=qc_receipt,
        skill_version=index.version if index else None,
        skill_sha256=index.digest if index else None,
        memory=not args.no_memory,
        seed=args.seed,
        model=llm.model if llm else "ranking",
        db_sha=dbhash,
        discovery=train,
        validation=val,
        test=test,
    )
    release = sha256_json(settings)
    config = out / "partition.json"
    if config.exists() and json.loads(config.read_text()) != settings:
        raise ValueError("Incompatible memory partition or source")
    config.write_text(json.dumps(settings, indent=2))
    (out / "skill_sources.json").write_text(json.dumps(index.hashes if index else {}, indent=2))
    ledger = BiTemporalClaimLedger(out / "memory.sqlite", out / "memory.jsonl")
    try:
        records = history_from(ledger, release, test)
        initial = len(records)
        rid = ledger.record_run(
            "research_" + uuid4().hex,
            "explore",
            sha256_file(Path(__file__)),
            dbhash,
            None,
            "donor",
            train + val,
        )
        for _ in range(args.steps):
            r = run_round(agents, frames, train, val, records, not args.no_memory)
            if not r:
                break
            cid = ledger.commit_claim(
                ClaimProposal(
                    cohort_release=release,
                    slot_key=r["version"],
                    subject_entity=r["target"],
                    predicate="direction_trial",
                    value=r,
                    status="tentative" if r["initial"] else "null_negative",
                    origin_tier=1,
                    requested_score=0.5,
                    donor_ids=tuple(train + val),
                    falsification_ref="frozen donor audit",
                    valid_from="2026-12-29",
                    receipt_run_id=rid,
                    source_id=rid,
                    source_root_id=dbhash,
                ),
                depends_on=tuple(r["previous_claims"]),
            )["claim_id"]
            records = history_from(ledger, release, test)
            print(
                cid, r["target"], r["action"]["choice"], r["validation"], r["decision"], flush=True
            )
            export(out, frames, records, train, train + val)
            version = out / r["version"]
            version.mkdir(exist_ok=True)
            export(version, frames, records, train, train + val)
        (out / "trace.json").write_text(
            json.dumps(records, indent=2, ensure_ascii=False, allow_nan=False)
        )
        summary = dict(
            loaded=initial,
            total=len(records),
            retained=sum(r["accepted"] for r in records),
            hash_chain=ledger.verify_hash_chain(),
            frozen=args.freeze,
        )
        if args.freeze:
            (out / "frozen.json").write_text(
                json.dumps(dict(trace_sha=sha256_file(out / "trace.json"), release=release))
            )
            audit(frames, records, train, test, args.seed).to_csv(out / "audit.csv", index=False)
            export(out, frames, records, train, train + val + test)
        (out / "summary.json").write_text(json.dumps(summary, indent=2))
        print(summary)
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
