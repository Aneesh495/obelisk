"""Exercise normal terminal output across the advertised execution tiers."""

import subprocess
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[2] / "bin" / "obelisk"


class JitCliOutputTest(unittest.TestCase):
    def test_all_tiers_print_the_same_bytes(self):
        programs = {
            "hello": ("++++++++[>++++++++<-]>+.", b"A"),
            "multiple": ("+++++.+.", b"\x05\x06"),
        }
        with tempfile.TemporaryDirectory() as directory:
            for name, (source, expected) in programs.items():
                fixture = Path(directory) / (name + ".bf")
                fixture.write_text(source, encoding="ascii")
                for tier in range(3):
                    with self.subTest(fixture=name, tier=tier):
                        result = subprocess.run([CLI, "run", fixture, f"--tier={tier}"],
                                                capture_output=True, timeout=10)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout, expected)
