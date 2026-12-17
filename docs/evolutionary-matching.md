# Reasoning-guided evolutionary matching

What the search can do, what it cannot, and how a shared version should work. Written 2026-12-16 from the
MDK and Rayman engines, eight other search attempts in our repositories, and published work. How to *use* a
search is in the skill: `references/template-search.md`.

**Short answer.** A model that understands the function should write the space of plausible sources. A fast,
compiler-driven search should explore it. When the search stalls, a report of what no version ever produced
should go back to the model. This division is supported by our own data. The shape of the population matters
much less than the quality of the template, the speed of a compile and the honesty of the score.

## What the evidence supports

| Claim | Evidence | Strength |
|---|---|---|
| If the template contains the answer, the search finds it in about 1,000 to 4,000 versions | MDK, 22 held-out functions, 42 of 44 runs solved (recomputed) | Good, for solved Watcom functions |
| If it does not close within about 50,000 versions, an alternative is missing | MDK's reading of the same runs | Reasonable rule of thumb |
| Crossover helps in templates | 25 of 27 with, 19 without. Holds after correction for eight comparisons | Good |
| Small grids beat large ones | 4x4 was faster than 12x8 on 18 of 19 functions that differed | Good for speed |
| A 4x4 grid beats one hill-climbing cell | 25 against 21 solved, one seed | Weak |
| Graded scores beat counting instructions | 27 cases, fails the same correction | Weak |
| A grid beats a pool for single edits | 10 against 12 of 60, results not committed | No difference seen |
| Fitness from inside the compiler beats emitted code | Lame Duke: 15/15/15/12/14 solved | Refuted there |
| Computing a decision beats searching for it | Watcom stack homes: 44 of 52 orders computed exactly, median 8 s | Good, per compiler release |
| Volume without reasoning closes hard functions | Blood II 3,682 rewrites, Lame Duke 71,500 compiles: 0 strict | Refuted at those settings |

The planted benchmarks behind these rows have a known bias. Every answer is reachable, and each wrong
choice is visible alone. They measure how fast an engine finds an answer, not whether open functions close.

## Established, adapted and possibly new

**Byte-exact decompilation by evolution is not new.** Schulte and others published it in 2018 ("Evolving
Exact Decompilation"): a population of 1,024 sources, scored against the original bytes, with lexicase selection
over instructions. About half of 19 small programs ended byte-equivalent.

| Part | Origin |
|---|---|
| Population on a torus with local mating | Cellular genetic algorithms. Dorronsoro and others (2004) compared grid shapes |
| Lexicase selection over instructions | Schulte and others, for this same problem |
| Hand-marked alternatives | `PERM_` macros of decomp-permuter |
| Models proposing program changes inside an evolutionary loop | FunSearch, AlphaEvolve and successors |
| Template written by a model, with named and dependent choices and free declaration blocks | Ours. I found no published counterpart, after a limited search |
| Hundreds of candidates per run of a historical compiler, with proof that batching is neutral | Ours |
| Computed declaration order for wanted stack homes | Ours |
| Stall report: original instructions that no version ever produced | Ours |

Published results also argue against tuning the machinery. One study of operator selection by reinforcement
learning in program repair found no gain ([arXiv 2306.05792](https://arxiv.org/pdf/2306.05792)). A comparison of
discovery harnesses found none that wins everywhere ([arXiv 2607.18235](https://arxiv.org/pdf/2607.18235)). A test of
language models on 60 matching tasks reports that after three failed attempts the chance of success
drops to about a quarter ([Gambiconf](https://gambiconf.substack.com/p/can-llms-really-do-matching-decompilation)).
That supports changing the method early instead of asking again.

Other sources: [Schulte et al. 2018](https://www.cs.unm.edu/~eschulte/data/bed.pdf),
[Dorronsoro et al. 2004](https://neo.lcc.uma.es/staff/bernabe/datos/CEC04.pdf),
[LEVI](https://arxiv.org/pdf/2605.09764), [Echo](https://arxiv.org/pdf/2609.18706). FunSearch and AlphaEvolve I know
from abstracts only.

## Which search for which state

| State of the function | Method | Why |
|---|---|---|
| Wrong program | None. Fix the logic | A search gains bytes with wrong programs |
| Structure understood, several natural spellings | Template on a 4x4 torus, then four times larger if it stalls | The space is small and coupled |
| Nearly exact, no idea what is left | Edit search with undo edits and merging | Nobody has to name the alternatives |
| Only stack homes differ, Watcom | Compute the order | Exact, seconds |
| Several partial candidates of a C++ unit | Hunk combination, then a template from the hunks | Keeps what each one solved |
| Residue moves with filler declarations | None in the body. Recover headers and order | The cause is outside |

Island models, MAP-Elites and adaptive operators are not worth building now. Lame Duke's beam, Pareto and
MAP-Elites runs solved 22, 21 and 15 of 64 alone and 25 together, so variety helped more than any winner.
Independent restarts give most of that for free.

## Who does what

| Task | Reasoning | Fixed tool | Search |
|---|---|---|---|
| Meaning, types, names, helpers | yes | supplies evidence | never |
| Which alternatives are natural | yes | checks that each compiles | never |
| Combinations and order of declarations | no | computes when a model of the compiler exists | yes |
| Reads of unset values, changed effects | explains the report | yes, before and during | rejects |
| Batch parity, peers, final proof | no | yes | never |
| Which alternative is missing | yes, from the report | lists unproduced instructions | supplies the data |
| Is the matching source natural | yes | removes redundant choices, checks policy | offers other exact versions |

## Loop

1. **Screen.** Compare semantics. Scan the original for reads of unset values. Shift the id counter where the
   compiler has one. Stop here if the cause is logic, a bug of the original or the context.
2. **Write the template.** The model reads the packet and writes natural alternatives, each with its reason.
3. **Check the template.** Every alternative compiles, the starting source scores as before, the original
   pieces of an accepted function can be found again.
4. **Search** with a compile budget, several seeds and real batches.
5. **Confirm** each hit in the real file, with all peers, in every image that uses it.
6. **Simplify.** Drop each choice that the exact result does not need. Among exact versions prefer the one that
   agrees with the evidence and the neighbouring code.
7. **Stall.** Produce the report, wake the model once, and go to 2 with a changed template.

**When to wake the model.** On an exact hit, on a budget that ran out, when every instruction was produced but
never together, and when a screen fails. Not on a timer and not per improvement.

## Stall report

At most about 60 lines. It answers the five questions a model needs to decide what to do next.

| Question | Field |
|---|---|
| What is still different? | Original instructions never produced, with their source line. Class: never, wrong register, wrong home, seen but not together |
| Why did the alternatives fail? | Per choice: effect on the score, inert or harmful, and the share among the best versions |
| Which assumption is doubtful? | Proven and strong facts that every good version contradicts |
| Is more search useful? | Distinct outputs per 1,000 versions, versions since the last gain, best score per seed |
| What would justify a new structure? | The first unproduced instruction and what it reads, writes or calls |

Verdicts are fixed words, so that tools can act on them:

| Verdict | Trigger | Next step |
|---|---|---|
| `missing-alternative` | An instruction was never produced at any level | Change the template at that line |
| `coupled` | All produced, never together | Larger population, more seeds. No model call |
| `outside-body` | The residue moves with filler, or no choice touches it | Headers, types, order, inline helpers |
| `wrong-program` | Effects differ | Reread the original |
| `tool-fault` | A control failed | Repair the tool. Discard the run |

A gain in score must never be reported as progress towards a match if the effects differ.

## Evidence inside the search

Every fact about the function has one of four levels. They decide what the search may touch.

| Level | Examples | In the template |
|---|---|---|
| Proven | Field offset from a shared accepted struct, call target, constant | Fixed text. Never a choice |
| Strong | Type from a sibling build with symbols, statement order in an `/Od` sibling | First alternative. A hit that takes another is reported as a contradiction |
| Plausible | Loop form, temporary or direct expression | Ordinary choice |
| Open | Name, unexplained cast | Listed in the result, never invented by the search |

Two rules follow. **The score never includes plausibility**, because a mixed number hides both facts. Sort by
bytes first and show the evidence next to it. **A contradicted strong fact is a finding**: either the fact is wrong
or the match is accidental, and one of them must be settled before the source is accepted.

Keep match quality and source quality as separate results for each candidate. A matching body that needs a
statement without effect stays marked as steered, in projects that accept such bodies at all.

## Engine

The generic part must not know a compiler, an object format or a project.

```text
template text + facts ──► Template / Search      ask(n) ─► versions, tell(rows) ◄─ scores
                               │
                 Problem.evaluate(versions) ─► {version: Result(score, key)}         matchkit/compile, x86
                               │
                 Problem.confirm(version) ─► None or the reason                      real file, protected peers
                               │
                 the project's gate                                                  project
```

- **Batching lives inside `evaluate`.** The engine must not see whether a batch holds renamed copies
  (Watcom), separate files (VC5) or one file at a time.
- **The batch adapter carries a parity test**: every accepted function of the unit must score 0 in a batch.
- **Scores work on aligned instructions.** Differing bytes alone led two projects to wrong bodies.
- **The result file is append-only JSON Lines** with seed, template hash, compiler hash and output hash.

This is `matchkit/` now, taken from MDK's `forms.py` without its restarts with growing populations, which gave nothing there.
It restarts with a new seed when nothing improves, reports what no version produced and which alternatives never compiled, and
compiles its best versions once more without the fast layout. Missing: Rayman's flow validity and the result file.

## Open questions, and what would settle them

| Question | Test | Give up when |
|---|---|---|
| Does it close more than reasoning alone? It closed two open functions on VC5, and both needed a reading of the disassembly first | Blood II with a control arm, [adoption plan](adoption-blood2-hercules.md) | Fewer solves than one unaided reasoning pass at equal cost |
| Does the stall report pay for itself? | Same functions, second template with and without it | Same solve rate |
| Does lexicase help in templates? | Planted set, 3 seeds, equal versions | p above .05 after correction |
| One cell or 4x4? | At least 40 functions, 3 seeds | No difference: keep one cell, it is simpler |
| Can a compiler model propose C, not only explain? | Watcom 11.0 allocator model on held-out near misses | One new strict function from 38 targets so far |
