# Reviewing the source of a match

Answer two questions for the same source revision, target and compiler context.

1. What did the project's verifier establish? Preserve its exact result and scope.
2. Which parts of the source does the evidence support? Record the weakest material assumption,
   where it occurs and what could settle it.

Keep this assessment in the existing provenance notes or handoff. Never rewrite a match ledger
to add these labels. A project may require both checks before publication. Report the two
counts separately over the same population, with unreviewed bodies visible.

## Review a candidate or audit an exact body

Start with the change or the unexplained construct. For a wider audit sample both easy and
hard exact bodies, including callers of a blocked helper. Read the actual preprocessed
declarations, the surrounding scope and at least one consumer. Respect frozen bodies. Return
a finding and a scratch comparison when permitted. A review does not authorize a cleanup.

| Assessment | Evidence and action |
|---|---|
| Supported | A named feature follows from debug types, surviving source of the right version or another independent constraint. Say which feature. A local name alone cannot establish its initializer. |
| Plausible | Ordinary source for this dialect explains the observed behavior and callers. Record alternatives that compile identically when they matter. |
| Steered | Some construct exists to influence emission alone. Identify the mechanism, test its removal and check local policy before considering it for publication. |
| Needs review | An unresolved alias, lifetime, declaration or side effect could make the source wrong. Give a counterexample or a test. Keep it open even if the bytes agree. |

Record more than one finding if needed. For a summary count each body once, taking open review
before steering, then plausibility, then support. Keep the scope of any supporting evidence
explicit. A pending review never upgrades or erases a binary result. Prohibited constructs
still block a new publication regardless of these labels.

## Which checks does this edit need?

- **Notes outside build inputs.** Check the claim against its evidence. For an edit in source
  assume the output can move, even for comments, names and formatting. Check line macros,
  stringization, debug records, name-dependent storage and the source encoding.
- **Claim about a name, type or relationship.** Identify its basis. Keep an honest placeholder
  when several readings fit. Check widths, signedness, access alignment, object lifetime and
  the meaning of any pointer adjustment. Prefer one declaration per compatible interface.
  Preserve demonstrated per-object differences explicitly. See [C++ recovery](cpp-recovery.md).
- **Change of expression or control flow.** Compare reads, writes and calls on each successor
  and at the join. Try overlapping inputs, signed boundaries, early exits and changing volatile
  values. A prettier expression can change how often an argument is evaluated.
- **Suspected steering.** Remove the construct alone in scratch. Predict the first changed
  instruction or compiler decision. Check whether it could execute, change evaluation count,
  depend on undefined behavior or mask a bad type. Compiler deletion alone answers none of
  those questions. Search for a genuine declaration, header or lifetime with the same effect.
  Keep the exact steered body as a separate, reproducibly verified class instead of discarding it,
  and revisit it when a model or type recovery changes. A pointer used for one field only, the
  others read directly, was masking an incomplete record type: recovering the 44-byte record gave
  the natural match (`ignition`, `ignition_recon@003a449:docs/decisions.md` D12).
- **Publication.** Re-run the ordinary fresh gate for any build input. Reject byte carriers,
  fabricated fixups and any device forbidden by the project. Original hardware access,
  documented assembly and normal era-specific idioms need evidence in context. A token search
  for `volatile`, `goto` or a cast can only nominate a site for review.

## Worked assessment

In `icytower_rerecon@d9f72e3:FREEZE.md`, `play` has 17,420 exact bytes under the pinned
TDM-GCC 4.4.1 profile. Debug information supports a local named `drew`. Separating drawing
from presentation explains its use. Two redundant conditions changed comparison operands
before GCC deleted them. Record the body as exact and steered, with the conditions identified
in `icytower_rerecon@d9f72e3:evidence/observations.json`. The original C spelling remains open.

By contrast, the repeated volatile test in `draw_frame` skipped a reachable pose. That was a
logic error. A redundant-looking condition is a hypothesis until both paths have been traced.
See [the paired controls](matching-loop.md#reopen-a-near-match-with-an-independent-check).
