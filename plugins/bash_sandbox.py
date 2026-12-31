"""Bubblewrap-isolated bash execution plugin."""

from __future__ import annotations

import base64
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from plugins import PluginResult, RunContext


def execute(
    script_body: str,
    data: bytes | None,
    out: Path,
    *,
    mounts: dict[str, Path] | None = None,
    work: Path | None = None,
    timeout: int = 25,
) -> int:
    """Run one bash script in a disposable Bubblewrap sandbox. No host fallback."""
    out.mkdir(mode=0o700)
    script = out / "script.sh"
    script.write_text(script_body, encoding="utf-8")
    prefix = Path(sys.prefix).resolve()
    base_prefix = Path(sys.base_prefix).resolve()
    py_exe = Path(sys.executable).resolve()
    with TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if work is None:
            work = tmp_path / "work"
            work.mkdir(mode=0o700)
        # plot.png is a per-step output. Never credit an earlier plot to a new step.
        plot = work / "plot.png"
        if plot.is_symlink() or not plot.is_dir():
            plot.unlink(missing_ok=True)
        bind_args: list[str] = []
        if base_prefix != prefix:
            bind_args.extend(["--ro-bind", str(base_prefix / "lib"), str(base_prefix / "lib")])
        if data is not None:
            table = tmp_path / "data.csv"
            table.write_bytes(data)
            bind_args.extend(["--ro-bind", str(table), "/data.csv"])
        for rel_name, host_path in sorted((mounts or {}).items()):
            clean = Path(rel_name).name
            bind_args.extend(["--ro-bind", str(Path(host_path).resolve()), f"/data/{clean}"])
        cmd = [
            "/usr/bin/bwrap",
            "--unshare-user",
            "--unshare-all",
            "--disable-userns",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
            "--ro-bind", "/usr/bin", "/usr/bin",
            "--symlink", "usr/bin", "bin",
            "--ro-bind", "/usr/lib", "/usr/lib",
            "--symlink", "usr/lib", "lib",
            "--ro-bind", "/usr/lib64", "/usr/lib64",
            "--symlink", "usr/lib64", "lib64",
            "--ro-bind", "/usr/share/fonts", "/usr/share/fonts",
            "--ro-bind", "/etc/fonts", "/etc/fonts",
            "--ro-bind", str(prefix / "lib"), "/py/lib",
            "--ro-bind", str(py_exe), "/py/bin/python",
            "--symlink", "python", "/py/bin/python3",
            "--dev", "/dev",
            "--proc", "/proc",
            "--size", "67108864",
            "--tmpfs", "/tmp",
            *bind_args,
            "--ro-bind", str(script), "/script.sh",
            "--bind", str(work), "/work",
            "--remount-ro", "/",
            "--chdir", "/work",
            "--setenv", "HOME", "/work",
            "--setenv", "XDG_CACHE_HOME", "/tmp/cache",
            "--setenv", "MPLCONFIGDIR", "/tmp/mpl",
            "--setenv", "PATH", "/py/bin:/usr/bin:/bin",
            "--setenv", "MPLBACKEND", "Agg",
            "--setenv", "OPENBLAS_NUM_THREADS", "1",
            "--setenv", "OMP_NUM_THREADS", "1",
            "/usr/bin/prlimit",
            "--as=2147483648",
            f"--cpu={max(20, timeout - 5)}",
            "--fsize=4194304",
            "--nproc=32",
            "--nofile=128",
            "--core=0",
            "--",
            "/usr/bin/bash",
            "-e",
            "/script.sh",
        ]
        log = out / "console.txt"
        with log.open("wb") as stream:
            try:
                result = subprocess.run(
                    cmd,
                    check=False,
                    stdin=subprocess.DEVNULL,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=timeout,
                )
                status = result.returncode
            except subprocess.TimeoutExpired:
                status = 124
                stream.write(b"\nTime limit exceeded.\n")
        if not status and not plot.is_symlink() and plot.is_file() and plot.stat().st_size:
            try:
                with Image.open(plot, formats=["PNG"]) as img:
                    if img.width * img.height > 8_000_000:
                        raise ValueError("Reduce figure size")
                    img.thumbnail((1400, 1400))
                    img.convert("RGB").save(out / "plot.png")
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                status = 65
                with log.open("a", encoding="utf-8") as f:
                    print("Cannot read plot.png:", exc, file=f)
        return status


class BashSandboxPlugin:
    name = "bash"
    prompt_hint = (
        "Run a fresh isolated bash script (no network, read-only inputs at /data.csv and/or /data/, "
        "writable cwd /work). Files in /work persist across steps and are copied on --previous. "
        "Only plot.png is cleared before each step. Standard CLI tools (including pdftotext) and "
        "`python` (pandas, numpy, scipy, sklearn, matplotlib) are on PATH. Use fixed seeds. "
        "Print concise aggregate results with n and uncertainty; never print individual records. "
        "Save a legible chart to plot.png in /work. Trimmed logs are saved under /work/.logs/."
    )

    def __init__(self, timeout: int = 25) -> None:
        self.timeout = timeout

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        folder = ctx.out_dir / f"step-{ctx.step}"
        work = ctx.out_dir / "work"
        status = execute(
            body, ctx.data, folder, mounts=ctx.mounts, work=work, timeout=self.timeout
        )
        full_log = (folder / "console.txt").read_text(errors="replace")
        trimmed = len(full_log) > 4000
        log_rel: str | None = None
        if trimmed:
            spill = work / ".logs" / f"step-{ctx.step}.txt"
            spill.parent.mkdir(mode=0o700, exist_ok=True)
            spill.write_text(full_log, encoding="utf-8")
            log_rel = f".logs/step-{ctx.step}.txt"
            n_lines = len(full_log.splitlines())
            log = (
                full_log[:1800]
                + f"\n[... trimmed ({len(full_log)} chars, {n_lines} lines). "
                + f"Full output saved to /work/{log_rel}; inspect with `read` ...]\n"
                + full_log[-2000:]
            )
        else:
            log = full_log
        text = f"Step {ctx.step}, exit {status}. Console:\n{log}"
        image = folder / "plot.png"
        if not status and image.exists():
            url = "data:image/png;base64," + base64.b64encode(image.read_bytes()).decode()
            obs: str | list[dict] = [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": url}},
            ]
        else:
            obs = text
        meta: dict[str, object] = dict(exit=status, image=isinstance(obs, list), trimmed=trimmed)
        if log_rel is not None:
            meta["log_path"] = log_rel
        return PluginResult(
            observation=obs,
            ok=(status == 0),
            step_dir=folder,
            meta=meta,
        )
