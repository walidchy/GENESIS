"""Build information (git commit) captured for experiment provenance."""

from __future__ import annotations

import subprocess
from functools import lru_cache

from app.core.settings import REPO_ROOT


@lru_cache(maxsize=1)
def git_commit() -> str | None:
    """Return the current git commit hash, or ``None`` when git is unavailable.

    Called once per process; the result is cached because experiments record it at creation.
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = result.stdout.strip()
    return commit if result.returncode == 0 and len(commit) == 40 else None
