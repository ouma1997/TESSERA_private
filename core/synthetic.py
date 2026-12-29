"""Small deterministic fixtures for exercising the research loop offline."""

import numpy as np
import pandas as pd

from agents.clinical import CLINICAL_CONTEXT_COLS, CLINICAL_CORE_COLS
from agents.physiology import PHYS_VIEWS


def synthetic_frames(seed: int, n: int = 160) -> dict[str, pd.DataFrame]:
    """Generate paired model-space features. No real data or physiological units."""
    rng = np.random.default_rng(seed)
    ids = pd.Index([f"SYN-{i:04d}" for i in range(n)], name="donor_id")
    factors = rng.normal(size=(n, 3))
    columns = {
        "clinical": CLINICAL_CONTEXT_COLS + CLINICAL_CORE_COLS,
        "physiology": sum(PHYS_VIEWS.values(), ()),
    }
    frames = {}
    for name, keys in columns.items():
        values = factors @ rng.normal(size=(3, len(keys))) + rng.normal(size=(n, len(keys))) * 0.4
        values[rng.random(values.shape) < 0.08] = np.nan
        frames[name] = pd.DataFrame(values, index=ids, columns=keys)
    return frames
