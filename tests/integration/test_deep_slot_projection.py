"""Compositional two-coordinate witnesses for the offline four-frame lesson."""

from itertools import permutations, product
import unittest

from test_deep_native_transactions import GLOBAL, LOCAL, g, oracle, scalar_step
from test_nested_native_transactions import native


def composed(records):
    """Project shared frame actions into two independent scalar histories."""
    states = [(False, None, None, ()), (False, None, None, ())]
    out = bytearray()
    for op, slot, operand in records:
        if op in LOCAL:
            if slot not in (0, 1):
                raise ValueError("only the two symbolic coordinates are in scope")
            states[slot], response = scalar_step(states[slot], (op, 0, operand))
        elif op in GLOBAL or op == 255:
            responses = []
            for index in (0, 1):
                states[index], response = scalar_step(states[index], (op, 0, operand))
                responses.append(response)
            if responses[0] != responses[1]:
                raise AssertionError("shared control state diverged")
            response = responses[0]
        else:
            raise ValueError("unexpected symbolic operation")
        if (states[0][0], len(states[0][3])) != (states[1][0], len(states[1][3])):
            raise AssertionError("inconsistent frame shape")
        out.extend(response)
    return bytes(out)


def mapped(records, labels):
    return [(op, labels[slot] if op in LOCAL else slot, value)
            for op, slot, value in records]


def read_both():
    return [g(20), g(21)] + [
        (op, slot, 0) for slot, op in product((0, 1), (4, 22, 24, 25))] + [
        (26, slot, frame) for slot, frame in product((0, 1), (0, 1, 2, 3, 4, 255))]


def histories():
    """Representative, not exhaustive, two-coordinate histories."""
    for depth, end in product(range(5), (6, 7)):
        trace = [g(7), g(1), (8, 0, 0), (8, 1, 0), g(6),
                 g(1), (2, 0, 0), (2, 1, 255)]
        for frame in range(depth):
            trace += [(2, frame % 2, 11 + frame),
                      (8, 1 - frame % 2, 0), g(10)] + read_both()
        trace += [(2, 0, 127), (2, 1, 193)] + read_both()
        for frame in (3, 0, 2, 1, 4, 255):
            trace += [g(27, frame)] + read_both()
        trace += [g(11), g(12), g(27, max(0, depth - 1))] + read_both()
        trace += [g(end), g(27, 0)] + read_both()
        yield trace


class DeepSlotProjection(unittest.TestCase):
    def test_all_ordered_slot_pairs_and_shared_frame_controls(self):
        templates = list(histories())
        abstract = [composed(trace) for trace in templates]
        for trace, output in zip(templates, abstract):
            self.assertEqual(oracle(trace), output)
        records = 0
        for labels in permutations(range(8), 2):
            # Each template resets the two selected coordinates. All other
            # coordinates remain untouched and absent in this synthetic scope.
            physical = [command for trace in templates for command in mapped(trace, labels)]
            expected = b"".join(abstract)
            self.assertEqual(oracle(physical), expected)
            for tier in (0, 1):
                self.assertEqual(native("deep_transactions.bf", physical, tier), expected,
                                 f"labels={labels}, tier={tier}")
            records += len(physical)
        self.assertEqual(len(templates) * 56, 560)
        print(f"two-slot projection: 560 ordered histories, {records} records per tier")

    def test_disjoint_updates_commute_and_alias_control_disagrees(self):
        prefix = [g(1), (2, 0, 5), (2, 1, 8), g(10)]
        suffix = [g(10)] + read_both() + [g(27, 0)] + read_both()
        left = prefix + [(2, 0, 0), (8, 1, 0)] + suffix
        right = prefix + [(8, 1, 0), (2, 0, 0)] + suffix
        expected = composed(left)
        self.assertEqual(expected, composed(right))
        self.assertEqual(oracle(left), expected)
        for tier in (0, 1):
            for labels in ((0, 7), (7, 0), (3, 4)):
                for trace in (left, right):
                    self.assertEqual(native("deep_transactions.bf", mapped(trace, labels), tier),
                                     expected)
            alias = mapped(left, (0, 0))
            self.assertNotEqual(native("deep_transactions.bf", alias, tier), expected)

    def test_released_frame_cannot_restore_either_coordinate(self):
        trace = [g(1), (2, 0, 17), (2, 1, 23), g(10),
                 (2, 0, 19), (2, 1, 29), g(10), g(12),
                 g(27, 1), (4, 0, 0), (4, 1, 0)]
        expected = composed(trace)
        self.assertEqual(expected[-6:], bytes((3, 0, 1, 19, 1, 29)))
        for tier in (0, 1):
            self.assertEqual(native("deep_transactions.bf", mapped(trace, (2, 5)), tier),
                             expected)
            mutated = trace[:-3] + [g(27, 0)] + trace[-2:]
            self.assertNotEqual(native("deep_transactions.bf", mapped(mutated, (2, 5)), tier),
                                expected)


if __name__ == "__main__":
    unittest.main()
