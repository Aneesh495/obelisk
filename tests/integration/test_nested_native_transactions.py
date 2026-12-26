"""Independent stack and cross-version oracles for the offline tape lessons."""

from collections import deque
from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import unittest

from test_native_transactions import model, verify_static_layout
from test_indexed_native_transactions import oracle as indexed_oracle

ROOT = Path(__file__).resolve().parents[2]
BINARY = ROOT / "bin/obelisk"
LOCAL = (2, 4, 8, 22, 24, 25)
GLOBAL = (1, 6, 7, 10, 11, 12, 20, 21)


def native(name, records, tier):
    return subprocess.run(
        [str(BINARY), "run", str(ROOT / "bf/educational" / name), f"--tier={tier}"],
        input=bytes(x for record in records for x in record) + b"\0",
        capture_output=True, check=True, timeout=20,
    ).stdout


def nested_oracle(records):
    committed, working, stack = {}, None, []
    out = bytearray()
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
        elif op == 8 and working is not None:
            working.pop(slot, None)
            status = 1
        elif op in (6, 7) and working is not None:
            if op == 6:
                committed = working
            working, stack = None, []
            status = 1
        elif op == 10 and working is not None and len(stack) < 2:
            stack.append(working.copy())
            status = 1
        elif op == 11 and stack:
            working = stack[-1].copy()
            status = 1
        elif op == 12 and stack:
            stack.pop()
            status = 1
        elif op in (4, 22, 24, 25):
            snapshot = ((committed if working is None else working) if op == 4
                        else committed if op == 22
                        else stack[-1] if op == 24 and stack
                        else stack[0] if op == 25 and stack else None)
            if snapshot is not None:
                status, value = (1, snapshot[slot]) if slot in snapshot else (2, 0)
        elif op == 20:
            status, value = 1, int(working is not None)
        elif op == 21:
            status, value = 1, len(stack)
        out.extend((status, value))
    return bytes(out)


def flags_and_snapshots():
    return [(20, 255, 0), (21, 255, 0)] + [
        (op, slot, 0) for op, slot in product((4, 22, 24, 25), range(8))]


def g(op):
    return (op, 255, 173)


def translate(records, alias=False):
    local = {2: (2, 0), 3: (2, 1), 4: (4, 0), 5: (4, 1),
             8: (8, 0), 9: (8, 1), 22: (22, 0), 23: (22, 1),
             24: (24, 0), 25: (24, 1)}
    out = []
    for op, value in records:
        mapped, slot = local.get(op, (op, 255))
        out.append((mapped, 0 if alias and slot == 1 else slot, value))
    return out


class NestedTransactions(unittest.TestCase):
    def check_trace(self, trace):
        expected = nested_oracle(trace)
        self.assertEqual(len(expected), 2 * len(trace))
        for tier in (0, 1):
            with self.subTest(tier=tier, records=len(trace)):
                got = native("nested_transactions.bf", trace, tier)
                if got != expected:
                    i = next((i for i, (a, b) in enumerate(zip(got, expected))
                              if a != b), min(len(got), len(expected))) // 2
                    self.fail(f"record {i}, command {trace[i] if i < len(trace) else 'end'}, "
                              f"expected {expected[2*i:2*i+2]!r}, got {got[2*i:2*i+2]!r}")
        return expected

    def test_two_depth_lifecycle_and_stale_snapshots(self):
        trace = flags_and_snapshots() + [g(11), g(12), g(10), g(1)]
        trace += [(2, i, i * 31) for i in range(8)] + [g(10)] + flags_and_snapshots()
        trace += [(8, 0, 0), (2, 1, 255), g(10)] + flags_and_snapshots()
        trace += [(2, 0, 0), (8, 1, 0), g(10)] + flags_and_snapshots()
        trace += [g(11)] + flags_and_snapshots() + [g(11)] + flags_and_snapshots()
        trace += [g(12)] + flags_and_snapshots() + [g(11)] + flags_and_snapshots()
        trace += [g(12), g(12), g(11)] + flags_and_snapshots()
        trace += [g(10), g(10), g(6)] + flags_and_snapshots()
        trace += [g(1), g(10), (8, 7, 0), g(10), g(7)] + flags_and_snapshots()
        self.check_trace(trace)

    def test_every_illegal_depth_action_is_observed(self):
        # Cover all five legal/illegal scope controls at each active depth and
        # in the inactive state, observing every slot after each command.
        for depth in (None, 0, 1, 2):
            for action in (10, 11, 12, 6, 7):
                trace = [] if depth is None else [g(1), (2, 0, 19)]
                for level in range(depth or 0):
                    trace += [g(10), (2, level, level + 77)]
                trace += flags_and_snapshots() + [g(action)] + flags_and_snapshots()
                self.check_trace(trace)

    def test_all_slots_distinct_in_both_frames(self):
        for base in (0, 64, 128, 192, 248):
            trace = [g(1)] + [(2, i, (base + i) % 256) for i in range(8)]
            trace += [g(10)] + [(2, i, (base + 33 + i) % 256) for i in range(8)]
            trace += [g(10)] + [(2, i, (base + 67 + i) % 256) for i in range(8)]
            trace += flags_and_snapshots() + [g(11), g(12)] + flags_and_snapshots()
            trace += [g(11), g(12)] + flags_and_snapshots()
            self.check_trace(trace)

    def test_seeded_mixed_scope_histories(self):
        rng = random.Random(997)
        ops = LOCAL + GLOBAL + (3, 13, 255)
        for _ in range(8):
            records = [(rng.choice(ops), rng.choice((*range(8), 8, 255)), rng.randrange(256))
                       for _ in range(96)]
            trace = []
            for offset in range(0, len(records), 16):
                trace += records[offset:offset+16] + flags_and_snapshots()
            self.check_trace(trace)

    def test_one_frame_projection_across_native_versions(self):
        # A v2 rejected second push does not belong to the restricted v3
        # relation. Keep the generated histories within depth <= 1.
        rng = random.Random(58)
        for _ in range(16):
            trace = [g(1)]
            active, depth = True, 0
            for i in range(80):
                op = rng.choice(LOCAL[:-1] + GLOBAL + (3, 255))
                if op == 10 and depth:
                    op = 21
                trace.append((op, rng.choice((*range(8), 8, 255)), rng.randrange(256)))
                if op == 1 and not active:
                    active = True
                elif op == 10 and active:
                    depth = 1
                elif op == 12:
                    depth = 0
                elif op in (6, 7) and active:
                    active, depth = False, 0
            want = indexed_oracle(trace)
            self.assertEqual(nested_oracle(trace), want)
            for tier in (0, 1):
                self.assertEqual(native("indexed_transactions.bf", trace, tier), want)
                self.assertEqual(native("nested_transactions.bf", trace, tier), want)

    def test_finite_v1_v2_projection_and_alias_control(self):
        actions = [(op, 0) for op in range(1, 14)] + [(2, 1), (3, 1)]
        witness = [(op, 0) for op in (20, 21, 22, 23, 24, 25, 4, 5)]
        reset = [(7, 0), (1, 0), (8, 0), (9, 0), (6, 0)]
        queue, seen, representatives = deque([[]]), {model([])[1]}, []
        while queue:
            trace = queue.popleft()
            representatives.append(trace)
            for action in actions:
                nxt = trace + [action]
                state = model(nxt)[1]
                if state not in seen:
                    seen.add(state)
                    queue.append(nxt)
        self.assertEqual(len(seen), 819)
        count = 0
        for offset in range(0, len(representatives), 24):
            batch = []
            for i, trace in enumerate(representatives[offset:offset+24], offset):
                batch += reset + trace + [actions[i % len(actions)]] + witness
            want = model(batch)[0]
            indexed = translate(batch)
            self.assertEqual(indexed_oracle(indexed), want)
            for tier in (0, 1):
                self.assertEqual(native("transactions.bf", batch, tier), want)
                self.assertEqual(native("indexed_transactions.bf", indexed, tier), want)
            count += len(batch)
        self.assertEqual(count, 17605)
        control = [(1, 0), (2, 19), (3, 23), (4, 0), (5, 0)]
        expect = model(control)[0]
        for tier in (0, 1):
            self.assertNotEqual(native("indexed_transactions.bf", translate(control, True), tier), expect)
            self.assertEqual(native("indexed_transactions.bf", translate(control), tier), expect)

    def test_v2_rejects_a_second_scope_that_v3_preserves(self):
        trace = [g(1), (2, 0, 19), g(10), (2, 0, 23), g(10),
                 (2, 0, 89), g(11), (4, 0, 0), g(12), g(11), (4, 0, 0)]
        want = nested_oracle(trace)
        self.assertEqual(want[8:10], bytes((1, 0)))
        self.assertEqual(want[14:16], bytes((1, 23)))
        self.assertEqual(want[20:22], bytes((1, 19)))
        for tier in (0, 1):
            old = native("indexed_transactions.bf", trace, tier)
            self.assertEqual(old[8:10], bytes((3, 0)))
            self.assertNotEqual(old, want)
        self.check_trace(trace)

    def test_layout_and_reproducible_emission(self):
        source = (ROOT / "bf/educational/nested_transactions.bf").read_text(encoding="ascii")
        layout = verify_static_layout(source, cell_limit=96)
        self.assertEqual((layout.minimum, layout.maximum, layout.final), (0, 96, 0))
        subprocess.run([sys.executable, str(ROOT / "tools/generate_nested_transactions.py"), "--check"],
                       check=True, timeout=5)


if __name__ == "__main__":
    unittest.main()
