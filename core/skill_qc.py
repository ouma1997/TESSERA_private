"""Read-only local audits distributed with the community skill package."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from config import PROJECT_ROOT, SKILLS_DIR
from core.schema import sha256_file
from core.skills import list_skills


def run_audits(out):
    out = Path(out).resolve()
    data = PROJECT_ROOT / "00.dataset"
    if out.is_relative_to(data.resolve()):
        raise ValueError("Write QC outside the raw data tree")
    out.mkdir(parents=True, exist_ok=True)
    registry = list_skills()
    commands = {
        "clinical": (
            "pancreas-clinical-and-genetics",
            "audit_clinical_labels.py",
            [
                "--input",
                data / "04.Clinical/Donor_Summary_222.xlsx",
                "--pancdb-donors",
                data / "PancDB_metadata.zip",
            ],
        ),
        "physiology": (
            "pancreas-islet-physiology",
            "check_physiology_qc.py",
            ["--root", data / "05.Islet_Physiology/extracted/hpapdata"],
        ),
    }
    receipts = {}
    for key, (skill, filename, args) in commands.items():
        relative = f"{skill}/scripts/{filename}"
        if relative not in registry[skill]["scripts"]:
            raise ValueError(f"Script missing from skill registry: {relative}")
        script = SKILLS_DIR / relative
        report = out / f"{key}.json"
        result = subprocess.run(
            [sys.executable, "-B", script, *args, "--json-out", report],
            check=True,
            capture_output=True,
            text=True,
        )
        json.loads(report.read_text())
        (out / f"{key}.log").write_text(result.stdout + result.stderr)
        receipts[key] = dict(
            script=relative,
            script_sha256=sha256_file(script),
            report=report.name,
            report_sha256=sha256_file(report),
        )
    (out / "receipts.json").write_text(json.dumps(receipts, indent=2))
    return receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out", type=Path, default=Path(os.environ.get("PANCREAS_OUT", "runs/skills")) / "qc"
    )
    print(json.dumps(run_audits(parser.parse_args().out), indent=2))
