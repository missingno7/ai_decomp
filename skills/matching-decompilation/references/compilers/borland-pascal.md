# Borland Turbo Pascal 5.0 / 6.0 / 6.01 and Borland Pascal 7.0

Projects:

| Project | Toolchain | Result |
|---|---|---|
| Secret Agent | TP 5.0 + TASM 1.0 + LZEXE 0.91 | Accepted with residue |
| CERVII | TP 6.0, real mode | Full image |
| Arabela | TP 6.0 + LZEXE 0.90 | Full packed file |
| M602 | TP 6.01 + Turbo Vision 1.x, FBOV overlays | In progress |
| T602 3.1 | BP 7.0 `-CP`, 16-bit DPMI NE | In progress |

Tools in `C:\tools`:

- `borland-turbo-pascal-5.00`
- `tp55`, `tp6`, `tp601`
- `bp70`, which includes the RTL and TV sources and TASM 3.2

## "TP6" is not one environment

| Version | Distinguishing evidence |
|---|---|
| TP 6.0 | 233-byte startup diagnostic, Graph offsets and game-routine fingerprints (CERVII) |
| TP 6.01 maintenance (1991-06-11) | Banner still says 6.0. Three SYSTEM changes: allocator exits, stack carry guard, empty-substring `Pos`. 1983,91 copyright. TV code can be older (1990 `TView.CalcBounds`) |
| BP 7.0 protected mode | `RTM`/`DPMI16BI` bytes match the disk set. A fresh `BPC -CP` gives the exact 3,646-byte MZ stub and NE fields |

Path-helper length separates releases: the same routine is 34 B on TP5.5, 32 B on TP6/6.01 and 29 B
on TP7.

Six common RTL routines do not separate TP 5.0 to BP 7. Use version-specific routines, startup code
and real game functions. TP 5.5 fails four byte-level `MemAvail`/`MaxAvail`/`Insert`/`Delete`
discriminants in Secret Agent.

References: `cervii_recon@8390a56:docs/STATUS.md`, `m602_recon@eb542b7:docs/notes/compiler_id.md`,
`t602_recon@3c87a8c:docs/notes/compiler_id.md`, `sam_recon@30228ae:docs/compiler.md`.

## Rules

| Rule | Context | Effect | Status |
|---|---|---|---|
| Unit and code order | TP 5.0 smart linking | Program first, then units in reverse dependency order, then System. Initialization runs in reverse dependency order. DS layout follows code-unit order, not init order | Verified (Secret Agent skeleton) |
| Body and literal placement | TP 5.0 / 6.0 | Bodies follow definition order. Unused routines vanish. A routine's short-string literals can sit just before it in CS. Nested routines come before their parent, take a hidden parent-frame link, and are absent from MAP publics (use MAP line records) | Verified |
| Typed constants and globals | TP 5.0 / 6.0 | Initialized typed constants precede variable blocks. `$A+`/`$A-` plus declaration order fix the offsets. Never add manual padding | Verified (CERVII: 4,192 initialized bytes; Arabela: main `$A-`, unit `$A+`) |
| Check switches | TP 6.0 / 6.01 / 5.0 | `$R+` adds range checks (an `Integer` timer gets an extra sequence; `Word` does not). `$S+` adds stack checks. `$G+` gives `enter`/`leave` and `push imm` | Verified. M602 `$R-$G-` gives 61 B, `$R+` gives 79 B and `$G+` gives 53 B |
| Per-unit directives | TP 6.01 (M602) | Resident code samples use `$S-`, while some overlays keep `$S+` | Verified per sample. Not a global rule |
| Statement form matters | TP 6.0 | `Round` versus `Trunc` and `Write` versus `WriteLn` change call sites | Verified. A masked probe missed these and the whole-image comparison caught them |
| Integer width | TP 6.0 | 16-bit `word` arithmetic wraps before widening. Keep the original width instead of casting to `LongInt` early | Verified (Arabela) |
| Calling convention | TP 5 / 6 / 7 | Far Pascal routines push arguments left to right and clean up with `RETF n`. Interface routines stay far. Same-segment helpers may use `PUSH CS; CALL near` | Verified |
| BP7 unit packing and DS order | BP 7.0 `-CP` (and `{$S n}`, default 16384) | Whole units packed first-fit into code segments of at most `n` bytes incl. the 2-byte self-segment-number header; units visited in reverse depth-first postorder of first-use dependencies (not the plain reverse `uses` list); only units of the same `$C` attribute class share a segment; no padding between units. DS: 16-byte prefix, then every unit's typed constants (incl. VMTs) in visitation order, then every unit's variables in the same order, independent of code placement. Some unit cuts are provably non-unique (byte-identical EXEs from different splits) | Verified by probes (`t602_recon@b112956:docs/notes/linker.md`) |
| Unconstrained directives | TP 5.0 | `$A/$D/$E/$L/$N/$O/$V` often cannot be inferred because the compared instructions do not depend on them | Verified as "not inferable". Do not overstate them |

## Libraries and overlays

- **Match RTL, Graph and Turbo Vision per routine, not per unit.** M602 combines the TP 6.01 RTL
  with 1990 TV methods and customized drivers, so whole-TPU reuse would regress it. Report library
  coverage separately. T602 builds address-taking reference probes from the shipped RTL and TV
  source.
- **Partial BP7 harnesses.** Challenge both relocation targets and out-of-range near calls
  with a stub at the expected address. The [NE checks](../reuse.md#ne-bp7-and-pascal-harnesses) cover the different
  identity checks in the Jazz and T602 comparators.
- **FBOV overlays (`$O+`).**
  - **Where the overlay data lives.** It can be an external `.OVR` file or appended to the EXE.
    M602 starts its FBOV block right after the MZ-declared extent, followed by an unidentified
    resource tail. Check the bytes after `e_cp`/`e_cblp` for the `FBOV` marker before you assume
    a separate file. Never trim the oracle at the MZ extent.
  - **Parse it.** Read the stub and descriptor tables and the overlay fixups. Match candidate
    overlay entries through MAP segment names from probe builds. Overlay ordinals are not
    identities.
- **How a TP 6.0 versus 6.01 claim is earned.**
  - **Strings and Turbo Vision show only the family.** Banners, copyright strings, FBOV and TV class
    names say "Borland Pascal family", nothing more.
  - **The release is separated by compiling probes against each candidate's SYSTEM unit.** The
    three 6.01 changes (allocator exit paths, the stack carry guard, `Pos` with an empty substring)
    plus the 1983,91 copyright string separate them. Match the target's resident System code byte
    for byte (`m602`).
- **Object holes.** TP 5.0 undefined `DB ?` storage can contain compiler buffer reuse, which makes
  it historical-state dependent. Secret Agent left 89, 80 and 31 bytes as documented residue and
  did not pad them.
- **LZEXE header loss.** LZEXE changes the MZ allocation fields. Arabela derived the TP allocation
  formula with a probe and then got a raw-identical packed file.

## Execution

- TPC, TASM and BINOBJ run under MS-DOS Player.
- **BPC 7.0 runs under MS-DOS Player** when `RTM.EXE` and `DPMI16BI.OVL` sit beside it (RTM supplies
  the DPMI host): about 0.08 s per compile, byte-identical EXE/MAP/TPP to DOSBox-X (0.7-0.9 s), which
  stays as fallback. TPP/OBJ embed the source time: round staged source mtimes to even seconds.
  A run that prints only the RTM banner and produces no output must fall back
  (`t602_recon@b112956:tools/bpc.py`, `C:\tools\dos-backends\REPORT.md`).
- `-GD` produces a detailed MAP.
- Use `-X` switch syntax from Git Bash.
- Preserve literal bytes and identify each consumer's encoding separately. In T602 3.1,
  observed UI literals follow KOI8-ČS while dictionary alphabet tables use Kamenický.
  Check rare characters against shipped fonts. Original source-file encoding remains open
  (`t602_recon@3c87a8c:docs/notes/encoding.md`).
