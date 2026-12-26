"""What every run of the suite sets up."""

import os
import sys

# Claude Code sessions set PYTHONDONTWRITEBYTECODE. Without compiled files every
# process of a run compiles the sources and the tests again. `__pycache__` is
# ignored by git.
os.environ.pop("PYTHONDONTWRITEBYTECODE", None)
sys.dont_write_bytecode = False


def pytest_xdist_auto_num_workers(config):
    """Say how many processes `-n auto` starts: none for a file or two.

    A worker imports and collects the whole selection before its first test, so
    for a few files one process is quicker. PYTEST_XDIST_AUTO_NUM_WORKERS
    overrides the number, on a machine that is short of memory.
    """
    if os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS"):
        return None
    if config.args and all(".py" in arg for arg in config.args):
        return 0
    return min(3, max(1, (os.cpu_count() or 2) // 2))
