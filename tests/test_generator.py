"""The synthetic data is reproducible."""

from __future__ import annotations

import filecmp
import subprocess
import sys

from bankfin.db import REPO_ROOT


def test_generator_reproduces_committed_data(tmp_path):
    subprocess.run([sys.executable, "generator/generate_data.py", "--output", str(tmp_path)],
                   check=True, cwd=REPO_ROOT, capture_output=True)
    data = REPO_ROOT / "data"
    committed = sorted(p.name for p in data.iterdir() if p.is_file())
    assert committed == sorted(p.name for p in tmp_path.iterdir())
    _, mismatch, errors = filecmp.cmpfiles(data, tmp_path, committed, shallow=False)
    assert not mismatch and not errors
