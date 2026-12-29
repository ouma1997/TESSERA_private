"""Repeated donor split controls. Each shuffled arm permutes inside each side only."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from eval.decision_point_1 import run_quantitative


def once(job):
    target, seed = job
    r = run_quantitative(target, seed=seed)
    return dict(target=target, seed=seed, **r["r2"])


if __name__ == "__main__":
    out = Path(os.environ.get("PANCREAS_OUT", "runs/m2"))
    out.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(once, [(t, s) for t in ("penn", "vandy") for s in range(1228, 1248)]))
    df = pd.DataFrame(rows)
    df.to_csv(out / "repeat.csv", index=False)
    print(df.groupby("target").median().to_string())
