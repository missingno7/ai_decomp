# Cross-project benchmark

A proposal for testing matching tools on solved problems, so that a change can be judged before a campaign
depends on it. Nothing here has been built yet. It reuses Lame Duke's sealed design, MDK's bookkeeping and
Rayman's self-test (`registry.py find --family benchmark`, `registry.py show search-self-test`).

## Three questions, three suites

| Suite | Question | Cases | Runs in |
|---|---|---|---|
| **Readers** | Do format readers and verifiers reject what is wrong? | Small synthetic files with one defect each | seconds, every change |
| **Search** | Does the engine find an answer that exists, and stay silent when none does? | Solved functions with the source before the solution | minutes to hours, per engine change |
| **Method** | Does a model with these tools solve more per dollar? | Held-back functions | days, before a campaign |

Do not mix them. A faster engine says nothing about whether models write good templates.

## Search cases

Take each case from a project's history: the source at the parent of the solving commit, the solving commit as
answer, and the unit, flags and image at that revision.

| Kind | Share | Purpose | Examples available |
|---|---|---|---|
| Real body edit | about half | The realistic case | Hercules 17, Blood II 14 and 93 in `vc5_history_cases.json` |
| Planted change, separate | a fifth | Speed, cheap to make | MDK `planted.py` |
| Planted changes that only work together | a tenth | Local optima | Lame Duke |
| **Answer outside the body** | a fifth | Must stay unsolved and be reported as such | Hercules 9 context fixes, Blood II 4 header fixes |
| Answer removed from the template | some | Must stay unsolved | Any planted case |

Start with 20 VC5 and 20 Watcom cases. Split them by translation unit into 60 % for tuning and 40 % held
back, so that neighbours do not appear on both sides. The harness holds no game data: a case is a list of
commits, paths and hashes, and the files come from the local repositories.

**Leakage.** A model must not see the solving commit, later revisions, or knowledge entries written from the
solution. Give it an extracted folder, not the repository. Retire a held-back case once it has been used to choose
between designs.

## What to record

One JSON line per run:

| Field | Note |
|---|---|
| case, suite revision, tool hashes, compiler hash, seed | Without these a run cannot be repeated |
| solved | The project's strict gate on the real file. Nothing else counts |
| false hit | Exact in the batch, not in the real file |
| peers lost | By name |
| versions, distinct outputs, compiles | Versions alone flatter a search that repeats itself |
| seconds, machine load | One machine, no other campaign |
| input, cached and output tokens per model | Raw counts. Prices are applied later |
| source review | supported, plausible, steered or needs review, by someone who does not know the arm |
| verdict and expected verdict | For the cases without an answer |

Report **solved per compile budget**, **solved per dollar** and **share of exact results that survive the source
review**. Never report a mean similarity score as a result.

## Fair comparison

- Same cases, revision and budget for each arm. For engines the budget is compiles, for methods dollars.
- At least three seeds. Compare by function, not by run: two seeds of one function are not two functions.
- Use a sign test on functions solved by only one arm. Correct for the number of comparisons.
- Always include two simple arms: one compile per candidate with random edits, and one unaided model pass.
- A refusal, crash or timeout is a result of its own, not an unsolved case.
- State the result before looking at the held-back set: what would make you keep the change.

With 20 held-back cases only large differences can be shown: six wins to none gives p = .03, five to none .06.
If the question needs more precision than that, add cases first.

## Controls for the benchmark itself

1. Every answer passes the strict gate today, and every starting source does not.
2. A crippled engine, for example without crossover or with a wrong score, must do worse.
3. Cases without an answer stay unsolved. One false solution invalidates the run.
4. Two runs with the same seed agree.

## Use as a regression test

Keep the reader suite and five small search cases as the quick check of any shared module. Run the full tuning
set before a release. Run the held-back set only to decide, and write down each use.
