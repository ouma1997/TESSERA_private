"""Research policy for a modality. Only discovery measurements are visible here."""

import json
from dataclasses import asdict

import numpy as np
import pandas as pd

from agents.clinical import CLINICAL_CORE_COLS
from agents.physiology import PHYS_VIEWS
from core.schema import NumericMessage, sha256_json
from core.skills import match_reference


def ask(agent, instruction, context, options):
    """Only whitelisted analyses run. An invalid response is visible in the trace."""
    if not options:
        raise ValueError("No eligible actions")
    if agent.llm is None:
        return dict(choice=options[0], reason="Highest ranked eligible action", policy="ranking")
    prompt = (
        instruction + " Return a single JSON object with keys choice (exact option), "
        "reason (one sentence), question (one falsifiable question), method_ref (one relevant supplied R identifier or null), method_quote (copy an exact contiguous 15-80 character excerpt from that reference, preserving punctuation and backticks), method_use (how it informs the choice, no invented assays). No other text. "
        "Prior tests are cross-modal rank ridge only. State new questions as hypotheses. Do not invent previous tests. No diagnosis, clinical advice or causal claims. All scores are dimensionless. "
        "Options: " + json.dumps(options)
    )
    response = agent.reason(prompt, context)
    raw = response.content
    try:
        obj = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        if obj["choice"] not in options or response.truncated_think:
            raise ValueError
        receipt = agent.last_skill_context
        return dict(
            **match_reference(obj, receipt),
            skills=receipt,
            choice=obj["choice"],
            reason=str(obj["reason"]),
            question=str(obj.get("question", "")),
            policy=response.model,
        )
    except (ValueError, KeyError, TypeError):
        return dict(
            choice=options[0],
            policy="invalid_response_fallback",
            reason=raw[:400],
            skills=agent.last_skill_context,
        )


def curiosity(frame, history, learned=None):
    """Coverage, robust tail size and novelty vs earlier directions, with retry penalty."""
    rows = []
    for key in frame:
        x = frame[key].dropna()
        if len(x) < 15 or x.std() == 0:
            continue
        scale = max(1.4826 * (x - x.median()).abs().median(), 0.1 * x.std())
        tail = min(5.0, float(((x - x.median()).abs() / scale).quantile(0.95)))
        seen = [h for h in history if h["target"] == key]
        similarity = 0.0
        for h in history:
            if h["accepted"] and h["target"] in frame:
                similarity = max(
                    similarity, abs(frame[key].corr(frame[h["target"]], min_periods=10))
                )
        if learned is not None:
            for col in learned:
                similarity = max(similarity, abs(frame[key].corr(learned[col], min_periods=10)))
        score = (
            (1 + tail / 5) * np.sqrt(len(x) / len(frame)) * (1 - 0.7 * similarity) / (1 + len(seen))
        )
        rows.append(
            dict(
                target=key,
                n=len(x),
                tail=round(tail, 3),
                attempts=len(seen),
                novelty=round(1 - similarity, 3),
                score=round(float(score), 4),
            )
        )
    return sorted(rows, key=lambda r: -r["score"])


def message(agent, receiver, kind, payload, ids, question, version):
    return asdict(
        NumericMessage(
            msg_id=sha256_json([agent.modality, version, payload, question])[:16],
            sender=agent.modality,
            receiver=receiver.modality,
            object_level="donor",
            match_granularity="same_donor",
            model_version=version,
            reference_entity_ids=tuple(ids),
            payload_type=kind,
            payload=payload,
            uncertainty={"paired_n": len(ids)},
            question=question,
            evidence_refs=(agent.db_path.name,),
        )
    )


def propose(agent, peer, x, history, version, learned=None):
    ranking = curiosity(x, history, learned)
    options = [r["target"] for r in ranking if not r["attempts"]][:4]
    if not options:
        return None
    plan = ask(
        agent,
        "Select an unresolved local measurement for the other modality to explain. "
        "Use the previous failed or successful tests to propose a complementary investigation.",
        {"curiosity": ranking, "prior_tests": history[-5:]},
        options,
    )
    target = plan["choice"]
    # Rank coordinates have no physical units. No test donor or raw clinical text enters the prompt.
    ranks = x[target].dropna().rank(pct=True).round(6)
    req = message(
        agent,
        peer,
        "distribution",
        dict(target=target, percentiles=ranks.to_dict()),
        ranks.index,
        plan.get("question", f"Can your observations predict {target}?"),
        version,
    )
    return ranking, plan, req


def investigate(peer, agent, x, request, history, version):
    y = pd.Series(request["payload"]["percentiles"])
    groups = (
        dict(PHYS_VIEWS)
        if peer.modality == "physiology"
        else {
            "biomarkers": CLINICAL_CORE_COLS,
            "context": tuple(c for c in x if c not in CLINICAL_CORE_COLS),
        }
    )
    groups["all"] = tuple(x.columns)
    # Train-only rank agreement is a proposal signal, never validation evidence.
    evidence = {}
    for name, cols in groups.items():
        sub = x.loc[y.index, list(cols)]
        paired = sub.notna().any(axis=1)
        if paired.sum() < 15:
            continue
        rho = sub.corrwith(y, method="spearman").dropna().round(3).to_dict()
        evidence[name] = dict(n=int(paired.sum()), rho=rho)
    eligible = sorted(
        evidence, key=lambda k: -max(map(abs, evidence[k]["rho"].values()), default=0)
    )
    if not eligible:
        return None
    action = ask(
        peer,
        "Choose a feature block to test the incoming hypothesis on unseen validation donors. "
        "Consider sample size, confounding and earlier failures. 'all' fits the joint block.",
        {
            "question": request["question"],
            "endpoint": request["payload"]["target"],
            "discovery_rank_agreement": evidence,
            "memory": history[-4:],
        },
        eligible,
    )
    reply = message(
        peer,
        agent,
        "local_direction",
        dict(block=action["choice"], evidence=evidence, features=list(groups[action["choice"]])),
        y.index,
        action.get("question", "Check validation gain"),
        version,
    )
    return action, reply


def fit_direction(x, y, alpha=10.0):
    """A peer-space direction with signed loadings anchored to an observed endpoint."""
    idx = y.dropna().index
    idx = idx[x.loc[idx].notna().any(axis=1)]
    if len(idx) < 12:
        raise ValueError("Insufficient paired rows")
    a = x.loc[idx]
    mu = a.mean().fillna(0.0)
    sd = a.std().replace(0.0, 1.0).fillna(1.0)
    z = ((a - mu) / sd).fillna(0.0).to_numpy()
    yy = y.loc[idx]
    if not yy.std() > 0:
        raise ValueError("Constant target")
    w = np.linalg.solve(z.T @ z + alpha * np.eye(z.shape[1]), z.T @ ((yy - yy.mean()) / yy.std()))
    return dict(
        n=len(idx),
        mu=mu.to_dict(),
        sd=sd.to_dict(),
        weights=dict(zip(x.columns, w.tolist())),
        center=float(yy.mean()),
        scale=float(yy.std()),
    )


def project(x, model):
    a = x[list(model["weights"])]
    z = (a - pd.Series(model["mu"])) / pd.Series(model["sd"])
    return (z.fillna(0.0) @ pd.Series(model["weights"])).where(a.notna().any(axis=1))


def assess(x, y, model):
    truth = (y - model["center"]) / model["scale"]
    pred = project(x, model)
    keep = truth.notna() & pred.notna()
    t, p = truth[keep], pred[keep]
    score = (
        None
        if len(t) < 2 or t.var() == 0
        else float(1 - ((t - p) ** 2).sum() / ((t - t.mean()) ** 2).sum())
    )
    return dict(n=len(t), r2=score)


def challenge(owner, name, action, model, training, y, validation, vy, score):
    """Requester selects a concrete falsification; receiver refits, without test data."""
    options = ["drop_top", "trim_tails", "high_coverage"]
    top = max(model["weights"], key=lambda k: abs(model["weights"][k]))
    if len(model["weights"]) == 1:
        options.remove("drop_top")
    check = ask(
        owner,
        "Select a stress test of the returned direction. drop_top removes its "
        "largest absolute loading. trim_tails excludes outer 10% at each end of training "
        "target ranks. high_coverage requires at least half the input features in training. "
        "No other analysis has been executed. Do not claim specific associations.",
        dict(endpoint=name, peer_block=action["choice"], top=top, validation=score),
        options,
    )
    cols = list(model["weights"])
    ids = y.index
    if check["choice"] == "drop_top":
        cols.remove(top)
    elif check["choice"] == "trim_tails":
        ids = y[y.between(0.1, 0.9)].index
    else:
        ids = ids[training.loc[ids, cols].notna().mean(axis=1) >= 0.5]
    result = {
        "choice": check["choice"],
        "planner": check,
        "features": cols,
        "changed": bool(len(cols) != len(model["weights"]) or len(ids) < len(y)),
    }
    if not result["changed"] or len(ids) < 12:
        return dict(**result, status="not_informative")
    try:
        alternate = fit_direction(training.loc[ids, cols], y.loc[ids])
    except ValueError:
        return dict(**result, status="insufficient_pairs")
    mask = project(validation, model).notna() & project(validation, alternate).notna()
    alt = assess(validation, vy.where(mask), alternate)
    base = assess(validation, vy.where(mask), model)
    if alt["n"] < 8 or alt["r2"] is None:
        status = "insufficient_pairs"
    elif alt["r2"] <= 0:
        status = "sensitive"
    else:
        status = "survives"
    return dict(
        **result,
        matched_original=base,
        matched_alternative=alt,
        status=status,
        training_pairs=alternate["n"],
    )
