"""Distinguish a complete profile from a sample stopped by the step budget."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROFILER = Path(__file__).resolve().parents[2] / "toolchain" / "tape_profiler.py"


class TapeProfilerCLI(unittest.TestCase):
    def test_budget_limited_profile_is_printed_but_is_not_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "move.bf"
            source.write_text("++>++.", encoding="ascii")
            for budget, expected in ((3, 1), (6, 0), (8, 0)):
                with self.subTest(budget=budget):
                    result = subprocess.run(
                        [sys.executable, str(PROFILER), str(source), "--steps", str(budget)],
                        cwd=root, capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    self.assertIn("Heatmap", result.stdout)
                    self.assertEqual("step budget exhausted" in result.stderr, expected == 1)
                    self.assertIn(f"Total Steps: {min(budget, 6)}", result.stdout)


if __name__ == "__main__":
    unittest.main()
