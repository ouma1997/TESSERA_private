"""Central paths and local single-GPU official Qwen4 configuration."""

from __future__ import annotations

import os
from pathlib import Path

SYSTEM_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = (
    Path(os.environ.get("TESSERA_PROJECT_ROOT", SYSTEM_ROOT.parent)).expanduser().resolve()
)

# Read-only data snapshots (existing verified baselines)
SNAPSHOT_DB = (
    Path(
        os.environ.get(
            "TESSERA_SNAPSHOT_DB",
            PROJECT_ROOT / "99.archive/04.pancreas_agent/data/clinical_phys_snapshot.sqlite",
        )
    )
    .expanduser()
    .resolve()
)
SKILLS_DIR = (
    Path(os.environ.get("TESSERA_SKILLS_DIR", SYSTEM_ROOT / "skills"))
    .expanduser()
    .resolve()
)

# OpenAI-compatible LLM endpoint (defaults to local loopback Qwen4 on PANCREAS_PORT)
LLM_BASE_URL = (
    os.environ.get("TESSERA_BASE_URL")
    or os.environ.get("OPENAI_BASE_URL")
    or f"http://127.0.0.1:{int(os.environ.get('PANCREAS_PORT', '8003'))}/v1"
)
LLM_MODEL = (
    os.environ.get("TESSERA_MODEL")
    or os.environ.get("OPENAI_MODEL")
    or "qwen4-35b-a3b-official-ud-iq4_xs"
)
LLM_API_KEY = os.environ.get("TESSERA_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
LLM_TEMPERATURE = 0.2
LLM_MAX_TOKENS = 2048

# Public read-only PanKgraph openCypher Knowledge Graph API (no API key required)
PANKGRAPH_API_URL = os.environ.get("PANKGRAPH_API_URL", "https://api.pankgraph.org/12/14/26/query")
PANKGRAPH_TIMEOUT = 15

# Modality -> skill folder mapping
MODALITY_SKILLS: dict[str, tuple[str, ...]] = {
    "clinical": ("pancreas-analysis-router", "pancreas-clinical-and-genetics"),
    "physiology": ("pancreas-analysis-router", "pancreas-islet-physiology"),
    "scrna": ("pancreas-analysis-router", "pancreas-single-cell-rna"),
    "spatial": ("pancreas-analysis-router", "pancreas-spatial-and-histology"),
    "ihc": ("pancreas-analysis-router", "pancreas-spatial-and-histology"),
    "epigenomics": ("pancreas-analysis-router", "pancreas-epigenomics"),
    "immune": ("pancreas-analysis-router", "pancreas-immune-and-multiome"),
    "multiome": ("pancreas-analysis-router", "pancreas-immune-and-multiome"),
    "wgs": ("pancreas-analysis-router", "pancreas-clinical-and-genetics"),
}
