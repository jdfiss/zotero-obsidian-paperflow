"""Optional progress reporting to an external task monitor.

Set `[progress] module_dir` to a folder holding `task_progress.py` that exposes
`Progress(name, total=, done=)` with `.step(current=)`, `.finish()`, `.fail(reason)`.
Without it every call here does nothing.
"""
from __future__ import annotations

import sys

from .config import Config


class _Null:
    def step(self, current: str = "") -> None: ...
    def finish(self) -> None: ...
    def fail(self, reason: str = "") -> None: ...


def start(cfg: Config, name: str, total: int):
    if not cfg.progress_module_dir or not cfg.progress_module_dir.exists():
        return _Null()
    try:
        sys.path.insert(0, str(cfg.progress_module_dir))
        from task_progress import Progress  # type: ignore
        return Progress(name, total=total, done=0)
    except Exception:  # noqa: BLE001 - progress is never worth failing for
        return _Null()
