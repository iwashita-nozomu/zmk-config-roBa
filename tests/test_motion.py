"""Run the real motion controller against local C test fixtures."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MotionTests(unittest.TestCase):
    def test_production_motion_dwell_time_boundaries(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "motion-dwell"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-pedantic", str(root / "tests/motion_dwell.c"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_production_mouse_lifecycle_pending_requests(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, "-B", str(root / "tests/bug/temp_layer_pending.py")],
                       check=True)

if __name__ == "__main__":
    unittest.main()
