# The matching loop

## One iteration

1. **Pick a target with a known extent.** Use symbols, DWARF, a MAP, call-graph roots or verified
   boundaries. Heuristic censuses (prologue scans, padding splits) only rank candidates.
2. **Gather the context.** You need:
   - disassembly with relocation targets;
   - callers and callees, with how each call is lowered (near or far, push cs);
   - data references and their extents;
   - the TU neighbours and their order;
   - any symbols, types and DWARF locations;
   - rules already known for this compiler (`compilers/*.md`, project knowledge base);
   - variants already tried, deduplicated by output hash.
3. **State a hypothesis and its predicted byte effect.** For example: "declaring `length` before
   `sum` moves the `lea` operand into ESI". Add the falsifier.
4. **Compile in the real context.** That means the full TU with genuine declarations and include
   order, and the pinned profile for that module. Isolated compiles are fast, but they can change
   compiler state (GCC `DECL_UID`, VC5 symbol IDs). Confirm in the full TU before you trust a
   result.
5. **Compare strictly, then classify the residue** (table below). Group identical
   outputs under the pinned inputs. A target hash can hide different peers, fixups or layout.
   An object hash describes this build only. Preserve source provenance and controls.
6. **Record it.** Write the outcome, the hash, any new rule, and any negative result with its
   context.
7. **Promote through the gate.** Use a fresh build with peer regression checks and one writer.

Target order that has worked:

1. Library and runtime members, by identification rather than rewriting.
2. Relocation-free leaf functions. Hercules grew from 44 to 113 strict functions this way.
3. Complete TU clusters, because compiler context and private data couple the functions in them
   (Blood II changed from function-sized to region/TU ownership after one day).
4. Data ownership.
5. The link and the packer.

Seeding from related source speeds up the start. It does not finish the hard tail.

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
14 of 30 flagged as different (`rayman_recon@d94c233:docs/CENSUS.md`). Check both verdicts
against the disassembly. A different branch can select the same set of values.

## Reopen a near-match with an independent check

1. **Find holes in the evidence.** List skipped blocks, unsupported instructions, mapped
   stack slots, reordered events and assumed invariants. A line match or a bounded simulation
   can leave one decisive edge untested. Include those blocks in the next check.
2. **Count and trace.** Compare a multiset of resolved addresses across the complete extent.
   Split loads and stores by width where decoding allows. Trace the first discrepancy through
   the branch condition, both successors and their join. Equal totals can hide substitutions.
3. **Try to break the proposed semantics.** Add braces according to the parse, test both sides
   of each signed boundary, then allow volatile samples to differ. In one idle path the old C
   tested `<= 11` twice, binding the next `else` to the inner test. A stable 25 missed frame 10.
   Sampling once for the entire cascade also fails on successive reads of 24, 25, 25.
   The original tests 11, 24 and 36 with a fresh read at each reached decision.
4. **Revisit unused evidence.** For a debug local, identify a producer, a consumer and a path
   that bypasses them. Test the smallest control-flow change that restores this role. For two
   mismatched instructions, check whether one supplies the flags for the other.
5. **Run paired controls.** Require the diagnostic to reject the old fragment and accept the
   corrected path. Check all peers and storage in the full TU. Record what the diagnostic shares
   with the verifier, such as resolved addresses. Only the usual strict gate can award a match.

The static control in `icytower_rerecon@d9f72e3:tools/check_frame_paths.py` found 235 absolute
references against 234 expected. The old certificate's own counters disclose incomplete coverage
(`icytower_rerecon@d9f72e3:evidence/equivalence/draw_frame.json`). See `compilers/gcc-mingw.md`
for controls that separate the logic repair from code generation and placement.

## Classify the residue

Use this table as a guide. Every mechanism listed here is compiler-specific: check the compiler file
before you act on it.

| Symptom | Common causes (compiler examples) | First discriminating experiment |
|---|---|---|
| Length or instruction mix differs a lot | Wrong compiler, version, model or flags. Wrong semantics, types or widths | Compile an accepted control under the same profile. Change one flag on one axis |
| Same instructions, different registers | Allocator inputs: use counts and loop weight (TC 2.0/TC++ SI then DI; MSC7 two-word limit), declaration order (MSC 6 register locals), `register` keyword, value lifetime, expression identity (VC5 C2 webs), TU context | One declaration-order or lifetime change with a predicted register. Then check TU context |
| Same code, different stack offsets | Local layout: MSC 5.10 orders BP homes by a name hash. Aggregates keep their full extent (MSC7). Block scope and frame reuse (VC5). EH state | Rename or rescope one local and predict the new offset |
| Operands of a commutative operation swapped | Declaration or extern order (MSC7). Symbol and expression IDs from earlier code (VC5). C versus C++ front end (VC5 SIB base) | Restore genuine header/include order. Try the other front end |
| Branch polarity, layout or tails | CFG shape: else-if against separate ifs, shared tails (TC `-Z`, MSC `/Os`), switch table thresholds, boolean lowering | Respell the control flow with the same semantics. Check the switch density threshold |
| `push cs; call near` against `call far` | The callee is defined in the same TU (MSC, TC, TP) | Settle TU membership and definition order |
| A NOP or alignment byte missing or extra | Per-function padding (MSC 5.10 `/O` pads odd functions; `/Os` does not). Linker fill against compiler fill | Check the profile per module. Verify ownership of padding before counting it |
| Final `add sp,N` missing | MSC 5.x without `/Zd` or `/Zi` | Recompile with `/Zd` |
| Data, BSS or literal offsets wrong | Definition order, literal pool order, BSS ordered by name hash (TC 2.0, TC++ 1.00, Watcom 10.x, MSC 5.10 statics), TP unit order | Rename or reorder against the known hash. Keep neutral storage names until it is solved |
| Code exact but relocation order wrong | LEDATA cut points (MSC `/Zi`, Watcom limits), assembler choice (MASM against TASM), module order, linker grouping | Parse the OMF records and change the record-splitting factor |
| An untouched function changes when its neighbours change | TU context: GCC 4.4.1 `DECL_UID` and peephole scratch state, VC5 TU-wide symbol IDs, MSC 5.10 symbol-table pressure, TC inline-asm whole-TU restart | Hold the body fixed and change one real predecessor declaration. Compare all peers |

## Patterns seen with several compilers

Each of these was discovered independently with more than one toolchain. The details are
compiler-specific; see the compiler files.

- **Storage order is often a hash of the identifier, not declaration order.**
  - Turbo C 2.0 and Turbo C++ 1.00 `_BSS`, with different formulas.
  - Watcom 10.x `_BSS` (`hashpjw % 241`).
  - MSC 5.10 BP homes and static flush order.

  Renaming a variable can move data. Keep neutral storage names until the hash is solved, and add
  readable aliases with macros.
- **Debug and listing switches change code or object records even with no debug info shipped.**
  - MSC 5.x `/Zd` keeps the final stack cleanup.
  - MSC 6 `/Zi` splits LEDATA, which changes relocation order.
  - Watcom `-d2` changes argument pushes.

  Include these switches in profile probes.
- **The build environment is an input.**
  - MSC 5.10 near-heap pressure depends on the pass path and `TEMP`.
  - Watcom `-ot` padding contains the source buffer.
  - TP 5 object holes contain buffer contents.
  - VC5 `__FILE__` embeds the source path.

  Pin paths, environment, line endings and host.
- **Full-TU context changes unchanged functions,** through different mechanisms:
  - GCC `DECL_UID` and peephole state;
  - VC5 symbol IDs;
  - MSC 6 same-file near calls and 5.10 symbol pressure;
  - Turbo C definition order and the inline-asm restart.

  Reconstruct real TUs early and accept functions only in their TU.
- **The relocation or fixup order belongs to a specific tool.** It is set by compiler record cuts,
  the assembler's direction, the linker's grouping and the packer's partitioning. Model each
  separately, and treat oracle-derived order as diagnostic only.
- **Runtime library members are shared across releases.** They identify the family, not the
  release.

**Lower byte-difference counts do not mean you are closer.** Track which mismatch dimensions
changed. A "better" variant can lose anchors or neighbour matches. Stunts' camera variant kept a
six-byte gap. Icy draw variants lost neighbours.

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

**Mine for inline helpers.** Collect fixup-free byte windows (12–20 bytes) from the oracle. Find
those that recur in many functions and occur **only** in non-matching ones. Such a window is
a candidate for a shared helper. Compare ordinary compiler idioms and library code first.
Look for these signs.

- the same registers and jump distances at every site;
- constants routed through registers instead of immediates (`mov cl,1; sar ax,cl`, or
  `xor ebx,ebx; cmp eax,ebx`);
- 1/0 results materialized and then tested.

Where the project permits evidence-backed assembly, reconstruct the helper and its register
contract from several independent call sites. Predict the *surrounding* allocation on a held-out site. That includes spills and reloads caused
by the helper's clobber list. In one project this turned a parked "unexpressible idiom" family of
81 functions into one hypothesis. The first rollout made 15 of them strict with no regressions
(`rayman`, see `compilers/watcom.md`).

Whether inline helpers are acceptable source is a project decision. Gate it on evidence, like
hand-written assembly.

## Stalls: diagnose, then decide

First name the obstacle category:

| Category | Signs | Typical way out |
|---|---|---|
| The original program | Hand assembly, a custom ABI, a missing compiler release (Aztec 3.4x signed-byte returns), stale buffer bytes in output | Assembly source, certificate, or documented residue |
| Incorrect reconstructed logic | Extra reads, missing stores, different branch joins, a skipped path in a certificate | Derive a counterexample and trace both builds before changing register allocation |
| Incomplete evidence | Unknown TU members, types, data owners, flags, header set | Go back to reconnaissance: DWARF, related source, data and caller analysis |
| The historical compiler | Context and allocator effects that do not respond to local edits | Context experiments, then compiler-internals instrumentation |
| Our own infrastructure | Wrong coordinates, verifier or binding model too weak, stale receipts, process overhead | Fix the tool. Capability stalls are common: Stunts code was understood but its fixups and data were not bindable yet |

Signs that you are grinding, not working:

- Repeated object hashes. Hercules found 60 attempt objects collapsed to 19 outputs. PoP2 ran a
  277-trial family without the predicted spill.
- An allocator diagnosis that survives only because all variants share the same decompiler
  temporary. Remove an alias or capture, inspect which expression the original reloads after
  a call, and try a different statement boundary around a switch. Check evaluation count and
  intervening writes (`cyberstorm_recon@bb477ed:docs/status.md`).
- Mechanical transform floods. Blood II applied 3,682 transforms and got 37 improvements and zero
  strict functions.
- Seeding the hard tail. Rayman's PS1 seeding gave 0 of 15.
- Permutation grids. Exhaustive declaration-order sweeps (24 to 720 orders on about 20 Watcom
  functions) succeeded about twice. Forbid grids explicitly in worker briefs: one wave still ran
  one, and its gain came from an ordinary rule.
- Proposer automation without promotions. DuckTales Amiga's local LLM produced zero promotions.
- Deep research with no target closure. ai_decomp's 2026-09 "breakthrough" GCC pass-state study
  produced zero strict matches.

What then:

- Switch families when outputs repeat without new evidence. Ten stagnant rounds was a review
  prompt in one project. Use a new discriminator whenever one appears, even on a previously
  certified function if the project permits reopening it.
- Move up the evidence ladder:
  1. expression;
  2. declarations, types and lifetime;
  3. TU context and genuine includes;
  4. per-module flags;
  5. compiler release;
  6. ABI or model;
  7. data ownership and linker;
  8. compiler internals.
- **Instrument the compiler only after the cause is narrowed.** It has worked several ways:
  - SimAnt Win16 ran the C7 allocator under Unicorn and checked it on 406 of 406 admitted sources.
  - Blupi traced C1/C2 symbol IDs (60 of 60 predictions held) and closed two functions.
  - Icy Tower used GCC dumps to locate the pass where two calls merge.

  It can also explain a residue without closing it. Blupi's allocator model left two functions
  open. Time-box this work.
- If the project accepts a bounded result, state the remaining mismatch, assumptions, skipped
  paths and a test that would reopen it. A small byte count alone cannot justify equivalence.
  Retain explicit residue or RAW debt when the evidence runs out. Keep pursuing strict acceptance
  when that is the goal and a discriminating experiment remains.

## Natural and steered source

Source is natural when it reflects plausible original code. It is steered when it exists only to
push the compiler: a dead guard, a dummy declaration, a padding declaration, or an order chosen to
hit a hash.

- Prefer genuine evidence: real headers and include order, DWARF scopes, source from related
  projects.
- Blood II and Blupi treat synthetic declaration-count filler as diagnostic only and forbid
  keeping it.
- If a steered construct stays in canonical source, label it (SimAnt Win16 uses EXACT_STEERED;
  Icy Tower records dead-guard steering in `evidence/observations.json`). Do not count it as
  recovered original source.
- Prove a guard redundant on every reaching path before keeping it. Check volatile reads,
  side effects, aliasing and defined arithmetic. A compiler deleting the guard provides
  evidence about emitted code only.
- Dead stores and no-code wrappers usually disappear before allocation (VC5 C2). They are a weak
  lever anyway.

## Recording rules and negatives

A reusable rule needs:

- the exact context (tool build, flags, model);
- the trigger;
- the predicted machine-code effect;
- its status (verified on accepted code, supported by probes, or hypothesis);
- the evidence: one accepted function plus a minimal control;
- counterexamples;
- a reference.

Rules from another project start as hypotheses. The Blood II rules transferred to Hercules and
Blupi had to be re-validated, and some failed.

A negative needs the hypothesis, the context, the result and a limit, for example "28 probes, not
exhaustive". Keep both in one project file or knowledge base, such as Blupi's `msvc5kb/` or Stunts'
`docs/msc510-codegen.md`. Do not keep a log per attempt.

## External tools (optional)

- `objdiff` and `asm-differ` give rich object and assembly diffs.
- `decomp-permuter` runs mechanical local search.
- `m2c` drafts matching-aware C.
- `decomp.me` is a shared compiler bench.
- `reccmp` covers old MSVC and PDB layouts.
- Ghidra is under `C:\tools`.

Most of these assume ELF or COFF. Their OMF and segmented-x86 support is limited. They are
helpers. The project's strict verifier is the authority.
