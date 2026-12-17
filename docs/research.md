# What to invest in next: the research record

One entry for each question about the search and about learned models. An entry is rewritten when a better measurement exists. How the
engine works is in [evolutionary-matching.md](evolutionary-matching.md). Written 2026-12-17.

**Before building something, estimate its gain with an oracle or a small controlled experiment.** Write down when to stop before the start.
Say which kind of number it is: an upper bound, an approximate oracle, or a measured result.

## Answer in short

1. **What limited the search was which edits it can write, not which it tries first.** New edits solved 120 of 442 past fixes that nobody had
   looked at, the old engine 72, in the same time. Perfect ordering over the old edits would have added about 1 in 100.
2. **Waste came next.** Half of each compile was copying headers. That fix needed no idea, only a profile.
3. **Models are worth trying where something has to be written, not where something has to be picked.** See the last entries.
4. **The largest open stock of matches is not a search problem.** 711 functions of Hercules have equal code and wait for a proof of what they refer to.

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

## Running

- A small model, trained on accepted functions, that writes the lines of a wrong place from the original's instructions. To be compared with a lookup of the most
  similar training cases and with the climb alone, at equal processor time. Stop if it closes no more than the lookup.
