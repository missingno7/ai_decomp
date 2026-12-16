# Adoption plan: Blood II first, then Hercules

How to bring reasoning-guided evolutionary search to two VC5 projects. Assessed 2026-12-16, read-only, at
`blood2_recon@26cae3d` and `hercules_recon@8976151`. Nothing was built or changed there.

**Verdict.** It is worth a small, measured trial. Batching works on VC5 if each candidate is its own file. The
main limit is the number of suitable targets: Blood II has about a dozen open VC5 functions where the source
form is the likely cause, Hercules has 235 that differ in code.

**Owner's decision.** Blood II recorded on 2026-10-29 that permuters are not to be used
(`blood2_recon@26cae3d:docs/experiments/2026-10-29-external-review/REPORT.md`). The owner said on 2026-12-16 that
they want to use this search there later. Update that document when the trial starts, so that agents do not refuse it.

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
| Code behind the target changes nothing | 208 of 208 | Cut the file after the target |
| Speed, small files with `windows.h` | 15/s with one `cl`, about 80/s with 8 to 16 | 4,000 versions in under a minute |
| A file of 104 KB | 0.23 s | Large units: about 4/s for each `cl` |

So a typical template of 1,000 to 4,000 versions costs about 1 to 5 minutes, not hours. The probe used four
invented functions. Step 2 below repeats it on real ones before anything depends on it.

## What exists and what must be written

| Part | Blood II | Hercules |
|---|---|---|
| Template engine | From MDK `tools/forms.py`, unchanged | same |
| `compile_many` | New: write files, cut behind the target, one `cl` per worker | Same code, other paths and hashes |
| Object reading | Its `scripts/coff.py` | Its `scripts/coff.py` |
| Score | New, short: align x86-32, mask references, classes from Hercules `scripts/funcdiff.py` | same |
| C++ | Templates are text, so members and references work. The unset check and the edit search parse C89 only | 187 of the 235 are C |
| Confirm | `scripts/agent/search.py`, whole module in every image | Rebuild the real file, check all peers |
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
| A, ties | Seven `LMessageImpl::Read*FL` in Client | Must report "cause outside the body" |
| B, packet code | `sm_FlushUpdate`, `WriteUnguaranteedInfo` | As A |
| C, x87 | Seven collision and matrix routines, Server `/O1` | Some solved, Client stays strict |
| **D, source form** | `Rotate_Update`, `con_DrawBorderedRect`, `w_TransformWorldModel`, `ic_SetupRotationFromMatrix`, `RunClientApp` | **The main trial** |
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
| 2 | Parity: compile accepted functions of ten units in batches, with the project's own flags and headers, with and without the code behind them | No deviation, or each one is explained |
| 3 | Retrospective test: 14 solved and 4 unsolvable cases, 3 seeds | At least half solved, no false hit |
| 4 | Set D, one template per function, at most two rewrites after a stall report. Control arm: one unaided model pass with the same token budget | At least one more function than the control |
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
