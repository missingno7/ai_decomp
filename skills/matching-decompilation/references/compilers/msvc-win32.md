# Visual C++ 5.0 / 6.0 and Intel C/C++ 2.4 / 3.0 (Win32 PE)

Provenance keys (see `../sources.md`):

- `blupi`: VC5 SP3 C++.
- `blood2`: VC5 engine and game code, Intel C renderers.
- `hercules`: VC5 RTM/SP2 C.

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
- **Intel C.** Blood II's 2.x renderers are Intel C/C++ 3.0 P98309 with module flags: d3d
  `-O1 -Qip`, soft `-O2 -Qip`. ICL 3.0 emits `call [reg+disp]`, where 2.4 loads and then calls,
  and its boolean and multiply idioms differ.

## Codegen rules (VC5 C1/C2)

| Rule | Context | Effect | Status |
|---|---|---|---|
| TU-wide symbol IDs | VC5 C1XX/C1 + C2, `/O1` or `/O2` | Earlier declarations, statements, includes and inline bodies shift front-end symbol and expression IDs. Equal-cost expression keys then cross decision windows and change operand order, load order and register ties in later functions. Approximate statement weights: if 1, if/else 2, `&&` 1, `\|\|` 2, loops 3, switch 4 plus cases, goto plus label 2 | Verified on 15 micro-TUs, 60 of 60 held-out predictions. A genuine include-order move (137 IDs) closed a function (`blupi`, `blood2`, `hercules`). It predicts order, not bytes |
| Genuine context, not filler | same | Dummy declarations or count filler can reproduce the effect, but they are diagnostic. Recover the real headers and include order instead | Policy in `blupi` and `blood2` |
| C front end versus C++ front end | VC5 RTM/SP2/SP3 front ends, `/O2`, nine ordinary source forms in one DLL | With `[global + index]` addressing, C++ used the loaded global pointer as the SIB base and C did not. Two spans were masked-equal only as C++, and another only as C with immediate stores. Constant `strcpy` lowering also differs | Masked equality on three spans only, not tested elsewhere (`hercules`). Use it as a discriminator to test, never as proof of a TU's original language |
| Lifetime and evaluation form | VC5 | Direct member access can reload at each use, where a genuine named local stays in a register. Use the `/Od` debug sibling form when one exists | Verified (`blood2`) |
| Statement and store order | VC5 `/O1`/`/O2` | The order of independent stores and assignments changes expression IDs, operand order and live ranges. `/O1` schedules stores differently from `/O2` | Verified |
| Block scope and frames | VC5, EH | Moving a local into or out of a block changes slot reuse and frame size. Escaped arrays with destructors change EH state and stack packing | Verified |
| Allocator identity | VC5 SP3 C2 | Value lifetimes, joins, constant interning and the order of equivalent expressions feed global web costs and ties, homes and rematerialization. This is not a simple variable-order heuristic | Verified with traced predictions. Closed `CDecor::Build` (1237/1237 bytes) |
| Dead code is deleted early | VC5 C2 | Dead stores, unused locals and no-code wrappers vanish before the first cost pass. Only expression identity can steer, and steering is labelled as non-historical | Verified negative (`blupi`) |
| Boolean lowering | VC5 SP3 `/O2` | A boolean assigned in if/else and consumed by a call stays in a register (`xor/test/setne`). The ternary form differs | Verified on one function |
| `~n + 1` against `-n` | VC5 RTM `/O2` | Emits NOT/INC rather than NEG | Verified. The same source in a second DLL still differs by two immediates |
| BYTE object read as DWORD | VC5 RTM | A BYTE defined in the same TU may be loaded as a dword and masked. An external BYTE uses a byte load | Verified. A DWORD access does not prove a DWORD object |
| Aggregate clear against `memset` | VC5 RTM | Struct zeroing can skip fields that are overwritten later. A full-size `memset` keeps the whole range | Controlled |
| Register choice is made before scheduling | VC5 P5 | The scheduler runs after physical register binding. Register differences are not scheduler artefacts | Verified (`blupi`) |
| Switch tails | VC5 `/O2` | Duplicate cleanup tails merge, while a redundant case-zero test is kept | Diagnostic (`hercules`) |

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
- **Restricted sandboxes can fail with WinError 623.** That is a launch problem, not evidence
  against the compiler.
