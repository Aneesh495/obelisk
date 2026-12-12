import subprocess
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[2] / "bin" / "obelisk"


class TranspileOutputTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.source = self.work / "fixture.bf"
        self.source.write_text("+++++.", encoding="ascii")

    def test_stdout_and_file_emit_same_c(self):
        file = self.work / "result.c"
        stdout = subprocess.run([CLI, "transpile", self.source], check=True, capture_output=True)
        output = subprocess.run([CLI, "transpile", self.source, "-o", file], check=True, capture_output=True)
        self.assertIn(b"obelisk_kernel_main", stdout.stdout)
        self.assertEqual(file.read_bytes(), stdout.stdout)
        self.assertIn(b"Transpiled C source written", output.stdout)

    @unittest.skipUnless(Path("/dev/full").is_char_device(), "requires /dev/full")
    def test_rejected_output_does_not_report_success(self):
        with self.subTest(destination="named output"):
            result = subprocess.run([CLI, "transpile", self.source, "-o", "/dev/full"], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Transpiled C source written", result.stdout)
            self.assertIn(b"Cannot write transpiled C source", result.stderr)
        with self.subTest(destination="standard output"):
            with open("/dev/full", "wb") as full:
                result = subprocess.run([CLI, "transpile", self.source], stdout=full, stderr=subprocess.PIPE)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"Cannot write transpiled C source", result.stderr)
