"""Independent finite tuple-state graph checks for symbolic tape lessons.

The complete one-slot graph and a representative two-slot orbit campaign
are compared with actual native Brainfuck execution. The two-slot exhaustive
transition count describes the abstract model, not native execution.
"""
from collections import deque
import unittest

from test_nested_native_transactions import native

VALUES = (None, 0, 1)
LOCAL = (2, 8, 4, 22, 24, 25)
ONE_ACTIONS = [(op, 0, value) for op, value in (
    (1, 0), (2, 0), (2, 1), (4, 0), (6, 0), (7, 0), (8, 0),
    (10, 0), (11, 0), (12, 0), (20, 0), (21, 0), (22, 0),
    (24, 0), (25, 0), (255, 0))]
TWO_ACTIONS = [(op, 0, None) for op in (1, 6, 7, 10, 11, 12, 20, 21, 255)]
TWO_ACTIONS += [(op, slot, value) for slot in (0, 1)
                for op, value in ((2, 0), (2, 1), (8, None), (4, None),
                                  (22, None), (24, None), (25, None))]


def initial(slots):
    blank = (None,) * slots
    return False, blank, blank, ()


def transition(state, command):
    active, committed, working, frames = state
    op, slot, value = command
    status, result = 3, 0
    if op == 1 and not active:
        active, working, status = True, committed, 1
    elif op in (2, 8) and active:
        working = tuple((value if op == 2 else None) if i == slot else old
                        for i, old in enumerate(working))
        status = 1
    elif op in (6, 7) and active:
        if op == 6:
            committed = working
        else:
            working = committed
        active, frames, status = False, (), 1
    elif op == 10 and active and len(frames) < 2:
        frames, status = frames + (working,), 1
    elif op == 11 and frames:
        working, status = frames[-1], 1
    elif op == 12 and frames:
        frames, status = frames[:-1], 1
    elif op == 20:
        status, result = 1, int(active)
    elif op == 21:
        status, result = 1, len(frames)
    elif op in (4, 22, 24, 25):
        if op in (24, 25) and not frames:
            pass
        else:
            row = (working if op == 4 else committed if op == 22
                   else frames[-1] if op == 24 else frames[0])
            item = row[slot]
            status, result = (2, 0) if item is None else (1, item)
    return (active, committed, working, frames), (status, result)


def swap(state):
    active, committed, working, frames = state
    return active, committed[::-1], working[::-1], tuple(row[::-1] for row in frames)


def project(state, slot):
    active, committed, working, frames = state
    return active, committed[slot], working[slot], tuple(row[slot] for row in frames)


def flip(command):
    op, slot, value = command
    return op, 1 - slot if op in LOCAL else slot, value


def explore(slots, actions, check_swap=False):
    root = initial(slots)
    queue = deque([(root, [])])
    seen = {root}
    representatives = []
    edges = local_checks = 0
    while queue:
        state, path = queue.popleft()
        representatives.append((state, path))
        for action in actions:
            successor, response = transition(state, action)
            edges += 1
            if check_swap:
                other, other_response = transition(swap(state), flip(action))
                assert (other, other_response) == (swap(successor), response)
                if action[0] in (2, 8):
                    slot = 1 - action[1]
                    assert project(state, slot) == project(successor, slot)
                    local_checks += 1
            if successor not in seen:
                seen.add(successor)
                queue.append((successor, path + [action]))
    return representatives, edges, local_checks


def batch(records, mapping):
    state = initial(len(mapping))
    expected = bytearray()
    native_records = []
    for command in records:
        state, response = transition(state, command)
        expected.extend(response)
        op, slot, value = command
        native_records.append((op, mapping[slot], 0 if value is None else value))
    return native_records, bytes(expected)


class NestedFiniteGraph(unittest.TestCase):
    def compare(self, records, mapping):
        physical, expected = batch(records, mapping)
        for tier in (0, 1):
            got = native("nested_transactions.bf", physical, tier)
            self.assertEqual(got, expected, f"tier {tier}, {len(records)} abstract records")
        return len(records)

    def test_complete_one_slot_edges(self):
        reps, edges, _ = explore(1, ONE_ACTIONS)
        self.assertEqual((len(reps), edges), (120, 1920))
        reset = [(op, 0, 0) for op in (7, 1, 8, 6)]
        witness = [(op, 0, 0) for op in (20, 21, 4, 22, 24, 25)]
        count = trials = 0
        for slot in (0, 7):
            for offset in range(0, len(reps), 8):
                records = []
                for _, path in reps[offset:offset + 8]:
                    for action in ONE_ACTIONS:
                        records += reset + path + [action] + witness
                        trials += 1
                count += self.compare(records, (slot,))
        self.assertEqual((trials, count), (3840, 66240))

    def test_two_slot_swap_orbits(self):
        reps, edges, local_checks = explore(2, TWO_ACTIONS, check_swap=True)
        self.assertEqual((len(reps), edges, local_checks), (7380, 169740, 44280))
        self.assertEqual(sum(state == swap(state) for state, _ in reps), 120)
        orbits, orbit_reps = set(), []
        for state, path in reps:
            orbit = frozenset((state, swap(state)))
            if orbit not in orbits:
                orbits.add(orbit)
                orbit_reps.append(path)
        self.assertEqual(len(orbit_reps), 3750)
        reset = [(7, 0, None), (1, 0, None), (8, 0, None), (8, 1, None), (6, 0, None)]
        witness = [(20, 0, None), (21, 0, None)] + [
            (op, slot, None) for op in (4, 22, 24, 25) for slot in (0, 1)]
        count = segments = 0
        for offset in range(0, len(orbit_reps), 32):
            records = []
            for i, path in enumerate(orbit_reps[offset:offset + 32], offset):
                tail = path + [TWO_ACTIONS[i % len(TWO_ACTIONS)]] + witness
                records += reset + tail + reset + [flip(command) for command in tail]
                segments += 2
            count += self.compare(records, (0, 7))
        # Both execution tiers perform these 7,500 representative segments.
        # This does not claim that each abstract transition was run natively.
        self.assertEqual((segments, count), (7500, 193512))

    def test_stale_frame_and_slot_alias_controls(self):
        records = [(1, 0, 0), (2, 0, 0), (2, 1, 1), (10, 0, 0),
                   (2, 0, 1), (8, 1, 0), (10, 0, 0),
                   (24, 0, 0), (24, 1, 0), (25, 0, 0), (25, 1, 0),
                   (12, 0, 0), (24, 0, 0), (24, 1, 0)]
        physical, expected = batch(records, (0, 7))
        alias = [(op, 0, value) for op, _, value in physical]
        stale = [(25 if op == 24 else op, slot, value) for op, slot, value in physical]
        for tier in (0, 1):
            self.assertEqual(native("nested_transactions.bf", physical, tier), expected)
            self.assertNotEqual(native("nested_transactions.bf", alias, tier), expected)
            self.assertNotEqual(native("nested_transactions.bf", stale, tier), expected)


if __name__ == "__main__":
    unittest.main()
