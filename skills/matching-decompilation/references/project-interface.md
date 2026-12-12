# Map the project interface

Use this when joining a project, setting up a new one or handing work to another contributor.
Map the operations below to existing commands in the local instructions or handoff. The
operation names are vocabulary for discussion. Reuse the local command names, arguments,
status labels and accepted-state file. Omit unsupported operations or identify what is missing.

## Minimum information for a new contributor

Record the branch and revision, working directory, target build, pinned profile, accepted
state, scratch paths, permitted writes and whether execution is allowed. Check local rules
before running any command, including tools that rebuild an index or update reports.

| Operation | Input and expected result | Side effects to identify |
|---|---|---|
| Baseline | Build ID and current inputs → accepted units by identity, storage owners and scope of proof | Separate read-only inspection, fresh validation and state refresh |
| Context | Build, TU and symbol or address → unique extent, caller contracts, bindings, prior attempts | Generated indexes, disassembly and restricted inputs |
| Trial | Candidate fragment, patch or TU plus pinned profile → first difference, resolved targets, peer and storage changes | Scratch objects, logs and caches |
| Check | Candidate on current baseline → complete fresh verdict, preserved claims and reason for rejection | Temporary writes and whether a real dry run exists |
| Publish | Reviewed candidate and current input identities → the project's canonical update | One writer, affected paths, tests and transaction boundary |
| Recover | Interrupted update and original identities → consistent state or explicit conflict | Only use the project's supported procedure. Preserve unrelated edits |

Keep each project's strongest native guarantee. A trial command returning zero may simply
mean comparison completed. Confirm the result field and the scope of checks in the tool
and its tests. A partial verifier cannot certify a wider scope by changing its label.

## Examples from two pinned revisions

These examples describe the interfaces at the cited revisions. Recheck the target checkout
before use. `F` stands for a function, `B` for a braced body and `T.c` for a candidate TU.

| Operation | Win32 COFF, TDM-GCC 4.4.1 | DOS PMW1, Watcom 10.6 |
|---|---|---|
| Baseline | Inspect `recovery.json`, verify with `python tools/verify.py --all` | Inspect `config/units.json` and `config/symbols.json`, run `python tools/verify.py` |
| Context | `python tools/context.py F --history` | `python tools/disasm.py F` and `python tools/xref.py F` |
| Trial | `python tools/search.py F B` in the original TU | `python tools/match.py T.c F` with a scratch TU and optional symbol overlay |
| Check | `python tools/promote.py F B --verify-only` | A trial can check object bindings. Full verification and tests belong to integration |
| Publish | `python tools/promote.py F B` manages source and state | Integrator updates source, bindings and unit registration, verifies and tests together |
| Recover | `python tools/promote.py --recover` for an interrupted transaction | No equivalent command established by the cited workflow. Protect the pre-change files before integrating |

See `icytower_rerecon@d9f72e3:README.md`, `icytower_rerecon@d9f72e3:tools/promote.py`,
`rayman_recon@d94c233:docs/MATCHING.md` and `rayman_recon@d94c233:AGENTS.md`.
A filename like `verify.py` alone tells you little about arguments, result semantics or writes.

## Test the map before scaling up

- For an existing project, trace a known pass and a known rejection through the authorized
  scratch path. Check which outputs change. If a body is frozen, use permitted fixtures or
  read the tests. Keep the distinction between inspected and reproduced results.
- For a new project, start with one known extent, one isolated compiler invocation and one
  independent comparison. Change a resolved target while preserving shape and length. The
  verifier must reject it. Add a lost-peer control when the first neighbors are proven.
  See [tested tool choices](reuse.md) and [proof levels](verification.md).
- Treat stale status and operative rules separately. At `icytower_rerecon@d9f72e3:AGENTS.md`
  the instructions still describe two equivalent bodies, while
  `icytower_rerecon@d9f72e3:recovery.json` records 253 strict functions. Report the recorded
  results and the discrepancy. A later result does not authorize edits to frozen source.
