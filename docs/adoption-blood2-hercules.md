# Adoption plan: Blood II first, then Hercules

How to bring reasoning-guided evolutionary search to two VC5 projects. Assessed 2026-12-16, read-only, at
`blood2_recon@26cae3d` and `hercules_recon@8976151`. Nothing was built or changed there.

**Verdict.** It works. The first trial on 2026-12-17 closed two open functions of Blood II in an exported copy,
confirmed by the project's own build, and found three accepted functions with a wrong constant. Reading the
disassembly and the search were needed together. The main limit is the number of suitable targets.

**Owner's decision.** Blood II recorded on 2026-10-29 that permuters are not to be used
(`blood2_recon@26cae3d:docs/experiments/2026-10-29-external-review/REPORT.md`). The owner asked for this search there on
2026-12-17. That document still has to be updated in Blood II, so that agents do not refuse it.

## First trial on Blood II

Exported copy of `blood2_recon@26cae3d`, with its `engine_functions.json` and images. Adapter: `matchkit/compile/msvc.py`.

| Function | Score before | After | What did it |
|---|---|---|---|
| `con_DrawBorderedRect`, 518 bytes | open | **exact** | `con_WordFill` is inline assembly. Witness: `repne stosd`, which the compiler never emits |
| `RunClientApp`, 900 bytes | 847 | **exact** | Null test of `pGlob` at the end, `Update()` called at the top of an endless loop, `m_bLostFocus` read from the global, a `float` factor. Then 231 versions for two argument tests |
| `w_TransformWorldModel` | 833 | 353 | Plane distance through `.Dot()` and a second vector |
| `Rotate_Update` | 3,097 | 1,337 | Pointer variables for the normal and the second axis |
| Seven `LMessageImpl::Read*FL` | 7 of 14 readers exact | 9 of 14 | One helper, 8,703 versions. The best spelling loses two accepted readers, so it is no gain |
| `ic_SetupEuler`, `ic_SetupRotationFromMatrix` | 1,356 and 881 | 0 and 74 | Not accepted: four neighbours change. Depends on the symbol count |
| `cis_RestoreSurface` | 178 | 178 | 170 versions |

In the project's build exact bytes of `Client.exe` went from 438,042 to 439,482, and no other function changed.

**Screen first.** Put 0 to 95 filler declarations in front of the unit, as a diagnosis only. `IntersectLine`, four of the
collision routines and the three `ic_` functions become exact at some count, so their cause is the context. Others never do,
and both solved functions are among them.

**Wrong constants in accepted source.** The verifier binds `$T` constants by address and does not compare the value.
`cm_MoveObject` says `3000.0f` where the image has 2000.0, and `MoveObject` in both images says `0.001` where it has `0.001f`.
With the corrected text all three score 0.

**In the project's gate.** On 2026-12-17 `promote.py` accepted both functions and the three constants with no loss in any of
the eight images (`blood2_recon@3db9e41`). It passes with the wrong constants too, so it does not confirm them.
`con_WordFill` first needed a reviewed record in `recon/syntax_evidence.json` for each `__asm` block: the native sites and
208 compiles of 26 C++ spellings with 8 flag sets, none with `repne stos`. Do that control before searching a function that
needs assembly.

**Measured on 2026-12-18** on 190 past fixes and twelve functions of Blood II: [the record](research.md#visual-c-5-and-c-the-same-two-measurements-on-blood-ii).
The search solves 27 of 190 in a minute, half the rate on Watcom at a tenth of the versions. A fresh draft of the strongest model is exact at the first try for half of twelve
past fixes. For Hercules that means: spend model tokens on one bounded draft for each function and not on search time, and none at all on the 711 whose code is already equal.

## Where the projects stand

| | Blood II | Hercules |
|---|---|---|
| Compiler | VC5 SP3: Server `/O1`, Client `/O2`. Renderers: Intel C 3.0 and 2.4 | VC5 RTM, mostly `/O2 /Gy` |
| Accepted | 5,420 strict rows in 8 images, duplicates included | 1,633 functions, 238,512 bytes |
| Open, code differs | 26 engine functions with source and position, 16,158 bytes. 251 in `soft.ren`, 241 of them without source | 235 functions, 146,352 bytes |
| Open for another reason | 1 renderer function in the SDK image | **711 functions, 224,743 bytes**: code is equal, references are unproven |
| Search so far | 3,682 single rewrites and 69 hunk combinations: 0 strict | 22 permuter compiles and 292 in a mechanical trial: 0 strict |
| What closed functions lately | Rewrites backed by sibling builds, several changes at once | Reference proofs and code shared between images |

For Hercules, proving references pays more per byte than any search. Search is the tool for the 235.

## What was measured for this plan

VC5 SP3 and RTM, `/O2 /Gy`, synthetic functions, `python tools/probes/vc5.py`:

| Finding | Number | Consequence |
|---|---|---|
| Many candidate files in one `cl` run equal a solo compile | 960 of 960 | **Use this form** |
| Renamed copies in one file often do not | 1 to 27 of 60 equal in 10 of 16 settings | Not as on Watcom |
| A precompiled prefix often does not | 0 of 60 in 4 of 16 settings | Avoid, unless the original used it |
| Code behind the target | 208 of 208 synthetic functions unchanged, but 27 of 2,592 real ones changed and 552 statics vanished | Keep the whole file |
| Speed, small files with `windows.h` | 15/s with one `cl`, about 80/s with 8 to 16 | 4,000 versions in under a minute |
| A file of 104 KB | 0.23 s | Large units: about 4/s for each `cl` |

So a typical template of 1,000 to 4,000 versions costs about 1 to 5 minutes, not hours. The probe used four
invented functions. On Blood II's own units, 4,057 of 4,060 accepted functions score 0 when their files are compiled many per run. The
other three are the wrong constants above. 676 hold a reference that no binding names, and `confirm` refuses to settle those. Real headers cost more than the probe's: 3 to 5 whole files per second for each `cl`, three times that
with headers expanded once per batch. That form changes 3 % of the functions, so the adapter tests it and falls back.

## What exists and what must be written

| Part | Blood II | Hercules |
|---|---|---|
| Search, batch, score, object reading | Done: `matchkit` | Same code, other paths and hashes |
| Project adapter | 70 lines: manifest, bindings, image. Not yet in the project | New |
| C++ | Members, references, overloads, inline helpers. Reads of unset locals come from warning C4700 | 187 of the 235 are C |
| Confirm | `matchkit` checks the unit in every image. The project's build decides | Rebuild the real file, check all peers |
| Context screen | `scripts/vc5phase.py` | `scripts/count_scan.py`, hard-coded to one DLL |
| Source rules | `scripts/agent/syntax_gate.py`, no dead stores | A port uses the same source, so behaviour must not change |

## Assumptions from MDK and Rayman that fail here

| On Watcom | On VC5 |
|---|---|
| Declaration order decides stack homes, and can be computed | Nearly inert. Frames follow reference weight and size |
| Copies of a function share one file | Each candidate needs its own file |
| One source, one image | Two to four images with different flags. Most open Blood II functions are already strict in one of them |
| Adopting a function leaves the others alone | A new symbol can change a later function |
| A body is C89 | Members, references, inline helpers, templates |
| Dead stores may steer | The compiler deletes them, and both projects forbid them |

The second image is an advantage. Score the open image, and require that the sibling image and all peers stay
strict. That rejects most accidental matches.

## Test sets

**Blood II**

| Set | Functions | Expectation |
|---|---|---|
| A, ties | Seven `LMessageImpl::Read*FL` in Client | Must report "cause outside the body". It did |
| B, packet code | `sm_FlushUpdate`, `WriteUnguaranteedInfo` | As A |
| C, x87 | Seven collision and matrix routines, Server `/O1` | Some solved, Client stays strict |
| **D, source form** | `Rotate_Update`, `w_TransformWorldModel`. Closed: `con_DrawBorderedRect`, `RunClientApp`. Context, not form: `ic_SetupRotationFromMatrix` | **The main trial** |
| E, Intel C | Six in `soft.ren`, 81 to 3,284 bytes | Only if the owner wants `soft.ren`. Needs its own parity test |

**Hercules**

| Set | Functions | Purpose |
|---|---|---|
| S1, operand order | Eleven with 1 to 10 differing bytes | First batch test |
| S2, registers | `eng1_35d70`, `eng3_22790`, the twins at ENG1 `0x13d70` and `0x142d0` | One cause, two checks |
| S3, frames and scheduling | `eng1_30790`, `title_17f50`, `eng3_231a0` | The same cause in three images |
| S4, families | Three ENG1 camera callbacks, four functions of `u02b70.c` | Transfer of one answer |
| S5, structure unknown | Nine with a different size | Tests the rewrite, not the search |

**Solved cases** for the retrospective test: 14 from Blood II's December commits and 17 from Hercules. Nine
context fixes in Hercules and four header fixes in Blood II are the cases that must stay unsolved. The search
sees only the source at the parent commit. Rules are in [the benchmark proposal](benchmark.md).

## Steps

| # | Step | Continue if |
|---|---|---|
| 1 | Freeze a baseline in a private worktree: commit, tool hashes, ledgers, a fresh census, and a copy of the uncommitted `analysis/engine_functions.json` | Two runs agree |
| 2 | Parity of the accepted functions in batches: **done for all units** | No deviation, or each one is explained |
| 3 | Retrospective test: 14 solved and 4 unsolvable cases, 3 seeds | At least half solved, no false hit |
| 4 | Set D, one template per function, at most two rewrites after a stall report. Control arm: one unaided model pass with the same token budget. **Two solved, control arm not run** | At least one more function than the control |
| 5 | Sets A to C | |
| 6 | Report cost, solves, false hits and source reviews. Update the registry | |
| 7 | Hercules: repeat 1 to 3 with RTM and its own cases, then S1 to S4 | As above |

**Stop** if step 2 shows deviations that nobody can explain, or if step 3 solves fewer cases than the old method did
at equal cost. Then record the result as an entry in `tried.toml`.

**Hercules waits for** these results from Blood II: deviations by language and flags, real candidates per second,
solve rate on known pairs, false hits, distinct outputs per template, and tokens per solve.

## Things that would spoil the measurement

- Blood II's progress table and census on disk are old, and 544 files are uncommitted. Use a fresh census.
- Its compile slots are per checkout. Several worktrees exceed the limit together.
- Its full agent test file takes about 40 minutes. Test the adapter separately.
- A new match in Hercules normally becomes "instruction-equal" first. Count that transition, not strict rows.
- Hercules' recorded byte differences have different ages and count positions, not instructions. Measure all 235
  again at the start.
- Another campaign on the same machine changes every time measurement.
