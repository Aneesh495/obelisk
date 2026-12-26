#!/usr/bin/env python3
"""Assemble the offline four-frame symbolic Brainfuck lesson.

The emitter only lays out finite source instructions. Depth and slot choices,
presence, snapshot copying and all byte responses execute inside Brainfuck.
"""

from argparse import ArgumentParser
from pathlib import Path
from generate_nested_transactions import Tape, OP, SLOT, OPERAND, ACTIVE, STATUS, VALUE, CMP, TEMP

OP_GATE, LOCAL_GATE, VALID = 8, 9, 10
SELECT = tuple(range(11, 19))
W, WP, C, CP = range(19, 23)
FRAMES = tuple((23 + 2 * i, 24 + 2 * i) for i in range(4))
SCRATCH = (W, WP, C, CP) + tuple(cell for pair in FRAMES for cell in pair)
CHOOSE, COND, DIRTY, DEPTH, LOCAL, INNER, INDEX_GATE, MEMBER = range(31, 39)
ROWS = tuple(tuple(range(39 + 12 * i, 51 + 12 * i)) for i in range(8))
DEPTH_LIMIT = len(FRAMES)
PROGRAM = Path(__file__).resolve().parents[1] / "bf/educational/deep_transactions.bf"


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
        t.clear(DEPTH)
        success()

    def push(index):
        copy_columns(0, 4 + 2 * index)
        t.set(DEPTH, index + 1)
        success()

    def push_scope():
        # Descend so changing depth cannot execute another push in this record.
        for index in reversed(range(DEPTH_LIMIT)):
            t.when_equal(DEPTH, index, INNER, lambda index=index: push(index))

    def restore(index):
        copy_columns(4 + 2 * index, 0)
        success()

    def restore_top():
        for index in range(DEPTH_LIMIT):
            t.when_equal(DEPTH, index + 1, COND, lambda index=index: restore(index))

    def pop_scope():
        def pop(index):
            t.set(DEPTH, index)
            success()
        for index in range(DEPTH_LIMIT):
            t.when_equal(DEPTH, index + 1, COND, lambda index=index: pop(index))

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

    def read_top():
        for index, pair in enumerate(FRAMES):
            t.when_equal(DEPTH, index + 1, COND, lambda pair=pair: read(*pair))

    def read_bottom():
        t.clear(MEMBER)
        for depth in range(1, DEPTH_LIMIT + 1):
            t.when_equal(DEPTH, depth, COND, lambda: t.set(MEMBER, 1))
        t.once(MEMBER, lambda: read(*FRAMES[0]))

    def indexed_frame(body):
        # Operand chooses a frame counted from the bottom (0..3).
        # Only active frames can be read/restored; stale cells stay inaccessible.
        for index in range(DEPTH_LIMIT):
            def select(index=index):
                t.clear(MEMBER)
                for depth in range(index + 1, DEPTH_LIMIT + 1):
                    t.when_equal(DEPTH, depth, COND, lambda: t.set(MEMBER, 1))
                t.once(MEMBER, lambda: body(index))
            t.when_equal(OPERAND, index, INDEX_GATE, select)

    def record():
        t.emit(SLOT, ",")
        t.emit(OPERAND, ",")
        t.set(STATUS, 3)
        t.clear(VALUE)
        t.clear(DIRTY)
        t.clear(VALID)
        t.clear(LOCAL)
        for op in (2, 4, 8, 22, 24, 25, 26):
            t.when_equal(OP, op, OP_GATE, lambda: t.set(LOCAL, 1))
        t.once(LOCAL, gather)
        actions = (
            (1, lambda: t.when_equal(ACTIVE, 0, COND, begin)),
            (2, lambda: valid_local(lambda: active(put))),
            (4, lambda: valid_local(lambda: read(W, WP))),
            (6, lambda: active(lambda: end(True))),
            (7, lambda: active(lambda: end(False))),
            (8, lambda: valid_local(lambda: active(delete))),
            (10, lambda: active(push_scope)),
            (11, restore_top),
            (12, pop_scope),
            (20, lambda: flag(ACTIVE)),
            (21, lambda: flag(DEPTH)),
            (22, lambda: valid_local(lambda: read(C, CP))),
            (24, lambda: valid_local(read_top)),
            (25, lambda: valid_local(read_bottom)),
            (26, lambda: valid_local(lambda: indexed_frame(lambda index: read(*FRAMES[index])))),
            (27, lambda: indexed_frame(restore)),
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
            raise SystemExit("Deep symbolic source differs from reproducible emitter")
    else:
        PROGRAM.write_text(result, encoding="ascii")


if __name__ == "__main__":
    main()
