# Nested native tape lesson (v3)

An offline educational Brainfuck program with eight symbolic byte slots,
a working and committed snapshot, and two fixed nested savepoint frames.
It extends the finite v2 lesson without changing either v1 or v2. Every
transition and observation is performed by the native tape. This is not
a database, server, persistence mechanism, or production guarantee.

## Interface

Each nonzero record has three bytes (operation, slot, operand) and
returns two bytes (status, value); a zero operation byte terminates the
complete synthetic input stream. Status 1 means success, 2 means a
missing value in an accessible snapshot, 3 means rejected. A stored zero
is distinct from absence. Global commands ignore both trailing bytes;
local commands reject any slot outside 0..7. Unused opcodes reject.

The v2 interface is retained except that:

| Operation | Effect |
| --- | --- |
| 10 | Push working snapshot if active and depth below two |
| 11 | Restore the top frame, without popping |
| 12 | Pop top frame, without restoring |
| 21 | Return actual depth (0, 1, or 2) |
| 24 | Read the top frame at a valid slot, if present |
| 25 | Read the bottom frame at a valid slot, if present |

A third push, empty restore or empty pop rejects without mutation.
Commit or rollback invalidates both frames; stale frame bytes are
inaccessible. Repeated restores are idempotent until another mutation.
Pop does not alter working values. A new push overwrites the entire
corresponding frame, including absence markers.

## Finite layout and native decision boundary

Cells 0..10 retain the opcode/slot/operand, active flag, response, copy
scratch and gate fields. Cells 11..18 are one-hot slot selectors;
19..26 are four scratch value/presence pairs. Cells 27..32 hold the
gather/scatter, conditional, dirty, depth, local, and inner gates.
Eight rows of eight cells fill 33..96, in order: working, committed,
bottom frame, top second frame. The source has a single shared local
dispatch and dirty working-pair scatter; only global snapshot operations
copy all rows. A depth test selects the accessible frame. Push checks
depth one before depth zero; pop checks depth one before depth two;
these orders prevent a newly modified depth from triggering another
transition inside the same record.

The deterministic nonruntime emitter
`tools/generate_nested_transactions.py` expands tape moves and
source-preserving loops. It does not read a record or compute any live
state. The checked-in Brainfuck runs through the ordinary native CLI.
A static check verifies bracket balance, pointer return at every loop,
and range 0..96. This finite layout property is not a termination proof.

## Reproducible tests

```sh
make all
python3 tools/generate_nested_transactions.py --check
python3 tests/integration/test_nested_native_transactions.py -v
```

The standard integration test discovery includes eight tests. Both
existing native tiers execute the same exact byte histories and are
compared with a separate dictionary/stack oracle; all four snapshots
and depth flags are observed. Tests exercise the two-frame lifecycle,
twenty depth/action controls, independent slot values, mixed seeded
histories, depth overflow/underflow, and invalidated snapshots. The
actual earlier v2 program rejects a second push; the v3 test observes
successful push, different inner and outer values, and no double-pop.

A restricted one-frame v2/v3 relation is checked on sixteen seeded
histories, not on attempted nested pushes. The separate v1/v2
projection covers 819 finite reachable shortest representatives, one
rotating outgoing action each plus observations: 17,605 records per
version per tier and 70,420 native record responses across both
versions and tiers, checked against independent v1 and v2 oracles.
A deliberately aliased translation is rejected by both native tiers.
This is finite evidence, not arbitrary history equivalence or a
claim about unbounded scopes.
