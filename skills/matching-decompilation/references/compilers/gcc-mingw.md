# GCC 4.4.1 on i386 MinGW with DWARF

## Establish the build context

The verified game profile here is TDM-GCC 4.4.1-tdm-2 SJLJ, binutils 2.19.1,
MinGW runtime 3.16, w32api 3.13 and Allegro 4.4.1 headers, with
`-O2 -g -mfpmath=387 -DALLEGRO_STATICLINK`. All 25 game TUs use it. Earlier
per-unit workarounds for top-level order and small-function inlining became
unnecessary after source recovery. Recheck overrides on accepted controls.
See `icytower_rerecon@d9f72e3:toolchain/README.md`.

- Distinguish the reproducing bundle from the precise historical release.
  Compare DWARF producers, include roots and runtime paths per compilation unit.
  Library members can have a different compiler. The original libogg objects
  identify GCC 4.2.1-sjlj (`icytower_rerecon@d9f72e3:third_party/README.md`).
- Index CU ranges, declaration lines, lexical scopes and location lists. Keep
  source order, compiler emission order and linked order separate. An optimized
  local can change location or disappear over part of its lifetime.
- Compare each variant in its original TU. For speed, isolate a function to
  test a prediction, then check whether the effect survives the full build.

## Choose a discriminating experiment

The observations below come from the profile above. The source choices and
measured results are recorded in `icytower_rerecon@d9f72e3:evidence/observations.json`
and `icytower_rerecon@d9f72e3:FREEZE.md`. Treat each mechanism as a hypothesis on a new TU.

| Symptom | Test and observed result | Limit |
|---|---|---|
| A local exists in DWARF but has no consumer in the reconstruction | Identify the event it records. In `play`, setting `drew` after drawing and testing it before presentation helped restore the frame and control flow | Check early returns, declaration order and both paths that skip drawing too |
| A timer or input appears twice in a guard | Expand the parsed braces. Compare read counts by address, signed thresholds and the common join. An extra volatile read in `draw_frame` hid a wrong `else` | Repeating a stable field can be harmless. Sampling a volatile field once for all decisions also changes behavior |
| x87 compares and reset stores differ together | Trace the live floating value through each predecessor. A separate integer sign result in `flip` enabled speed reuse. Reasserting the standing pose after the vertical checks recovered the fifth static clear | An x87 stack trace alone cannot verify which predecessor reaches a store |
| A compare and its branch differ | Check operand reversal and the consumer as one predicate. In `play`, a provable loop bound and repeated cursor check folded away and changed the operand order | Document compiler steering. Recheck equality, signedness and side effects before proposing a redundant condition |
| Target bytes agree, peers differ | Compare source-indexed and destination-indexed descending copies. Both matched all 8,518 target bytes. Only the source index preserved both neighbors | The loop exits with different index values. The next loop resets the index here |
| Every body agrees, starts differ | Compare external calls before builtin expansion along with declaration order. Changing a single-character append to `strncat` with count one retained 109 bytes and restored eight offsets | Moving definitions alone failed. Source count does not bound destination capacity |

## Localize a compiler effect

1. Hold the later body fixed. Change one earlier declaration, scope or expression
   and compare the earliest differing dump, then all affected functions.
2. If the first change is in PHI inputs or temporary order, investigate declaration
   IDs and SSA name reuse. If only a late scratch register differs, compare the
   preceding **emitted** functions and peephole pass state. If only placement
   differs, examine the pre-expansion call graph and final section map.
3. Treat `DECL_UID` hashing, temporary numbering and persistent peephole state as
   competing explanations until a controlled probe separates them. A matching
   instruction sequence cannot identify which mechanism produced it.
4. Return to the unmodified compiler, ordinary profile and full TU. Compare the
   target, peers, storage and section layout independently. Preserve both the
   positive and negative variants when their target bytes alone tie.

Two controls show how to limit the inference.

- Earlier declaration-count probes left one `draw_frame` candidate unchanged across 128
  shifts at each of two insertion sites. The same study recorded 39 outcomes for `play`.
  This rules out those shifts as a fix for that candidate. It leaves other context effects
  open (`icytower_rerecon@d9f72e3:experiments/game-main/draw_frame.md`).
- In `create_profile`, a memory comparison in the register allocator dump became a load and
  test using a scratch register later. Changing a predecessor changed the choice. Upstream
  GCC 4.4.1's `peep2_find_free_register` advances a static `search_ofs`. That supports a late
  pass explanation in this case. The upstream source alone cannot establish TDM patch identity
  (`icytower_rerecon@d9f72e3:experiments/game-profile/create_profile.md`).

Useful controls are `icytower_rerecon@d9f72e3:experiments/game-main/play.jsonl`
(rounds 156–157), `icytower_rerecon@d9f72e3:experiments/game-main/draw_frame.jsonl`
(rounds 155–159) and `icytower_rerecon@d9f72e3:tools/check_frame_paths.py`
(the timer decision tree). The diagnostic uses the verifier's address bindings.
It cannot establish those bindings or grant a match.

## GCC 4.6.3 on Linux (ELF), a second data point

From one C++ game, `jng_recon@ca8e5ab:docs/codegen_rules.md`. Do not carry rules between the two releases.

| Observation | Compared with 4.4.1 above |
|---|---|
| Ordinary declarations placed in front of a TU changed no function | 4.4.1 showed effects through declaration IDs |
| `peep2_find_free_register` keeps its search offset through the whole TU, so the order of **definitions** and the last scratch request of one function change a register in a later one. Restoring definition order closed several functions | Same mechanism, better supported here |
| Stack objects are placed by size, then alignment, then declaration. The smallest are nearest the top, and of two equal ones the later declared has the higher address | Not tested |
