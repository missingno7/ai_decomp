# GCC 4.x / MinGW (Win32 PE with DWARF)

Provenance key: `icytower`, Icy Tower 1.5.1 (TDM-GCC 4.4.1 SJLJ, binutils 2.19.1, MinGW runtime
3.16, w32api 3.13, Allegro 4.4.1). Its final state is 251 of 253 game functions strict and two
EQUIVALENT certificates. 24 of 25 TU text contributions match exactly, and all 25 initialized data
contributions match. There is no full-image claim.

## Identification and evidence

- **DWARF producer strings, include paths and libgcc build paths identify the compiler family.**
  Icy Tower's libgcc paths name `b4.4.1-tdm-1` and its include paths a Code::Blocks MinGW tree.
  The project pins `tdm-2` because it reproduces the matches. tdm-1 and tdm-2 gave identical output
  in a 4,440-row matrix, so the bundle is output-reproducing, not proven historical.
- **Prebuilt libraries can come from a different compiler.** libogg and libvorbis are
  GCC 4.2.1-sjlj (`mingw32-2`). Identify the compiler per library.
- **The PE linker field and binutils version do not identify the link recipe.**
- **DWARF is the strongest evidence you can get** when it is present. It gives the original TU
  split, CU paths, function definition order, lexical scopes, locals and their locations, and
  types. Index it on demand (SQLite generated from the hashed fixture) rather than dumping
  59 MB of JSON.
- Flags: `-O2 -g -mfpmath=387 -DALLEGRO_STATICLINK` for game TUs. Remove workaround flags such as
  `-fno-toplevel-reorder` once source and context fixes make them unnecessary.

## Rules (TDM GCC 4.4.1, i386, -O2; local to the cited contexts)

| Rule | Effect | Status |
|---|---|---|
| Declaration context (`DECL_UID`) | Adding, removing, moving or re-prototyping declarations anywhere earlier in the TU shifts DECL_UIDs and temporary ordering. That can change SSA PHI order, register allocation and instruction order in **unchanged** later functions and their peers. With all source token positions held fixed, it still reorders PHIs and two emitted instructions | Observed mechanically. Used in the final source. The UID-hash cause is a hypothesis |
| Persistent peephole scratch state | `peep2_find_free_register` keeps `search_ofs` across functions, so earlier emitted functions change later scratch-register choices | Observed on two functions. Not every register mismatch |
| Definition order | Ordering definitions by executable address instead of DWARF order changes emission and neighbours. One order fix made a function exact with no body edit | Use DWARF order. Not a layout recipe |
| Scope and lifetime | A wrong lexical scope or local lifetime changes allocation, spills and frame slots | Observed. Check against DWARF scopes |
| Static storage scope | File-static against function-static changes BSS symbol order and text operands | Observed. Needs separate owner proof |
| Branch structure | Separate guards against `else if`, and code-free dead guards, change CFG probabilities, block order and jump polarity | Observed. A dead guard kept in the frozen source is labelled steering |
| x87 evaluation | With `-mfpmath=387`, float compare and evaluation order chooses `fucom/fstp` against `fucompp/sahf`, and the spill order | Residual in one large function |

**Working practice:**

- Match in the **whole TU** with the body held fixed and compare every peer. Isolated compiles are
  faster but change `DECL_UID` and peephole state. Confirm in the full TU.
- Treat declaration order as a high-value family to try once body and CFG fixes converge. It is not
  a licence to shuffle until the bytes move.
- **Pass dumps and debug counters are diagnostic only.** Examples: `-fdump-*` locating the pass
  where two calls merge, and a calibrated `treepre_insert` debug counter. Use them to design the
  next test, never as proof.
- **Watch the payoff of compiler-internals research.** A 2026-09 study of GCC pass state explained
  real effects but produced **no** strict match.

## Restarting a bloated project

When a workspace drowns in process state, extract it into a fresh project.

- **Keep** the pinned compiler, strict gates, DWARF facts and accepted sources.
- **Re-verify** the accepted baseline from scratch.
- **Drop** queues, attempt limits and stored build trees.

This took one project from a 21.65 GB checkout and 211 exact functions to a 4.5 MB workspace and
251 (`icytower`). The two largest remaining frames were closed as equivalence certificates instead
of being ground further.
