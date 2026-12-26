"""Black-box, offline tests of the finite Brainfuck tape lesson."""

from collections import deque
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import random
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = ROOT / "bf/educational/transactions.bf"
BINARY = ROOT / "bin/obelisk"


def model(records):
    """Independent dictionary snapshot model; never interprets Brainfuck."""
    committed = {}
    working = None
    saved = None
    result = bytearray()
    for op, operand in records:
        status, value = 3, 0
        if op == 1 and working is None:
            working = committed.copy()
            status = 1
        elif op in (2, 3) and working is not None:
            working[op - 2] = operand
            status = 1
        elif op in (4, 5):
            visible = committed if working is None else working
            key = op - 4
            if key in visible:
                status, value = 1, visible[key]
            else:
                status = 2
        elif op in (6, 7) and working is not None:
            if op == 6:
                committed = working
            working = None
            saved = None
            status = 1
        elif op in (8, 9) and working is not None:
            working.pop(op - 8, None)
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
        elif op in (22, 23, 24, 25):
            snapshot = committed if op < 24 else saved
            if snapshot is not None:
                key = (op - 22) % 2
                status, value = (1, snapshot[key]) if key in snapshot else (2, 0)
        result.extend((status, value))
    def frozen(mapping):
        return None if mapping is None else tuple(sorted(mapping.items()))
    return bytes(result), (frozen(committed), frozen(working), frozen(saved))


def expected(records):
    return model(records)[0]


@dataclass(frozen=True)
class TapeLayout:
    instructions: int
    loops: int
    minimum: int
    maximum: int
    final: int


def verify_static_layout(source, cell_limit=23):
    """Check a sufficient local invariant for input-independent pointer bounds.

    Every loop must end at the pointer position where it started. Inducting
    over nested loops makes each body repeat exactly the same pointer interval,
    independent of its contents or iteration count. This checks layout only;
    it does not establish termination, values, flags, or general BF safety.
    """
    pointer = minimum = maximum = instructions = loops = 0
    stack = []
    for offset, instruction in enumerate(source):
        if instruction not in "><+-.,[]":
            continue
        instructions += 1
        if instruction == ">":
            pointer += 1
        elif instruction == "<":
            pointer -= 1
        elif instruction == "[":
            stack.append((pointer, offset))
        elif instruction == "]":
            if not stack:
                raise ValueError(f"unmatched closing loop at source offset {offset}")
            entry, start = stack.pop()
            if entry != pointer:
                raise ValueError(f"nonzero loop displacement at source offset {start}")
            loops += 1
        minimum = min(minimum, pointer)
        maximum = max(maximum, pointer)
        if pointer < 0 or pointer > cell_limit:
            raise ValueError(f"pointer outside declared cells at source offset {offset}")
    if stack:
        raise ValueError(f"unmatched opening loop at source offset {stack[-1][1]}")
    return TapeLayout(instructions, loops, minimum, maximum, pointer)


def byte_lifecycle(a, b):
    """Reset using the native interface, then exercise both stored byte values."""
    witness = [(op, 0) for op in (20, 21, 22, 23, 24, 25, 4, 5)]
    reset = [(7, 0), (1, 0), (8, 0), (9, 0), (6, 0)]
    return (
        reset + witness
        + [(1, 0), (2, a), (3, b), (10, 0)] + witness
        + [(2, a ^ 255), (9, 0)] + witness
        + [(11, 0)] + witness
        + [(8, 0), (3, b ^ 255), (11, 0)] + witness
        + [(12, 0)] + witness
        + [(6, 0)] + witness
        + [(1, 0), (8, 0), (3, b ^ 255), (10, 0)] + witness
        + [(7, 0)] + witness
        + [(1, 0), (9, 0), (6, 0)] + witness
    )


class NativeTransactions(unittest.TestCase):
    def assert_trace(self, records):
        wire = bytes(x for record in records for x in record) + b"\0"
        want = expected(records)
        for tier in (0, 1):
            with self.subTest(tier=tier, records=records):
                actual = subprocess.run(
                    [str(BINARY), "run", str(PROGRAM), f"--tier={tier}"],
                    input=wire, capture_output=True, timeout=5, check=True,
                )
                self.assertEqual(actual.stdout, want, actual.stderr)

    def test_empty_and_unknown_operations(self):
        self.assert_trace([])
        self.assert_trace([(13, 0), (255, 255), (4, 0), (5, 0)])

    def test_presence_distinguishes_zero_from_missing(self):
        self.assert_trace([(4, 0), (1, 0), (2, 0), (4, 0), (5, 0),
                           (3, 255), (6, 0), (4, 0), (5, 0)])

    def test_commit_and_rollback_survive_later_transactions(self):
        self.assert_trace([(1, 0), (2, 10), (3, 20), (6, 0),
                           (1, 0), (2, 99), (3, 0), (7, 0),
                           (4, 0), (5, 0), (1, 0), (3, 21), (6, 0),
                           (4, 0), (5, 0)])

    def test_rejected_actions_do_not_modify_state(self):
        self.assert_trace([(2, 123), (3, 99), (6, 0), (7, 0), (1, 0),
                           (2, 255), (1, 0), (255, 99), (4, 0),
                           (6, 0), (7, 0), (4, 0)])

    def test_savepoint_isolation_and_repeatable_restore(self):
        self.assert_trace([(1, 0), (2, 0), (3, 255), (10, 0),
                           (8, 0), (3, 2), (10, 0), (11, 0),
                           (4, 0), (5, 0), (8, 0), (11, 0), (4, 0),
                           (12, 0), (11, 0), (9, 0), (6, 0),
                           (4, 0), (5, 0), (1, 0), (11, 0), (7, 0)])

    def test_outer_rollback_clears_savepoint(self):
        self.assert_trace([(10, 0), (11, 0), (12, 0), (1, 0),
                           (2, 17), (6, 0), (1, 0), (8, 0),
                           (10, 0), (2, 22), (7, 0), (4, 0),
                           (1, 0), (11, 0), (12, 0), (4, 0)])

    def test_exhaustive_short_traces(self):
        alphabet = [(n, 0 if n % 2 else 255) for n in range(1, 14)]
        for a, b in product(alphabet, repeat=2):
            self.assert_trace([a, b, (4, 0), (5, 0)])

    def test_every_reachable_state_over_two_value_alphabet(self):
        # Exhaustive finite graph exploration independent of the tape layout.
        actions = [(op, 0) for op in range(1, 14)] + [(2, 1), (3, 1)]
        queue = deque([[]])
        seen = {model([])[1]}
        while queue:
            trace = queue.popleft()
            for action in actions:
                next_trace = trace + [action]
                state = model(next_trace)[1]
                if state not in seen:
                    seen.add(state)
                    queue.append(next_trace)
            # Observe the current, saved, and committed snapshots in sequence.
            self.assert_trace(trace + [(4, 0), (5, 0), (11, 0),
                                       (4, 0), (5, 0), (7, 0),
                                       (4, 0), (5, 0)])
        # Nine maps per snapshot: absent, zero or one independently per key.
        # Nine inactive states, 81 active without a savepoint, 729 with one.
        self.assertEqual(len(seen), 819)

    def test_native_snapshot_witnesses_do_not_consume_or_expose_stale_saved_values(self):
        self.assert_trace([(20, 0), (21, 0), (24, 0), (1, 0), (2, 0),
                           (22, 0), (10, 0), (24, 0), (3, 255), (25, 0),
                           (11, 0), (24, 0), (4, 0), (12, 0), (24, 0),
                           (6, 0), (22, 0), (23, 0), (20, 0), (21, 0),
                           (1, 0), (2, 255), (10, 0), (7, 0), (24, 0),
                           (22, 0), (4, 0)])

    def test_every_outgoing_transition_and_snapshot_over_finite_alphabet(self):
        actions = [(op, 0) for op in range(1, 14)] + [(2, 1), (3, 1)]
        # Non-mutating commands expose active, savepoint, committed, saved,
        # and visible state without changing the transition under test.
        witness = [(op, 0) for op in (20, 21, 22, 23, 24, 25, 4, 5)]
        # Reset using existing native operations, not a hidden host state change.
        reset = [(7, 0), (1, 0), (8, 0), (9, 0), (6, 0)]
        queue = deque([[]])
        seen = {model([])[1]}
        transitions = 0
        while queue:
            trace = queue.popleft()
            batch = []
            for action in actions:
                next_trace = trace + [action]
                state = model(next_trace)[1]
                if state not in seen:
                    seen.add(state)
                    queue.append(next_trace)
                batch.extend(reset + next_trace + witness)
                transitions += 1
            self.assert_trace(batch)
        self.assertEqual(len(seen), 819)
        self.assertEqual(transitions, 819 * len(actions))

    def test_native_source_respects_declared_static_tape_layout(self):
        layout = verify_static_layout(PROGRAM.read_text(encoding="utf-8"))
        self.assertGreater(layout.instructions, 0)
        self.assertGreater(layout.loops, 0)
        self.assertEqual(layout.minimum, 0)
        self.assertLessEqual(layout.maximum, 23)
        self.assertEqual(layout.final, 0)

    def test_static_layout_checker_accepts_balanced_loops_and_rejects_bad_controls(self):
        layout = verify_static_layout(">>[<[-]>]<", cell_limit=2)
        self.assertEqual((layout.minimum, layout.maximum, layout.final, layout.loops),
                         (0, 2, 1, 2))
        for source, reason in (
            ("[>]", "nonzero loop displacement"),
            ("[>[<]>]", "nonzero loop displacement"),
            ("<", "pointer outside declared cells"),
            (">>>", "pointer outside declared cells"),
            ("]", "unmatched closing loop"),
            ("[", "unmatched opening loop"),
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, reason):
                    verify_static_layout(source, cell_limit=2)

    def test_every_byte_in_each_key_across_native_snapshot_lifecycle(self):
        # Multiplication by 73 is a bijection modulo 256, so each byte occurs in
        # both keys. Cross controls test equal values and high/low boundaries
        # separately without claiming exhaustive coverage of all 65,536 pairs.
        pairs = [(a, (73 * a + 19) % 256) for a in range(256)]
        edge_values = (0, 1, 2, 127, 128, 253, 254, 255)
        pairs += list(product(edge_values, repeat=2))
        self.assertEqual({a for a, _ in pairs}, set(range(256)))
        self.assertEqual({b for _, b in pairs}, set(range(256)))
        self.assertEqual(len(pairs), 320)
        for offset in range(0, len(pairs), 8):
            records = [record for a, b in pairs[offset:offset + 8]
                       for record in byte_lifecycle(a, b)]
            with self.subTest(offset=offset):
                self.assert_trace(records)

    def test_seeded_long_traces(self):
        rng = random.Random(73041)
        for _ in range(24):
            records = [(rng.choice(list(range(1, 14)) + [255]),
                        rng.randrange(256)) for _ in range(128)]
            self.assert_trace(records + [(4, 0), (5, 0)])


if __name__ == "__main__":
    unittest.main()
