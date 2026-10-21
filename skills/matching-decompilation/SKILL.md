---
name: matching-decompilation
description: Historical matching decompilation. Rebuilds an original DOS, Win16, Win32, DOS-extender or Amiga executable byte-for-byte from reconstructed C, C++, Pascal or assembly using its original toolchain. Use when starting or running a matching reconstruction, identifying a historical compiler, linker or packer, building a strict binary oracle and verifier, diagnosing why equivalent source compiles to different bytes, or planning parallel matching work. Not for source ports, modernization or behaviour-only reimplementation.
---

# Matching decompilation

Goal: readable source that the historical toolchain turns back into the original bytes. You must
prove that result against an immutable oracle, not estimate it.

**Precedence:** the target repository's `AGENTS.md` and docs, and any limits in your task (allowed
paths, read-only rules, no execution), override this skill. This skill gives
defaults and knowledge from about 25 local projects (2026-09 to 2026-10). Each compiler rule in it is
a fact about the stated toolchain and context only. Test it on your target before you rely on it.

Guiding order: **evidence first, historical toolchain second, strict oracle before scaling, and
reconstruct only what really needs reconstructing.**

## Principles

- **Treat every inherited mechanism as a hypothesis.** This covers tools, conventions,
  verification stages and orchestration from earlier projects. Adopt one only when its benefit for
  this target justifies its complexity. Take lessons from earlier projects, not their procedures.
  Learn from their detours as well as their successes.
- **Use the simplest process that keeps the required proof guarantees.** Newer is not automatically
  better. Sophisticated is not automatically more correct. A small DOS program may need only
  300 lines of verifier.
- **Measure useful progress.** Count strictly proven bytes and units, closed proof obligations and
  explained blockers. Do not count experiments, generated files, agent utilization or documentation
  volume.
- **Diagnose a stall before reacting.** The obstacle can come from the original program (hand
  assembly, unusual source, a missing compiler release), from incomplete evidence (unknown TU,
  types, data owner or flags), from the historical compiler (context, allocator, environment), or
  from our own infrastructure (a wrong coordinate, verifier or binding model, stale state, or
  process overhead). Each needs a different response.

## Invariants

1. **The original binaries are immutable.** Hash every oracle input and keep the files out of Git. Work
   on copies. Never derive expected bytes from a candidate.
2. **Strict means strict.** A strict match has every byte of the complete extent, including padding,
   equal. Every relocation or fixup is bound to an independently proven target. Placement is
   unambiguous. Masked, normalized, aligned, similar, prefix, region and "only relocations differ"
   results are diagnostics. They never count toward strict proof.
3. **Name the proof level.** "Function", "object/TU", "hybrid image", "natural link" and "full file"
   are different claims (see `references/verification.md`). Behavioural equivalence is a separate
   certificate and never counts as a byte match.
4. **No fabricated equality.** Do not copy original machine code into source, use `db`/`inline`
   byte blobs for compiled code, patch binaries after the build, `INCBIN` the oracle, trim output to
   the oracle's length, or feed oracle-derived ordering to the linker as proof. Hand-written assembly
   is legitimate source when there is evidence the original module was assembly. So are runtime
   members rebuilt from the original library. Unknown bytes in an assembly-origin source stay
   explicit, labelled debt.
5. **Separate the historical toolchain from a reproducing configuration.** "These tools reproduce
   the output" does not mean "these tools were used". Record which of the two your evidence
   supports.
6. **Acceptance is fresh and protective.** Build fresh with no cached objects. Re-prove every
   previously accepted match. Keep one writer for canonical source and status, and publish
   atomically. Search caches and worker receipts are not proof.
7. **Record negatives.** Every failed hypothesis, every search that found nothing and every
   inconclusive probe gets its exact toolchain and context, so no one repeats it.

## Workflow

**Joining an existing project?** Use its canonical state file and acceptance gate. Do not create a
second ledger, lock or verifier. When narrative docs (status, handoff) disagree with the canonical
state, trust the state and report the drift. Then use the steps below only where they fill a gap.

**0. Reconnaissance (do this before any decompilation).** Look for evidence that removes work:
original or partial source releases, SDKs and libraries, symbols (DWARF, CodeView/PDB paths, MAP,
SYM), embedded source paths and banners, runtime libraries, earlier or later versions, demos, ports
and console versions, sibling games on the same engine, and community decompilations. Check every
oracle variant before choosing one. Read `references/reconnaissance.md`.

**1. Oracle and format.** Triage the file first: is there an overlay tail, an executable packer, or
installer compression? Lock the hashes of the file, the load image, the header fields and the
relocation stream (ordered, multiset and set). If an executable packer is confirmed, cross-check
your decoder against the original stub, and test early whether the original packer reproduces the
packed file. Read `references/verification.md`.

**2. Toolchain.** Gather candidates from the evidence: runtime library members, startup code,
banners, linker and format fingerprints. Look in `C:\tools` (`C:\tools\CATALOG.md`) before
downloading anything. Discriminate between candidates with small one-axis probes. Expect flags to
differ per module. Pin compilers, libraries, runners and the DOS-visible environment by hash. Read
`references/toolchain.md`, then only the compiler file under `references/compilers/` that matches
your target.

**3. Smallest strict verifier.** Start with a read-only census: an oracle lock and a format
reader that accounts for every byte. When the first candidate exists, add a hashed compiler
wrapper with isolated scratch directories, a strict comparator that resolves relocations, one
accepted-state file and a validate command. Finished projects needed 300 to 2,500 lines of code.
Do not add queues, databases or dashboards.

**4. Matching loop.** Pick a target and gather its context. State a hypothesis that predicts a
specific byte effect. Compile it in the full TU. Compare, classify the mismatch, record the result,
and promote through the gate. Read `references/matching-loop.md`.

**5. Scale up by structure, not volume.** Function matches are a stepping stone. Most real progress
came from recovering whole translation units and data ownership, then reproducing the link and the
packer.

**6. Parallel work (optional).** Use it only when ownership is disjoint. Read `references/agents.md`.

## Decide quickly

| Situation | Do this first | Read |
|---|---|---|
| New binary, nothing known | Inventory variants, embedded strings and debug data, runtime and packer. Search for related source | `references/reconnaissance.md` |
| Packed (LZEXE, EXEPACK, PKLITE, PMW1) | Decode, verify against the stub, test repacking reproducibility | `references/verification.md` |
| Compiler unknown or ambiguous | Compare runtime members and startup, then run discriminating probes on real functions | `references/toolchain.md` |
| Same residue across many functions | Suspect a global cause (compiler, flags, model, ABI, environment, assembler), not source | `references/matching-loop.md` |
| An unchanged function changes when its neighbours change | TU context. Match in the full TU and restore real declarations and include order | `references/matching-loop.md` + compiler file |
| Body exact, object or image still wrong | Data ownership, fixups, alignment, TU boundaries, linker or packer order | `references/verification.md` |
| Assembly-origin program | Real assembler and linker path, OMF and fixup order, explicit UNKNOWN debt | `references/compilers/assemblers.md` |
| Related port or version exists | Use it for names, types and semantics. Prove ancestry, then rebuild under the target toolchain | `references/reconnaissance.md` |
| Progress has stalled | Deduplicate outputs, stop permuting, look for new evidence or a truthful boundary | `references/matching-loop.md` |
| Several agents available | Split work by TU or region, keep one integrator, cap compiler fan-out | `references/agents.md` |

## Compiler knowledge (load only the file that matches)

`references/compilers/`: `borland-c.md` (Turbo C 2.0, Turbo C++ 1.00), `borland-pascal.md`
(TP 5.0 to BP 7.0), `microsoft-c-16bit.md` (MSC 5.x/6.x/7, QuickC, LINK, RTLink),
`msvc-win32.md` (VC5/VC6, Intel C 2.4/3.0), `watcom.md` (10.x DOS/4GW and PMODE/W; Win32 PE
not yet verified),
`gcc-mingw.md` (TDM GCC 4.4.1), `aztec-amiga.md`, `assemblers.md` (TASM/MASM/NASM,
assembly-origin programs).

## Evidence and examples

The references are self-contained: you do not need to open any earlier reconstruction project to
apply them. Short keys in parentheses, such as (`stunts`), are provenance only.
`references/sources.md` resolves each key to a pinned `repo@commit`, for when you want to
reproduce or challenge a finding. `references/examples.md` shows bootstraps for a DOS target, a
Win32 target and Watcom/Pascal targets.

## Contributing back

When a project establishes a reusable fact, add it to the matching reference file as one row or
paragraph. Include the context (exact tool build and flags), the trigger, the predicted effect, the
status (verified, supported or hypothesis), counterexamples and a pinned `repo@commit:path`
reference. Replace or narrow the old statement instead of appending an exception. Do not copy
project histories into this skill.
