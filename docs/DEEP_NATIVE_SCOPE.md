# Four-frame native symbolic scope lesson

The offline `bf/educational/deep_transactions.bf` extends the separate
two-frame lesson to four ordered snapshot frames over eight indexed
symbolic slots. The generated Brainfuck instructions own the working and
committed value/presence pairs, depth, all frame contents, selection and
response. The deterministic Python emitter only assembles source; it does
not execute state transitions. This is a finite educational model, not a
production transaction engine or a claim about the separate C server.

## Interface

Use the existing three-byte record format (operation, slot, operand),
followed by a zero operation sentinel. The complete records, external
operation/time budget, and trusted synthetic input requirements remain the
same as the [two-frame lesson](NESTED_NATIVE_TRANSACTIONS.md).

All previous operations retain their meaning, except that operation 10 can
push up to four frames. A fifth push is rejected. Operation 11 restores the
top frame without consuming it; 12 releases the top frame without changing
working values. Operation 21 exposes the current frame count (0 to 4).

| Operation | Additional behavior |
| --- | --- |
| 26 | Read slot from frame at operand index, counted from the bottom (0 to 3) |
| 27 | Restore working snapshot from frame at operand index, leaving depth and all frames unchanged |

Operation 26 observes slot range and presence, with status 2 for absent in a
valid frame. Operation 27 is global and ignores the slot byte. Both reject
unavailable frame indices, including released frames and any frame after
commit/rollback. Rejected operations leave semantic values unchanged.
Reading a present zero is distinct from absence.

## Layout and evidence

Cells 0 to 38 hold input, state flags, selection and scratch; each of eight
twelve-cell rows (cells 39 to 134) contains distinct working, committed and
four saved value/presence pairs. All loops are pointer balanced and end at
cell zero. Native one-shot equality gates choose a slot and an active
frame, with membership tested before accessing its stored value. Descending
push selection and ascending release selection prevent a single command
from updating the depth more than once. Frame-index selection changes
working pairs only for restore; it leaves stored frames and depth intact.

The generated source is 246,175 bytes, containing 243,737 Brainfuck
instructions and 2,713 loops; this is an expanded executable representation,
not a count of independently authored algorithms. The emitter is auditable,
reproducible and independent of runtime inputs. It reuses the v3 emitter's
balanced tape primitives. Run:

```sh
python3 tools/generate_deep_transactions.py --check
python3 -m unittest discover -s tests/integration -p test_deep_native_transactions.py -v
```

The standard discovery tests compare both existing native source tiers
against an independent dictionary/stack oracle: every frame/slot/depth
boundary, repeated restore, stale frame rejection, absent versus zero,
overflow, commit/rollback, seeded mixed traces, and all legal depth-two
projections tested against the earlier native v3 source. A deliberately
aliased frame-index projection must disagree. A separate finite tuple-state oracle exhausts 1,092 one-slot reachable
states over absent/zero/one and every one of 26 operation variants,
including indexed reads/restores. All 28,392 outgoing edges are replayed
with their shortest representative history and 11 observations through
both actual native tiers: 724,386 records per tier. The count is not
a proof about arbitrary byte values or every multislotted history.
The static source checker
independently establishes bounded pointer movement, not termination or
proof of every possible byte history. No server, runtime, persistence,
compiler or other execution tier is changed.

## Two-coordinate composition and label symmetry

A two-coordinate history can be projected into two scalar histories. A
local read/write changes only its selected projection; shared frame commands
apply the same operation to both scalar states. Both projections must agree
on active state, frame depth, and the response of every shared operation.
Composing their local responses in original record order makes a third
independent oracle, beside the dictionary snapshots and native tape.

The standard discovery suite checks ten representative histories (all five
frame depths and both commit/rollback endings) under all 56 ordered pairs
of distinct slot labels: **560 histories and 150,640 record responses per
native tier**. Each history checks presence, indexed and stale frame
observations, restoration, and local updates. It also checks that two
disjoint updates commute in a representative mixed history, that aliasing
slot labels fails the witness, and that replacing a rejected stale restore
with a valid one changes the result. This is bounded evidence for the
standalone lesson, not exhaustive enumeration of all two-slot/depth-four
states or verification of the separate runtime.

## Reproducible educational source bundle

Run `python3 tools/package_symbolic_lessons.py /tmp/obelisk-lessons.tar.gz`
from a source checkout. The explicit source manifest covers all four
lessons, their emitters, scope notes, independent integration tests,
packager, and license. The archive has sorted fixed metadata and individual
SHA-256 entries. Repeated builds in the same toolchain, including rebuilding
from a relocated bundle, must be byte-identical. The ordinary integration
suite also checks the three regenerated native sources and two native
projection witnesses from the relocated bundle, using the independently
built repository interpreter. The package does not contain an executable,
server, or production runtime and is not itself a hosted release.
