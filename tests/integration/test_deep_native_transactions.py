"""Independent offline symbolic snapshot oracle for the native four-frame lesson."""

from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import unittest

from test_native_transactions import verify_static_layout
from test_nested_native_transactions import native, nested_oracle

ROOT = Path(__file__).resolve().parents[2]
LOCAL = (2, 4, 8, 22, 24, 25, 26)
GLOBAL = (1, 6, 7, 10, 11, 12, 20, 21, 27)


def oracle(records):
    committed, working, frames = {}, None, []
    result = bytearray()
    for op, slot, value in records:
        status, item = 3, 0
        if op in LOCAL and not 0 <= slot < 8:
            pass
        elif op == 1 and working is None:
            working, status = committed.copy(), 1
        elif op == 2 and working is not None:
            working[slot], status = value, 1
        elif op == 8 and working is not None:
            working.pop(slot, None)
            status = 1
        elif op in (6, 7) and working is not None:
            if op == 6:
                committed = working
            working, frames, status = None, [], 1
        elif op == 10 and working is not None and len(frames) < 4:
            frames.append(working.copy())
            status = 1
        elif op == 11 and frames:
            working, status = frames[-1].copy(), 1
        elif op == 12 and frames:
            frames.pop()
            status = 1
        elif op == 27 and value < len(frames):
            working, status = frames[value].copy(), 1
        elif op in (4, 22, 24, 25, 26):
            snapshot = ((committed if working is None else working) if op == 4
                        else committed if op == 22
                        else frames[-1] if op == 24 and frames
                        else frames[0] if op == 25 and frames
                        else frames[value] if op == 26 and value < len(frames)
                        else None)
            if snapshot is not None:
                status, item = (1, snapshot[slot]) if slot in snapshot else (2, 0)
        elif op == 20:
            status, item = 1, int(working is not None)
        elif op == 21:
            status, item = 1, len(frames)
        result.extend((status, item))
    return bytes(result)


def g(op, operand=0):
    return op, 255, operand


def witness():
    return [g(20), g(21)] + [
        (op, slot, 0) for op, slot in product((4, 22, 24, 25), range(8))] + [
        (26, slot, frame) for slot, frame in product(range(8), (0, 1, 2, 3, 4, 255))]


class DeepTransactions(unittest.TestCase):
    def compare(self, trace):
        expected = oracle(trace)
        self.assertEqual(len(expected), len(trace) * 2)
        for tier in (0, 1):
            actual = native("deep_transactions.bf", trace, tier)
            if actual != expected:
                index = next((i for i, (a, b) in enumerate(zip(actual, expected))
                              if a != b), min(len(actual), len(expected))) // 2
                self.fail(f"tier {tier}; record {index}: {trace[index] if index < len(trace) else 'end'}; "
                          f"expected {expected[2*index:2*index+2]!r}, got {actual[2*index:2*index+2]!r}")
        return expected

    def test_four_frames_independent_reads_and_restore(self):
        trace = [g(1)]
        for depth in range(4):
            trace += [(2, slot, (depth * 67 + slot * 31) % 256) for slot in range(8)]
            if depth > 0:
                trace += [(8, depth, 0)]
            trace += [g(10)] + witness()
        trace += [g(10), (2, 7, 255)] + witness()
        for index in (3, 1, 0, 2, 3, 4, 255):
            trace += [g(27, index)] + witness()
        for depth in reversed(range(4)):
            trace += [g(12), g(27, depth)] + witness()
        trace += [g(10), g(7)] + witness()
        trace += [g(1), g(10), g(6)] + witness()
        self.compare(trace)

    def test_all_depth_and_operand_controls(self):
        for depth in (None, 0, 1, 2, 3, 4):
            trace = [] if depth is None else [g(1)]
            for index in range(depth or 0):
                trace += [(2, 0, index + 7), (2, 7, 255 - index), g(10)]
            for frame in (0, 1, 2, 3, 4, 255):
                trace += [(26, 0, frame), (26, 7, frame), (26, 8, frame), g(27, frame)]
            trace += witness()
            self.compare(trace)

    def test_seeded_mixed_histories(self):
        rng = random.Random(1226)
        for _ in range(6):
            trace = []
            for _ in range(8):
                trace += [(rng.choice(LOCAL + GLOBAL + (255,)),
                           rng.choice((*range(8), 8, 255)),
                           rng.choice((0, 1, 2, 3, 4, 255))) for _ in range(16)]
                trace += witness()
            self.compare(trace)

    def test_restricted_depth_two_projection(self):
        rng = random.Random(44)
        for _ in range(8):
            trace = []
            active, depth = False, 0
            for _ in range(100):
                op = rng.choice(LOCAL[:-1] + GLOBAL[:-1] + (255,))
                if op == 10 and depth == 2:
                    op = 21
                trace.append((op, rng.randrange(9), rng.randrange(256)))
                if op == 1 and not active:
                    active = True
                elif op == 10 and active:
                    depth += 1
                elif op == 12 and depth:
                    depth -= 1
                elif op in (6, 7) and active:
                    active, depth = False, 0
            expected = nested_oracle(trace)
            self.assertEqual(oracle(trace), expected)
            for tier in (0, 1):
                self.assertEqual(native("nested_transactions.bf", trace, tier), expected)
                self.assertEqual(native("deep_transactions.bf", trace, tier), expected)

    def test_depth_index_selection_and_stale_negative(self):
        trace = [g(1), (2, 0, 17), g(10), (2, 0, 23), g(10),
                 (2, 0, 29), g(10), (2, 0, 31), g(10)]
        trace += [(26, 0, i) for i in range(4)] + [
            g(27, 1), (4, 0, 0), g(12), (26, 0, 3)]
        expected = self.compare(trace)
        self.assertEqual(expected[-16:-8], bytes((1, 17, 1, 23, 1, 29, 1, 31)))
        self.assertEqual(expected[-6:-4], bytes((1, 23)))
        self.assertEqual(expected[-2:], bytes((3, 0)))
        alias = [(op, slot, 0 if op in (26, 27) else value) for op, slot, value in trace]
        for tier in (0, 1):
            self.assertNotEqual(native("deep_transactions.bf", alias, tier), expected)

    def test_layout_and_reproducible_emission(self):
        source = (ROOT / "bf/educational/deep_transactions.bf").read_text(encoding="ascii")
        layout = verify_static_layout(source, cell_limit=134)
        self.assertEqual((layout.minimum, layout.maximum, layout.final), (0, 134, 0))
        subprocess.run([sys.executable, str(ROOT / "tools/generate_deep_transactions.py"), "--check"],
                       check=True, timeout=5)

def scalar_step(state, command):
    """Finite tuple oracle, independent of the dictionary/stack oracle."""
    active, committed, working, frames = state
    op, _, operand = command
    status, value = 3, 0
    if op == 1 and not active:
        active, working, status = True, committed, 1
    elif op in (2, 8) and active:
        working, status = (operand if op == 2 else None), 1
    elif op in (6, 7) and active:
        if op == 6:
            committed = working
        else:
            working = committed
        active, frames, status = False, (), 1
    elif op == 10 and active and len(frames) < 4:
        frames, status = frames + (working,), 1
    elif op == 11 and frames:
        working, status = frames[-1], 1
    elif op == 12 and frames:
        frames, status = frames[:-1], 1
    elif op == 27 and operand < len(frames):
        working, status = frames[operand], 1
    elif op == 20:
        status, value = 1, int(active)
    elif op == 21:
        status, value = 1, len(frames)
    elif op in (4, 22, 24, 25, 26):
        valid = (op in (4, 22) or (op in (24, 25) and frames)
                 or (op == 26 and operand < len(frames)))
        if valid:
            item = (working if op == 4 else committed if op == 22
                    else frames[-1] if op == 24 else frames[0] if op == 25
                    else frames[operand])
            status, value = (2, 0) if item is None else (1, item)
    return (active, committed, working, frames), (status, value)


class DeepFiniteGraph(unittest.TestCase):
    def test_complete_scalar_depth_index_graph(self):
        from collections import deque
        root = (False, None, None, ())
        actions = [(op, 0, 0) for op in (1, 4, 6, 7, 8, 10, 11, 12, 20, 21, 22, 24, 25, 255)]
        actions += [(2, 0, operand) for operand in (0, 1)]
        actions += [(op, 0, index) for op in (26, 27) for index in range(5)]
        queue, paths = deque([(root, [])]), {root}
        representatives = []
        while queue:
            state, path = queue.popleft()
            representatives.append(path)
            for action in actions:
                successor, _ = scalar_step(state, action)
                if successor not in paths:
                    paths.add(successor)
                    queue.append((successor, path + [action]))
        # 3 inactive plus 9 committed/working choices times 1+3+9+27+81 frames.
        self.assertEqual(len(paths), 1092)
        reset = [(op, 0, 0) for op in (7, 1, 8, 6)]
        witness = [(op, 0, 0) for op in (20, 21, 4, 22, 24, 25)] + [
            (26, 0, index) for index in range(5)]
        records = edges = 0
        for offset in range(0, len(representatives), 16):
            physical, expected, state = [], bytearray(), root
            for path in representatives[offset:offset + 16]:
                for action in actions:
                    for command in reset + path + [action] + witness:
                        state, response = scalar_step(state, command)
                        expected.extend(response)
                        physical.append(command)
                    edges += 1
            for tier in (0, 1):
                self.assertEqual(native("deep_transactions.bf", physical, tier), expected,
                                 f"tier {tier}, representative offset {offset}")
            records += len(physical)
        self.assertEqual(edges, 28392)
        self.assertEqual(records, 724386)
        print(f"four-frame scalar graph: {edges} edges, {records} records per tier")


if __name__ == "__main__":
    unittest.main()
