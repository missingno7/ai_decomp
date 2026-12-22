# Visual C++ 5.0 / 6.0 (and the 4.2 notes) and Intel C/C++ 2.4 / 3.0 (Win32 PE)

Provenance keys (see `../sources.md`):

- `blupi`: VC5 SP3 C++.
- `blood2`: VC5 engine and game code, Intel C renderers.
- `hercules`: VC5 RTM C and C++.
- `ignition`: Visual C++ 4.2 C (CL 10.20.6166), rules below marked 4.2.
- `wormsrt`: VC6 SP4 with the Processor Pack (CL 12.00.8804, C1/C1XX 12.00.8867, C2 13.00.8943), LINK 6.00.8447,
  C++ and C; rules below marked VC6 PP.

Tools in `C:\tools`:

- `msvc5_rtm`, `msvc5_sp2`, `msvc5_sp3`, plus loose `msvc5_cc_*` and `msvc5_link_*` component builds
- `msvc6_rtm`, `msvc6_sp3`, `msvc6_sp4`, `msvc6_sp5`, `msvc6_sp6`, and the Processor Packs `msvc6_sp4_pp`,
  `msvc6_sp4_ppbeta`, `msvc6_sp5_pp`; `msvc42`, `msvc42b`
- `hercules\msvc500-*` and `hercules\msvc500sp2-*`
- `intel_cc_2.4_icc98012`, `intel_cc_3.0_p98309`
- `dx5sdk`, `dx6sdk`, `dx61sdk`, `dx7sdk`, `dx7sdk_full` (with samples), `dx8sdk`
- `vc_data_layout`: the data-layout kit, its results matrix and the per-toolchain JSON
  (the code is also in this repository: `tools/probes/msvc_layout.py`)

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
- **The Processor Pack shows in the data layout.** Only the PP back end (C2 13.00) keeps `char[1]`
  1-aligned and `char[2]` 2-aligned in `.bss`; C2 12.00 (VC6 RTM to SP6) and VC5 align them to 4. One
  object with small arrays tells the back ends apart without matching any code (`wormsrt`, kit rule R6). The
  Rich header's C2 build number agrees.
- **Intel C.** Blood II's 2.x renderers are Intel C/C++ 3.0 P98309, `-O2 -Qip` by default. Flags differ per
  TU: many d3d files need `-O1 -Qip`. ICL 3.0 emits `call [reg+disp]`, where 2.4 loads and then calls,
  and its boolean and multiply idioms differ.

## Tracers for later back ends

[c2scope](https://github.com/NoahBPeterson/c2scope/tree/d1bc4c8363c559050cdabc9fea53187b2d4bde45) traces and forces the decisions of one exact
`c2.dll` per release: VC6 with Processor Pack 5 (13.00.9044), VS 2002, 2003, 2005 SP1, 2008 SP1 and 2012 Update 4. Compare the SHA-256
first. VC5, plain VC6 and PP build 8943 are not supported. Its documents describe allocation, scheduling and stack slots for these
back ends and are worth reading before writing a new model. See registry entry `c2scope`.

## Codegen rules (VC5 C1/C2)

| Rule | Context | Effect | Status |
|---|---|---|---|
| TU-wide symbol IDs | VC5 C1XX/C1 + C2, `/O1` or `/O2` | Earlier declarations, statements, includes and inline bodies shift front-end symbol and expression IDs. Equal-cost expression keys then cross decision windows and change operand order, load order and register ties in later functions. Approximate statement weights: if 1, if/else 2, `&&` 1, `\|\|` 2, loops 3, switch 4 plus cases, goto plus label 2 | Verified on 15 micro-TUs, 60 of 60 held-out predictions. A genuine include-order move (137 IDs) closed a function (`blupi`, `blood2`, `hercules`). It predicts order, not bytes |
| Expanded headers are another context | VC5 SP3 `/O1`, `/O2` | Compiling the output of `/E` changes 156 of 4,344 functions, since each opened file takes an ID. As many filler declarations in front repair only a quarter | Measured 2026-12-17 on Blood II's units. Usable for a fast search, never for a verdict |
| Operands of `\|` and commutative sums | same | The order in the source is inert where the compiler sorts by ID: 144 orders of one colour packing gave one result | One function (`cis_ConvertColor`). Look at the call site instead |
| Genuine context, not filler | same | Dummy declarations or count filler can reproduce the effect, but they are diagnostic. Recover the real headers and include order instead | Policy in `blupi` and `blood2` |
| A repeated guard in a loop keeps addresses in the loop | VC5 RTM and SP3 `/O2` | `if (p->k) for (i = 0; p->k && i < n; ++i) f(&p->a)`: the second test keeps `&p->a` in the loop, without it the address is computed once in front. A repeated `if (!p) return;` does the same and leaves no code | Decoded by [Infernal Machine](https://github.com/andrewspode/infernal-machine-decomp-public/blob/ef9054f2d01ae6e2a3ee036e40c6588d17d3c8ed/docs/COMPILER-INTERNALS.md) on SP3. Two pairs compiled here on both, 64 against 48 bytes |
| The scope of a local whose address is taken | same | A pointer that a call returns may point at every such local **in scope at the call**, so a store to the local makes the compiler load `p->x` again. Declare the local in the block after the call to keep the value in a register | Same source. One pair here on both, 112 against 96 bytes |
| Parentheses in float expressions are code | same | `x*K + K` becomes `(x - -1)*K`, `fsub` then `fmul`; `(x*K) + K` stays `fmul`, then `fsub` of `-K`. Integer parentheses change nothing | Same source. One float pair differs and one integer pair is equal here on both |
| C front end versus C++ front end | VC5 RTM `/O2` | Constant `strcpy` lowering differs. **The SIB base does not tell the languages apart**: in both it is a tie decided by the declaration count | An earlier rule here said the opposite. Later controls refuted it (`hercules_recon@8976151:docs/vc5_compiler_findings_2026_10_20.md`) |
| Lifetime and evaluation form | VC5 | Direct member access can reload at each use, where a genuine named local stays in a register. Use the `/Od` debug sibling form when one exists | Verified (`blood2`) |
| Statement and store order | VC5 `/O1`/`/O2` | The order of independent stores and assignments changes expression IDs, operand order and live ranges. `/O1` schedules stores differently from `/O2` | Verified |
| Block scope and frames | VC5, EH | Moving a local into or out of a block changes slot reuse and frame size. Escaped arrays with destructors change EH state and stack packing | Verified |
| Allocator identity | VC5 SP3 C2 | Value lifetimes, joins, constant interning and the order of equivalent expressions feed global web costs and ties, homes and rematerialization. This is not a simple variable-order heuristic | Verified with traced predictions. Closed `CDecor::Build` (1237/1237 bytes) |
| `.bss` order is a name hash | VC4.2 to VC6 SP6, all Processor Packs; any `/O` flags. Uninitialised globals and statics of C++ objects | `h = (h>>4) + 4*h + c` per character, bucket `(h ^ (h>>16)) & 0x3ff`, ascending. In one bucket the later **first declaration** (an earlier `extern` counts) comes first. Local statics, their `$S<n>` guards and class statics hash on the **decorated** name. Namespace members form one block at the namespace's bucket, ordered in a 256-bucket table. In C these globals are communals | Verified: 20 of 20 random-name objects on VC5 (`tools/probes/vc5.py bss`). `tools/probes/msvc_layout.py`: 53 probes on 16 MSVC builds, R1 to R3 and R8 PASS, wrong-hash, wrong-key, wrong-tie and wrong-table controls rejected (`wormsrt`). Intel C 2.4/3.0 have no hash |
| Explicit zeros | VC5, VC6; VC4.2 differs | Globals written `= 0`, `= NULL`, `= {0}` are not hashed. They follow the hashed block in definition order. **VC4.2 puts them in `.data`** among the initialised data | Verified (kit R4, all builds) |
| A local static constrains its function's name | VC5, VC6 | A function's decorated name, and so its source name and signature, sets the bucket of each of its local statics. Two statics, or one static and its guard, fix their relative order. A descriptive guess can then be proven impossible. Label a substitute name that merely satisfies the order as such | Verified on one dialog procedure: the obvious name fails, about 14 % of random names fit (`wormsrt`, `tools/negctl.py` control `tu3_procname`) |
| `.bss` alignment comes from C2 | VC6 PP (C2 13.00) | Natural alignment; `char[1]` 1, `char[2]` 2, other arrays 4; objects of 64 bytes or more 8. Without the PP, 1- and 2-byte arrays are 4-aligned | Verified: kit R6, 0 of 31,512 placements wrong under C2 13.00 only (8876 beta, 8943, 9044) |
| `""` lives in `.bss` | VC6 PP, `/Gf` | The empty string literal is a 1-byte all-zero COMDAT in `.bss`, shared by every use, placed before the object's hashed variables | Verified (`wormsrt` TU3) |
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
| Tail merging fixes `case` order | VC6 PP `/O2` | Cases that share a tail are emitted around it, so their source order is constrained. `break` in each case with one `return` after the switch merges; a `return` in each case does not | Verified on four dialog procedures (`wormsrt`) |
| Running index against literal indices | VC6 PP `/O2` | `a[n++] = x;` keeps the stores in source order. `a[0] = ...; a[1] = ...` lets them move around `memcpy`/`memset` | Verified on one function (268 bytes) |
| String-pool order reveals discarded functions | VC6 PP `/Gf`, LINK `/OPT:REF` | Literals are pooled per function in reverse order, functions in definition order. A string that is out of order belongs to a function the linker discarded, and the source must keep that function | Verified: removing it is rejected (`wormsrt`, control `tu3_nohelper`). The discarded body itself is unobservable: say so |
| 4.2: the same TU-wide IDs | CL 10.20.6166 C, `/O2` and `/O2 /G5` | Moving a type and its instance among the globals, public prototypes after the globals, local declaration order and lifting inner-block locals flip compare operand order and SIB base/index. `/FAc` label numbers serve as coordinates Statement shape counts too: four separate early-return guards shifted two IDs and reversed a compare in a peer function of the same TU; one short-circuit condition restored both. When a compare is already reversed at C2 entry, look for the source statements that set its operands' IDs | Verified on 4 functions, model predicted 608/608 sweep choices with later exceptions (`ignition_recon@acbc2af:research/context/REPORT.md`); two further STRICT fixes by restoring IDs: guard grouping (`ignition_recon@6a9571d:src/engine/sample_raster.c`) and declaration order with typed header fields (`ignition_recon@8cc55b0:src/engine/sound_resource_bank.c`) |
| VC6 PP: moving type definitions into a header | VC6 SP4 + PP `/O2`, C++ | TU3's whole type block (about 90 lines, five structs) moved from the `.cpp` into an included header: all 23 functions (13 KB) stayed byte-identical. Contrast MSVC 4.2, where moving one extern declaration changed a 5.4 KB function (`ignition`) | One TU, types only (`wormsrt_recon@0412ec0:src/game.h`). Re-gate each further shared-header step |
| 4.2: the C2 register allocator | CL 10.20.6166 C2, `/O2` and `/O2 /G5` | Graph colouring over virtual live-range IDs held in a 3 x 32 bucket table; the first ID of each source coordinate is ordered by coordinate modulo 32, which is the 32-position declaration cycle. Benefit = operand score x loop weight (1, 5, 25, 125, then 125 + depth), capped at 30000; priority = 100 x benefit / initial degree. Simplify runs two modes and keeps the one with the smaller spilled benefit. Colouring takes the first free register of EAX ECX EDX ESI EDI EBX EBP. Stack homes are packed by size groups. Use it by tracing C2, finding the earliest decision behind a cascade, simulating graph changes, then compiling only realizable C edits | Verified by replay: 4,713/4,713 colouring decisions, 79/79 homes; first-ID order 15,736/15,736. NEGATIVE: exact replay does not predict source edits; 58 model-ranked edits gave 3, after reranking 21, correct role predictions and no direct STRICT; matches came from follow-up edits guided by the trace (`ignition_recon@03fd539:research/c2trace/REPORT.md`) |
| 4.2: a lost peer is a wrong count, not a conflict | CL 10.20.6166 C, `/O2` | Measure for each function the filler counts at which it is equal, then look for one sequence through the unit with the fewest jumps. A jump shows where the reconstructed unit consumes too many or too few IDs: declarations, or the locals and labels of an open neighbour | One unit: 117 of 118 functions equal together with four jumps (`ignition_recon@a109e27:research/idphase/REPORT.md`). That an open neighbour causes a jump is a hypothesis. Changing one prototype or one body at a time lost peers; combined changes did not (next row but one) |
| 4.2: exact at another count, fix it inside the function | CL 10.20.6166 C, `/O2` | When a body is equal only at another ID count, reorder and regroup its own locals before touching earlier declarations. The order changes the relative IDs and leaves the total unchanged, so later functions keep their match | Four functions closed this way with no lost peer; four other exact bodies did not close this way (`ignition_recon@36f8803:research/idphase/REPORT.md`) |
| 4.2: chain several small count changes | CL 10.20.6166 C, `/O2` | When the function's own locals cannot fix the count, treat the neighbours as adjustable too. An accepted function often has several exact spellings that use a different number of IDs (a counting loop for a countdown, one name per value for a reused variable, one redundant local fewer). List them with their ID use and the counts where each is exact, then chain them: count after = count before + change in use. Prototype groups moved to a later place are the other lever | The four bodies left over from the row above closed in ordinary files, no lost peer (`ignition_recon@a0defcd:research/idphase/REPORT.md`). The answer is not unique: 880 of 3,458 local orders and 660 of 3,200 prototype layouts were lossless, so it proves bytes, not the original text. Reject a local that only copies another |
| 4.2: a plateau in one unit can be a wrong flag | CL 10.20.6166 C, `/O2 /G5` against `/O2 /G5 /Oa` | Drafts that a search has bent toward the bytes lose under the right flag, so a flag test on them points to the wrong one. Before the test, rewrite a few small open functions plainly: globals read directly, few locals, counting loops. Signs of `/Oa`: array values stay in registers across stores through other pointers, and a spilled local is loaded again from the global it came from | One unit went from 16 to 24 strict functions with the flag, nothing lost, and to 35 with plain bodies (`ignition_recon@a3942fe:docs/decisions.md` D13). `/Ow` gives the same bytes there |
| 4.2: the order of data externs is a variable too | same | The ID of each extern takes part in the ties, not only the total count. Removing or regrouping externs changes functions far below although the count is equal. Many orders fit: search one, then regroup it line by line and keep a move only if nothing is lost | The same bodies: 35 strict functions with one order, 25 with another. 2,353 of 7,120 tried orders kept all 35; regrouping reduced the disorder from 78 breaks to 10 (`ignition_recon@a3942fe:research/idphase/REPORT.md`) |
| 4.2: finish a unit in address order | same | Collect several exact bodies per function with the positions where each is exact, choose one per function so that they chain, then walk the file from the top and search only what is not exact at the position it really has. Functions with few positions fix the start of the file; drafts between two groups absorb the rest | 11 functions, 4,443 bytes, in one file without a loss (`ignition_recon@a3942fe:research/idphase/REPORT.md`). One accepted function takes only one position in 32. Three bodies exact elsewhere did not fit |
| 4.2: zero pooling by use count | CL 10.20.6166 C2, `/O2 /G5` | C2 pools a zero constant into one register when it has more than one eligible use; relative symbol IDs do not decide it. The pooled copy is placed at the first rewritten use. A source form with a single eligible use removes the pooling | Verified by trace: 19 threshold decisions and 11 insertion points over nine traces, three STRICT controls; the natural single-use form removed pooling as predicted but did not by itself give STRICT (`ignition_recon@a9f508d:research/c2trace/ZERO_POOLING.md`) |
| 4.2: which copy is coalesced | CL 10.20.6166 C2, `/O2` and `/O2 /G5` | Register copies are queued by weight (8 x block weight, repeats added up), and the queue is rebuilt after each merge, which reverses the order of equal weights: neither first copy nor last copy wins. A copy is refused when the two ranges interfere or both are physical registers. The range with the larger degree keeps its identity; on a tie, the smaller ID | Replayed on 26 of 26 passes, 708 merges (`ignition_recon@8359c46:research/c2web/REPORT.md`). The protected capacity test (flag 0x400) was read, not exercised. It explains a given graph only: predicting the graph from a source edit failed a blind test, 15 of 501 edits covered |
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
- **LINK 6.00 `/OPT:REF` discards a COMDAT even when `/include` names it.** A stub that must keep a function
  has to take its address (`wormsrt`).
- **The Rich `Import0` count (id 1) includes imports of discarded COMDATs** (LINK 6.00.8447). Dead SDK-sample
  functions explain 14 imports in `wormsrt`; one import is still unexplained there.
- **Short CRT members cannot be placed by their bytes alone.** `atoi`, `operator new`/`delete`, `fopen` are
  too short and too similar for a unique match. Prove one where a relocation points: equal bytes from the pinned
  `LIBC.LIB`, and its own relocations bound to proven members or IAT slots. Follow OLDNAMES aliases
  (`itoa` -> `_itoa`). A shift of one byte must fail (`wormsrt_recon@a454aec:tools/libimplied.py`).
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
