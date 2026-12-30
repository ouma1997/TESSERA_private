"""Minimal Plugin protocol: everything the agent can call is a Plugin."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class RunContext:
    step: int
    out_dir: Path
    data: bytes | None = None
    mounts: dict[str, Path] = field(default_factory=dict)


@dataclass(frozen=True)
class PluginResult:
    observation: str | list[dict[str, Any]]
    ok: bool = True
    step_dir: Path | None = None
    meta: dict[str, Any] = field(default_factory=dict)


class Plugin(Protocol):
    name: str
    prompt_hint: str

    def run(self, body: str, ctx: RunContext) -> PluginResult: ...
