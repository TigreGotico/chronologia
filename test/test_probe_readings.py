"""Each sentence of test/probes/readings reads as its row says."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_reading_differs_from_the_record():
    done = subprocess.run([sys.executable, "scripts/gate.py", "readings"], cwd=ROOT,
                          capture_output=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    assert done.returncode == 0, done.stdout + done.stderr
