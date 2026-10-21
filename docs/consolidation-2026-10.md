# Consolidation audit, 2026-10-21

This file explains the rebuild that turned ai_decomp from a research archive into the
`matching-decompilation` skill. It is a one-time record. Day-to-day knowledge lives in the skill.

## Starting point

Before the rebuild, ai_decomp held 113 tracked files (about 2.2 MB) and about 23 MB of uncommitted
"breakthrough" research. It was a research memory built on 2026-09-23/24 from four projects:

| Project | State the research described |
|---|---|
| Empires | Already exact |
| Stunts | 28 C functions, 197 KB of raw bytes |
| SimAnt Win16 | A grinding factory |
| Icy Tower | The predecessor repository |

The research included:

- generated catalogs (`catalog/`, about 360 KB of JSON), a catalog builder, and provenance, fleet,
  ecosystem and adversarial checkers;
- authored dossiers and records;
- fleet and model-economics studies;
- an ecosystem survey;
- metadata schemas;
- pass-state research on a GCC 4.4.1 compiler (the "breakthrough" work).

**None of it produced a strict match.** Its main subjects were overtaken by the projects
themselves:

- Stunts froze at HYBRID_EXACT with zero raw debt.
- Icy Tower was restarted, and went from 211 exact functions to 251 plus 2 EQUIVALENT.
- SimAnt Win16 changed its mission and deleted its grinding machinery.

Its process advice described the queue, card and fleet era that all of those projects later
removed. About 20 other projects existed by 2026-10 and were not covered at all. These include 9
full or near-full executable matches: Duke, Dave, Kegg, Empires, CERVII, Arabela, Secret Agent,
Pre2 and Overkill.

The uncommitted research was saved first in `git stash` ("pre-consolidation snapshot 2026-10-21").

## Method

Fourteen read-only Codex surveys (GPT-6 Luna, xhigh) covered 25 reconstruction repositories at
pinned commits:

- 22 local checkouts;
- `overkill_recon`, `arabela_recon` and the `icytower_recon` predecessor, from GitHub;
- quick looks at `dos_re` and `win16_re`.

Each survey reported identity, proof level, reconnaissance, toolchain evidence, codegen rules,
verification core, workflow evolution, agent practice and contradictions. No source repository was
built, refreshed or modified. Findings were reconciled across projects by mechanism and toolchain,
not by project age.

## Removed, and why

| Removed | Reason |
|---|---|
| `catalog/` (projects, mechanisms, negative evidence, sources, tools, trajectories, ecosystem, fleet, adversarial, updates) and `tools/build_catalogs.py` | A generated layer that existed to maintain itself. The valid mechanisms it held are now scoped rows in the compiler files |
| `research/` (dossiers, records, fleet replay, adversarial A–H, ecosystem studies, 2026-09-24 updates, breakthrough artifacts) | Snapshots of four projects, all superseded by those projects' later states. Kept only where a finding still changes decisions (see below) |
| `knowledge/` (comparison, mechanisms, principles, trajectories, negative evidence, proof models, recovery levels, fleet operation, large-function regions, ecosystem pages, source index) | Organized around those four projects and their histories. Replaced by decision-oriented references |
| `docs/` (bootstrap, provenance rules, next-work, shared tools, validation, ecosystem validation, historical replay, compiler-response prototype spec) | Superseded by `SKILL.md` and the references. The prototype it specified was never needed by any project |
| `experiments/` schemas and `tools/` (experiment matrix, fleet report, region inventory, provenance, workspace, fleet, ecosystem and adversarial checkers, 13 breakthrough probes) with their tests | Metadata tooling for the research layer. No reconstruction project used them. The new checker covers the only recurring error class: broken references |

All of it remains in git history: commit `06c317d` and earlier, plus the stash for the uncommitted
part. `.research-cache/` (1.7 GB, ignored) holds local probe output from that research and can be
deleted.

## Kept and rewritten

| Earlier finding | Where it lives now |
|---|---|
| Body equality is weaker than object, TU or image proof. Name the proof level | `verification.md` vocabulary, now backed by about 10 projects' near-misses |
| Compilation context changes unchanged functions | `matching-loop.md` cross-compiler patterns, with mechanisms for GCC, VC5, MSC and TC |
| Variants collapse to fewer outputs, so deduplicate by object hash | `matching-loop.md` stall section |
| Turbo C inline asm restarts the TU through TASM. TC native FIXUPP order against TASM | `compilers/borland-c.md` |
| MSC7 declaration order (SimAnt Win16), MSC 5.10 trailing label null result | `compilers/microsoft-c-16bit.md`, with the C7 rules restated from the current project |
| DWARF constrains scope and definition order | `compilers/gcc-mingw.md`, `reconnaissance.md` |
| Fresh acceptance with invalidation of stale success | `verification.md` |
| Fleet economics: supervisor cost exceeded worker cost; batching did not raise strict yield | One line in `agents.md` |
| Ecosystem tools (objdiff, permuter, m2c, decomp.me, reccmp) | One paragraph in `matching-loop.md` |
| GCC pass-state "breakthrough" | Kept as a cautionary data point: explained, did not close |

## Corrected or superseded

| Old claim | Now |
|---|---|
| A bounded Luna-first fleet trial is the next step; a fleet result and report contract | Every mature project removed fleets, queues and quotas. Current guidance: disjoint ownership, one integrator, and default Luna/Sol routing with no escalation ladder |
| A compiler-response matrix and causal experiment state are the missing shared capability | Not adopted by any project. What worked was per-project rule knowledge bases, object-hash dedupe and targeted compiler instrumentation after the cause is narrowed |
| Stunts and Icy Tower blocker analyses | Obsolete. Stunts closed through OMF binding, per-TU profiles and whole-object trials. Icy Tower closed through a restart and DWARF order |
| The 11-step bootstrap that mandated an experiment and negative ledger plus unattended-ownership proofs up front | Replaced by a 0–6 workflow and "smallest strict verifier first". Add coordination only after a real coordination failure |

## Deliberately excluded

- SDL3 ports, modernization, renderer work and behavioural frameworks (`dos_re`, `win16_re`,
  `*_port`, `*_forged`, z6 firmware). Their only matching-relevant lesson is in the skill: replay
  and behaviour are not byte proof.
- Per-project status, histories, diaries and worker logs.
- Tool binaries, game assets and copied upstream code.

## Contradictions and how they were resolved

| Contradiction | Cause | Resolution |
|---|---|---|
| Register-allocation ties go to the earlier declaration (TC 2.0, Duke) or the later one (TC++ 1.00, Dave) | Compiler release | Both kept, each scoped to its release. Re-measure on transfer |
| Declaration order picks SI/DI (MSC 6), is often inert (C 7.00), or homes follow a name hash (MSC 5.10) | Compiler generation | Scoped per compiler. Not a universal "swap declarations" rule |
| Steered source: Icy Tower keeps a dead guard, Blood II and Blupi forbid filler, SimAnt Win16 labels EXACT_STEERED | Policy evolved independently | Allowed only when labelled and never counted as natural source. Prefer genuine headers and order |
| `db` bytes: 1,567 NASM encoding exceptions in Lemmings against "no artificial byte emission" | Assembler not identified | Allowed only as an encoding workaround in assembly-origin source, labelled. Prefer the historical assembler |
| Relocations must be ordered (Empires, Arabela, Stunts) or only the set must match (Pre2, Overkill) | Packer or linker observability and proof boundary | Compare order when it is observable. Otherwise compare the set and keep the file difference visible |
| Masked residue accepted (Secret Agent object holes) against "masked is never strict" | Truthful boundary for bytes the historical state leaked | A named "accepted with residue" state. Never full-file equality |
| Kegg `-ot` stale-buffer padding reproduced by pinning host and path | The compiler leaks its environment | A narrow, documented exception. It reproduces compiler behaviour and is not patching |
| Compiler concurrency: cap of 6 (Blupi), 8–12 (Kegg), 16 (C7 service) | Host, runner and compiler differ | Measure per runner. There is no global number |
| Function grinders first against TU ownership first | Project stage | Relocation-free leaves and library members first. TU ownership for anything coupled |
| Compiler-internals work closed functions (Blupi C2, SimAnt Win16 allocator) and also stalled (Blupi last two functions, the ai_decomp GCC study) | It depends on whether the cause was narrowed first | Instrument only after narrowing, and time-box it |
| Dave's "exact from source" build decodes original assets at build time; Empires has an oracle-free build path | Maturity | The skill requires the oracle never to feed the build, and names this as a limitation |

## Open questions recorded in the skill

- The exact original compiler release is open for most targets: MSC 5.00 or 5.10, VC5
  RTM/SP2/SP3, Watcom 10.x, TDM-1 or TDM-2.
- The LINK 5.10.7287 build and the RTLink release are unidentified.
- The EXEPACK RB variant is unreproduced.
- The Aztec 3.4x compiler release is unavailable.
- The natural link order in Stunts is unresolved.
- It is unknown whether name-hash storage ordering appears in other compilers, and whether
  allocator emulation transfers beyond C 7.00 and VC5 C2.

## Validation results

**Mechanical checks:**

- `agentskills validate` (reference `skills-ref` 0.1.1): valid.
- `tools/check_skill.py`: frontmatter, links, and 53 pinned evidence objects resolved read-only.
  `arabela`, `overkill` and the `icytower_recon` predecessor were skipped because they are
  GitHub-only.
- Unit tests pass.

**Onboarding exercises.** Five fresh GPT-6 Luna (xhigh) agents each got only the skill and a
target. They were forbidden to read other projects or history, worked read-only and ran no
compilers. The blind targets were the original binaries of finished projects, so their conclusions
can be scored against what those projects established.

| Exercise | Agent's conclusion | Established by the project | Verdict |
|---|---|---|---|
| DOS 16-bit, blind (`PRINCE.EXE`) | MS C runtime 6.x family. RTLink/Plus root plus overlays. No packer. MSC 6.00 first, QuickC as a control. Found and characterized the 5-byte `PRINCE2.EX_` variant | MSC 6.00, RTLink overlays, same variant | Correct and appropriately hedged |
| Watcom, blind (`KE.EXE`) | Watcom C/C++32 with DOS/4GW. MZ+LE, 3 objects, 38 pages. No packer. Release left open | Watcom 10.0 GA, DOS/4GW 1.95 | Correct family. Correctly did not over-claim the release |
| Pascal, blind (M602 assets) | Chose `M602X.EXE` over the COM launcher. MZ followed by an FBOV tail. Borland Pascal + Turbo Vision. TP 6.01 as a hypothesis | TP 6.01 + TV, FBOV | Correct |
| Win32, new (CyberStorm) | Official v1.1 as primary. The GOG build differs despite equal size and timestamp. A Watcom C/C++32 PE (not MSVC). Did not transfer DOS Watcom rules | None (new) | Plausible and well bounded. It exposed missing Win32 Watcom knowledge |
| Joining an active project (Hercules) | Reused the project's `recovery.json` and gate. VC5 RTM `/O2 /Gy`. Added no new infrastructure. Spotted stale handoff counts (113 against 132) | Matches the project | Correct |

**Reading cost.** Every agent read `SKILL.md` plus five reference files, about 690 to 860 lines,
which is half the skill. None opened `sources.md` or another project. None proposed queues,
databases or dashboards. None adopted a prior project's flags as fact.

**Shortcomings found and fixed after the exercises:**

- **No triage of MZ overlay against packer against installer compression.** The packer steps read
  as mandatory. Fixed with a triage checklist in `verification.md`; packer work is now conditional.
- **The verifier was prescribed before there was anything to verify.** Fixed with census-first,
  gate-later steps in `SKILL.md` and `verification.md`.
- **Projects already have state.** Added "joining an existing project: reuse its state and gate".
- **RTLink and LE layouts were behind provenance keys.** They are now stated in the compiler files.
- **FBOV can be embedded in the EXE.** Added, together with how a TP 6.0 versus 6.01 claim is
  earned.
- **A `C:\tools` directory that the catalog does not list is not a pinned tool.** Added to
  `toolchain.md` and `watcom.md`.
- **Out-of-scope searches needed their own state.** Added, with query templates.
- **The VC5 C/C++ front-end rule was over-broad.** Re-scoped to the measured spans.
- **Project profiles read like defaults.** Labelled as examples.
- **Watcom file scope.** Labelled DOS/LE/PMW1-only, with how to recognize a Watcom PE.

**Known limits of this validation:**

- The blind tests are partly contaminated: the skill contains facts from the very projects whose
  binaries were used. Two agents noted this. Retrospective tests cannot avoid it, so the
  CyberStorm cold start is the most honest test.
- The exercises were static. No agent ran the compile/compare loop, so the matching-loop and
  agents guidance is checked against project evidence, not against a live session.
- Coverage gaps: Borland C++ 3.x, MSVC 4.x/6.x as primary compilers, DJGPP, Lattice, Zortech, and
  Watcom Win32 have no verified rules. The skill says so instead of guessing.
