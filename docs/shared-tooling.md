# Shared tooling: portability, architecture and roadmap

Which tools to share between reconstruction projects, how, and in what order. Written 2026-12-16 from a
read-only audit of 33 repositories. The best implementation per problem is in the registry:

```powershell
python skills/matching-decompilation/scripts/registry.py families
```

**Recommendation.** Share small modules, not a framework. Start with the template search, because four
projects need it and its engine is already free of project code. Leave verifiers, ledgers and gates in the projects.
Do not migrate finished projects.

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
  search/    template, population, merge, pool, stall report       no compiler, no format
  x86/       align, score, unset-read scan                         no project
  formats/   pe, coff, le, mz, omf (one file per dialect)           bytes in, records out, strict
  compile/   result type, cache key, host-wide slots                adapters live in the projects
project/
  adapter.py compile_many, target, confirm                          about 100 to 300 lines
  ledger, manifests, gate, promotion, source policy                 stay here
```

Rules:

- `search` imports none of the others. `x86`, `formats` and `compile` never import `search`.
- Nothing in `matchkit` reads a project's config file or writes a project's file.
- A second project must need a module before it moves here. A third must not need a flag in it.
- Readers reject what they do not understand. An `unsupported` list that callers may ignore is a defect.

**Distribution.** Copy the files into the project with a header line that names the source commit and hash, and
check that hash in the project's tests. Compared with a package or submodule, this keeps old projects
reproducible, works offline and lets a project stop at a version. The price is deliberate updates, which is
what we want. Change a shared file only here, never in the copy.

## What to share first

Ordered by expected gain per effort. "Users" counts projects with open matching work.

| # | Module | Users | Gain | Effort | Start from |
|---|---|---|---|---|---|
| 1 | Template search, worker pool, stall report | MDK, Rayman, Blood II, Hercules | Removes the fork and opens VC5 | medium | `template-search`, `missing-instructions` |
| 2 | x86-32 alignment and score | same four | One honest score, comparable results | medium | `edit-search-mdk`, `aligned-residue-classes` |
| 3 | Unset-read scan | same four | Finds functions that no body can match | small | `unset-read-scan` |
| 4 | Search benchmark with hard cases | same four | Protects 1 to 3 against regressions | medium | `sealed-search-benchmark`, `search-self-test` |
| 5 | PE and COFF readers | Blood II, Hercules, Blupi, Jazz2 | New Win32 projects start in a day | small | `pe-coff-kernel` |
| 6 | Cost script | any agent campaign | Five scripts count differently today | small | `cost-accounting` |
| 7 | OMF readers with one control suite | MDK, Rayman, Lame Duke, KE4, SimAnt, PoP2 | Closes real gaps in strictness | medium | `omf-watcom`, `omf-16bit-msc`, `omf-borland` |
| 8 | Publication transaction | new projects | Saves one rewrite each | small | `publish-transaction`, `publish-batch` |

**Not planned:** one common verifier, one ledger schema, a scheduler, tracers, linker models. Copy those from
the registry when a project needs one.

## Roadmap

Each step is useful alone and can be the last one.

| Step | Work | Done when |
|---|---|---|
| 0 | Registry, guidance, this plan | Done 2026-12-16 |
| 1 | Offer the backlog to MDK and Rayman at their next pause | Each entry is taken or refused with a reason |
| 2 | Run the parity and speed probe on Blood II's own accepted functions | A table of deviations by unit and flags |
| 3 | Write the benchmark set, at first 20 VC5 and 20 Watcom cases | Two runs give equal results |
| 4 | Build `matchkit/search` from `forms.py` with a Watcom and a VC5 adapter | Same solves as MDK's on its held-out set, at most 10 % more versions |
| 5 | Trial on Blood II, [adoption plan](adoption-blood2-hercules.md) | The trial's own stop rule |
| 6 | Hercules with the same adapter, VC5 RTM | As step 5 |
| 7 | MDK and Rayman replace their forks, if they want | Their own tests pass and nothing solves worse |
| 8 | Formats and the rest, when a project asks | Two users |

Step 4 starts only if step 2 succeeds. Steps 7 and 8 are the owner's decision for each project.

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
