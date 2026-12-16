# Controlled permutations

This file is about designing single experiments and reading their results. To let a program combine many
alternatives at once, use [template search](template-search.md). Before either, rule out
[logic, binding and context errors](blocker-diagnosis.md). Preserve an unchanged control in
the same full TU and restore it between families. Follow the project's scratch rules.

## Choose variants that can teach you something

1. Name one observable decision and two possible causes. For a spill across a call, for
   example, distinguish a long-lived capture from a wrong callee contract. Check the
   declaration in a passing caller first.
2. Start from distinct plausible sources, such as a named result and a direct expression.
   Describe which values are live on each path. Reject a transformation that changes a
   volatile sample, evaluates an argument again, changes promotion width, or moves a load
   across a possible write. Check ambiguous cases independently.
3. Vary one feature at a time. Predict which use, spill, comparison or branch will move.
   If a second feature seems necessary, retain the original, each individual edit and
   the combination. An effect seen only in the combination is evidence of interaction.
4. Compare resolved targets and instruction order, size, frame, joins, peer identities and
   storage. Keep distinct tradeoffs. A longer variant may recover a lost branch or be the
   only one to keep a peer. Preserve the best reproducible result on today's baseline
   separately from historical scores.
5. Extract the smallest source change that explains a gain. Replay with and without it,
   remove incidental changes and verify a second site where possible. Review
   [source authenticity](source-authenticity.md) before the ordinary fresh gate.

## Avoid collapsing independent outcomes

Group only within a fixed baseline, environment, target and extent. Treat a normalized
target hash as an index. Compare the raw result, unresolved references, exact peer gains
and losses by identity, storage and layout within each group. Preserve differing outcomes.
Missing or masked evidence remains unknown. Even an identical object may arise from sources
with different provenance.

The optional [search log diagnostic](../scripts/search_collisions.py) reads existing JSON
Lines. Map the field names to the local log, adding a baseline field when it varies. Supply
one pinned baseline per input if the log omits that field. From the skill directory, with
an existing log at `history.jsonl`, a PowerShell example is

```powershell
python scripts/search_collisions.py history.jsonl --where outcome observed `
  --by environment target function effective_output_id `
  --compare response.strict_exact response.peer_losses response.peer_gains
```

The report lists one 1-based line per distinct result in each conflicting group. It
counts excluded rows, compares arrays in order and rejects missing or null selected fields.
Use stable sorted names for sets. Retain the order of relocation streams. Pass `-` to read
stdin. A conflict calls for inspection. Absence of conflicts applies only to supplied fields.

For `icytower_rerecon@d9f72e3:experiments/game-main/draw_frame.jsonl` this comparison selects
387 observations and excludes two compilation failures. Eight of 238 groups split. Lines
388 and 389 have identical effective identities and 8,518 exact target bytes. Round 158
lost `play` and `do_replay_menu`. Round 159 changed the descending copies to use a source
index and preserved both. A search that discarded repeats by target alone could lose the
only publishable result of that pair. See `icytower_rerecon@d9f72e3:FREEZE.md`.

## When to change direction

Switch families when the predicted decision never moves, outputs repeat without new evidence
or gains disappear in the full TU. Report the scope of the negative and one next discriminator.
A large number of variants does not establish that the compiler cannot emit a sequence.

- Repeated object hashes. Hercules found 60 attempt objects collapsed to 19 outputs
  (`hercules_recon@8f2dbb0:docs/workflow_experiment.md`). PoP2 ran a 277-trial family without the
  predicted spill.
- An allocator diagnosis that survives only because all variants share the same decompiler
  temporary. Remove an alias or capture, inspect which expression the original reloads after
  a call, and try a different statement boundary around a switch. Check evaluation count and
  intervening writes (`cyberstorm_recon@bb477ed:docs/status.md`).
- Single mechanical transforms, one compile each. Blood II applied 3,682 and got 37 improvements and
  zero strict functions. On Watcom, thousands of scored and merged edits per minute did close functions.
- Seeding the hard tail. Rayman's PS1 source gave 0 of 15. For whole objects that nobody had worked on it
  gave 8 of 23 and 8 of 29.
- Sweeps over declaration orders on Watcom. Compute the order instead.
- Proposer automation without promotions. DuckTales Amiga's local LLM produced zero promotions.

Before you repeat an idea, ask `python scripts/registry.py tried WORDS`.
- Deep research with no target closure. ai_decomp's 2026-09 "breakthrough" GCC pass-state study
  produced zero strict matches.
