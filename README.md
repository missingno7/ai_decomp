# ai_decomp

What we have learned about **historical matching decompilation**, packaged as one Agent Skill with a few
shared modules:
rebuilding original DOS, Win16, Win32, DOS-extender and Amiga executables byte-for-byte from
reconstructed source with their original toolchains.

Use this skill to choose a tool, understand where related implementations disagree and
carry a correction from one project to another. Each reconstruction keeps its own pinned
inputs, local build and acceptance gate. The guidance works without sibling checkouts.

## Start or join a reconstruction

[Map the local commands](skills/matching-decompilation/references/project-interface.md)
for context, trials, verification and publication. Worked examples cover both a fragment-based
workflow and a whole translation unit. Keep accepted results and source quality separate
when [reviewing exact functions](skills/matching-decompilation/references/source-authenticity.md).
If another change landed during a trial, [compare it against the current baseline](skills/matching-decompilation/references/agents.md#integrate-a-result-after-the-baseline-moves)
before merging.

## Before building or replacing a tool

Ask the registry which implementation to start from, how well it is proven and what it cannot do. It covers
33 repositories and a few external projects, and also lists ideas that failed.

```powershell
python skills/matching-decompilation/scripts/registry.py find --for compiler:msvc-5 format:coff
```

```powershell
python skills/matching-decompilation/scripts/registry.py tried permuter
```

```powershell
python skills/matching-decompilation/scripts/registry.py backlog rayman_recon
```

Other commands are `families`, `show ID`, `drift` and `check`. Then read
[tool selection and compatibility checks](skills/matching-decompilation/references/reuse.md).
Search that guide and compare its cited files with the local checkouts in one command.

```powershell
python tools/check_skill.py --review omf
python tools/check_skill.py --review "Pascal"
python tools/check_skill.py --review rollback
```

For a new project, select a proven case and a deliberately wrong input before adapting code.
For an existing one, compare both versions on identical inputs and investigate every changed
verdict. The [OMF controls](skills/matching-decompilation/scripts/omf_controls.py) supply
synthetic 16-bit modules for checksum and coverage tests. They run without a game or compiler.

```powershell
python skills/matching-decompilation/scripts/omf_controls.py
```

Each line contains the module as hex and the expected initialized runs as offset and hex data.
A null result calls for rejection. Use `--allow-omitted` only for a producer that permits omitted
zero checksums. A receiving project's tests can call `check_reader` with a local adapter.

## Find other people's decompilations

`catalog/projects.csv` lists public matching decompilations of games, compilers and firmware, with the compiler that each
one names. Use it to find somebody who solved the same compiler, engine or game.

```powershell
python tools/catalog.py find --compiler watcom
```

```powershell
python tools/catalog.py find --platform dos --compiler "turbo pascal"
```

Words search every column: `find lego`. `--kind tool` lists tools for matching, `--urls` prints links only. Each row has a level:

| level | meaning |
|---|---|
| stated | the project's own report, description or topic says that it matches, or two weaker signs agree |
| signs | one weak sign: a README phrase, a progress badge or the files of a matching workflow. Expect some ports and mods |
| listed | only unbaked.games calls it matching. Hidden unless you add `--all` |

Nothing in it was built or verified here. `matched` is the percentage from the project's own objdiff report. Pure assembly
listings, repositories without source and projects that say they do not match are left out.

To update it, run `refresh` until it says that nothing remains, then `build` and look at the diff. Correct a wrong row in
`catalog/overrides.toml`. Names come from [unbaked.games](https://unbaked.games/), [decomp.fun](https://decomp.fun/),
[awesome-decomp-games](https://github.com/SubmitGame/awesome-decomp-games) (CC0) and GitHub search. Projects that exist
only on Discord, Codeberg or other hosts are mostly missing, and so are GitHub forks that no list names. On 2026-12-21 the table
held 203 of the 210 projects on decomp.fun before that list became a source.

```powershell
python tools/catalog.py refresh
```

```powershell
python tools/catalog.py build
```

## Search with a template

`matchkit` compiles thousands of versions of a function and finds the combination that gives the original bytes.
[How to use it in a project](docs/shared-tooling.md#use-it-in-a-project).

## What's included

```
skills/matching-decompilation/
  SKILL.md                    entry point: invariants, workflow, decision table
  references/
    project-interface.md      map existing commands, side effects and authority
    reuse.md                  select a tool by problem, check its limits and test a correction
    reconnaissance.md         find source, symbols, libraries and related builds before decompiling
    toolchain.md              identify, acquire, pin and run historical tools (C:\tools, runners)
    verification.md           oracles, formats, proof levels, relocations, the minimal verifier
    matching-loop.md          experiments, path checks and patterns across compilers
    blocker-diagnosis.md      classify the first divergence and choose a control
    permutation.md            design paired variants and investigate repeated outputs
    template-search.md        write alternatives for a batched search and read a stall
    source-authenticity.md    review exact bodies and distinguish evidence from steering
    helper-recovery.md        test repeated operations across callers and compiled output
    cpp-recovery.md           recover object layout, receiver adjustments and dispatch
    agents.md                 when parallel agents help, isolation, handoffs, measuring outcomes
    compilers/*.md            per-toolchain rules: Borland C/Pascal, MSC 16-bit, MSVC/Intel,
                              Watcom, GCC/MinGW, Aztec, assemblers
    examples.md               bootstrapping DOS, Win32, Watcom and Pascal targets
    sources.md                provenance key: short names -> repo@commit (optional reading)
  registry/
    tools.toml                best implementation per problem: status, evidence, limits, control
    tried.toml                ideas that failed or were overturned, and when to try again
    backlog.toml              improvements one project has and another lacks
    repos.toml                last reviewed commit of each repository
  scripts/registry.py         query the registry, list commits since the last review
  scripts/search_collisions.py  find discarded distinctions in existing JSON Lines logs
  scripts/omf_controls.py     portable synthetic OMF inputs and expected results
matchkit/                     shared modules: template search, x86 score, OMF reader, batched Watcom compile
catalog/projects.csv          public matching decompilations: game, platform, compiler, level (generated)
catalog/overrides.toml        hand corrections to that table
tools/catalog.py              search and refresh the table
docs/shared-tooling.md        how to use matchkit in a project, its rules and the roadmap
docs/research.md              what was measured, ruled out and left open, and where to invest next
docs/evolutionary-matching.md what reasoning-guided search can do, evidence and design
docs/benchmark.md             proposal for testing tools on solved functions
docs/adoption-blood2-hercules.md  trial plan for the two VC5 projects
docs/consolidation-2026-10.md what the 2026-10 rebuild kept, changed and removed, and why
tools/check_skill.py          topic lookup, reference and registry checks, local Git drift review
tools/share.py                copies matchkit into a project, pinned to a commit, and checks the copy
tools/learn/                  experimental: a small model that writes the statements of a wrong place, and its data
tools/probes/watcom.py        is the batched Watcom compile faithful, and does the search recover known code
tools/probes/vc5.py           measurements on VC5 that the guidance cites
tools/probes/borland.py       order of uninitialised globals in six Borland C releases
tools/probes/drafts.py        what a reasoning model reaches from the earlier body, a simplified one or no draft, with counted tries
tools/install-skill.ps1       links the skill into ~/.codex/skills and ~/.claude/skills
```

## Use

Install once, as junctions that point at this checkout so the installed copies cannot drift:

```powershell
powershell -File tools\install-skill.ps1
```

Then start an agent in any reconstruction repository. Its `AGENTS.md` takes precedence over the
skill's defaults. To read the skill without installing it, start at
`skills/matching-decompilation/SKILL.md`.

## When a match stalls

Start with [blocker diagnosis](skills/matching-decompilation/references/blocker-diagnosis.md)
or [the near-match checks](skills/matching-decompilation/references/matching-loop.md#reopen-a-near-match-with-an-independent-check).
Use [proof levels and coverage](skills/matching-decompilation/references/verification.md)
to distinguish target bytes, section layout and source link closure. The compiler
references give controlled examples for [GCC on MinGW](skills/matching-decompilation/references/compilers/gcc-mingw.md)
and [Watcom on DOS and Win32](skills/matching-decompilation/references/compilers/watcom.md).

If a search keeps returning the same target, [compare the peer sets and bindings](skills/matching-decompilation/references/permutation.md#avoid-collapsing-independent-outcomes).
The included read-only diagnostic accepts local field names, so projects can keep their
current search logs. The worked example compares two exact candidates for one target with
different peer losses.

## Review changes across projects

Run `python tools/check_skill.py --review` to check all pins and compare every cited path
with its sibling's committed local HEAD. A topic filters the evidence check to matching
sections of the reuse guide. Structural checks still cover the whole skill. This review
does not fetch updates, inspect uncommitted changes or execute a project's code.
It cannot discover changes to uncited dependencies or prove that unchanged claims are true.

A different or missing file is a review prompt. A port branch may have removed the historical
tools. Inspect the diff, the tests and the consumer's assumptions before changing a pin.
Differences and unavailable repositories are informational. Broken local pins and unmatched
topics return a nonzero exit code. Use `--no-evidence` to validate the skill in isolation.

When forks disagree, keep one recommendation per applicable context. Describe the smallest
input that separates them, the expected result, affected versions and any unresolved cases.
Update the existing recommendation when a correction transfers. Leave the receiving project's
gate in charge of adopting it.

## Contributing knowledge

A tool or a failed idea goes into the registry, a compiler fact into a reference file. The steps of a review
are in [AGENTS.md](AGENTS.md#review-what-the-projects-learned).

When a project establishes something reusable, edit the reference file that covers it. A typical
addition is one table row in `references/compilers/<family>.md`, or one sentence in
`matching-loop.md`. State:

- the exact context (tool build, flags, model);
- the trigger;
- the predicted effect;
- the status (verified on accepted code, supported by probes, or hypothesis);
- counterexamples;
- one pinned `repo@commit:path` reference. Add a new key to `sources.md` if the project is new.

If the new evidence contradicts existing guidance, **replace or narrow** the old statement. Do not
append an exception. Keep project histories, experiment diaries and status snapshots in their own
repositories.

Check before committing:

```bash
python tools/check_skill.py
```

```bash
python -m unittest discover -s tests
```

The checker resolves every `repo@commit:path` reference read-only against sibling checkouts under
`D:\Prog`, and skips repositories that are not present. It never changes those repositories.
