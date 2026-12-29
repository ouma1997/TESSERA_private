"""Export a compact, inspectable skill receipt per action, without donor rows."""

import csv
import json
import sys
from pathlib import Path

from core.skills import SkillIndex


def export(out):
    index = SkillIndex()
    trace = json.loads((out / "trace.json").read_text())
    rows = []
    for r in trace:
        for stage, a in (
            ("plan", r["plan"]),
            ("investigate", r["action"]),
            ("challenge", r["challenge"]["planner"]),
        ):
            skills = a["skills"]
            if skills["package_sha256"] != index.digest:
                raise ValueError("Installed skill bundle differs from this run")
            refs = skills["references"]
            selected = next((ref for ref in refs if ref["id"] == a.get("method_ref")), None)
            quote = a.get("method_quote", "")
            if quote and (not selected or quote not in selected["text"]):
                raise ValueError("Quote not found in recorded reference")
            rows.append(
                dict(
                    round=r["version"],
                    action=stage,
                    choice=a["choice"],
                    policy=a["policy"],
                    mode=skills["mode"],
                    prompt_tokens=skills["prompt_tokens"],
                    loaded=" | ".join(e["path"] for e in skills["entries"]),
                    references=len(refs),
                    community=sum("community_" in v["path"] for v in refs),
                    citation_status=a.get("citation_status", "legacy_unverified"),
                    source=selected["path"] if selected else "",
                    line=selected["line"] if selected else "",
                    excerpt=quote,
                )
            )
    with (out / "skill_usage.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(
        out,
        len(rows),
        "decisions,",
        sum(r["mode"] == "full_body" for r in rows),
        "full bodies,",
        sum(bool(r["community"]) for r in rows),
        "with community references",
    )


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        export(Path(folder))
