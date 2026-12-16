# Assemblers and assembly-origin programs (TASM, MASM, NASM)

Provenance keys (see `../sources.md`):

| Key | What it covers |
|---|---|
| `pre2` | TASM 1.0 + TLINK 2.0 hand-written MZ |
| `overkill` | TASM 1.0 + TLINK 2.0 hand-written MZ, multi-stage packed |
| `lemmings` | NASM flat image of a PKLITE-unpacked program |
| `dave` | TASM 2.0 alongside Turbo C++ |
| `empires` | TASM 1.0 alongside Turbo C 2.0 |
| `kegg` | TASM 3.1 alongside Watcom |
| `sam` | TASM 1.0 alongside TP 5.0 |
| `dostales` | MASM 5.10 |

## When the target is assembly-origin

- **Signs:**
  - an author credit;
  - custom register and global ABIs with no frames;
  - flag-returning helpers;
  - code that no candidate compiler reproduces under controlled probes;
  - an engine with no C runtime.
- **Reconstruct with a real assembler and linker path when the oracle is a linked executable.**
  That means readable `.ASM`, then OMF, then the historical linker, then a natural MZ. The proof
  needs segment order, OMF fixups, linker placement and header behaviour, not just instruction
  bytes.
- **Forcing C onto it fails.**
  - Overkill tried Turbo C 2.0 and MSC 5.10 on ten routines, with 365,280 checks. Ordinary C
    matched none. Four matched only after ABI and layout specialization that was almost as
    detailed as assembly.
  - Its project then deleted 324 files of C-matching and analysis machinery, kept one maintained
    assembly source and one exact verifier (`fe7f4bb`), and closed.
- **C can come later, as a separate behavioural translation.** Verify it against the assembly
  oracle by differential testing. It is never a byte-matching claim.
- **Modern names are fine.** Original names and module cuts are rarely recoverable. Relocation
  grouping and padding give a lower bound on the module count, not the original files. Stop module
  archaeology when the boundaries are not unique.
- **Keep unknown bytes explicit.** Leave them as labelled UNKNOWN `db` spans in the source.
  They count as debt, never as matched code or data. Reject `INCBIN` of original bytes. Make the
  verifier *fail* when UNKNOWN is non-zero once the project claims full classification. The verifiers
  of Overkill and Pre2 only report it.
- **A bootstrap generator is disposable.** Decoding the image into source and using explicit
  bytes where the assembler re-encodes differently can produce the first exact image. Freeze that
  output as maintained source and delete the generator (Pre2 `8f21cee`).

## Assembler identification

Assembler versions often cannot be told apart:

- TASM 1.0 to 2.01 and MASM 4.0 to 5.1 were byte-identical on the Secret Agent probes.
- Stunts' sampled routines matched MASM 5.00/5.10/5.10A and TASM 1.0/1.01.

Report the result as a reproducing choice unless a discriminator exists. Discriminators that
worked:

| Discriminator | Example |
|---|---|
| A forward same-segment far call | TASM 2.0/2.01 emit `PUSH CS; CALL near; NOP`. TASM 1.0/1.01 and tested MASM versions do not. `/m2` multi-pass removes the NOPs and breaks both modules, so single-pass is required (`dave`) |
| Fixup emission order | MSC emits descending fixups within a LEDATA, while tested MASM and TASM emit ascending, so a descending run in an "assembly" module may be compiler output. TC native output is descending against TASM ascending. MASM 5.10A changed WLINK fixup order where TASM 3.1 did not (`kegg`) |
| Encoding forms | MASM 5.10 needs explicit `JMP SHORT` or it pads a NOP (`dostales`) |

## TASM 1.0 quirks (pre2, empires, overkill)

- A forward `jmp` without `short` emits `EB xx 90` (single pass).
- `jmp near ptr` to an in-range backward target still emits the short form. Use an explicit
  encoding when the original is long.
- `mov reg, DATA` before DATA is declared emits a NOP. Writing `seg DATA` avoids it.
- `even` pads with NOP (`90`). Inter-module word-alignment bytes of `00` come from TLINK. Use this
  to tell assembler padding from linker padding.
- Bare numeric memory brackets can assemble as an immediate. A typed `EXTRN` in a comma list may
  bind only the last name. FIXUPP order follows the order of emitted contributions.
- A forward far reference inside a module emits its fixup late, which puts a few sites out of order
  (2 of 123 in Overkill). Compare the relocation set strictly and the order diagnostically, and
  record the five-byte whole-file difference instead of hiding it (`pre2`).
- When C uses MSC's C model, the assembler adds the leading underscore to a public. Underscoring
  by hand gives the wrong public even when the code matches (`dostales`).

## Linker behaviour

- **TLINK 2.0** emits fixups by object, then by segment within the object. Relocation-table blocks
  therefore show module groupings. Pin source order with a `sources.txt` or response file.
- **Run TLINK under the upstream i86 MS-DOS Player build** when linking about 20 or more objects
  (see `../toolchain.md`). Overkill and Pre2 use a separate i86 player for TLINK, for the same
  reason.

## NASM flat images

NASM `-f bin -O0` emitting the full image is a good semantic oracle when there is no linker stage,
for example Lemmings' PKLITE-unpacked program. Two limits:

- It does not establish the original assembler, OMF or linker ancestry.
- Where NASM picks a different valid encoding, the source needs annotated `db` encoding exceptions:
  1,567 in Lemmings. These are an *encoding* workaround for an unidentified assembler, not copied
  code. Identifying the historical assembler would remove them.

Prefer the historical assembler when it can be found.
