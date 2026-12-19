# Visual C++ 5.0 / 6.0 and Intel C/C++ 2.4 / 3.0 (Win32 PE)

Provenance keys (see `../sources.md`):

- `blupi`: VC5 SP3 C++.
- `blood2`: VC5 engine and game code, Intel C renderers.
- `hercules`: VC5 RTM C and C++.
- `ignition`: Visual C++ 4.2 C (CL 10.20.6166), rules below marked 4.2.

Tools in `C:\tools`:

- `msvc5_rtm`, `msvc5_sp2`, `msvc5_sp3`, plus loose `msvc5_cc_*` and `msvc5_link_*` component builds
- `msvc6_rtm`
- `hercules\msvc500-*` and `hercules\msvc500sp2-*`
- `intel_cc_2.4_icc98012`, `intel_cc_3.0_p98309`
- `dx5sdk`, `dx6sdk`, `dx61sdk`, `dx7sdk`

Provenance manifests are in `C:\tools\provenance\`.

## Identification

- **A linker version of 5.0 or 5.10 identifies neither the compiler nor the exact LINK build.**
  The VC5 and Intel objects in these projects carry no Rich compiler entries. A `Linker510`
  record comes from the linker-generated export object, so non-exporting EXEs do not have it.
- **One CL driver banner (11.00.7022) ships with different C1/C1XX/C2 builds.**
  - **Front end and back end differ separately.** Identify the C2 back end with a pristine-body
    discriminator. Blupi's `Display` matches the SP3 C2 and differs from RTM by 16 bytes. Under
    one linker, SP3 matched 95.6% of Blood II `Object` function bytes and RTM matched 64.9%.
  - **An unidentified residual is not proof of the wrong compiler.** A header and TU-context
    probe reproduced 70 of 261 SP3 misses.
- **The CRT tells you the runtime model.**
  - Match `rand.obj` and `__getptd`/`__initptd`, and look at the TLS imports. That separates
    `/MT` LIBCMT from LIBC, which differs by 35 bytes (`hercules`).
  - Single-threaded `_WinMainCRTStartup` means `/ML` (`blupi`).
  - VC5 frame handlers and array-unwind code mean `/GX`.
- **Released `.dsp` files give the flags** when you have them (`blood2`). For example
  `CShell /G5 /MT /W3 /Ot /Oi /Oy /Ob1`, `Object /G5 /MT /W3 /O2`.
- **Weak controls.** `/O2` against `/Ox`, `/G5` against the default, and RTM against SP2 often
  cannot be told apart on small pilots. `/O1` and `/O2 /Og-` are easy to exclude (`hercules`).
- **Intel C.** Blood II's 2.x renderers are Intel C/C++ 3.0 P98309, `-O2 -Qip` by default. Flags differ per
  TU: many d3d files need `-O1 -Qip`. ICL 3.0 emits `call [reg+disp]`, where 2.4 loads and then calls,
  and its boolean and multiply idioms differ.

## Codegen rules (VC5 C1/C2)

| Rule | Context | Effect | Status |
|---|---|---|---|
| TU-wide symbol IDs | VC5 C1XX/C1 + C2, `/O1` or `/O2` | Earlier declarations, statements, includes and inline bodies shift front-end symbol and expression IDs. Equal-cost expression keys then cross decision windows and change operand order, load order and register ties in later functions. Approximate statement weights: if 1, if/else 2, `&&` 1, `\|\|` 2, loops 3, switch 4 plus cases, goto plus label 2 | Verified on 15 micro-TUs, 60 of 60 held-out predictions. A genuine include-order move (137 IDs) closed a function (`blupi`, `blood2`, `hercules`). It predicts order, not bytes |
| Expanded headers are another context | VC5 SP3 `/O1`, `/O2` | Compiling the output of `/E` changes 156 of 4,344 functions, since each opened file takes an ID. As many filler declarations in front repair only a quarter | Measured 2026-12-17 on Blood II's units. Usable for a fast search, never for a verdict |
| Operands of `\|` and commutative sums | same | The order in the source is inert where the compiler sorts by ID: 144 orders of one colour packing gave one result | One function (`cis_ConvertColor`). Look at the call site instead |
| Genuine context, not filler | same | Dummy declarations or count filler can reproduce the effect, but they are diagnostic. Recover the real headers and include order instead | Policy in `blupi` and `blood2` |
| C front end versus C++ front end | VC5 RTM `/O2` | Constant `strcpy` lowering differs. **The SIB base does not tell the languages apart**: in both it is a tie decided by the declaration count | An earlier rule here said the opposite. Later controls refuted it (`hercules_recon@8976151:docs/vc5_compiler_findings_2026_10_20.md`) |
| Lifetime and evaluation form | VC5 | Direct member access can reload at each use, where a genuine named local stays in a register. Use the `/Od` debug sibling form when one exists | Verified (`blood2`) |
| Statement and store order | VC5 `/O1`/`/O2` | The order of independent stores and assignments changes expression IDs, operand order and live ranges. `/O1` schedules stores differently from `/O2` | Verified |
| Block scope and frames | VC5, EH | Moving a local into or out of a block changes slot reuse and frame size. Escaped arrays with destructors change EH state and stack packing | Verified |
| Allocator identity | VC5 SP3 C2 | Value lifetimes, joins, constant interning and the order of equivalent expressions feed global web costs and ties, homes and rematerialization. This is not a simple variable-order heuristic | Verified with traced predictions. Closed `CDecor::Build` (1237/1237 bytes) |
| `.bss` order is a name hash | VC5 RTM and SP3, VC6 SP5. C++ globals without an initializer | `h = (h>>4) + 4*h + c` per character of the plain name, bucket `(h ^ (h>>16)) & 0x3ff`, ascending. In one bucket the later first declaration comes first. Explicit zeros are not hashed. In C these globals are communals without a section | Verified: 20 of 20 objects with random names on each VC5 build (`tools/probes/vc5.py bss`), found separately in `hercules` and mafia-re |
| Stack homes ignore declaration order | VC5 SP3 | Above 128 packed bytes homes are sorted by reference weight divided by size. Smaller frames follow reference history and size. Moving a declaration changes 1 to 2 % of sites | Verified (`blood2_recon@26cae3d:scripts/vc5frame.py`, `blupi`). Do not copy Watcom's declaration search. One Hercules function did close by declaration order |
| Inline budget per caller | VC5 `/O2` | Early calls stay out of line while later calls are inlined when wrappers use up the budget | Verified (`blood2`, VC5-INL-01). Look for a missing typed wrapper |
| Colouring and scratch registers | VC5 RTM `/O2` | Priority descending, then the latest definition first. Ties go EAX, ECX, EDX, ESI, EDI, EBX, EBP. The scratch rotation resets in each function. Ready instructions: priority, then lowest id | Verified there with held-out cases (`hercules_recon@8976151:docs/vc5_compiler_findings_2026_12_01.md`) |
| Intel C homes and entries | ICL 3.0 and 2.4 | Scalar homes follow the first definition, lowest address first in 3.0 and highest first in 2.4. Declaration order is inert. With `-Qip` a register entry means a static function or callers in the same TU | Verified (`blood2`, ICL-LOC-01, ICL-CTX-01) |
| Dead code is deleted early | VC5 C2 | Dead stores, unused locals and no-code wrappers vanish before the first cost pass. Only expression identity can steer, and steering is labelled as non-historical | Verified negative (`blupi`) |
| Boolean lowering | VC5 SP3 `/O2` | A boolean assigned in if/else and consumed by a call stays in a register (`xor/test/setne`). The ternary form differs | Verified on one function |
| `~n + 1` against `-n` | VC5 RTM `/O2` | Emits NOT/INC rather than NEG | Verified. The same source in a second DLL still differs by two immediates |
| BYTE object read as DWORD | VC5 RTM | A BYTE defined in the same TU may be loaded as a dword and masked. An external BYTE uses a byte load | Verified. A DWORD access does not prove a DWORD object |
| Aggregate clear against `memset` | VC5 RTM | Struct zeroing can skip fields that are overwritten later. A full-size `memset` keeps the whole range | Controlled |
| Register choice is made before scheduling | VC5 P5 | The scheduler runs after physical register binding. Register differences are not scheduler artefacts | Verified (`blupi`) |
| Switch tails | VC5 `/O2` | Duplicate cleanup tails merge, while a redundant case-zero test is kept | Diagnostic (`hercules`) |
| 4.2: the same TU-wide IDs | CL 10.20.6166 C, `/O2` and `/O2 /G5` | Moving a type and its instance among the globals, public prototypes after the globals, local declaration order and lifting inner-block locals flip compare operand order and SIB base/index. `/FAc` label numbers serve as coordinates | Verified on 4 functions, model predicted 608/608 sweep choices with later exceptions (`ignition_recon@acbc2af:research/context/REPORT.md`) |
| 4.2: expanded headers are another context | CL 10.20.6166 | `/E` output changed 200 of 664 functions at `/O2`, including a calibrated function's accepted neighbour. Whole-file batches equalled the normal build on 95 TUs and were faster end to end: use `Compiler(layouts=('whole',))` | Measured (`ignition_recon@acbc2af:research/search/REPORT.md`) |

## PE, COFF and LINK

- **Compile with `/Gy`** to get one COMDAT per function, which is easy to compare. Whether the
  original used `/Gy` is a separate question.
- **Separate the extent from alignment.** Read the section-definition auxiliaries for the extent
  and treat trailing alignment separately.
- **ICF folds identical COMDATs.** Prove the surviving copy through verified callers. Count the
  body once (FOLDED status).
- **Prove imports through IAT slots, or through an exact `ff 25` + IAT `jmp` thunk.** Check C++ EH
  `.text$x`/`.xdata$x` companions too.
- **The `__FILE__` path is a compile input.** Reproduce the drive and path (Blupi maps `F:`
  temporarily). Never use `#line` to fake it.
- **Host `qsort` reorders tied members.** LINK 5.10.7303's host CRT `qsort` reorders tied ICF and
  archive members, which affects survivors and IAT order. Binding the historical MSVCRT helped in
  Blood II. Compare both hosts per image, holding response inputs fixed. In the VC5 SP3
  game build the historical host was selected for Object and servers. CShell and CRes kept
  the stock host provisionally. The all-historical CShell control made a deleting destructor
  ambiguous (`blood2_recon@5150022db015:docs/toolchain.md`). Check individual survivors
  before standardizing a host across targets.
- **A full PE match is a separate project stage.** It needs imports, data placement, resources, the
  Rich count and headers. SB1 US has 90.1% strict coverage of unique game `.text` bytes.
  Its historical-clock relink differs at 121,401 file offsets
  (`blupi_recon@61c96b3:docs/STATUS.md`).

## Execution

- **Native Windows processes.** Use isolated `PATH`/`INCLUDE`/`LIB`/`TMP` and clear `CL`/`_CL_`.
  `cl.exe` finds `c1`/`c1xx`/`c2` next to itself, so a tool overlay must include the driver.
  `link.exe` needs `msvcp50.dll` next to it.
- **Cap concurrency machine-wide** (six in `blupi`); parallel VC5 builds froze the host.
- **Batch candidates as separate files.** One `cl` run with many files gives the code of a solo compile, at
  about 50 small files per second, or 15 with `windows.h`. Renamed copies in one file and precompiled
  prefixes do not. Keep the code behind the function: without it 27 of 2,592 functions of Blood II changed and 552
  unreferenced statics vanished. See [template search](../template-search.md).
- **Restricted sandboxes can fail with WinError 623.** That is a launch problem, not evidence
  against the compiler.
