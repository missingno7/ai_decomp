# Microsoft C 5.x / 6.x / 7.0, QuickC, MS LINK, EXEPACK, RTLink (DOS and Win16)

Provenance keys (see `../sources.md`): `stunts` (MSC 5.10 medium plus one MSC 6.00 TU), `gp` (MSC
5.00/5.10), `dostales` (MSC 5.10), `pop2` (v1.1, MSC 6.00A, RTLink), `simant` (MSC 6.00A/6.00AX large,
RTLink), `simantw` (C 7.00 Win16 NE, LINK 5.30).

Tools in `C:\tools`:

- `microsoft-c-4.00`, `msc-5.00`, `msc-5.10`, `msc-5.10-msdos`
- `msc-6.00` (non-A), `msc-6.00a*`, `msc-6.00ax-*`, `msc-7.00-*`
- `quickc-2.*`, `masm-*`, `rtlink-plus-6.10`

## Identification

- **The DOS runtime libraries are often shared between releases.** MSC 6.00, 6.00A and QuickC
  2.50/2.51 share byte-identical DOS libraries. Of 45 Stunts runtime members, 38 are identical in
  MSC 5.00 and 5.10. Runtime matches give the family; codegen probes give the release.
- **Discriminators that worked:**

  | Separates | Evidence |
  |---|---|
  | MSC 5.10/QuickC from MSC 6.x | Frame rule FRAME-1: MSC 6.x keeps `mov sp,bp` before `pop bp` in a stack-checked function with no locals, and 5.10 and QuickC drop it (`simant`) |
  | MSC 5.00 from 5.10 | A word `AND` immediate versus a sign-extended byte form, and a different local order (`gp`). The startup `crt0` matched 197 bytes outside fixups for 5.10 (`stunts`, `dostales`) |
  | 6.00AX from 6.00A | `DoAntLions` is 1,002 versus 1,001 bytes. The DOS-extended AX passes also compile modules that exceed real-mode 6.00A's pass-2 budget (C4203) (`simant`) |
  | QuickC from MSC | QuickC matches some functions and breaks others, and emits BAKPAT records (`stunts`) |
  | C7 from 6.00A | C7 matched 18 frozen probes across six NE code groups and 6.00A failed them (`simantw`) |

- **Expect profiles to vary per module.** The profiles below are the reproducing profiles of those
  targets. They show how much profiles vary. None of them is a default for a new target.
  - `stunts` uses `/AM /O /Gs` everywhere except one TU that needs MSC 6.00 non-A
    `/Os /Oe /Og /Gs /Zi`.
  - `simant` uses `/AL /G0 /Os` with per-module `/Oe`, `/Gs` and `/Og`, plus one fastcall module.
  - `pop2` uses `/AM /Oe /Gs /Zl /Gc` (Pascal convention), with `/O /Or` for some components.
  - `gp` uses `/AS` (Circuit) against `/AM` (Cycles), with `/Oa`, `/Ox` and `/Zd` exceptions.
- **The pass environment is an input.** MSC 5.10 C2 output depends on the pass directory and `TEMP`
  path length near the near-heap or symbol-table limit. Pin them. Free memory had no effect
  between 316 and 660 KB (`stunts`).

## MSC 5.00 / 5.10 rules

| Rule | Context | Effect | Status |
|---|---|---|---|
| Final cleanup kept by `/Zd` or `/Zi` | 5.00/5.10, small and medium | The optimizer removes the final `add sp,N` before `mov sp,bp` unless `/Zd` or `/Zi` is set. Debug records are not needed in the shipped file | Verified: 4,600-probe matrix, nine blocked functions promoted (`gp`) |
| BP homes ordered by a name hash | 5.10 `/O` | Named automatic locals get homes by `(sum of the first 31 name bytes) & 15`, in ascending buckets, newest first within a bucket. Renaming a local moves its stack offset | Verified on 360 synthetic mappings and 19 accepted files. Does not apply to spills, parameters or temporaries (`stunts`) |
| SI/DI locals | 5.10 `/O` | Explicit eligible `register` locals take SI, then DI, in declaration order, and each still reserves an unused BP home | Verified (`stunts`) |
| Call evaluation | 5.10 `/O` | In a binary expression with calls, the right call is evaluated first. Results park in SI, then DI, then spill below the named homes | Verified |
| Plain loop counters | 5.10 `/O` | Stay in memory (`inc word [bp-x]`). A global `/Ol` theory was falsified | Verified |
| CSE and pressure bands | 5.10 `/O` | Identical folded expressions are CSE'd. Symbol-table pressure (many names or literals, a longer pass path) changes temporaries and dead pops in non-monotonic bands, so global names couple TUs | Supported |
| Switch tables | 5.10 `/O` | A dense range of 1..7 gets a CS-relative word table. Ranges of 1..4, 5 or 6 compile to compare chains. Table words add their own TEXT fixups | Verified on fixtures |
| Same-TU calls | 5.10 medium | A callee in the same TU gets `push cs; call near` plus a self-relative fixup. An external callee gets `9A` far CALL | Verified. Use it as TU-membership evidence |
| Odd-function padding | 5.10 `/O` | One `90` pad follows each odd-length function in a C object. `/Os` (and MSC 6 `/Os`) emits none. A neighbour that is not C may show LINK `00` fill instead | Verified |
| LEDATA cut | 5.10 OMF | A CODE record closes after the emission unit that reaches ≥944 bytes, or at the 99th FIXUPP. Within a LEDATA, fixups are in descending order | Verified |
| DATA and BSS order | 5.10 | The literal pool comes first in order of occurrence, then globals with word-alignment holes. File statics are flushed at the next function definition in identifier-hash order | Verified |
| `F3 A6` is not proof of assembly | 5.10 intrinsics | Intrinsic `strcmp`/`memcmp` emits `REPE CMPSB`. Only `F3 A4/A5/AA/AB` (MOVS/STOS) suggest assembly | Corrected marker (`stunts`) |

## MSC 6.00 / 6.00A / 6.00AX rules

| Rule | Context | Effect | Status |
|---|---|---|---|
| Same-file callee | 6.00 large | If the callee is defined anywhere in the same file, a far call becomes `push cs; call near`. A prototype-only callee stays a relocated far call, one byte longer | Verified (`simant` TU-1) |
| Register locals | 6.00 without `/Og` | Explicit `register` locals take SI, then DI, in declaration order. A return-only value can vanish. `/Oe` may keep an unused BP home | Verified (REG-1, OE-1) |
| `/Os` shared epilogues | 6.00 `/Os` | A shared return idiom (`if (v<0) return -v; return v`) gets a jump to a shared epilogue and no alignment NOP | Verified |
| `/Zi` reproduces fixup grouping | 6.x OMF, with RTLink order | `/Zi` splits LEDATA at function and label boundaries, which matches the target's grouped relocation order | Supported: 18 of 22 TUs, two counterexamples |
| Literal flush | 6.00 | The literal and data order follows the compiler's flush point, which shifts data-contribution addresses | Verified on one module |
| Pascal ABI | 6.00 `/AM /Gc` | Upper-case publics. The highest argument is pushed first. `RETF 2n`. A char parameter takes a word slot | Verified (`pop2`) |
| Alignment NOPs | 6.00 | A `90` may precede a jump target that follows an unconditional transfer, and a tail. They belong to the extent; never synthesize or trim them | Verified on 17 tails (`pop2`) |
| `volatile` | 6.00 | Forces a reload on every access | Verified |
| `register` hint | 6.00 `/Oe` | Can move a pointer or int to DI with `PUSH DI`, while unqualified values may be allocated globally | Verified (`pop2`) |

## C 7.00 (Win16) rules

**Check the whole unit before selecting flags from fragments.** SimAnt Win16's MSC 7.00
fragment profile `/AL /G2 /Gs /Oelw /NT<group>` remains valid for its recorded receipts.
For a new whole unit there, start with `/AL /G2 /Gs /Oegilwz /Ob2 /GA /Zi /NT<segment>`, original
function order and the actual segment name. This line rebuilt the whole executable. With `/Zi` the
source line layout decides where object records are cut, and so the order of relocation chains
(`simantw_recon@d2bf055:README.md`). The compact `/AL /G2 /Oxwz /Ob2 /GA /NT<segment>`
gave identical OMF on six fixed units. This is a reproducing configuration. The option
expansions differ and the historical command line remains unknown.

The following controls are reported in `simantw_recon@61fdfb0f:docs/msc7-codegen.md`
(T3, T4, I1, F1G, A5–A11A, X2). Recheck them against the receiving module.

| Question | Discriminating experiment and scope |
|---|---|
| A caller is too short despite a separate callee definition | Under `/AL /G2 /Gs /Oeglw /NTSIMANT1_MODULE` compare default, `/Ob1` and `/Ob2` on the same TU. The first two gave 8,494 code bytes. `/Ob2` gave 11,598 and all 4,005 fixups, retaining out-of-line definitions. Private placements were inferred. One shorter fragment inlined the wrong call under `/Ob2`. |
| A far address or frame home differs | Toggle `/Oz` at the driver with `/Ob2` fixed. In the yard tests this hoisted a far pointer and added four frame bytes. Four other whole units and all 22 unchanged fragment controls were neutral. An isolated fragment negative cannot exclude the option. |
| Only old fragment spellings need different flags | Two of 22 failed under the whole-unit command and passed using DOS-derived bodies. Removing `/Og` restored the old spellings but broke all six whole units. Test a genuine source alternative before splitting profiles. |
| A frame or operand order differs | Hold statements fixed. In MakeBalloon under the whole-unit profile, moving `i` last created another range for the same array and changed ENTER from `56h` to `70h`. In red_nest, extern order reversed six fixup pairs without moving public offsets. Neither establishes the MSC 5.10 name hash. |
| A local appears to need a larger home | Used arrays and structs kept their full extent in L7/L8. Check interference and overlapping homes before inferring an extra field from a gap. |
| Competing locals | Reference counts help on simple shapes. A lexical model fitted 5,872 of 5,928 lab placements but only 45 of 90 named placements in admitted functions. Inspect generated ranges, loop depth, addressing roles and lifetime overlap. The emulated compiler reproduced 406 of 406 test objects. That measures object reproduction, not predictive accuracy of the heuristic. |
| A far segment register seems to need manual setup | In 71 admitted functions a call-free single-segment region loaded DS once and restored it with `push ss` then `pop ds` on exit. Check each exit and any intervening call before generalizing. |

See the [project interface](../project-interface.md) for how to distinguish a trial from
publication. The `/Ob2` pilot explicitly limits its proof to a strongly supported member
(`simantw_recon@61fdfb0f:evidence/experiments/ob2-pilot/simant1/REPORT.md`).
The operational profile is recorded in `simantw_recon@61fdfb0f:AGENTS.md`.

## Linkers and packers

- **MS LINK 3.61/3.65.** Keeps object order, then FIXUPP order. LINK 3.61 and 3.65 tied on a
  five-segment fixture. `/DOSSEG /NOI /NOD /MAP /CP:1 /ST:2048` reproduced one tested layout
  (`gp`). It is not proven historical.
- **EXEPACK 4.06.** Stable-partitions relocations into 64 KB banks, so the order across banks is
  lost. The standalone EXEPACK did not reproduce the 16-byte `RB` header variant seen in
  `dostales`.
- **LINK 5.30 (Win16).** Reproduces FARCALLTRANSLATION as `NOP; PUSH CS; CALL near`. Keep NE
  tables as LINK debt until they are reproduced.
- **RTLink/Plus.**
  - **How to recognize it.** An MZ root whose declared length ends before the physical end of file.
    The root contains `Internal error in .RTLink(R)/Plus run-time code.` Read the manager's flags
    for each overlay. In PoP2 v1.1, bit 0x20 selects expansion for overlays 2–15. Overlay 16 is
    stored and 17 contains preloaded data. The relocation tables refer to expanded positions.
  - **Locate the descriptor table from the original manager code, not by scanning.** The table is
    inside the root and holds N records of 18 bytes. Each record is `<HHHBBHHHHH>`: link segment,
    filename-record pointer, relocation position (paragraphs), high byte of the relocation
    position, flags, memory size (paragraphs), relocation count, ancestor table index, overlay ID,
    file size (paragraphs).
  - **Where each overlay's data sits.** Its relocation block starts at
    `(pos + hi*65536) * 16`. Each relocation is 4 bytes (`<HH>` offset, segment). The block is
    padded to `ceil(n/4)*16` bytes. The last descriptor field gives the payload's file extent
    in paragraphs. Check the physical last paragraph separately for a short file tail.
  - **Relocation sites.** Apply `(rseg - link_segment)*16 + roff` in the memory image.
    For compressed overlays, verify the expanded length and relocation bounds. Inferring
    zero fill from the difference between stored and memory sizes would lose code
    (`pop2_recon@527792b:docs/rtlink.md`).
  - **Version.** RTLink 6.10's `OVLMGR.INC` uses this 18-byte layout. The 4.00 structure is
    16 bytes.
  - **Relocation order.** In RTLink/Plus 6.10 probes, group within each output segment by
    target symbol **and field kind**. A base16 and a pointer32 reference to the same symbol
    form separate groups. Keep FIXUPP traversal order within a group. Between-group order
    depends on link context, including symbol IDs. A useful control has both field kinds
    referring to one symbol (`pop2_recon@527792b:evidence/rtlink-probe/bucket-order/rule.md`,
    `pop2_recon@527792b:docs/codegen-rules.md`).
    The group order is a hash: the key is four words `(flags, 0, id, id)`, the bucket is the sum over
    its 8 bytes of `ror16(byte, position)`, modulo 101. A new group goes to the head of its bucket, and
    buckets are written from 0 up. Version 4.00 uses a 12-byte key. Verified on 22 held-out links
    (`simant_recon@af2d293:evidence/toolchain/rtlink-order/model.py`). The linker's symbol ids for a
    whole program are still an input.
- **LINK 3.65 library search.** The needed members of a library load in physical order. Libraries are
  visited in rotation. At most 512 found symbols are held per visit, so a root object that names
  everything scrambles the order. With one library of game modules Stunts links to the original packed
  file. The member order inside that library is taken from the image, and 49 pairs are unconstrained
  (`stunts_recon@c4adf64:README.md`).

## Execution

- CL, MASM and LINK 3.x run under the MS-DOS Player fork.
- MSC 6.00's LINK 5.10 fails under the player with L1093/L1089.
- MSC 6.00AX (`/EM`) and C 7.00 need a DPMI host. Use DOSBox-X; C 7.00 ran under Windows 3.x in
  DOSBox-X.
- For many C 7.00 compiles, use bounded batch sessions: 96 jobs per DOSBox boot. Unbounded runs
  stalled at about 160 jobs.
