#!/usr/bin/env python3
"""Reproducibly assemble the offline eight-slot Brainfuck tape lesson.

This emitter has no runtime input/state; all actual byte operations and
branches execute in the generated Brainfuck program. Each helper emits
balanced loops and ends at a deterministic tape cell.
"""

from argparse import ArgumentParser
from pathlib import Path

OP, SLOT, OPERAND, ACTIVE, STATUS, VALUE, CMP, TEMP = range(8)
OP_GATE, LOCAL_GATE, VALID = 8, 9, 10
SELECT = tuple(range(11, 19))
W, WP, C, CP, S, SP = range(19, 25)
CHOOSE, COND, DIRTY, SAVED, LOCAL, INNER = range(25, 31)
ROWS = tuple(tuple(range(31 + 6 * i, 37 + 6 * i)) for i in range(8))
SCRATCH = (W, WP, C, CP, S, SP)
PROGRAM = Path(__file__).resolve().parents[1] / "bf/educational/indexed_transactions.bf"


class Tape:
    def __init__(self):
        self.parts = []
        self.pointer = 0

    def at(self, cell):
        distance = cell - self.pointer
        self.parts.append(">" * distance if distance >= 0 else "<" * -distance)
        self.pointer = cell

    def emit(self, cell, code):
        self.at(cell)
        self.parts.append(code)

    def clear(self, cell):
        self.emit(cell, "[-]")

    def set(self, cell, value):
        self.clear(cell)
        self.emit(cell, "+" * value)

    def loop(self, cell, body):
        self.emit(cell, "[")
        body()
        self.emit(cell, "]")

    def once(self, cell, body):
        def run():
            self.clear(cell)
            body()
        self.loop(cell, run)

    def copy(self, source, target):
        assert source != target and TEMP not in (source, target)
        self.clear(target)
        self.clear(TEMP)
        def transfer():
            self.emit(source, "-")
            self.emit(target, "+")
            self.emit(TEMP, "+")
        self.loop(source, transfer)
        def restore():
            self.emit(TEMP, "-")
            self.emit(source, "+")
        self.loop(TEMP, restore)

    def equal(self, source, value, gate):
        assert source not in (CMP, TEMP, gate)
        assert gate not in (CMP, TEMP)
        self.copy(source, CMP)
        self.emit(CMP, "-" * value)
        self.set(gate, 1)
        self.once(CMP, lambda: self.clear(gate))

    def when_equal(self, source, value, gate, body):
        self.equal(source, value, gate)
        self.once(gate, body)

    def render(self):
        assert self.pointer == 0
        source = "".join(self.parts)
        return "\n".join(source[i:i + 100] for i in range(0, len(source), 100)) + "\n"


def generate():
    t = Tape()

    def success():
        t.set(STATUS, 1)

    def copy_columns(source_index, target_index):
        for row in ROWS:
            for offset in (0, 1):
                t.copy(row[source_index + offset], row[target_index + offset])

    def gather():
        for idx, row in enumerate(ROWS):
            selection = SELECT[idx]
            t.equal(SLOT, idx, selection)
            t.copy(selection, CHOOSE)
            def collect(row=row):
                t.set(VALID, 1)
                for source, target in zip(row, SCRATCH):
                    t.copy(source, target)
            t.once(CHOOSE, collect)

    def scatter():
        for idx, row in enumerate(ROWS):
            t.copy(SELECT[idx], CHOOSE)
            def store(row=row):
                t.copy(W, row[0])
                t.copy(WP, row[1])
            t.once(CHOOSE, store)

    def begin():
        copy_columns(2, 0)
        t.set(ACTIVE, 1)
        success()

    def end(commit):
        copy_columns(0 if commit else 2, 2 if commit else 0)
        t.clear(ACTIVE)
        t.clear(SAVED)
        success()

    def savepoint():
        copy_columns(0, 4)
        t.set(SAVED, 1)
        success()

    def restore():
        copy_columns(4, 0)
        success()

    def release():
        t.clear(SAVED)
        success()

    def put():
        t.copy(OPERAND, W)
        t.set(WP, 1)
        t.set(DIRTY, 1)
        success()

    def delete():
        t.clear(W)
        t.clear(WP)
        t.set(DIRTY, 1)
        success()

    def read(value, presence):
        t.set(STATUS, 2)
        def present():
            t.copy(value, VALUE)
            success()
        t.when_equal(presence, 1, INNER, present)

    def flag(cell):
        t.copy(cell, VALUE)
        success()

    def valid_local(body):
        t.when_equal(VALID, 1, LOCAL_GATE, body)

    def active(body):
        t.when_equal(ACTIVE, 1, COND, body)

    def saved(body):
        t.when_equal(SAVED, 1, COND, body)

    def record():
        t.emit(SLOT, ",")
        t.emit(OPERAND, ",")
        t.set(STATUS, 3)
        t.clear(VALUE)
        t.clear(DIRTY)
        t.clear(VALID)
        t.clear(LOCAL)
        for op in (2, 4, 8, 22, 24):
            t.when_equal(OP, op, OP_GATE, lambda: t.set(LOCAL, 1))
        t.once(LOCAL, gather)

        actions = (
            (1, lambda: t.when_equal(ACTIVE, 0, COND, begin)),
            (2, lambda: valid_local(lambda: active(put))),
            (4, lambda: valid_local(lambda: read(W, WP))),
            (6, lambda: active(lambda: end(True))),
            (7, lambda: active(lambda: end(False))),
            (8, lambda: valid_local(lambda: active(delete))),
            (10, lambda: active(lambda: t.when_equal(SAVED, 0, INNER, savepoint))),
            (11, lambda: saved(restore)),
            (12, lambda: saved(release)),
            (20, lambda: flag(ACTIVE)),
            (21, lambda: flag(SAVED)),
            (22, lambda: valid_local(lambda: read(C, CP))),
            (24, lambda: valid_local(lambda: saved(lambda: read(S, SP)))),
        )
        for op, action in actions:
            t.when_equal(OP, op, OP_GATE, action)
        t.once(DIRTY, scatter)
        t.emit(STATUS, ".")
        t.emit(VALUE, ".")
        t.emit(OP, ",")

    t.emit(OP, ",")
    t.loop(OP, record)
    return t.render()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = generate()
    if args.check:
        if PROGRAM.read_text(encoding="ascii") != result:
            raise SystemExit("Indexed Brainfuck source differs from reproducible emitter")
    else:
        PROGRAM.write_text(result, encoding="ascii")


if __name__ == "__main__":
    main()
