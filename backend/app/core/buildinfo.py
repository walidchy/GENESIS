"""Build information captured for experiment provenance: the commit, and whether it is the code.

A commit hash names a result's source only if the code that ran was that commit. Both facts are
read once per process, when it starts, which is when the code was loaded.
"""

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


@lru_cache(maxsize=1)
def source_modified() -> bool | None:
    """Whether the code under ``backend/app`` differs from the commit :func:`git_commit` names.

    ``True`` when a tracked file there is changed or a file there is not tracked at all, ``None``
    when git cannot say. A result made from modified code cannot be reproduced from its commit
    alone, so an experiment records this next to the commit.
    """
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--", "backend/app"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return bool(result.stdout.strip()) if result.returncode == 0 else None
