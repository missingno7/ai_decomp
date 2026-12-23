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
4. **Score a candidate where the gate will accept it.** That means the full TU with genuine declarations and include
   order, the pinned profile, the same functions in front and the same place. Old compilers break ties by state
   that the text in front leaves behind (GCC `DECL_UID`, VC5, VC6 and VC4.2 symbol IDs), so another place is another experiment.
   - **A function that is not in its unit yet** goes in front of the next function of the original, behind the declarations
     that stand there, never at the end of the file. One rule for all tools of a project. With VC6, 33 of 637 accepted
     functions above 500 bytes give other code at the end of their file (`dukemp`). A search that put drafts there measured
     8 of 133 wrongly; two of those were already exact at their place and scored 102 and 4 differing bytes.
   - **Isolated files, renamed copies and expanded headers are shortcuts.** Before a search, an unchanged function must
     give the same code through the search and through the ordinary build. Compile the best versions in place too, not only
     the exact ones.
   - **Test that with the function missing from its unit**, as a draft is. A tool that finds it there replaces it in place
     and hides a wrong rule. Include functions known to depend on their place, or the test has no power
     (`registry.py show search-in-place-check`).
   - **A negative result records its place and what stood in front.** If either was wrong or has changed, measure the draft
     again before reopening or repeating the search: most results stand.
5. **Compare strictly, then [classify the residue](blocker-diagnosis.md).** Group identical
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

## Before changing the body

[Check external causes](blocker-diagnosis.md) first. If a local decision remains,
[run controlled permutations](permutation.md). Keep a full-TU control and check whether
equal effective identities hide different peer losses or storage.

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

## Natural and steered source

[Review source authenticity](source-authenticity.md) independently of the strict verdict.
Check project policy first. Blood II and Blupi forbid synthetic declaration-count filler.
SimAnt Win16 labels steering with `EXACT_STEERED`. Icy Tower records it separately.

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
