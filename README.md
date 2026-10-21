# ai_decomp

What we have learned about **historical matching decompilation**, packaged as one Agent Skill:
rebuilding original DOS, Win16, Win32, DOS-extender and Amiga executables byte-for-byte from
reconstructed source with their original toolchains.

The skill is the product. Our reconstruction repositories are the evidence it was distilled from,
and you do not need them to use it.

```
skills/matching-decompilation/
  SKILL.md                    entry point: invariants, workflow, decision table
  references/
    reconnaissance.md         find source, symbols, libraries and related builds before decompiling
    toolchain.md              identify, acquire, pin and run historical tools (C:\tools, runners)
    verification.md           oracles, formats, proof levels, relocations, the minimal verifier
    matching-loop.md          experiments, residue classification, stalls, natural/steered source
    agents.md                 when parallel agents help, isolation, handoffs, model routing
    compilers/*.md            per-toolchain rules: Borland C/Pascal, MSC 16-bit, MSVC/Intel,
                              Watcom, GCC/MinGW, Aztec, assemblers
    examples.md               bootstrapping DOS, Win32, Watcom and Pascal targets
    sources.md                provenance key: short names -> repo@commit (optional reading)
docs/consolidation-2026-10.md what the 2026-10 rebuild kept, changed and removed, and why
tools/check_skill.py          frontmatter, links and pinned evidence references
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

## Contributing knowledge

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
