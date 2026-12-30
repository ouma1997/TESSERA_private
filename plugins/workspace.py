"""Private working files for one episode."""

import shutil
from pathlib import Path


def prepare(out: Path, previous: Path | None) -> None:
    """Fork only after memory.recall has validated the previous episode."""
    work = out / "work"
    if previous is not None and (previous / "work").is_dir():
        source = previous / "work"
        if source.is_symlink():
            raise ValueError("Invalid workspace root")
        shutil.copytree(source, work, symlinks=True)
    else:
        work.mkdir(mode=0o700)
