# Borland Turbo C 2.0 and Turbo C++ 1.00 (DOS, 16-bit OMF)

Projects:

- Empires: TC 2.0, compact model, full image.
- Duke Nukum: TC 2.0, large model, three full packed EXEs.
- Dangerous Dave: TC++ 1.00, small model, full packed EXE.

Tools in `C:\tools`: `borland-turbo-c-2.00-empires`, `turboc-2.00-full`, `borland-turbo-c++-1.00`,
`tasm-*`, `lzexe-0.91`.

**TC 2.0 and TC++ 1.00 differ in several layout and allocation rules. Re-measure before you
transfer a rule between them (Dave's catalogue lists the failed transfers).**

## Identification

- **The runtime copyright string identifies the C++ release.** Dave's `Turbo C++ - Copyright 1990
  Borland Intl.` rejected TC++ 1.01 and BC++ 3.0. The OMF comment record of a fresh probe also
  says `TC86 Borland Turbo C++ 1.00` (`dave_recon@17f9682:docs/toolchain-identification.md`).
- **The startup object and library give the memory model:**
  - `C0S` + `CS.LIB` for small (Dave);
  - `C0C` + `CC.LIB` for compact (Empires);
  - `C0L` + `CL.LIB` for large (Duke).
- **Profiles that reproduce output.** Each is per project; none is historical proof unless noted:
  - Empires: `tcc -c -mc -1- -f- -N-`, plus `-B` and `-k` per unit where inline assembly explains
    them (`empires_reconstruction@9f9adaf:layout/toolchain.json`).
  - Duke: `tcc -c -ml -Z -G -O -1- -f- -K`. The project labels these flags a HYPOTHESIS taken from
    an external Duke1Decomp `BUILD.BAT`, although individual effects were measured
    (`duke1_recon@9ba0d12:docs/turbo-c.md`).
  - Dave: `tcc -c -ms -1- -f- -N -G`. Disabling `-G` breaks five real cases. `-O` removes the
    observed `EB 00` jumps. `-K` zero-extends char instead of using CBW
    (`dave_recon@17f9682:docs/compiler-behaviors.md`).

## Codegen and layout rules

| Rule | Context | Effect | Status |
|---|---|---|---|
| Inline `asm` restarts the whole C unit through TASM | TC 2.0, TC++ 1.00 | C and assembly share one TASM-produced object. Branch relaxation differs from the native writer. Neighbouring functions change. In TC++ 1.00, automatic register locals are disabled in the function that contains the `asm` | Verified in both. Empires `GAME.C`: replacing an `asm sti` with an intrinsic broke `TURNLOOP`/`LVLDRV` (`empires_reconstruction@9f9adaf:docs/current/tu-structure.md`) |
| Symbolic SI/DI references in inline assembly add saves | TC 2.0 compact | The compiler emits save and restore even where hand assembly would not. Near and far declarations select MOV versus LES/ES | Verified. This is why the Empires runtime moved to standalone TASM (`empires_reconstruction@9f9adaf:docs/current/tasm-reconstruction-rules.md`) |
| Native TC FIXUPP order versus TASM | TC 2.0 + TASM 1.0 + TLINK 2.0 | Native Turbo C emits fixups in descending order. TASM emits them ascending. TLINK keeps object, then FIXUPP order. The relocation order therefore reveals which route built a unit | Verified (Empires MUSIC). Never sort fixups |
| Definition order decides near or far calls | TC 2.0 large model | A callee defined earlier, or static, gets `push cs; call near`. A later, public or cross-TU callee gets a far call | Verified (`duke1_recon@9ba0d12:docs/turbo-c.md`) |
| `_DATA` order | TC 2.0 / TC++ 1.00 | Definitions in source order, then local aggregate images, then the literal pool in order of appearance. Duplicate literals stay duplicated. Initialized data of each TU precedes its literals | Verified (Duke, Dave) |
| `_BSS` order is a hash of the identifier | TC 2.0 | Key `(first + 4*last + 32*length) mod 1024`. Ties follow first declaration or use | Verified (Duke). Duke keeps neutral `d_XXXX_` storage names and adds readable macros |
| `_BSS` order is a hash of the identifier | TC++ 1.00 | Key `(n[0] + 256*n[1] + 8*n[len-2] + 64*len) mod 1024`; a one-character name sorts by its first character. Ties follow first appearance. Non-char objects are word-aligned | Fitted on about 800 names, confirmed on 12 fresh units (`dave_recon@17f9682:tools/bss_names.py`). The TC 2.0 key and declaration-order hypotheses were refuted |
| Register allocation | TC 2.0 | Loop-weighted use counts pick SI then DI. Ties go by declaration order | Verified (Duke) |
| Register allocation | TC++ 1.00 `-G` | Weighted uses fill SI then DI. **Ties favour the later declaration.** An explicit `register` wins. With `-G`, loop use can promote parameters | Verified. The TC 2.0 tie assumption was refuted |
| Switch jump table | TC++ 1.00 | Four or more cases with range ≤ 3n+1 emit a CS-relative table in `_TEXT` after the return. Otherwise a split or a compare chain | Verified with lab cases plus `F_6D64` |
| Tail merge and `-Z` | TC 2.0 `-O`/`-Z` | Identical tails merge. `-Z` can suppress an AX reload. Source `goto`s and expression shape can preserve the original code | Verified (Duke) |
| Far arrays | TC++ small model | Each far object gets its own paragraph-aligned `FAR_DATA` segment at offset 0 | Verified (Dave) |
| Caller cleanup | TC++ 1.00 | With `-G`, a 2-byte cleanup is emitted as `inc sp; inc sp` | Verified |

TC++ hypotheses that Dave refuted (`dave_recon@17f9682:docs/compiler-behaviors.md`):

- declaration-order BSS;
- "char arguments always use CBW";
- "only dense switches get tables";
- "`-a` aligns functions";
- "`-Z` changes code by itself".

## Linking and packing

- **TLINK 2.0.** Object order, then FIXUPP order. Inter-module alignment uses zero fill. The
  nmlgc MS-DOS Player fails with about 20 or more objects; use the upstream i86 build (see
  `toolchain.md`).
- **TLINK 3.0.** Dave links with `/m /c`.
- **Duke's link order:** `C0L`, `TOOLBOX`, `GAME1`, `GAME2`, `CL.LIB`.
- **LZEXE 0.91 repacks deterministically.** This closed Duke and Dave at the packed-file level.
  Run it in DOSBox-X.
- **Empires has one remaining FIXUPP-order adapter.** It is checked and limited to subrecord
  reordering, for one arithmetic module. It is documented as open debt, not as source
  (`empires_reconstruction@9f9adaf:docs/exact-structural-link.md`).

## Lessons

- **Episode builds share source.** Duke builds all three episodes from one source with
  `-DEPISODE=n`. Each episode is still a strict target.
- **Duke went from bootstrap to three exact packed EXEs in about 6 hours of commit time.** It used
  TU builders, then a natural TLINK and LZEXE, then deleted its scaffolding (`d2cc7e4`).
- **Dave moved from 85 per-function files to three real TUs** once `_DATA` order, the `_BSS` hash,
  public sets and TLINK composition were solved. Isolated functions could not prove that layout.
