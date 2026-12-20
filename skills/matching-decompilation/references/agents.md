# Parallel agents

Parallelism multiplies throughput only when the work items really are independent. Otherwise it
multiplies conflicts and supervision cost:

- A strong supervisor over cheap workers can cost more than all of them together. In one Stunts cohort it was
  about five times as much. The ratio depends on the prices of the models used.
- Protection costs more than search when it runs per function. Hercules spent 17 targeted compiles and 585 in
  all to accept six functions (`hercules_recon@8976151:docs/parallel_matching_2026_10_25.md`).

## When it helps

- Independent TUs, regions or library clusters with disjoint source files.
- Relocation-free leaf harvests. Hercules ran six private lanes and converged on 69 of 78 leaves.
- Read-only evidence gathering: inventories, toolchain acquisition, cross-version mapping, project
  surveys.
- Bounded hypothesis families on one target whose prediction is already stated.

## When it does not

- A shared blocker: a header set, ABI, compiler profile, data-ownership model or binder
  capability. Give it to one strong agent, then hand the answer back to the workers.
- A frontier that has drained into structural blockers. DuckTales Amiga, SimAnt Win16 and Grand Prix built
  schedulers or lease stores and then retired or never used them.
- Supervisors under supervisors. They added 22 to 60 % of lead tokens and lost negative results on the way.
- Work whose integration cost exceeds its search cost (see above).

## Rules that survived across projects

- **Private scratch per worker:** `build/workers/<name>/` or a separate git worktree. Do not clone
  the whole repository per worker; one clone in DuckTales Amiga took 24 GB. Workers never edit
  canonical source, manifests or acceptance tools, and never commit.
- **One integrator** promotes through the fresh strict gate, resolves overlaps and commits. Shared
  headers and global symbol ownership have one owner. Make the integrator script fail closed:
  - check every step's exit code, not just the text of the last line;
  - protect existing staged, unstaged and untracked changes in every path it will write;
  - on failure, restore only the files it wrote. Never `git clean` a shared source directory,
    because another agent's untracked work may be in it;
  - commit only the files it wrote.
- **Cap compiler processes per host and runner.** The VC5 fan-out froze Blupi's host, and its cap
  is now six. DOS runners differ, so measure first. Workers do not start persistent services or
  leave processes running.
- **Write the handoff as a compact evidence packet, not a transcript:**
  - target and extent;
  - canonical HEAD;
  - profile;
  - the hypothesis, its prediction and its falsifier;
  - the result class and first differing instruction;
  - families tried, with output hashes and the reason each failed;
  - peer regressions;
  - the candidate source or patch path;
  - one next discriminator.
- **Give each function one packet** of 1,500 to 6,000 tokens: best body and score, the declarations it uses,
  original code with symbols, the first aligned differences, accepted functions with the same code there, and
  causes already tried. Mark every cut, and how to see more. A failure that the packet does not print will be
  repeated (`registry.py show function-packet`).
- **Brief workers to extend shared mechanisms**, keep line endings, and return patches against a
  named HEAD. In DuckTales Amiga two workers solved the same dependency independently, and a
  CRLF rewrite turned 9 real edits into a 936-line diff.

## Integrate a result after the baseline moves

Use the [local command map](project-interface.md). A worker's successful trial belongs to
its original baseline. Keep the target source hash, header and profile identities, candidate
patch, accepted peer set and storage assumptions with the result.

1. Compare the worker's base with the current source, including pending local changes.
   If a previous integration already solved the target, keep only new evidence or a
   separately testable improvement. Never replay a stale whole TU over newer work.
   When a worker returns a whole file instead of a patch against a named HEAD, merge per
   function: split both sides at the function annotations, take as base the committed revision
   with the most identical functions, keep newer source for functions the worker left as in the
   base, take the worker's version for the ones it changed, and refuse functions both sides
   changed. Break ties between candidate bases by the textual similarity of the differing
   functions, never by recency: preferring the newest revision hides the conflict and reverts a
   newer match. Then gate and restore every written file on a regression or no gain
   (`ignition`, `ignition_recon@0482db3:tools/integrate.py`, update mode).
2. Rebuild the current baseline before applying the candidate in scratch. If an accepted
   control fails, resolve that independent problem first. When a patch no longer applies
   uniquely, reconstruct its intent against the new input and recheck the prediction.
3. Compare the new trial to the **current unmodified baseline** before updating any state.
   Keep the old comparison for diagnosis. If needed, replay this small matrix.

| Comparison | What it isolates |
|---|---|
| Old baseline vs old trial | Reproducibility of the worker's gain |
| Old baseline vs current baseline | Changes introduced by intervening work |
| Current baseline vs current trial | Marginal effect of this candidate, including previously unrelated peers |

A changed score in an unproved neighbor is a clue. Loss of any accepted match, binding,
storage owner or other required guarantee blocks publication, even in an untouched file.
Compare identities. One gained and one lost function can leave the total unchanged.

**Publish** only through the current fresh gate, including any required link and test steps.
If inputs moved during the check, discard that verdict and retry on the new base. On
interruption use the project's recovery path. Confirm the post-publication state before
starting the next integration. Count only gains that survive this step.

## Choose work and measure the result

Use parallel workers only when authorized and supported in the current environment.
Check that workers can write only to their assigned scratch paths. Use the project's
available runner and resource limits. A working directory alone gives no isolation.

- Separate a new hypothesis from a new worker. A different approach to the same cases
  can expose a false diagnosis. In one four-arm trial on 44 parked functions, 33 distinct
  fixes were published. Many supposed allocator problems came from extra capture locals,
  switch statement placement or inline calls (`cyberstorm_recon@bb477ed:docs/status.md`).
- Compare approaches on the same starting revision and targets. Measure unique accepted
  gains after integration, lost peers, time and cost. A selected group of hard cases
  cannot establish a general ranking of models.
- Assign an independent review when evidence is shared or circular. A fresh build can
  reproduce the same wrong binding. Ask the reviewer for a counterexample or an
  independent source of the address.

## Measure cost and stop in time

- Count uncached, cached and output tokens separately. Codex includes cached tokens in its input number, Claude
  does not. Use the last cumulative counter of each session and drop repeated events. Apply prices later.
- Divide by bytes or functions that survive integration. Include failed workers and the supervisor.
- The class of target changes cost per match far more than the model does: up to 40 times in CyberStorm.
- Stop on stagnation, not on a fixed number of attempts: no new effective output, or a marginal cost
  above about three times the recent median.

**Record a failure so that it can be reused:** function, cause family, prediction, what would refute it, verdict
(refuted, inconclusive, blocked), source and tool hashes, and what new evidence would reopen it. It is not a
ban: CyberStorm wrongly withheld 55 functions because earlier reports existed.

## Avoid unnecessary infrastructure

- Queues, cards, epochs, reopen ceremonies or readiness gates.
- Attempt quotas or retry ladders.
- Model-tier escalation rules.
- Several competing status ledgers.
- Hot per-function transcripts.

Keep the pinned inputs, accepted source and technical checks when retiring process machinery.
Rebuild the baseline before attributing gains to a workflow change. The Icy Tower migration
retained 211 exact functions. The later gains required new source work
(`icytower_rerecon@d9f72e3:README.md`).

Add a coordination mechanism only after a real coordination failure. Remove it when the
concurrency that needed it ends. A lease database for duplicate-scope ownership can earn its place
during a large concurrent push (`gp`). It does not schedule work or establish equivalence.
