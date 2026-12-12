# Recovering a shared helper

Use both directions. A repeated operation in readable source can reveal a missing abstraction
even in an exact caller. An unusual instruction sequence can expose a helper no reconstructed
caller expresses yet. Neither repetition nor a single successful extraction establishes origin.

## Nominate from the source

- Compare callers that perform the same operation on the same owner. Look for an otherwise
  high-level function reaching inside another type, repeating a flags test, navigating the same
  list or manually clipping the same range. Include an exact caller and a counterexample if
  available. Read them without changing them.
- Describe the operation independently of its spelling. List inputs, output width and
  signedness, memory touched, evaluation order, side effects and early exits. Check whether
  two similar predicates disagree at an endpoint or use different widths.
- Distinguish an ordinary expression, a macro, a header intrinsic, an inline function and
  a remaining out-of-line call. For instance, a two-use macro can read a volatile argument
  twice while a by-value helper samples it once. Trace the reads on each path. Check headers
  and library versions before attributing the pattern to the application.

## Nominate from the binary

Look for recurring fixup-free windows, initially around 12 to 20 bytes when appropriate.
Group by distinct caller and TU. Validate every hit against decoded instruction boundaries,
operand widths and proved function extents. Exclude data, padding, duplicates from folding
and hits straddling a boundary. Compare prevalence in accepted and blocked callers.
A pattern concentrated in blocked callers is a promising lead. A hit in an exact caller lets
you inspect a known way to produce it.

Record constant setup, register choices, jump distances, result materialization and what
survives the sequence. Test a normal language idiom, an intrinsic with the original header
and a library implementation before inferring a custom register contract.

## Predict a caller you did not use

1. Infer a candidate contract from independent sites. Reserve a caller with a value live
   across the operation. Predict its argument setup, spills, reloads, frame and result use.
2. In scratch, change just the declaration or expression under test. Compare the full callers
   and their bindings, including code outside the common window. A correct inner sequence
   with a wrong caller suggests a missing contract or an accidental match.
3. Try a negative control that separates the alternatives. If it makes no observable
   difference, leave that part unresolved. With no independent caller, report the limitation.
4. Apply the project's assembly and header policy. A repeating byte string gives no license
   to paste machine code. Recheck every consumer and any out-of-line copy before integration.
   Keep the evidence even when a frozen caller cannot be rewritten.

## Why the surrounding code matters

In the Rayman Watcom 10.6 profile, a shift helper's advertised clobbers included all of
`CX`. Restricting that declaration to `CL` changed the frame. A copy sequence reproduced its
inner bytes while complete callers still differed. Two apparent ordinary C counterexamples
to a separate min/max pattern were a 16-bit operation and an out-of-extent hit.
See `rayman_recon@d94c233:docs/COMPILER.md` and [Watcom profiles](compilers/watcom.md).
Keep these project-specific assembly findings separate from an ordinary C helper hypothesis.
