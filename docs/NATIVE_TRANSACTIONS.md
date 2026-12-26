# Native finite transaction lesson

`bf/educational/transactions.bf` is an offline Brainfuck program. It owns
the complete state and transitions for two symbolic keys, A and B, each with
a byte value and independent presence flag. No host mapping, host transaction
engine, network, file persistence, cryptography, or dynamic record allocation
is involved. This is not a claim about the separate C server or production ACID.

## Finite interface

Input is a sequence of complete two-byte records (operation, operand),
followed by a single zero operation byte. Only put operations interpret the
operand. The caller must supply complete records and stop at the sentinel.
EOF/truncated framing is not validated by this model. Use trusted,
synthetic streams, a bounded number of operations and an external time
limit. Every nonzero operation produces exactly two bytes (status, value).

| Operation | Meaning |
| --- | --- |
| 1 | Begin, only when inactive |
| 2 / 3 | Put A / B, only when active |
| 4 / 5 | Read A / B from current visible state |
| 6 | Commit the working snapshot and end transaction |
| 7 | Restore committed snapshot and end transaction |
| 8 / 9 | Delete A / B, only when active; idempotent |
| 10 | Create one savepoint, only during an active transaction without a savepoint |
| 11 | Restore savepoint without consuming it |
| 12 | Release savepoint without altering current values |
| 20 / 21 | Observe the transaction active / savepoint active flag (value zero or one) |
| 22 / 23 | Read committed A / B without changing working state |
| 24 / 25 | Read saved A / B without consuming the savepoint; rejected if inactive |
| Other nonzero | Rejected, no state change |

Status 1 means success, 2 means absent on read, 3 means rejected. The result
value is zero except on a successful read. A stored zero is not absence.
A commit or outer rollback invalidates the savepoint. Observation commands
are read-only; an invalidated saved snapshot is never exposed even if its
tape bytes have not been cleared.

## Tape and invariants

Cells 0 and 1 receive operation and operand. Cell 2 is the active bit.
Cells 3 through 6 are the working value/presence pairs; cells 7 through 10
are the committed pairs. Cells 11 and 12 hold the response.
Cells 13 through 17 and 23 are scratch for exclusive opcode comparisons,
source-preserving copies and one-shot conditional loops. Cell 18 is
the savepoint flag; cells 19 through 22 hold its value/presence pairs.

The working and committed pairs agree whenever inactive. A legal write
or delete affects only the working pair. A commit copies working pairs to
committed pairs; rollback copies committed pairs back. A savepoint copies
working pairs into its separate snapshot; repeat restore does not modify that
snapshot. Rejected transitions leave all semantic cells unchanged. Each
operation starts with a rejection and a zero result, then changes them
only in its matching native branch. Temporary copy loops restore their sources;
all semantic flags are Boolean. No pointer movement outside cells 0 to 23 is
needed. The source comments contain no Brainfuck instruction symbols.

## Verification

Run `make all` then `python3 tests/integration/test_native_transactions.py -v`.
The independent dictionary oracle uses committed, working, and saved maps and
compares exact response bytes through the existing CLI's Tier 0 and Tier 1.
It includes explicit zero versus absence, both snapshot directions,
savepoint lifecycle, repeated restore and rejected actions, every ordered
pair of 13 operations including rejection followed by both reads, and
24 deterministic 128-operation random traces with arbitrary byte values.
The oracle also explores all 819 reachable states over the two-value
alphabet zero and one with absent as a distinct state, and replays a shortest
representative trace of each into both native CLI tiers. The final read,
restore, read, rollback, read suffix observes all three snapshot layers.
The normal integration test discovery includes this file. These finite tests
are not an exhaustive proof of all histories or other execution tiers.

The snapshot observation extension additionally exercises all 12,285 outgoing
transitions of the 819-state graph over the finite absent/zero/one alphabet
through each actual native tier. A batch resets via the existing native
rollback/begin/delete/commit operations, then replays a shortest history, one
transition and all eight nonmutating snapshot observations. The independent
map oracle checks every response byte. The alphabet is limited; this is not
a proof over arbitrary byte values or unbounded histories.

A permanent static source check scans only Brainfuck instruction symbols,
verifies matched brackets and zero net pointer displacement at every loop,
and checks every pointer position against cells 0 through 23. Because each
nested loop starts and ends at the same cell, any completed iteration
repeats the same bounded pointer interval, regardless of the number of
iterations. Negative controls include escaping the declared cells,
unmatched brackets and nonzero loop displacement. This is a sufficient
symbolic layout invariant, not a proof of termination or of byte values.

A separate native byte-lifecycle campaign exercises all 256 values in both
keys via a bijective paired sweep, plus all 64 ordered pairs from eight
boundary values. Each synthetic case resets through the native commands,
then observes committed, working and saved snapshots before and after
changes, repeated restore, release, commit, rollback and deletion. The
dictionary oracle compares every returned status and value in both native
tiers. There are 320 selected two-key scenarios, not exhaustive coverage
of all 65,536 arbitrary pairs or all possible histories.

The separate [indexed native tape lesson](INDEXED_NATIVE_TRANSACTIONS.md)
uses explicit finite slot selection and a shared local command path. The
version-one interface and its independent tests remain available.

