#!/usr/bin/env python3
"""Reproducible source-only bundle for the four offline tape lessons."""

from argparse import ArgumentParser
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "LICENSE",
    "bf/educational/transactions.bf",
    "bf/educational/indexed_transactions.bf",
    "bf/educational/nested_transactions.bf",
    "bf/educational/deep_transactions.bf",
    "docs/NATIVE_TRANSACTIONS.md",
    "docs/INDEXED_NATIVE_TRANSACTIONS.md",
    "docs/NESTED_NATIVE_TRANSACTIONS.md",
    "docs/DEEP_NATIVE_SCOPE.md",
    "tools/generate_indexed_transactions.py",
    "tools/generate_nested_transactions.py",
    "tools/generate_deep_transactions.py",
    "tools/package_symbolic_lessons.py",
    "tests/integration/test_native_transactions.py",
    "tests/integration/test_indexed_native_transactions.py",
    "tests/integration/test_nested_native_transactions.py",
    "tests/integration/test_nested_finite_graph.py",
    "tests/integration/test_deep_native_transactions.py",
    "tests/integration/test_deep_slot_projection.py",
)


def bundle(root=ROOT):
    """Build an in-memory source artifact with stable bytes and ordering."""
    content = {name: (root / name).read_bytes() for name in FILES}
    manifest = {"schema": 1, "scope": "offline-symbolic-lessons-source",
                "files": [{"path": name, "bytes": len(data),
                           "sha256": sha256(data).hexdigest()}
                          for name, data in sorted(content.items())]}
    content["manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(content.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(data), 0o644, 0
            archive.addfile(item, io.BytesIO(data))
    compressed = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=compressed,
                       compresslevel=9, mtime=0) as stream:
        stream.write(tar.getvalue())
    return compressed.getvalue()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = bundle()
    args.output.write_bytes(data)
    print(f"{sha256(data).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
