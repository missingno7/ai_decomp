# Diagnosing a blocked match

Start at the earliest unexplained difference in the production of a value, even if a later
branch or relocated operand accounts for more wrong bytes. Follow the first applicable row.
Keep any later discrepancy that the explanation fails to predict.

| Observation | Discriminating check | Next action |
|---|---|---|
| A previously accepted control now fails | Rebuild unchanged input twice. Compare source, tools, environment, paths, oracle, section coordinates and verifier versions | Restore the baseline or isolate the unstable input before searching |
| A deliberately wrong target also passes | Change one resolved callee or data owner while retaining the operand width. Check extent and decoded coverage | Repair the comparison or narrow the claim. Recheck affected records |
| Instructions agree except for addresses | Resolve both destinations independently. For a relative branch, compare the change in target address minus the change in address after the instruction | If this explains the displacement, investigate layout. Otherwise inspect the binding, addend and declaration |
| Calls, loads, stores or reachable paths differ | Trace both sides of the first divergent decision, including read counts, return width and cleanup | Use [path controls](matching-loop.md#reopen-a-near-match-with-an-independent-check) or test the caller contract before touching allocation |
| The same pattern recurs across callers | Compare one exact caller under the same headers and profile, then vary a shared input | Test [helper recovery](helper-recovery.md), ABI or toolchain |
| Only registers, spills or scheduling differ | Mark the last equal definition and first different use. Compare liveness across a call and inspect the frame | Hold TU context fixed for a [paired experiment](permutation.md) |
| The target is exact but a peer changed | Replay the old and new body against one fresh common baseline. Identify the first affected peer and its dependencies | Keep the losing candidate in scratch. Investigate TU state and shared storage |
| The target and peers agree, but a wider claim fails | Compare object extents, order, padding, fixups, ownership and linker input order | Work at the failing [proof level](verification.md) |

For a handoff, name a rival explanation and an observation that would distinguish it.
Suppose a call moved by six bytes while its target moved by eight. With unchanged instruction
length the relative displacement should increase by two. A different delta reopens the target
identity or coordinates. A correct delta alone cannot identify the callee.

## Check the original for its own bugs

Scan the original code for registers and stack slots that are read before any write. Compilers of the time
accepted unset locals, and a corrected body can never match. In Rayman the scan flagged 12 of 69 open
functions, and about six closed as bugs of the original (`rayman_recon@4cbcc92:config/original_bugs.json`). A flagged
path may be impossible, so treat each hit as a question.

## Check outside causes before shaping the body

Many function mismatches are not caused by the function. Check these cheap external causes first.
In one Watcom project they covered about 60 units, and one function took about 40 failed body
variants before its real cause was found (`rayman`).

1. **Layout.** The code bytes are equal and only intra-object call, jump-table or self references
   fail. Fix the neighbour instead: an earlier function's size, a missing (often empty) function,
   a switch table, a shared `ret`.
2. **Prototype.** The difference is on the caller side (`test al` against `test eax`, an extra
   `movsx`, a wrong argument register or count). Fix the callee's prototype *as this object
   declares it*. Original objects can disagree on a helper's prototype, so take it from a strict
   caller in the same object, not from a shared header.
3. **Binding.** A global or field reference differs. Check the symbol's true start and type, and
   the addend convention. A `-2` or `-3` displacement can be a load idiom, not another field.
4. **Port additions.** Size or calls differ a lot. Remove debug code, clamps, guards and masks
   that a port or reference decompilation added, and restore calls that only the original makes.

Use inventories of calls, globals, fields and constants to prioritize checks. In one
retrospective, 28 of 30 equal-inventory cases needed only a change in source form. So did
14 of 30 flagged as different (`rayman_recon@4cbcc92:docs/CENSUS.md`). Check both verdicts
against the disassembly. A different branch can select the same set of values.

## Classify the residue

Use this table as a guide. Every mechanism listed here is compiler-specific: check the compiler file
before you act on it.

| Symptom | Common causes (compiler examples) | First discriminating experiment |
|---|---|---|
| Length or instruction mix differs a lot | Wrong compiler, version, model or flags. Wrong semantics, types or widths | Compile an accepted control under the same profile. Change one flag on one axis |
| Same instructions, different registers | Allocator inputs: use counts and loop weight (TC 2.0/TC++ SI then DI; MSC7 two-word limit), declaration order (MSC 6 register locals), `register` keyword, value lifetime, expression identity (VC5 C2 webs), TU context | One declaration-order or lifetime change with a predicted register. Then check TU context |
| Same code, different stack offsets | Local layout: MSC 5.10 orders BP homes by a name hash. Aggregates keep their full extent (MSC7). Declaration order (Watcom). Reference weight and size (VC5), first definition (Intel C). Block scope and frame reuse (VC5). EH state | Rename or rescope one local and predict the new offset |
| Operands of a commutative operation swapped | Declaration or extern order (MSC7). Symbol and expression IDs from earlier code (VC5) | Shift the count with filler in scratch. If it moves, restore the genuine headers and include order |
| Branch polarity, layout or tails | CFG shape: else-if against separate ifs, shared tails (TC `-Z`, MSC `/Os`), switch table thresholds, boolean lowering | Respell the control flow with the same semantics. Check the switch density threshold |
| `push cs; call near` against `call far` | The callee is defined in the same TU (MSC, TC, TP) | Settle TU membership and definition order |
| A NOP or alignment byte missing or extra | Per-function padding (MSC 5.10 `/O` pads odd functions; `/Os` does not). Linker fill against compiler fill | Check the profile per module. Verify ownership of padding before counting it |
| Final `add sp,N` missing | MSC 5.x without `/Zd` or `/Zi` | Recompile with `/Zd` |
| Data, BSS or literal offsets wrong | Definition order, literal pool order, BSS ordered by name hash (TC 2.0, TC++ 1.00, Watcom, MSC 5.10 statics, VC5 and VC6 C++), TP unit order | Rename or reorder against the known hash. Keep neutral storage names until it is solved |
| Code exact but relocation order wrong | LEDATA cut points (MSC `/Zi`, Watcom limits), assembler choice (MASM against TASM), module order, linker grouping | Parse the OMF records and change the record-splitting factor |
| An untouched function changes when its neighbours change | TU context: GCC 4.4.1 `DECL_UID` and peephole scratch state, VC5 TU-wide symbol IDs, MSC 5.10 symbol-table pressure, TC inline-asm whole-TU restart | Hold the body fixed and change one real predecessor declaration. Compare all peers |

## Local cause or global cause

Suspect a global cause when you see any of these:

- the same residue in many unrelated functions;
- a rule that held on accepted controls stops holding;
- a whole module never matches.

Hold a passing control fixed and vary one shared input. Include headers, macros, helpers and
binding rules alongside the compiler, profile and ABI. Examples from the pinned projects include

- Grand Prix `/Zd`: nine blocked functions promoted.
- SimAnt MSC 6.00AX: three over-budget modules compiled.
- Stunts `seg007` under MSC 6.00 non-A.
- Blood II renderers under Intel C 3.0 instead of VC5.
- Kegg TASM 3.1: MASM changed fixup order.
- Dave TASM 2.0 single-pass.
- Duke and Dave neutral BSS storage names.

Always re-run the accepted controls after a profile change.

For a repeated idiom, [test a shared helper](helper-recovery.md) against both matched and
blocked callers. Predict the effects outside the sequence on a caller held back from inference.

## When the cause is still open

Choose the category that best explains the remaining evidence.

| Category | Signs | Typical way out |
|---|---|---|
| The original program | Hand assembly, a custom ABI, a missing compiler release (Aztec 3.4x signed-byte returns), stale buffer bytes in output | Assembly source, certificate, or documented residue |
| Incorrect reconstructed logic | Extra reads, missing stores, different branch joins, a skipped path in a certificate | Derive a counterexample and trace both builds before changing register allocation |
| Incomplete evidence | Unknown TU members, types, data owners, flags, header set | Go back to reconnaissance: DWARF, related source, data and caller analysis |
| The historical compiler | Context and allocator effects that do not respond to local edits | Context experiments, then compiler-internals instrumentation |
| Our own infrastructure | Wrong coordinates, verifier or binding model too weak, stale receipts, process overhead | Fix the tool. Capability stalls are common: Stunts code was understood but its fixups and data were not bindable yet |

## Escalate from evidence

- Switch families when outputs repeat without new evidence. Ten stagnant rounds was a review
  prompt in one project. Use a new discriminator whenever one appears, even on a previously
  certified function if the project permits reopening it.
- **After several rounds on one body, start it again instead of polishing it.** Give a model the
  original instructions and the unit without that body, not the draft; or tell it to rewrite the
  draft as the simplest natural C first. Run the search from its first try, and from its best text
  when it stops. Experimental: Watcom C 10.6 and 11.0, 27 past fixes, one model. With eight or more
  bodies before, 3 of 11 matched from the draft and 6 to 7 without it at the same 30 tries, though
  the draft was nearer by score. Ordinary fixes showed no difference (14 of 16 either way). Check
  calls, fields and constants of a simplified draft first: 11 of 27 had changed some.
  Counterexample: on the nine hardest open functions of MDK (Watcom 11.0) it closed one, the
  smallest, and left the stored bodies nearer on the other eight. Try it once for each such
  function; it does not replace the diagnosis above.
  [Record](../../../docs/research.md#start-over-or-go-on-a-reasoning-model-with-and-without-the-earlier-body).
- Use the earliest failing control to choose between expression, lifetime, TU context,
  per-module flags, compiler release, ABI, data ownership and linker. A failed control
  that spans the module deserves attention before another local edit.
- **Instrument the compiler only after the cause is narrowed.**
  - SimAnt Win16 ran the C7 allocator under Unicorn and checked it on 406 of 406 admitted sources.
  - Blupi predicted expression order from C1/C2 symbol IDs (60 of 60) and closed one function with its
    allocator model.
  - Icy Tower used GCC dumps to locate the pass where two calls merge.

  It can also explain a residue without closing it. Blupi's allocator model left two functions
  open. Time-box this work.
- If the project accepts a bounded result, state the remaining mismatch, assumptions, skipped
  paths and a test that would reopen it. A small byte count alone cannot justify equivalence.
  Retain explicit residue or RAW debt when the evidence runs out. Keep pursuing strict acceptance
  when that is the goal and a discriminating experiment remains.
