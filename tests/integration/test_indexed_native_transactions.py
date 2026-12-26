"""Independent dictionary oracle for a bounded offline native tape lesson."""

from collections import Counter
from itertools import product
from pathlib import Path
import random
import importlib.util
import tempfile
import subprocess
import sys
import unittest

from test_native_transactions import verify_static_layout

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = ROOT / "bf/educational/indexed_transactions.bf"
BINARY = ROOT / "bin/obelisk"
LOCAL = (2, 4, 8, 22, 24)
GLOBALS = (1, 6, 7, 10, 11, 12, 20, 21)


def oracle(records):
    """No tape representation: maps and optional snapshots are the state."""
    committed, working, saved = {}, None, None
    output = bytearray()
    for op, slot, operand in records:
        status, value = 3, 0
        if op in LOCAL and not 0 <= slot < 8:
            pass
        elif op == 1 and working is None:
            working = committed.copy()
            status = 1
        elif op == 2 and working is not None:
            working[slot] = operand
            status = 1
        elif op in (4, 22, 24):
            snapshot = (committed if working is None else working) if op == 4 else (
                committed if op == 22 else saved)
            if snapshot is not None:
                status, value = (1, snapshot[slot]) if slot in snapshot else (2, 0)
        elif op == 8 and working is not None:
            working.pop(slot, None)
            status = 1
        elif op in (6, 7) and working is not None:
            if op == 6:
                committed = working
            working, saved = None, None
            status = 1
        elif op == 10 and working is not None and saved is None:
            saved = working.copy()
            status = 1
        elif op == 11 and saved is not None:
            working = saved.copy()
            status = 1
        elif op == 12 and saved is not None:
            saved = None
            status = 1
        elif op in (20, 21):
            status, value = 1, int(working is not None if op == 20 else saved is not None)
        output.extend((status, value))
    return bytes(output)


def observe_all():
    return [(20, 255, 0), (21, 255, 0)] + [
        (op, slot, 0) for op, slot in product((4, 22, 24), range(8))]


def global_op(op):
    # Explicitly verify that a global operation ignores the slot and operand.
    return (op, 255, 173)


def reset():
    return [global_op(7), global_op(1)] + [
        (8, slot, 0) for slot in range(8)] + [global_op(6)]


def lifecycle(values):
    trace = reset() + observe_all() + [global_op(1)]
    trace += [(2, slot, val) for slot, val in enumerate(values)]
    trace += [global_op(10)] + observe_all()
    trace += [(8, slot, 0) if slot % 2 else (2, slot, 255 - values[slot])
              for slot in range(8)] + observe_all()
    trace += [global_op(11)] + observe_all() + [
        (2, slot, values[7 - slot]) for slot in range(8)] + [
        global_op(11), global_op(12), global_op(11), global_op(6)] + observe_all()
    trace += [global_op(1)] + [(8, slot, 0) for slot in range(8)] + [
        global_op(10), global_op(7)] + observe_all()
    return trace


class IndexedTransactions(unittest.TestCase):
    def native(self, records, tier):
        wire = bytes(x for record in records for x in record) + b"\0"
        completed = subprocess.run(
            [str(BINARY), "run", str(PROGRAM), f"--tier={tier}"],
            input=wire, capture_output=True, timeout=15, check=True,
        )
        return completed.stdout

    def assert_trace(self, records):
        want = oracle(records)
        self.assertEqual(len(want), 2 * len(records))
        for tier in (0, 1):
            with self.subTest(tier=tier, records=len(records)):
                actual = self.native(records, tier)
                if actual != want:
                    mismatch = next((i for i, (a, b) in enumerate(zip(actual, want))
                                     if a != b), min(len(actual), len(want)))
                    record = mismatch // 2
                    self.fail(f"record {record}, expected {want[2*record:2*record+2]!r}, "
                              f"got {actual[2*record:2*record+2]!r}, "
                              f"op {records[record] if record < len(records) else 'end'}")
        return want

    def test_empty_and_unused_codes(self):
        self.assert_trace([])
        self.assert_trace([(op, 0, 255) for op in range(1, 256)
                           if op not in LOCAL + GLOBALS] + observe_all())

    def test_all_eight_slots_and_three_snapshots(self):
        values = (0, 1, 17, 63, 127, 128, 254, 255)
        self.assert_trace(lifecycle(values))

    def test_invalid_slots_reject_all_local_ops_without_aliasing(self):
        # Every possible invalid byte, all five local commands; every valid
        # working/committed/saved pair observed before and after each batch.
        count = 0
        for start in range(8, 256, 16):
            trace = [global_op(1)] + [(2, slot, slot * 31) for slot in range(8)] + [
                global_op(6), global_op(1)] + [
                (2, slot, 255 - slot * 31) for slot in range(8)] + [
                global_op(10)] + observe_all()
            invalid = [(op, slot, 255) for slot in range(start, min(start + 16, 256))
                       for op in LOCAL]
            count += len(invalid)
            for action in invalid:
                trace += [action] + observe_all()
            trace += [global_op(7)] + observe_all()
            self.assert_trace(trace)
        self.assertEqual(count, 248 * len(LOCAL))

    def test_every_value_in_every_symbolic_slot(self):
        # Eight permutations of 256 byte values preserve lane diversity.
        seen = [Counter() for _ in range(8)]
        for base in range(0, 256, 16):
            trace = [global_op(1)]
            for value in range(base, base + 16):
                values = tuple((value + slot * 37) % 256 for slot in range(8))
                for slot, val in enumerate(values):
                    seen[slot][val] += 1
                    trace.append((2, slot, val))
                trace.extend((4, slot, 0) for slot in range(8))
            trace += [global_op(6)] + observe_all()
            self.assert_trace(trace)
        self.assertEqual([len(counter) for counter in seen], [256] * 8)
        self.assertTrue(all(set(c.values()) == {1} for c in seen))

    def test_slot_permutation_metamorphism(self):
        rng = random.Random(147)
        trace = lifecycle((7, 0, 255, 2, 13, 70, 113, 124))
        for _ in range(8):
            perm = list(range(8))
            rng.shuffle(perm)
            renamed = [(op, perm[slot] if op in LOCAL else slot, operand)
                       for op, slot, operand in trace]
            want = oracle(trace)
            self.assertEqual(oracle(renamed), want)
            self.assert_trace(renamed)

    def test_seeded_mixed_history(self):
        rng = random.Random(739)
        ops = LOCAL + GLOBALS + (3, 5, 9, 13, 23, 25, 255)
        for _ in range(12):
            history = [(rng.choice(ops), rng.choice(tuple(range(8)) + (8, 255)),
                        rng.randrange(256)) for _ in range(128)]
            trace = []
            for i in range(0, len(history), 16):
                trace.extend(history[i:i+16])
                trace.extend(observe_all())
            self.assert_trace(trace)

    def test_independent_oracle_rejects_aliased_native_rows(self):
        # Deliberately alias two symbolic rows in an isolated generated control.
        # The native state cannot then retain distinct values for both slots.
        path = ROOT / "tools/generate_indexed_transactions.py"
        spec = importlib.util.spec_from_file_location("indexed_control_emitter", path)
        emitter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emitter)
        emitter.ROWS = (emitter.ROWS[0], emitter.ROWS[0]) + emitter.ROWS[2:]
        control = emitter.generate()
        verify_static_layout(control, cell_limit=78)
        trace = [global_op(1), (2, 0, 19), (2, 1, 23), (4, 0, 0), (4, 1, 0)]
        wire = bytes(x for record in trace for x in record) + b"\0"
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "aliased.bf"
            wrong.write_text(control, encoding="ascii")
            for tier in (0, 1):
                actual = subprocess.run(
                    [str(BINARY), "run", str(wrong), f"--tier={tier}"],
                    input=wire, capture_output=True, timeout=5, check=True,
                ).stdout
                self.assertEqual(len(actual), len(oracle(trace)))
                self.assertNotEqual(actual, oracle(trace))
        self.assert_trace(trace)

    def test_native_layout_and_reproducible_emission(self):
        source = PROGRAM.read_text(encoding="ascii")
        layout = verify_static_layout(source, cell_limit=78)
        self.assertEqual((layout.minimum, layout.maximum, layout.final), (0, 78, 0))
        self.assertGreater(layout.loops, 0)
        subprocess.run(
            [sys.executable, str(ROOT / "tools/generate_indexed_transactions.py"), "--check"],
            check=True, timeout=5,
        )


if __name__ == "__main__":
    unittest.main()
