# What to invest in next: the research record

One entry for each question about the search and about learned models. An entry is rewritten when a better measurement exists. How the
engine works is in [evolutionary-matching.md](evolutionary-matching.md). Written 2026-12-17.

**Before building something, estimate its gain with an oracle or a small controlled experiment.** Write down when to stop before the start.
Say which kind of number it is: an upper bound, an approximate oracle, or a measured result.

## Answer in short

1. **What limited the search was which edits it can write, not which it tries first.** New edits solved 120 of 442 past fixes that nobody had
   looked at, the old engine 72, in the same time. With the model of point 3: 148. Perfect ordering over the old edits would have added about 1 in 100.
2. **Waste came next.** Half of each compile was copying headers. That fix needed no idea, only a profile.
3. **A model pays where something has to be written, not where something has to be picked.** A small model that writes the statements of a wrong place closed 28 of 319
   unread cases that the new search had left, the same time of search alone 5. A network that picks among edits closed nothing more.
4. **Hercules' 711 functions with equal code are a data problem, not a search problem and not bookkeeping.** 48 could be accepted with what is proven today.
   The others refer to 1,563 places in the data that nobody has proven yet.

## The sets

| Set | What | Use |
|---|---|---|
| Seen | 275 past fixes of Rayman (`rayman_recon@f207404`), read by hand | Building and tuning |
| Unread | The other 281 of Rayman, and 161 of MDK (`mdk_recon@7879c0a`) | Once for each decision, never read. Used once now, for the wider edits |
| Open functions | 24 of Lame Duke, about 40 of Rayman | Campaigns only. What is left there gets harder, so never tune on it |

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
| Start | Real mistakes for the model: benchmark drafts, and drafts that a model writes for accepted functions without seeing the answer | 20 % against 59 % is the gap between real and made mistakes | The 20 % does not move with five times the real examples |
| Start | The model inside the climb, several rounds, and the same for Visual C++ with Blood II's accepted functions | One round behind the search already gave 28 of 319 | Blood II's accepted functions give too few examples that compile alone |
| Start | Compile source of that time with each compiler to get examples before a game has matches | The model lost nothing between Watcom 9.5b and 10.6 on made mistakes | Real mistakes do not transfer |
| Simplify | The sweep stage, the learned order and the pair stage of `sweep.py` | The climb replaced them for one function; they still run for several functions at once | The climb loses on helpers with their callers |
| Postpone | Networks that rank or pick, recording of searches, larger models | Perfect picking adds about 1 in 100; the gap is in the data, not in the size | Edits of a function take minutes, or an oracle reaches clearly more than the search |
| Postpone | Hercules' 711 | 48 are free. The rest is the data layout | The project wants its data recovered anyway |
| Stop | Tuning populations, more seeds, longer runs on the same open functions | Everything a climb solves it solves in half a minute | |

**Not measured, and it should be before more is built:** a fresh draft against work on an old one, at equal tokens. The model's bodies were the better start in Lame Duke, and
`setBossReachingSpeeds` in Rayman closed in 16 s from a plain rewrite after long work on the old body. A fair test takes accepted functions, lets a model that never saw them write one
draft with and one without three similar accepted functions in front of it, and counts what the search then closes. It costs reasoning tokens, so it waits for a decision.

## Questions about what the model learns

| Question | What we know | What would settle it |
|---|---|---|
| Does it know the compiler or our damage? | Both. Instructions add 9 points on made mistakes and 12 on real ones | Train without instructions and compare on real places |
| Does it combine edits it never saw together? | Not tested | Leave pairs of kinds out of the training and test on them |
| More data or more kinds of data? | 1,731 functions give 26,396 examples that resemble each other | Half the functions with twice the examples each, against the opposite |
| Would learning source to instructions help? | Not tested. The compiler already answers that question exactly in 1.4 ms | Only if guesses could be scored without compiling, and compiling is not what limits us |
| What should every search keep from now on? | Nothing yet | Decide when a model inside the climb needs the versions that did not help |
