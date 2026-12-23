# Template search

Use this when the program is right, the cause lies in the body, and several natural spellings could combine.
You write the alternatives. A search compiles thousands of combinations and scores them against the original
code. Start from the shared one, `matchkit/` in ai_decomp: `python scripts/registry.py show template-search`,
and `show watcom-batch` or `show msvc-batch` for the compiler side. For edits without a template: `show edit-search-rayman`.

## Before you search

Each of these has ended long searches that could not succeed.

1. **Check the program.** Compare reads, writes, calls and constants: `matchkit.solve.check` does it in a second. Where it names something, 1 of 28
   past drafts closed by search, else 1 of 4. A search gains bytes with wrong code.
2. **Check the original for reads of unset values** (`registry.py show unset-read-scan`). No correct body matches
   such a function without knowing the bug.
3. **Check the context.** Shift the declaration count with filler in scratch. If the residue moves, work on headers,
   types and order.
4. **Prove the batch.** Compile every accepted function of the unit in the batch form. Each must score 0. An open function must
   also stand [where the original has it](matching-loop.md#one-iteration).

| Compiler | Faithful batch | Not faithful |
|---|---|---|
| Watcom 9.5, 10.6, 11.0 | Renamed copies in one file, at the function's own place, each in its own code segment | Copies in `_TEXT`: they share return tails |
| VC5 SP3, RTM | One complete file per candidate, many files per `cl` run | Renamed copies in one file, precompiled prefix, a file cut off behind the target, headers already expanded (3 % of functions change) |
| Others | Unknown. Measure, or compile one at a time | |

Watcom numbers come from three projects, VC5 numbers from 4,060 accepted functions of Blood II. Measure your own unit
with `tools/probes/watcom.py` in ai_decomp, or score its accepted functions with `matchkit/compile/msvc.py`. A function that ends in the return tail of a *later*
function cannot be batched on Watcom; for an earlier one the batch brings the neighbour along.

## Write the template

Start from the best correct body. `[[a~~b]]` is a choice, `[[x=a~~b]]` names it, `[[x?c~~d]]`
elsewhere follows it, and `<<` with `>>` on their own lines encloses declarations whose order is free.

```c
<<
int i, total;
[[walk=struct node *p;~~]]
>>
total = 0;
for ([[walk?p = list; p; p = p->next~~i = 0; i < count; i++]]) {
    [[total += size(i);~~total = total + size(i);]]
```

- **Offer only source that a programmer of the time could have written.** No statement without effect, no test that
  is never true, no cast without a reason.
- **First compare the two disassemblies yourself.** A null test, a loop that is not rotated or a constant of another width is
  read off, not searched for. `RunClientApp` in Blood II closed after four such corrections and 231 versions.
- **Fix what is proven.** Offsets, targets and constants are text, not choices.
- Put what the evidence favours first, and note the reason for each alternative outside the template.
- Tie choices that only make sense together, such as a declaration and its use.
- **Edit inlined helpers with their caller.** On Watcom 9.5 three of four hard fixes needed it: `checkhitswitch` stayed
  at score 204 with its own body alone and closed with its two helpers. Several functions go into one version as
  `@@ name` sections, and each is compared.
- Good sources of alternatives: accepted functions with the same instructions at the difference
  (`registry.py show accepted-lookalikes`), an `/Od` or console sibling, and earlier partial candidates.
- Start with five to fifteen choices around the first differences. Compile each alternative once alone.

- **Try the simpler text of a helper that already matches**, when its caller does not. Workarounds in an accepted helper can
  be what blocks the caller: `operatefta` in Lame Duke closed when two of them left `minitext`.

On Watcom, when only stack homes differ, compute the declaration order first (`registry.py show
watcom-home-order`).

## Run and read it

Use a small population (4x4), a compile budget and three seeds. Score aligned instructions. Differing bytes alone
lead to bodies of the right size with wrong blocks.

| Result | Meaning | Next |
|---|---|---|
| Exact in the batch | A candidate | Confirm in the real file, with all accepted peers and every image that uses it. A peer that never matched may change |
| Some instruction was never produced | An alternative is missing there | Reread that line of the original and change the template |
| All produced, never together | Coupled choices | More seeds or a larger population. Or fix the choice that gives a missing instruction, even when the score rises, and search the rest: one Rayman function went 30, 147, 0 that way |
| The best body is close and nothing moves it | It may be a dead end | Write a new body from the disassembly, with the spelling of accepted siblings. Three Rayman functions closed so; one had been at score 10, the plain body went from 256 to 0 |
| No choice moves the residue | The cause is outside | Headers, types, inline helpers, order |
| Each spelling of a helper closes other callers | The helper is not found yet, or the context decides | Require all callers at once. Do not trade one for another |
| An alternative never compiled | A wrong name or type in the template | The report quotes the compiler |
| Few distinct outputs | The alternatives are inert | New structure, not more versions |

A template that contains the answer closed within about 1,000 to 4,000 versions in MDK's held-out test. After about
50,000 do not search on. **Before you report a negative, plant a known answer** in the same setup and see it found.

## After a hit

1. Compare all exact versions. A choice that they share is needed. For the others take the most natural form.
2. Remove one unusual construct at a time and keep what is not needed for the match.
3. Review the [source](source-authenticity.md), and run the ordinary gate.
4. Record the template, seeds, versions, distinct outputs and verdict. Record failures too: print them in the next
   packet for this function.

## Without a template of your own

`matchkit/solve.py` writes it from the body and searches: types, scopes, locals added and removed, loop, branch and switch forms, order of
statements and operands, then single edits that change the program (`registry.py show auto-template`). Use it first on every body that is not exact.

1. Run it for a few minutes. About one in four past near misses closes this way without reasoning, most of them within 30 seconds. So do
   not wait for hours: if nothing closed, the report is the result. One round of reasoning on it, one more run, then take another function.
   It also tries edits that change the program, such as another argument, a constant or a missing call of the original. Read what it found
   as a claim about the original, not as a spelling.
2. It looks at inlined helpers by itself. A helper that is exact alone can still be wrong where it is expanded, and then its call is the line
   that differs in every caller. `compile/inline.py` lists what is expanded where.
3. Read the report. An instruction never appeared: first compare reads, calls, arguments and constants with the original, because the
   program is wrong more often than a form is missing. Then add the form to the template by hand. Nothing missing, only stack places:
   `registry.py show watcom-home-order`.
4. If you know the kind of change, say it: `settings={'likely': {'loop': 5, 'order': 0}}`. Take it from the difference in this function.

On a new compiler or project run `tools/probes/coverage.py` on the accepted functions. It lists constructions that matched code uses and
the template cannot write, and with `--exe` those that never change the code.

The edit search changes one thing at a time and merges improvements. It helps when the body is nearly exact and
you cannot name the alternatives. It needs a flow-based check that every local is set before use, because
`if (x) a = 1; f(a);` can score better than the correct body. Single random rewrites at one compile each closed
almost nothing on hard VC5 functions: `registry.py tried vc5`.
