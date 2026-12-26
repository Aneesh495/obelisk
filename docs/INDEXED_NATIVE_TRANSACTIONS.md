# Indexed native tape lesson (v2)

This is a finite, offline educational program in Brainfuck. Eight symbolic
slots each have three value/presence pairs: working, committed and saved.
The native tape owns the entire state and all state transitions. There is
no host data path, network, persistence, JIT change, or production database
claim. The original two-key lesson remains unchanged.

## Three-byte records

Use complete synthetic records (operation, slot, operand), followed by one
zero operation byte. Each nonzero operation returns exactly two bytes
(status, value). The caller provides a bounded complete stream and timeout;
this lesson does not validate truncated input or EOF framing.

| Operation | Effect |
| --- | --- |
| 1 | Begin when inactive |
| 2 | Put operand at slot when active |
| 4 | Read visible value at slot |
| 6 | Commit and end active transaction |
| 7 | Roll back and end active transaction |
| 8 | Delete slot when active, idempotently |
| 10 | Take one savepoint when active and none exists |
| 11 | Restore existing savepoint without consuming it |
| 12 | Release existing savepoint |
| 20 / 21 | Observe transaction / savepoint active flag |
| 22 | Read committed value at slot |
| 24 | Read saved value at slot, when savepoint exists |

Local operations require a slot byte in 0..7. Every other slot byte is
rejected, even when not active. Global operations ignore both trailing
bytes. Unused nonzero operations are rejected. Status 1 means success,
2 means missing on a valid read and 3 means rejected. The result byte is
zero for every absent/rejected response and successful non-read command;
successful flags report 0 or 1. A stored zero has presence 1.

## Layout and transition boundaries

- Cells 0..7: opcode, slot, operand, active flag, response status and
  value, equality scratch and source-preserving copy scratch.
- Cells 8..10: opcode gate, validity branch gate and valid-slot bit.
- Cells 11..18: one-hot comparison gates for eight slots.
- Cells 19..24: the selected scratch record (working, committed, saved
  value/presence pairs).
- Cells 25..30: gather/scatter gate, condition gate, dirty bit, saved flag,
  local-dispatch gate, and inner condition gate.
- Cells 31..78: eight equal-width records, six cells each, in slot order.

The opcode comparison is separate from slot selection. Exactly the five
local opcodes enter a native one-hot selector, which compares the slot
byte with each index and gathers the matching six-cell record. There is
one shared local command path; reads operate on the selected record and
do not scatter. A successful put or delete sets a dirty bit, causing
only the selected working value/presence pair to scatter. Invalid slot
bytes produce no selector and no semantic mutation.

Global transitions copy snapshot columns across the eight fixed rows.
When inactive, working agrees with committed. Begin copies committed
into working; commit copies working into committed; rollback restores
working from committed. Commit and rollback clear the saved flag.
Savepoint copies working into saved and restore copies saved back without
consuming it. Stale scratch and inaccessible saved values are never
returned. The scratch cells have no authority outside their selected
native branch.

The checked-in source is assembled deterministically by the small
nonruntime emitter `tools/generate_indexed_transactions.py`. It expands
pointer motion and source-preserving copy loops, not any runtime store.
No operand, record or value is read by the emitter. Row transfer code is
unrolled for a finite tape; local opcode semantics are shared, rather
than duplicated eight times. Every emitted loop returns to its entry
cell. The static checker verifies all brackets and pointer positions
against 0..78; this does not prove termination or every possible history.

## Repeatable verification

```sh
make all
python3 tools/generate_indexed_transactions.py --check
python3 tests/integration/test_indexed_native_transactions.py -v
```

The standard integration discovery includes the new tests. Both existing
native Tier 0 and Tier 1 CLI paths are compared with an independent
dictionary snapshot oracle, checking the exact response bytes.

The selected finite controls include all 248 invalid slot bytes for every
local command, with all 24 snapshot cells and both flags observed after
each rejection; every byte value stored and read in each of the eight
slots; simultaneous distinct values and zero presence; commit, rollback,
savepoint, repeated restore, release, and all unused command bytes;
eight deterministic slot-renaming histories and twelve seeded mixed
histories. An isolated negative native control deliberately aliases two
symbolic rows: both actual tiers return a different trace, demonstrating
that the dictionary oracle can reject an incorrectly shared record. The
full source and layout are independently checked for deterministic
regeneration. These are bounded test campaigns over synthetic histories,
not an exhaustive eight-slot state graph or an operational guarantee.

A separate [nested native tape lesson (v3)](NESTED_NATIVE_TRANSACTIONS.md) extends the scope depth.
