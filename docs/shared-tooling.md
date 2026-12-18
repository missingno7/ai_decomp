# Shared tooling: portability, architecture and roadmap

Which tools to share between reconstruction projects, how, and in what order. Written 2026-12-16 from a
read-only audit of 33 repositories. The best implementation per problem is in the registry:

```powershell
python skills/matching-decompilation/scripts/registry.py families
```

**Recommendation.** Share small modules, not a framework. The template search came first, because four
projects need it. Leave verifiers, ledgers and gates in the projects. Do not migrate finished projects.

## Use it in a project

Commit here first, then give the project a pinned copy. `check` reports edits in the copy and newer files here.

```powershell
python tools/share.py copy D:\Prog\some_recon\tools
```

Check the unit. If neither Watcom batch layout reproduces at least 70% of the current copies,
`Functions` uses `layout='single'`: one complete version per compiler run, in its original place and
under its original name. This is slower; the threshold for using batches is unchanged.

```powershell
python tools/probes/watcom.py layout C:\tools\watcom-9.5b\BINNT\WCC386.EXE src\game.c --flags="-4r -s" --include src
```

The adapter takes the original bytes from the project's own oracle. `Code` holds them with zeros in relocated fields,
and for each field what it refers to. Filler behind the function does not belong to it.

```python
from matchkit.compile.watcom import Code, Compiler, Functions
from matchkit.search.driver import run

compiler = Compiler(exe, sha256, ('-4r', '-s'), 'game.c', include=('src',))
target = {'f': Code(original_bytes, ((13, ('symbol', '_g2', 0)), (40, ('constant', b'text\0'))))}
if __name__ == '__main__':                                  # the workers import this file again
    print(run(Functions, (compiler, source, ['f'], target, 'esp'), template, minutes=5, jobs=12))
```

- **Start with `matchkit.solve.solve`.** It needs no template and takes the helpers that are expanded in the function into account.
  `target(name)` is the function above that returns a `Code`. Pass `types` (the project's typedefs) and `alike` (its names for abs, min and max).
- The frame is `'ebp'`, or `'esp'` for functions that address their locals through ESP. On 61 such
  functions both settings needed the same number of versions.
- Several functions go into one version, an inlined helper with its own target if it has one. Each is compiled once for each text of
  itself and its helpers, the score of each stays visible in `Result.parts`, and `hold` names helpers that have to stay exact.
- Pass `free=` for functions of the file that do not match yet. All others are protected.
- A reported version still goes through the project's gate.
- `Report.best_facts` parallels `best`: a nonempty string gives `told()` differences (another program),
  `''` means none found, and `None` means unchecked. `Report.faithful` is the first retained best row
  `(Result, genome, text)` with no such differences, or `None`. Write `r.faithful[2]` when available.
  Search scores and ordering are unchanged. These facts cover calls, globals and constants, not equivalence or acceptance.

**Visual C++** works the same way with `matchkit.compile.msvc`. `target(image, address, size)` reads the wanted code from the
PE file, `places` maps symbols to their known addresses, and `also` protects a second image that is built from the same source.
A reference without a known address never counts as proof: `confirm` names it, and the project has to settle it.

Another compiler needs a class with `evaluate` and `confirm` ([problem.py](../matchkit/problem.py)).

## How portable each kind of tool is

| Kind | Fixed by | Reusable as it is | Needs an adapter |
|---|---|---|---|
| Template and population engine, three-way merge, worker pool | nothing | yes | compile, score, confirm |
| Edit generator, validity check | C89 | in C projects | C++ needs another parser |
| Instruction alignment, unset-read scan | x86-32 | yes | calling convention, frame register |
| PE, COFF, LE, MZ readers | format | yes | none |
| OMF readers | format plus compiler dialect | per dialect | Watcom, TASM, Borland and Microsoft records differ |
| Compiler wrapper | compiler and host | the pattern | paths, flags, environment, batch form |
| Order models (BSS, stack homes) | exact compiler release | only for that release | new constants, then a held-out test |
| Compiler tracers | one binary, by hash | no | new addresses for each build |
| Strict verifier | format plus ledger | the comparison | symbol bindings, manifests |
| Promotion and transactions | repository layout | the journal | list of files and the gate |
| Linker and packer models | exact tool release | for the same release | image data |
| Orchestration, queues | one project's phase | no | not worth sharing |

Hard-coded facts that looked generic and were not: `_TEXT` as the code segment, EBP frames, one image per
source, declaration order as a lever, 1-byte packing, the folder `build/locks` as "machine-wide", 32-bit fields in
16-bit record types, and the meaning of input tokens in Codex and Claude logs.

## Boundaries

Cut along these lines. Each has at least two real users today.

```text
matchkit/
  problem.py   evaluate, confirm: all that search and compile know of each other
  solve.py     one open function from its body to a result          uses search and compile, Watcom only
  search/      auto writes templates, wild edits, climb, population no compiler, no format
  unset.py     refuses versions that read unset locals              C text
  x86/         align, score, facts. Planned: unset-read scan of the original
  formats/     omf, coff, pe. Planned: le, mz (one per dialect)     bytes in, records out, strict
  compile/     watcom, msvc, and what both share                    one file per compiler family
               inline: which helper is expanded where. repairs: learned order of edits, a table per compiler
project/
  adapter.py   target from the oracle, paths, flags                 about 50 to 150 lines
  ledger, manifests, gate, promotion, source policy                 stay here
```

Rules:

- `search` imports only `problem`. `compile` may import everything except `search`. Tested.
- Nothing in `matchkit` reads a project's config file or writes a project's file.
- A second project must need a module before it moves here. A third must not need a flag in it.
- Readers reject what they do not understand. An `unsupported` list that callers may ignore is a defect.

**Distribution.** `tools/share.py` copies the files into the project with a list of hashes and the source commit. The
project's tests call `matchkit.integrity.changed`. Compared with a package or submodule, this keeps old projects
reproducible, works offline and lets a project stop at a version. The price is deliberate updates, which is
what we want. Change a shared file only here, never in the copy.

## What to share first

Ordered by expected gain per effort. "Users" counts projects with open matching work.

| # | Module | Users | Gain | Effort | Start from |
|---|---|---|---|---|---|
| 1 | Template search, stall report, Watcom and Visual C++ batch: **done** | MDK, Rayman, Lame Duke, Blood II, Hercules | Removes the fork and opens VC5 | medium | `template-search`, `watcom-batch`, `missing-instructions` |
| 2 | x86-32 alignment and score: **done** | same five | One honest score, comparable results | medium | `edit-search-mdk`, `aligned-residue-classes` |
| 3 | Unset-read scan | same four | Finds functions that no body can match | small | `unset-read-scan` |
| 4 | Search benchmark with hard cases: **done** for Watcom, `tools/probes/history.py` | same four | Protects 1 to 3 against regressions | medium | `sealed-search-benchmark`, `search-self-test` |
| 5 | PE and COFF readers: **done** | Blood II, Hercules, Blupi, Jazz2 | New Win32 projects start in a day | small | `pe-coff-kernel` |
| 6 | Cost script | any agent campaign | Five scripts count differently today | small | `cost-accounting` |
| 7 | OMF readers with one control suite. Watcom and TASM: **done** | MDK, Rayman, Lame Duke, KE4, SimAnt, PoP2 | Closes real gaps in strictness | medium | `omf-watcom`, `omf-16bit-msc`, `omf-borland` |
| 8 | Publication transaction | new projects | Saves one rewrite each | small | `publish-transaction`, `publish-batch` |

**Not planned:** one common verifier, one ledger schema, a scheduler, tracers, linker models. Copy those from
the registry when a project needs one.

## Roadmap

Each step is useful alone and can be the last one.

| Step | Work | Done when |
|---|---|---|
| 0 | Registry, guidance, this plan | Done 2026-12-16 |
| 1 | Offer the backlog to MDK and Rayman at their next pause | Each entry is taken or refused with a reason |
| 2 | Parity on Blood II's own accepted functions | Done 2026-12-17. 4,057 of 4,060 equal, three wrong constants found in accepted source |
| 3 | Write the benchmark set | Watcom done 2026-12-17: 551 past fixes of Rayman, made from its git history by `tools/probes/history.py`. VC5 open |
| 3b | Automatic template, with a check against matched code | Done 2026-12-17. [Results and next steps](evolutionary-matching.md#what-the-genome-can-write-and-the-plan) |
| 4a | `matchkit/search` from `forms.py`, with a Watcom adapter | Done 2026-12-17. Same versions in the same order as MDK's engine, same score except for indirect jumps and, since then, the width of a register |
| 4b | Trial on Lame Duke's open functions | Done 2026-12-17, see below |
| 4c | VC5 adapter | Done 2026-12-17 |
| 5 | Trial on Blood II, [adoption plan](adoption-blood2-hercules.md) | Started: two open functions closed. Retrospective test and control arm are open |
| 6 | Hercules with the same adapter, VC5 RTM | As step 5 |
| 7 | MDK and Rayman replace their forks, if they want | Their own tests pass and nothing solves worse |
| 8 | Formats and the rest, when a project asks | Two users |

Steps 7 and 8 are the owner's decision for each project.

**Lame Duke, step 4b.** Exported copy of `lameduke_recon@1d92453`, judged by its own `tools/match.py`. `operatefta` passed the
project's gate and is in `lameduke_recon@c5e398b`. `displayhighscores`, still open, went from 10 to 446 differing bytes there.

| Function | Result |
|---|---|
| `operatefta` | Strict after `minitext` lost two steered declarations. `minitext` and all other strict functions stay |
| `lotsofglass` | Strict with five locals, but the copy inlined in `moveeffectors` then fits the original worse: 0.66 instead of 0.97 similarity. Probably not the original text |
| `strget`, `displayhighscores` | Best score 4.5, not solved. Five callers of `minitext` together: 15.5 |
| `spawn_pistol_tracer` | Best score 301.5, not solved |
| All other open functions of the game | Free declaration order and types only, 1.2 minutes each: none solved. Two large scores fell by more than half, so order is part of the answer there |

## Protecting a project that adopts

1. Record the baseline: commit, accepted set, tool hashes, and the time and cost of the old method.
2. Add the module next to the old tool. Run both on the same inputs and keep the old one as the judge.
3. Require that no accepted item is lost, that known-bad inputs still fail, and that speed is comparable.
4. Switch one caller. Keep the old tool until one campaign has finished with the new one.
5. Record the result in the registry, also when the answer is no.

A shared module never decides acceptance. The project's own gate does, with its own code.

## Life of a finding

| Stage | Where | Who moves it on |
|---|---|---|
| Found | The project's docs and tests | The project |
| Reported | A short log in the project, such as MDK's `research/handoff/log.md` | The project, when convenient |
| Reviewed | `registry.py drift`, read the range, note it in the registry as `experimental` or `validated` | ai_decomp |
| Confirmed | Repeated in a second project, or by an independent test here | ai_decomp |
| Recommended | Registry entry with evidence, tests, limits and a control that must fail | ai_decomp |
| Shared | Moves to `matchkit` when a second project needs it | Owner |
| Adopted | Steps above | The receiving project |

Active projects owe ai_decomp nothing. Reviews read committed work only, and a claim that rests on an
uncommitted file is marked as such. The steps of one review are in [AGENTS.md](../AGENTS.md).
