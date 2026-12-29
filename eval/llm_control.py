"""Blind local model to condition and donor ID. Same five test folds as DP1."""

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from agents import ClinicalAgent, PhysiologyAgent
from agents.physiology import PHYS_VIEWS
from core.llm import LocalQwenClient
from core.splits import make_donor_kfold
from eval.decision_point_1 import _knn_feature, shuffle_within_fold


def main():
    out = Path(os.environ.get("PANCREAS_OUT", "runs/m2"))
    out.mkdir(exist_ok=True, parents=True)
    client = LocalQwenClient()
    if not client.is_available():
        raise RuntimeError("Official Qwen required")
    ca = ClinicalAgent(llm_client=client)
    pa = PhysiologyAgent(attach_skills=False)
    raw, _ = ca.load(log_transform=False)
    phys, _ = pa.load()
    target = phys.v_ins_g167_mean.dropna()
    x = phys.loc[target.index].drop(columns=list(PHYS_VIEWS["vandy"]))
    rng = np.random.default_rng(1228)
    outputs = []
    receipts = []
    for split in make_donor_kfold(list(target.index)):
        tr, te = list(split.train_donors), list(split.test_donors)
        sh = shuffle_within_fold(x, tr, te, rng)
        med = float(np.median(np.exp(target.loc[tr])))
        group = raw.loc[te].rename(columns={"hba1c": "hba1c_pct", "bmi": "bmi_kg_m2"})
        truth = np.exp(target.loc[te]) >= med
        res = pd.DataFrame(dict(fold=split.fold, observed_above=truth.astype(int)))
        for name, data in (("clinical", None), ("numeric", x), ("shuffled", sh)):
            inp = group.copy()
            if data is not None:
                pred = np.exp(_knn_feature(pa, data, tr, target.loc[tr], te))
                inp["neighbor_estimate_ng_per_100_IEQs_min"] = pred
                res[name + "_alone"] = (pred >= med).astype(int)
            rows = json.loads(inp.reset_index(drop=True).round(5).to_json(orient="records"))
            prompt = (
                "Predict whether each row's Vanderbilt mean insulin secretion under 16.7 mM glucose "
                "is at or above the training median (1) or below (0). Units ng/100 IEQs/min. "
                "Any neighbor estimate is derived from other physiological assays and training donors only. "
                "Output ONLY a JSON list of "
                + str(len(te))
                + " binary integers in row order, no prose."
            )
            for attempt in range(2):
                answer = ca.reason(prompt, dict(training_median=med, rows=rows)).content
                try:
                    vals = json.loads(answer[answer.index("[") : answer.rindex("]") + 1])
                    if len(vals) == len(te) and all(v in (0, 1) for v in vals):
                        break
                except (ValueError, TypeError):
                    pass
            else:
                raise ValueError("Invalid output in fold " + str(split.fold))
            receipts.append(dict(fold=split.fold, condition=name, skills=ca.last_skill_context))
            res[name] = vals
        outputs.append(res)
    (out / "llm_control_skills.json").write_text(json.dumps(receipts, indent=2))
    df = pd.concat(outputs)
    df.to_csv(out / "llm_control.csv", index_label="donor_id")
    metrics = {k: float((df[k] == df.observed_above).mean()) for k in df.columns[2:]}
    (out / "llm_control.json").write_text(
        json.dumps(dict(model=client.model, n=len(df), accuracy=metrics), indent=2)
    )
    print(metrics)


if __name__ == "__main__":
    main()
