"""Relocated source bundle verification for offline educational lessons."""

import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PACKAGER = ROOT / "tools/package_symbolic_lessons.py"


class SymbolicLessonPackage(unittest.TestCase):
    def test_reproducible_source_and_relocated_native_witness(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            paths = (root / "a.tar.gz", root / "b.tar.gz")
            for path in paths:
                subprocess.run([sys.executable, str(PACKAGER), str(path)],
                               check=True, capture_output=True, timeout=10, cwd=root)
            data = paths[0].read_bytes()
            self.assertEqual(data, paths[1].read_bytes())
            dest = root / "relocated"
            dest.mkdir()
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
                names = archive.getnames()
                manifest = json.load(archive.extractfile("manifest.json"))
                entries = manifest["files"]
                self.assertEqual(manifest["schema"], 1)
                self.assertEqual(manifest["scope"], "offline-symbolic-lessons-source")
                self.assertEqual(len(entries), 19)
                self.assertEqual(names, sorted(names))
                self.assertEqual(set(names), {entry["path"] for entry in entries} | {"manifest.json"})
                for entry in entries:
                    name = entry["path"]
                    self.assertNotIn("..", Path(name).parts)
                    self.assertFalse(Path(name).is_absolute())
                    item = archive.getmember(name)
                    self.assertTrue(item.isfile())
                    self.assertEqual((item.mtime, item.mode), (0, 0o644))
                    payload = archive.extractfile(item).read()
                    self.assertEqual(len(payload), entry["bytes"])
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), entry["sha256"])
                    self.assertEqual(payload, (ROOT / name).read_bytes())
                    target = dest / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(payload)
            self.assertEqual(len(tuple((dest / "bf/educational").glob("*.bf"))), 4)
            for gen in sorted((dest / "tools").glob("generate_*.py")):
                subprocess.run([sys.executable, str(gen), "--check"], cwd=dest,
                               capture_output=True, check=True, timeout=10)
            relocated_archive = root / "relocated.tar.gz"
            subprocess.run([sys.executable, str(dest / "tools/package_symbolic_lessons.py"),
                            str(relocated_archive)], cwd=dest, check=True,
                           capture_output=True, timeout=10)
            self.assertEqual(relocated_archive.read_bytes(), data)
            # Source archive deliberately excludes the runtime. Supply the
            # independently built repository binary for offline native replay.
            (dest / "bin").mkdir()
            shutil.copy2(ROOT / "bin/obelisk", dest / "bin/obelisk")
            subprocess.run([sys.executable, "-m", "unittest",
                            "test_deep_slot_projection.DeepSlotProjection.test_disjoint_updates_commute_and_alias_control_disagrees",
                            "test_deep_slot_projection.DeepSlotProjection.test_released_frame_cannot_restore_either_coordinate"],
                           cwd=dest / "tests/integration", check=True,
                           capture_output=True, timeout=30)
            print(f"symbolic source bundle: {len(entries)} inputs, {len(data)} bytes, "
                  f"sha256={hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    unittest.main()
