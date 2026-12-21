# What to invest in next: the research record

One entry for each question about the search and about learned models. An entry is rewritten when a better measurement exists. How the
engine works is in [evolutionary-matching.md](evolutionary-matching.md). Written 2026-12-17, the comparison of starts for a reasoning model and Visual C++ 2026-12-18.

**Before building something, estimate its gain with an oracle or a small controlled experiment.** Write down when to stop before the start.
Say which kind of number it is: an upper bound, an approximate oracle, or a measured result.

## Best-version facts and Watcom calibration (2026-12-18)

The score can trade a wrong reference against byte gains. Reports now label each retained best using
`told()` and expose the first retained best with no differences as `faithful`; this does not change ranking.
`tests/test_solve.py` controls a wrong call with zero differing bytes against a faithful body with a remaining byte difference.

Supported synthetic failure: Watcom 10.6 (`b533dd0b...`, `-zq -oaxt -s -5r -fpc`), a named
`#pragma aux f parm [esi] value [edi]` followed by `int f(int x) { return use(x)+1; }`.
Both renamed batch layouts reproduce 0 of 10 copies: the pragma applies to `f`, so copies use the
default registers. Compiling each version in place preserves the convention and reaches `solve()`.
The 70% rule still selects ordinary batches; failing both layouts selects the serial fallback.
The synthetic test also runs on 9.5. Local numeric-array and string-initializer examples reproduced
in both layouts on 10.6; these probes did **not** establish the cause of the reported
`INIT_AFFICHE_ECRAN_OPTIONS` failure. Only that body and the toolchain configuration were read in
the Rayman working tree; no project campaign or scripts were run, and that working tree is not pinned evidence.

Real-unit refind control: exported `lameduke_recon@d597cc2:src/game/sector.c`, Watcom 9.5,
`-4r -s -otexan -oe=3000`, jobs=1, 1,000 versions / 0.3 minutes per arm. `doanimations` found after
180 versions, `setanimation` after 48; **2 of 2 found, 0 of 2 missing-alternative controls confirmed**.
`operateactivators` did not yield a puzzle. These validate the normal batch path, not the serial fallback
on a real function; the fallback has the synthetic search control above.

## Answer in short

1. **What limited the search was which edits it can write, not which it tries first.** New edits solved 120 of 442 past fixes that nobody had
   looked at, the old engine 72, in the same time. With the model of point 3: 148. Perfect ordering over the old edits would have added about 1 in 100.
2. **Waste came next.** Half of each compile was copying headers. That fix needed no idea, only a profile.
3. **A model pays where something has to be written, not where something has to be picked.** A small model that writes the statements of a wrong place closed 28 of 319
   unread cases that the new search had left, the same time of search alone 5. A network that picks among edits closed nothing more.
4. **Hercules' 711 functions with equal code are a data problem, not a search problem and not bookkeeping.** 48 could be accepted with what is proven today.
   The others refer to 1,563 places in the data that nobody has proven yet.
5. **A function that had many rounds is better written again than polished.** With the same 30 tries a reasoning model matched 3 of 11 such functions from the
   earlier body, and 6 or 7 when it never saw that body or had to simplify it first. One fresh draft with no feedback and a minute of search matched 7 to 9 of 16
   ordinary past fixes; the earlier body with the same search 3. Three fresh drafts mostly make the same mistakes, and combining them added nothing.
   On Visual C++ (Blood II) half of the fresh first drafts were exact at once, and the search solved half as many past fixes as on Watcom with a tenth of the versions.
   **That is for functions somebody closed.** On the nine hardest open functions of MDK the same restart closed one, the smallest; on the other eight the stored body stayed nearer.

## The sets

| Set | What | Use |
|---|---|---|
| Seen | 275 past fixes of Rayman (`rayman_recon@f207404`), read by hand | Building and tuning |
| Unread | The other 281 of Rayman, and 161 of MDK (`mdk_recon@7879c0a`) | Once for each decision, never read. Used once now, for the wider edits |
| Open functions | 24 of Lame Duke, about 40 of Rayman | Campaigns only. What is left there gets harder, so never tune on it |
| Drafts of a model | 27 of the seen fixes: 16 by strata, and the 11 whose function had eight or more bodies before. 162 runs, 2,269 scored texts | Kept outside the repositories, as real mistakes with their corrections |

A past fix is the body before a function became exact, searched in today's file. `tools/probes/history.py make` writes them, for MDK with `--any`.

- **They flatter a search:** headers, prototypes and helpers are already right. In Rayman 98 of 556 fixes needed more than the body.
- **They are easier than open functions:** somebody closed each of them.
- 132 of the first 293 MDK cases were renames: the same instructions, another name of a function. They made the new edits look three times as
  good (61 against 9 of 137) until they were taken out. `--any` leaves them out now.

## What would perfect X be worth?

| If this were perfect | Kind of number | Result |
|---|---|---|
| Order, place and combination of today's edits | Approximate oracle: follow the distance to the known source, 550 Rayman fixes | 118 reached. All earlier searches together: 120, of which the oracle misses 9. It adds 7 |
| The same with the wider edits | As above, 275 seen fixes | 84 reached, searches 88, together 103 |
| Compiler context | Measured: the right body in the file and headers of the day before, 556 fixes | Enough in 455. 98 also needed changes around the body. Fixes of the context alone are not in this set |
| Draft quality | Measured on the unread fixes by distance of the draft | Solved: 11 of 24 at a score of 5 to 30, 25 of 73 at 30 to 150, 40 of 181 above |
| Calls, globals and constants right | Measured earlier | 112 of 413 closed against 5 of 138 |
| Choice of the version to go on from | Oracle: 8 s of search from each of 20 guesses of the model, 356 functions | 52 solved by any of them, 38 by the four with the best score, 43 by the eight |
| The draft, written again by a reasoning model that never saw it | Measured, 27 seen fixes, one minute of search from the first try | 14 of 27 from one fresh draft (16 from any of three), 5 from the earlier body |
| One wrong place written right | Oracle: one changed stretch of lines from the known answer, then 24 s of search. 176 seen fixes that no search solves | 31 exact at once, 66 after the search. With two places 93 |

**Limits.** The oracle follows one known source greedily. It shows that this source is not reached by single steps that each come nearer. It does
not show that no source with the same code is reachable: 19 functions that the search solved with the wider edits are out of its reach.

## Decided

### Which edits the search can write
- **Hypothesis.** Most past fixes are missed because no edit writes them. *Support:* 416 of 550 neither solved nor reached by the oracle. Read by hand, the
  places left were small: an `else` too many, two arguments exchanged, another helper, a cast, a statement on the other side of a call.
- **Method.** `search/wild.py` and `search/climb.py`, then the population, against the sweep and the population. 60 s on one core each. Stop if it gains
  less than 10 % on unread cases.
- **Result.**

| | New | Old | Only new | Only old |
|---|---|---|---|---|
| Seen, 275 | 95 | 62 | 37 | 4 |
| Unread, Rayman, 281 | 76 | 55 | 22 | 1 |
| Unread, MDK, 161 | 44 | 17 | 28 | 1 |

- The version in this repository solved 166 of the 556 Rayman cases, the experiment 171, 5 and 10 only by one of them. Runs that end by the clock differ that much.
- **Confidence.** High for Watcom C. Not tested on C++ or Visual C++, nor on open functions at length.
- **Checked by another agent.** MDK's own rerun on its 161 past fixes (`mdk_recon@cb91cbd:research/search_bench2/REPORT.md`, the project reports it): this search 49, MDK's
  `bsearch` 22, 14 both. The 8 that only `bsearch` solved name forms `wild.py` lacks: the loop variable after the loop in place of a constant, a cast of one operand
  of a comparison to `double`, an `int` temporary that widens a product. Its compile needs no header copies at all: it sets `INCLUDE`.
- **Decision.** Adopted. **Again when** a project's misses are read: each new form that closes a past fix belongs into `wild.py`.

### A learned order of single edits
- **Result.** The repairing edit at place 2 instead of 17.5, and not one function more. *Why:* a batch holds 60 versions, so both places are in the first batch, and
  every edit is tried within seconds anyway. It also learns from mistakes that one edit repairs, while the misses have none.
- **Decision.** Kept for the template edits, where it costs nothing. **Again when** the edits of a function take minutes.

### A model that picks combinations, on the GPU
- **Hypothesis.** What each edit did alone tells which pairs to compile. *Expected:* at most the 7 of 550 above.
- **Method.** 900 spoiled functions of Rayman with 1 to 4 planted edits, 266,000 compiled pairs, files held out. Place of the exact pair among about 500.

| Order | Median place | In the first 10 | Better than both alone, share found in the first 60 |
|---|---|---|---|
| By chance | 81 | 12 % | 22 % |
| The sweep's rule | 9 | 56 % | 48 % |
| Sum of the two effects | 1 | 86 % | 46 % |
| Sum over single instructions | 1 | 90 % | 48 % |
| Boosted trees, 38 features | 1 | 93 % | 69 % |
| Transformer, 3.1 M parameters, with features (2 seeds) | 1 | 92 to 94 % | 54 to 55 % |
| The same without features | 1 | 89 to 90 % | 54 to 56 % |

- In 404 of 499 pairs each part already helps alone, in 80 one does, in 15 none. Planted edits interact little, so real ones may differ.
- Cost is no obstacle: 4 ms for a function and 4 µs for a pair on an RTX 4090.
- **Decision.** Not built in. **Again when** an oracle with the edits of that day reaches clearly more than the search.

### Time of one compile
- **Method.** Profile of two searches, then 14 units. **Result.** An empty file 118 ms, with the headers copied once 14 ms; a batch of 60 versions 239 and 87 ms.
  Other work ran at the same time, so the ratio is rough. **Decision.** Adopted. The compiler itself is now the larger part.

### Hercules: the 711 functions whose code is equal
- **Question.** How many can be accepted by passing on what accepted functions have already proven? Read from `hercules_recon@8976151:recovery.json`, nothing was run.
- **Result.** 14 refer to nothing and 17 only to accepted functions. With data places that an accepted function already refers to: 48 in all, 4,618 bytes.
  36 wait only for other open functions. The other 627 need 1,563 data places, 987 of them used by one function. The 100 most used would free 42 more functions, the 400 most used 101.
- **Limits.** `link_symbols` of the ledger is taken as the list of references, and a place counts as proven when an accepted function names it. The project's rules ask more:
  the whole object, its size, and for zeroed data its owner.
- **Decision.** Not the quick gain it was taken for in [the adoption plan](adoption-blood2-hercules.md). The 48 are worth an hour. The rest is the recovery of the data layout,
  one structure or table at a time, and each of them pays for few functions.

### Hercules: which open functions need only another context
- **Question.** How many of the 169 functions of the right size but with different code are right already, and differ only because the unit declares another number of names?
- **Result.** 13 functions, 5,760 bytes, measured result: `extern int` filler of 0 to 511 names in front of each of the 62 units of `hercules_recon@8976151`. 94 functions never move, 62 move and stay different.
  All references of the 13 agree with the addresses that equal functions give. In 9 of 10 units a count exists that closes a function and loses none (12 functions); `handlers_121c0.c` becomes equal as a whole.
  Shuffling local declarations on top closed none of 107. The length of the source path changes nothing on RTM (2,579 functions, 11 lengths), unlike what Byte Tactics reports for SP3.
- **Control.** The same checker calls all 2,344 accepted or equal functions of the ledger equal and all 235 others different.
- **Library callees.** 68 references of the 711 equal functions go to code without a row that the RTM `libcmt`, `nafxcw` or `ctl3d32s` contains; all 68 have that member's bytes at the address, 61 nowhere else in the image. At the address of another library function 0 of 68 compare equal.
- **Decision.** Run the scan before any body search. Search bodies of the 94, look for headers for the 13.

### What the public projects that finished quickly did
Read 2026-12-21: documents, not code, and the numbers are theirs. Creation dates in the catalog are dates of publication, so they do not measure the work.
- **Easy target.** Final Fantasy VII is `/Od`; Destruction Derby 64 (20 hours, no person) is GCC 2.7.2, where m2c drafts are compiled and compared with no model at all. There is no such drafter for optimised x86.
- **Not what it seems.** Rising Kingdoms is byte-identical with 89.7 % of the code as naked assembly. Third Strike added 44 rules to a rebuilt compiler: with the original one 1,883 of 10,066 functions are exact.
- **Hard target, really finished.** [Infernal Machine](https://github.com/andrewspode/infernal-machine-decomp-public/tree/ef9054f2d01ae6e2a3ee036e40c6588d17d3c8ed) (VC5 SP3, a little over a month) had an earlier decompilation, a debug build of the same source, and breakpoints in C2 for each kind of residue. It fits the declaration count with labelled filler: 128 functions depend on it.
  [Byte Tactics](https://github.com/HectorBailey/byte-tactics/tree/fc62db2b927c3f2d8b380712377e1236617c0b8e) (VC5 SP3, 3,267 functions) prints the allocator's own priorities for a function and names functions by address, so that proof of references is a separate, later link.
- **Cost.** [SimCity 4](https://github.com/ploppable-llama/SimCity4-Decomp/tree/03bce21c547460d2240eff43d527f9260be133e4) (VC7.1) reports 90 to 100 tokens for each matched byte, 99 % matched below 64 bytes and 5 % above 4 KB. It measures each lane, stops a function after 6 variants without progress and a lane after two weak workers.
- **Decision.** What we lack is not a tool but the order: context scan, then the compiler's own numbers, then a body search, with a stop rule for each. Proof of references runs beside it and does not hold up the code.

### A small model that writes the statements of a wrong place
- **Hypothesis.** What the search lacks is the right text at one place, and a model can write it from the original's instructions there. *Support:* the oracle above, 66 of 176.
  *Simplest rival:* take the answers of the most similar training places (inverse frequency of instruction names, operands and pairs) and apply the same change of tokens.
- **Method.** `tools/learn`. A place is the smallest run of statements that holds the lines of a stretch of differing instructions. 26,396 examples from 1,731 accepted functions of
  Rayman and MDK: 26,256 broken by one to four edits, 140 from real drafts, which count three times. No function of a benchmark is among them. Qwen2.5-Coder-1.5B, all weights, two
  epochs, 43 minutes on an RTX 4090. Then 64 guesses for up to 18 places of each function, compiled, and a climb of 40 s from the best four. Stop if it closes no more than the rival.
- **Result,** on cases that the new search had not solved, at equal processor time:

| Set | Functions | Model and climb | Of these a guess alone | Climb alone | Rival and climb |
|---|---|---|---|---|---|
| Seen, held out of the training | 58 | 7 | 2 | 0 | 1 |
| Unread, Rayman | 203 | 17 | 10 | 3 | 2 |
| Unread, MDK | 116 | 11 | 3 | 2 | not run |

- **What it has learned.** Share of places where the right text is among 16 guesses, on functions it has not seen:

| Mistakes | Right instructions | None | Those of another function |
|---|---|---|---|
| Made by our edits, 300 | 59 % | 50 % | 48 % |
| Real drafts, 60 | 20 % | 8 % | 10 % |
| Made, Lame Duke with Watcom 9.5b, 400 | 57 % | | |

  So it reads the instructions, and on real mistakes they more than double its hits. Most of what it does on made mistakes is recognising our own damage without the compiler. It is no
  lookup table: the rival closed 3 where it closed 24. Another Watcom release and project cost nothing on made mistakes; real ones were not tested there.
- **Cost.** About 10,500 tokens or 150 guesses a second, 3.4 s of GPU for a function, then 40 s of one core. No reasoning tokens.
- **Limits.** 60 real places are few. Only Watcom C. A guess can match with a statement that is not what the original says: the source review decides, as for every match of
  a search. It was run once, behind the search, not inside it, and one round only. Weights and examples stay on the machine that made them.
- **Decision.** Worth building on. Not in `matchkit` yet: it needs a GPU, a Linux environment and a second project that uses it. **Next,** in this order: real mistakes in the
  training (the drafts of every benchmark case whose function is not tested, and drafts that models write for accepted functions), then several rounds, then Visual C++.
  **Stop when** more real examples do not move the 20 %.

### A value model: which version to go on from
- **Hypothesis.** The score says how far the code is from the original, not how far the source is from the answer, so a learned estimate of what a version will lead to
  would pick better starts than the score. *The decision that exists today:* which of the model's guesses get the search (`places.py take`).
- **How misleading is the score?** `tools/probes/history.py path`: the stretches of lines that a fix changed are its places, and every set of right ones is compiled. 427 fixes of
  Rayman with at most 9 places:

| Way from the draft to the answer | Fixes |
|---|---|
| One place | 117 |
| The score never rises, one place at a time | 161 |
| Two at a time | 101 |
| Three at a time | 21 |
| Has to get worse | 27 |

  One right place alone makes the score better in 476 cases, leaves it in 153, makes it worse in 237 and does not compile in 469. Two versions of a fix with another number of places
  left are ordered wrongly by the score in 15 % of the pairs (median), in 32 % or more for a quarter of the fixes. But of 80 seen fixes with a way that never rises, the search solved
  31: it cannot write the places, wherever the score points.
- **What would a perfect choice be worth?** `places.py take --candidates 20 --every`: the search runs 8 s from each of 20 guesses with different code, the 10 best by score and 10 drawn
  from the rest. Functions solved when the k best get the search:

| Chosen by | Rayman, 249 functions: k = 1, 2, 4, 8 | MDK, 107, not looked at before: k = 1, 2, 4, 8 |
|---|---|---|
| Score | 19, 22, 27, 31 | 8, 8, 11, 12 |
| How often the model guessed it | 6, 15, 19, 29 | |
| Calls, globals and constants that differ, then score | 21, 23, 29, 36 | 7, 7, 10, 11 |
| Logistic regression, 17 features | 16, 23, 26, 29 (functions held out) | 8, 9, 11, 12 (trained on Rayman) |
| Boosted trees, ranking | 14, 17, 23, 29 | 8, 8, 8, 11 |
| Any of the 20 | 39 | 13 |

  A guess at the first place by score leads to a match in 7.6 % of the functions, one below the tenth place in 0.9 %. In 28 % of the pairs of one function the guess that leads to a
  match has the worse score (Rayman), in 16 % on MDK.
- **Result.** The choice matters on Rayman (39 against 27 with four starts) and hardly on MDK (13 against 11). No rule and no learned order beats the score on functions it has not
  seen: the rule that won on Rayman lost on MDK, and 88 guesses that lead to a match in 39 functions are too few to learn from. Starting from more guesses gets what a perfect choice
  would get, for seconds of processor time: 8 starts instead of 4 gave 31 against 27 and 12 against 11.
- **Limits.** One seed and 8 s for each start, so "does not lead to a match" means within that. Guesses of one model in one round, behind a search that had already failed.
  Versions inside a climb or a population were not compared this way; the first table says a tenth of the fixes would need it.
- **Decision.** No value model now. The score stays the selector, and when processor time is free the search starts from more candidates. **Again when** candidates are expensive
  to follow up, such as several drafts of a reasoning model for one function, or when thousands of continuations with their outcome exist: then train on those, with whole
  projects held out.

### Start over or go on: a reasoning model with and without the earlier body

**Hypothesis.** Work on a function piles up in its draft, and a model that sees the draft stays near it. A draft written again from the original code would be the
better start, and several such drafts would hold alternatives that a search could combine. **Abandon if** the earlier body is as good a start at the same number of tries.

**Method.** `tools/probes/drafts.py`. 27 past fixes of the seen set: 16 "ordinary" ones by strata (12 Rayman, 4 MDK; 3 that the search solves; one short and one long of
each way from draft to answer), and all 11 others whose function had eight or more different bodies in git before it matched. For each function six runs of GPT-6.3-astra at high
effort, each alone in a folder with the tree minus that body, the original instructions and a tool that compares a body and counts: 30 scored tries.

| Arm | Starts from |
|---|---|
| A | The earlier body: go on from it |
| B | The earlier body: first rewrite it as the simplest natural C, then go on |
| C1, C2, C3 | No draft, only the original code. Three runs that know nothing of each other |
| F | No draft, and the three matched functions whose code is most like it, with their instructions |

No run saw the answer. All 162 sessions were read for paths outside the run's folder and tree: none. Exact means every byte and reference. "Search" is 60 s of the
permuter of this repository on one core, one seed.

| | Ordinary, 16 | | | | Many rounds, 11 | | | |
|---|---|---|---|---|---|---|---|---|
| Start | First try exact | First try, then search | Worker, 30 tries | Then search from its best | First try exact | First try, then search | Worker, 30 tries | Then search from its best |
| Earlier body, no model | | 3 | | | | 2 | | |
| A | | | 14 | 15 | | | 3 | 6 |
| B | 4 | 6 | 11 | 11 | 0 | 1 | 6 | 7 |
| C1 | 5 | 9 | 14 | 15 | 2 | 5 | 7 | 8 |
| C2 | 5 | 7 | 14 | 15 | 2 | 5 | 6 | 7 |
| C3 | 5 | 9 | 13 | 14 | 1 | 4 | 6 | 9 |
| F | 5 | 8 | 13 | 13 | 1 | 4 | 7 | 8 |
| Any of C1 to C3 | 5 | 10 | 14 | 15 | 2 | 6 | 8 | 9 |

Left by everything: `display_text_sin` and `do_flocons` (only stack places differ, the second by one) and `AFFICHE_ECRAN_SAVE`.

**What it says.**

- **An ordinary past fix is easy for this model from any start**: 11 to 14 of 16, at a median of 3 tries. Past fixes are a benchmark for the search, not for a reasoning model.
- **With many rounds behind a function the earlier body is the worse start, although it is nearer.** Its code has 86 % of the original's instructions right, a fresh
  first try 80 %, and only 6 of 33 fresh first tries score below it. Yet A ends at 25, 24, 5 and 27 on four functions that others match. All five arms without the body, or told
  to simplify it, match twice as many as A.
- **It is not visible clutter.** Earlier bodies and answers have the same length, casts and `goto`s (699 and 690 words, 2.0 and 1.8 casts). What B changes is that
  the model lets go of the structure. It pays with mistakes: calls, fields or constants differ in 11 of 27 simplified first tries, in 3 of 80 fresh ones, in 5 of 27 earlier bodies.
- **The first draft and the search do most of it without a loop.** One fresh draft costs 75 to 190 thousand tokens (15 to 28 thousand not cached) and half a minute to
  a minute. With one minute of search that is 9, 7, 9 of 16 and 5, 5, 4 of 11. A whole run costs three times the tokens for an ordinary fix and about ten times with many rounds.
- **The search finishes what a worker leaves**: 4 of 17 unfinished runs of the ordinary set and 10 of 31 with many rounds, among them two functions that none of six
  workers matched. `rayMayLandOnAnObject` (231 lines, 12 bodies before): the search matched it from the first fresh try, while the worker that wrote that try ended its 30 tries at 43,
  the score of the earlier body.
- **Similar matched functions in front of the model (F) changed nothing** that 16 and 11 functions can show. The tree with all its other functions was readable in every arm.

**Do independent drafts differ?** Little. Three fresh first tries have exactly the same instructions right in 9 of 15 and 3 of 11 functions, and 60 % of the
instructions that any of them has wrong all three have wrong. Against the earlier body they do add: of the instructions it has wrong, they have 70 % right in the ordinary set
and 43 % with many rounds. For the five functions that no worker matched, the best texts of six workers share the rest: 21 of 309, 16 of 232, 8 of 393 and 3 of 229 instructions
are wrong in all six, and in the fifth only stack places.

**Combining drafts.** Each stretch of lines in which another draft differs, and each pair, is put into a draft with the locals renamed, the batch compiled, the best kept,
until nothing lowers the score. Hundreds to a few thousand candidates and seconds for a function; half of them compile between fresh drafts, one in seven with the earlier body.

| Combined | Functions without an exact text among them | Lower score | Exact | Exact after the search | The search from each of them alone |
|---|---|---|---|---|---|
| Three fresh first tries, ordinary | 11 | 3 | 0 | 3 | 5 |
| Three fresh first tries, many rounds | 9 | 5 | 0 | 4 | 4 |
| Earlier body and three fresh, ordinary | 11 | 6 | 3 | 3 | 5 |
| Earlier body and three fresh, many rounds | 9 | 4 | 0 | 2 | 4 |
| Best texts of six workers, no worker matched | 5 | 2 | 0 | 2 | 2 |

Nothing matched after combining that the search did not match from one of the drafts alone.

**Cost.** 155 million tokens, 6.0 million of them not cached and 0.7 million written, under half an hour of wall time for 162 runs, 6 points of the weekly limit of the
account as Codex reports it. Median run: 1.0 minute and about 250 thousand tokens for an ordinary fix, 4.7 minutes and 0.9 to 1.8 million with many rounds.

**Limits.** One model at one effort, 27 functions, 23 of them Rayman, both compilers Watcom. Every case was closed once from that very body, which favours A; "many rounds"
picks functions on which polishing had gone badly, which favours the others, and is the situation the result is for. Header and context are today's. Arms differ by one or
two functions from run to run (C1 to C3), so only the gaps of three and more count: 3 against 6 to 7, and 3 against 7 to 9. Rayman's tree carries addresses of a console build,
so its text may be public; asked without any input, the model said it recalls none of ten of these functions, and MDK's four behaved alike. The searches ran once.

**On open functions it did not hold** (`mdk_recon@cb91cbd:research/blind/REPORT.md`, the project reports it; same model and effort, 30 tries, a fresh and a simplify arm, then
MDK's search from each first and best text). Nine open functions that had survived many rounds: one closed, the smallest (92 bytes, exact at try 9, no search needed,
after weeks 2 bytes short). On the other eight both arms ended 1.5 to 20 times further from the original than the stored body, and where a fresh draft differed in the
regions the stored body has wrong, it was wrong there too. The stored bodies there are the best of hundreds of searched versions, not the body of the commit before a fix,
and what is open is frame size, a static buffer, helpers: nothing a writer sees in the instructions. So a restart is one bounded try (2 to 25 minutes of a worker there), worth making once,
not a way through the residue. MDK's version of the kit also removes macros that only the emptied body used, which an earlier
draft had written: `drafts.py` does not, and should before it is used on a tree where drafts left such macros.

**Decided.**

- For a function that has had several rounds: do not show the model the draft, or tell it to simplify first. Run the search from its first try before it iterates,
  and from its best text when it stops. In the skill as an experimental rule.
- No merger of drafts. Use several drafts as several starts when the processor is free.
- The small model's training: real first tries with their corrections, which this kit writes at one draft's price, not templates from several drafts and not variety.
  What remains after a fresh draft is registers and stack places with the program right.

**Look again when** another model or prompt writes drafts that differ from these (variety by design, not by a second sample), and on Visual C++.

### Visual C++ 5 and C++: the same two measurements on Blood II

**Why.** Everything above is Watcom C. Blood II and Hercules are Visual C++ 5, where one version costs a whole file and a compile with real headers.
**Abandon the search there if** it solves under a tenth of past fixes; **keep the restart finding for Watcom only if** fresh drafts do clearly worse here.

**Past fixes.** `blood2_recon@3db9e41`, 114 units, all C++. 435 accepted functions of `Client.exe` (`/O2`) and `Server.dll` (`/O1`) have an earlier body in git; 190 of those
compile in today's file to other code. Targets come from the images, not from a compiled answer.

| | Blood II, Visual C++ 5 | Watcom 10.6 and 11.0 |
|---|---|---|
| Solved in 60 s on one core | 27 of 190, 5 of them equal with a reference the project has no name for | 166 of 556 (Rayman) |
| Versions tried in that minute, median of the unsolved | 774 | 8,092 (Rayman) |
| Draft 30 to 150 away | 13 of 49 | 25 of 73 (the unread fixes) |
| Draft under 30 away | 1 of 18 | 11 of 24 (the unread fixes) |
| Four minutes on 40 that one minute left | 1 more | half a minute is enough |

The parser read 84 % of the 1,787 bodies when this started: no `A::b`, `new`, `delete`, C++ casts, or a declaration in `for (`. It reads 99.5 % now. Seven cases
were not searched because their body still does not parse (a template type as a local, `::operator new`, `__asm`).

**Starts.** Twelve of the 190 by strata, 30 scored tries, the kit of `drafts.py` with Blood II's own adapter (not in this repository). No session read outside its folder.

| Start | First try exact | First try, then 60 s of search | Worker, 30 tries | Median tries of the exact | Tokens to the first try, whole run (median) |
|---|---|---|---|---|---|
| Earlier body, no model | | 2 | | | |
| GPT-6.3-astra high, from the earlier body | | | 12 | 3.5 | 15 k, 193 k |
| GPT-6.3-astra high, no draft (two runs) | 7, 6 | 8, 7 | 11, 11 | 1 | 88 k and 73 k, 250 k and 194 k |
| GPT-6.2-sol medium, no draft | 4 | | 11 | 2 | 109 k, 365 k |
| GPT-6-luna high, no draft | 3 | | 5 | 1 | 129 k, 346 k |

**What it says.**

- **The restart finding carries over, more strongly.** Half of the fresh first tries are exact with no feedback at all. Past fixes here are as easy for the model as on Watcom.
- **The search matters less here.** It solves half as many past fixes with a tenth of the versions, and after a fresh first try it adds one function in twelve. More time does not
  repair that. Small leftovers (under 30) are where it loses most: on Visual C++ the order of declarations moves nothing, and that was most of what closed them on Watcom.
- **The strongest model was the cheapest per match.** It used the fewest tokens for a whole run and matched most. Luna stopped after one to four tries on seven functions
  and matched five; Sol matched eleven with half again as many tokens. This counts tokens; what each model costs against a limit is not in it.
- **An existing first draft is still worth going on from** when a function had one body before: 12 of 12 at 3.5 tries, the cheapest row. Nine of these twelve had one.

**Limits.** Twelve functions, one project, one seed. In five of them a third or more of the answer's lines also stand in a neighbour of the same file; that is what a real unit looks like, but it is not
a function without relatives. The engine has public descendants, so recall cannot be excluded. Acceptance in Blood II also needs the other image and every neighbour; this counted the
function alone.

**What is open in Blood II** (its status file of 2026-12-17): 23 functions with a draft and a known place, the survivors of 3,682 rewrites; about 140 of `Client.exe` and `Server.dll`
that nobody has written; 264 of the software renderer, which is Intel C and outside every tool here.

**Decided.**

- On Visual C++ the order is: one draft by the strongest model without the old body, one scored try; a minute of search; then the same session goes on. Polish an existing first draft instead where there is one.
- Do not buy search time on Visual C++. What would help is cheaper versions, and edits that are about weights and sizes of locals instead of their order.
- The kit and the benchmark for Visual C++ need a project adapter (compiler, bindings, image). They stay with the project until a second one needs them.

### A general local model that rewrites the whole function
- **Method.** Qwen2.5-Coder-7B-Instruct, untrained, 48 rewrites for each of 187 seen cases that the first version of the wider edits had left, from the draft and the difference of the listings.
- **Result.** 3 exact, 14 after a climb of 40 s, 6 of them that no search had. 20 % of the answers compile, 1.8 % are nearer than the draft. 2,000 tokens a second.
- **Decision.** Superseded by the entry above, which is five times as fast and was trained in 43 minutes.

## Not built, and why

- **Recording of every version of a search for training.** The ranking that it would feed does not limit anything now. The examples above are written by `places.py` from accepted functions instead.
- **Regions of large functions, prototypes and parameter types, return tails shared with a later function.** Still open from the last round. Lame Duke's open functions need the first.

## Open functions

Lame Duke, 24 open, with the search of this commit: 4 minutes on 8 cores each, from the body in the source and from the body that a model wrote in one round of reasoning before
(nine workers, about 20 minutes each, no exact match). None closed. Nearest: `displayhighscores` and `lotsofglass` at 4.5, `update_menu_cursor` at 16.5, `strget` at 20.5, `dobonus` at 69.
The model's bodies were the better start in 12 of 18 functions where both ran, the worse one in 2. Five functions are refused: their file has a reference of a kind the reader does not know (`ptr16:32`).
What is left there is the order of stack places and large functions with helpers expanded in each other, which neither the wider edits nor the model address.

## Where the next 100 hours should go

| | What | Why | It would change if |
|---|---|---|---|
| Go on | Read the misses of each project and add the edit that was missing | 120 against 72, twice now the only thing that raised solves | Two rounds in a row add under 5 % on unread cases |
| Start | Functions never drafted or drafted once (Blood II has about 140 unwritten in its two engine images): one draft by the strongest model, one try, a minute of search, then go on | 14 of 27 past fixes on Watcom and 8 of 12 on Visual C++ from one draft and a minute of search | The unwritten ones lack declarations and a unit, so the draft is not what limits them |
| Once each | The same restart on functions that survived many rounds (Lame Duke's 24) | 1 of 9 on MDK's hardest, 2 to 25 minutes of a worker each | |
| Go on | The three forms MDK's search has and `wild.py` lacks | 8 of 161 past fixes that only MDK's search solved | |
| Start | First tries of a reasoning model on accepted functions as real mistakes for the small model: `drafts.py make --arms C1 --tries 1`, about 120 thousand tokens each | 20 % against 59 % is the gap between real and made mistakes, and 2,269 scored texts exist from 27 functions already | The 20 % does not move with five times the real examples |
| Start | The model inside the climb, several rounds, and the same for Visual C++ with Blood II's accepted functions | One round behind the search already gave 28 of 319 | Blood II's accepted functions give too few examples that compile alone |
| Start | Compile source of that time with each compiler to get examples before a game has matches | The model lost nothing between Watcom 9.5b and 10.6 on made mistakes | Real mistakes do not transfer |
| Simplify | The sweep stage, the learned order and the pair stage of `sweep.py` | The climb replaced them for one function; they still run for several functions at once | The climb loses on helpers with their callers |
| Postpone | Networks that rank, pick or estimate the value of a version, recording of searches, larger models | Perfect picking of edits adds about 1 in 100, and the score picks starts as well as anything learned; the gap is in the data, not in the size | Edits of a function take minutes, or an oracle reaches clearly more than the search |
| Postpone | Hercules' 711 | 48 are free. The rest is the data layout | The project wants its data recovered anyway |
| Stop | Tuning populations, more seeds, longer runs on the same open functions | Everything a climb solves it solves in half a minute | |

## Questions about what the model learns

| Question | What we know | What would settle it |
|---|---|---|
| Does it know the compiler or our damage? | Both. Instructions add 9 points on made mistakes and 12 on real ones | Train without instructions and compare on real places |
| Does it combine edits it never saw together? | Not tested | Leave pairs of kinds out of the training and test on them |
| More data or more kinds of data? | 1,731 functions give 26,396 examples that resemble each other | Half the functions with twice the examples each, against the opposite |
| Would learning source to instructions help? | Not tested. The compiler already answers that question exactly in 1.4 ms | Only if guesses could be scored without compiling, and compiling is not what limits us |
| Is it worth making drafts differ on purpose? | Samples of one model with one prompt share 60 % of their wrong instructions | Drafts of a second model or of prompts that ask for another structure, measured by the instructions that only one of them has right |
| What should every search keep from now on? | Nothing yet | Decide when a model inside the climb needs the versions that did not help |
