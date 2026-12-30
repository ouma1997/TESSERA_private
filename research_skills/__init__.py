"""Domain-independent research methods, with no data access or model dependencies."""

from hashlib import sha256
from pathlib import Path

NAMES = (
    "form-open-questions",
    "assess-source-fit",
    "design-fair-comparison",
    "challenge-interpretation",
)


def load(names=NAMES):
    """Return selected instructions and content hashes, keeping evaluation cases separate."""
    bodies, hashes = [], {}
    for name in names:
        if name not in NAMES:
            raise ValueError(f"Unknown research skill: {name}")
        raw = (Path(__file__).parent / name / "SKILL.md").read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        bodies.append(f"## {name}\n" + raw.decode().split("---", 2)[2].strip())
    return "\n\n".join(bodies), hashes
