# Parallel agents

Parallelism multiplies throughput only when the work items really are independent. Otherwise it
multiplies conflicts and supervision cost:

- In one measured cohort, supervisor cost exceeded the combined worker cost (`stunts`).
- In one actor run, compile and compare took 7.7 s while coordination and reasoning took about
  36 minutes (`hercules`).

## When it helps

- Independent TUs, regions or library clusters with disjoint source files.
- Relocation-free leaf harvests. Hercules ran six private lanes and converged on 69 of 78 leaves.
- Read-only evidence gathering: inventories, toolchain acquisition, cross-version mapping, project
  surveys.
- Bounded hypothesis families on one target whose prediction is already stated.

## When it does not

- A shared blocker: a header set, ABI, compiler profile, data-ownership model or binder
  capability. Give it to one strong agent, then hand the answer back to the workers.
- A frontier that has drained into structural blockers. DuckTales Amiga retired its fleet at
  this point.
- Work whose integration cost exceeds its search cost (see above).

## Rules that survived across projects

- **Private scratch per worker:** `build/workers/<name>/` or a separate git worktree. Do not clone
  the whole repository per worker; one clone in DuckTales Amiga took 24 GB. Workers never edit
  canonical source, manifests or acceptance tools, and never commit.
- **One integrator** promotes through the fresh strict gate, resolves overlaps and commits. Shared
  headers and global symbol ownership have one owner. Make the integrator script fail closed:
  - check every step's exit code, not just the text of the last line;
  - refuse to start if the paths it will write have staged or untracked changes;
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
  - families tried, with output hashes;
  - peer regressions;
  - the candidate source or patch path;
  - one next discriminator.
- **Brief workers to extend shared mechanisms**, keep line endings, and return patches against a
  named HEAD. In DuckTales Amiga two workers solved the same dependency independently, and a
  CRLF rewrite turned 9 real edits into a 936-line diff.

## Model routing (local default; project AGENTS.md overrides)

| Work | Default model |
|---|---|
| Bounded mechanical work, inventories, compiler experiments, independent function or TU recovery | **GPT-6 Luna, xhigh** |
| Shared compiler, ABI or binding blockers, architectural uncertainty, cross-project synthesis, a stalled near-match that needs a new idea | **GPT-6.1 Sol, high** |

Hand the diagnosed work back to Luna. Do not escalate because a task is large or because the first
attempt failed. Do not run routine second-model reviews. The verifier is the reviewer. No project
has measured a strict-match advantage for any model tier.

## Local tooling

- Launch Codex workers with `cx`: `python ~/.codex-dashboard/cx.py run -n NAME -C DIR -m MODEL -e
  EFFORT < PROMPT.md`. Run each worker as a background task, always pass `-m`/`-e`, and never poll.
  The `codex-workers` skill describes this in full. `cx` writes only a label per session.
- `codex-dashboard` (`D:\Prog\codex_agents_monitor`) is a read-only observer of `codex exec`
  sessions. Nothing depends on it.
- The default sandbox confines a worker's writes to its `-C` directory. Point `-C` at the worker's
  scratch directory or worktree, not at the canonical checkout, when the worker must not touch the
  canonical source.

## Do not build

- Queues, cards, epochs, reopen ceremonies or readiness gates.
- Attempt quotas or retry ladders.
- Model-tier escalation rules.
- Lease databases.
- Several competing status ledgers.
- Hot per-function transcripts.

This evidence is consistent across seven projects (`stunts`, `icytower`, `simantw`, `overkill`,
`duke`, `sam`, `blood2`). Each built some of this machinery, then removed it while keeping the
technical controls. No project recorded a strict-match gain from it. Matching continued or improved
after removal: the Icy Tower restart went from 211 to 251 exact functions with a 4.5 MB tracked
workspace.

Add a coordination mechanism only after a real coordination failure. Remove it when the
concurrency that needed it ends. A lease database for duplicate-scope ownership can earn its place
during a large concurrent push (`gp`). It does not schedule work or establish equivalence.
