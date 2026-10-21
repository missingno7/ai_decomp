# Working in ai_decomp

This repository holds one product: the `matching-decompilation` Agent Skill and its references.
Read `README.md` first.

- **Keep the skill small and decision-oriented.** `SKILL.md` stays short (under 500 lines; today
  about 100). Detail goes in one focused reference file that is loaded only when relevant. Before
  adding text, ask whether it changes what an agent would do. If not, leave it out.
- **Organize by technical problem and toolchain, not by project.** Project keys and
  `repo@commit:path` references are provenance. Never make them required reading.
- **Scope every compiler or linker rule** to its exact toolchain and context. Give its status and a
  counterexample when one exists. Rules from another project are hypotheses until re-validated.
- **Replace, do not accumulate.** When new evidence changes a recommendation, rewrite the active
  guidance and leave the history to git. Do not add `archive/` or `legacy/` directories, catalogs,
  databases or generated summaries.
- **Reconstruction repositories are read-only evidence.** Never edit them or run their scripts from
  here. Even a "report refresh" can write state. Pin evidence to commits that you inspected. A
  dirty worktree is not a commit, so say so instead of citing it.
- **Validate:** `python tools/check_skill.py` and `python -m unittest discover -s tests`. If
  available, also run the reference validator: `agentskills validate skills/matching-decompilation`
  from the `skills-ref` package.
