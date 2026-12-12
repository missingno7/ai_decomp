# Bootstrap examples

Two short walkthroughs. The targets are hypothetical; the decisions are the point.

## A. DOS 16-bit game, `GAME.EXE` 60 KB, LZEXE-packed

**Hour 0–2: reconnaissance.**

- **Pin the oracle.** Hash every copy: the CD, the installed copy, a shareware episode. They
  differ, so the registered v1.1 is the primary and the rest are secondary.
- **The header says LZ91.** Write or adapt a decoder. Check it by running the original stub at two
  load segments, and lock the packed hash, image hash and relocation set. LZEXE sorted the
  relocations, so record that their order is unobservable.
- **Strings:** `Turbo C - Copyright 1988 Borland` and a `ProGraphx` banner. So the target is
  probably Turbo C 2.0 with a third-party graphics library. Check `C:\tools\CATALOG.md`:
  `turboc-2.00-full`, `tasm-1.00` and `lzexe-0.91` are already there.
- **Search for related evidence.** An earlier episode exists, and a community disassembly with IDA
  addresses. Note the address convention. Search archive.org for a source release and find
  nothing; write that down as a negative.

**Hour 2–4: toolchain and verifier.**

- **Identify the runtime first.** Compile `C0L` and `CL.LIB` members and compare whole members.
  The large-model runtime matches, so the model is large.
- **Test the packer immediately.** Repack the unpacked oracle with LZEXE 0.91 under DOSBox-X.
  The packed hash is identical, so closing the packed file only needs an exact unpacked image.
- **Write a verifier of about 500 lines:**
  - a `tcc` wrapper running under `C:\tools\nmlgcdos\msdos.exe -e -v5.00`, with a fresh scratch
    directory and a pinned environment;
  - an OMF reader;
  - a strict component comparator;
  - `accepted.json`;
  - `validate.py`.

  Write no queue and no dashboard.

**Hour 4 onward: matching.**

- **Pilot.** Pick three relocation-free leaves. One matches with `-ml -O -Z`, and another differs
  only in SI/DI choice. Load `references/compilers/borland-c.md`: TC 2.0 allocates registers by
  loop-weighted use counts. Swapping the declaration order matches it.
- **Library code.** The graphics library is hand assembly shared with another game. Write it as
  TASM source and verify it through OMF fixups.
- **The global BSS offsets are scrambled.** The compiler file says TC 2.0 orders `_BSS` by a hash
  of the name. Keep neutral storage names that satisfy the hash and add readable macros.
- **Move to translation units.** Once two TUs are complete, link `C0L` + TUs + `CL.LIB` with TLINK
  under the upstream i86 player (more than 20 objects). Then compare the image and relocation set.
  Then pack with LZEXE and compare the hash.

Parallel workers are used only for disjoint TUs once the verifier exists, with one integrator.

## B. Win32 game, `GAME.EXE` 500 KB, 1997, no debug directory

**Reconnaissance.**

- **Hash and diff the variants.** The installed EXE differs from the InstallShield member by one
  byte (a no-CD patch), so the archive member is the oracle.
- **Read the PE.** Linker version 5.0, no Rich compiler entries, an MFC 4.2 static RTTI string,
  DirectX 5 GUIDs.
- **Look for related evidence:**
  - a 1999 sequel with a released source tree;
  - a PlayStation version with a symbol-bearing debug build;
  - an earlier demo.

  Map the sequel's source onto the oracle with exact string xrefs, member offsets and initializer
  byte runs. That shows mixed ancestry: the UI and support code are shared and the gameplay is
  not. The console version gives names and types only.

**Toolchain.**

- **Candidates in `C:\tools`:** `msvc5_rtm`, `msvc5_sp2`, `msvc5_sp3`, `msvc6_rtm`.
- **CRT probes:** `rand.obj` and `_WinMainCRTStartup` match LIBC, so `/ML`. EH frame handlers mean
  `/GX`.
- **Discriminate the compiler:** compile ten sequel functions from the sequel's source under each
  candidate. SP3 C2 matches 10, RTM 7, VC6 4. Pin SP3 as the reproducing configuration. The exact
  release stays an open question.
- **Execution:** native `cl.exe` with isolated `INCLUDE`/`LIB`/`TMP`, a machine-wide cap of six
  compiles, and `msvcp50.dll` next to `link.exe`.

**Verifier.**

- `/Gy` COMDAT extraction.
- A strict comparator: complete extent plus padding, REL32 targets bound to proven functions,
  imports through IAT slots or exact thunks, data payload checks.
- `recon.json` as the single accepted state.
- A fresh full-TU promotion that re-checks all peers.

**Matching.**

- **Work by TU.** Relocation-free leaves first, then the sequel-seeded TUs.
- **A pattern appears.** A group of functions matches only after an unrelated earlier header moves.
  Load `compilers/msvc-win32.md`: VC5 TU-wide symbol IDs. Restore the genuine include order from
  the sequel's source instead of adding filler.
- **A few bytes remain after allocator work.** Pair each compare with its flag consumer,
  review uncovered paths and try a held-out counterexample. Record any certificate's scope
  and keep it separate from strict coverage. See `matching-loop.md`.

## C. Watcom or Pascal targets

- **Watcom DOS/4GW (LE).**
  - Identify the runtime release (CLIB3R/CLIB3S members, the DOS/4GW version).
  - Run `BINNT` tools natively, not under MS-DOS Player.
  - Find the calling convention from calls (`-3s` stack against `-5r` register).
  - Expect `_BSS` ordered by `hashpjw % 241`.
  - Expect assembler choice to show up in WLINK fixup order.
- **Turbo Pascal.**
  - Separate TP 5.0, 6.0, 6.01 and 7.0 by version-specific SYSTEM routines, not by common RTL
    routines.
  - Run TPC under MS-DOS Player. Run BPC there too, with `RTM.EXE` and `DPMI16BI.OVL` next to it,
    and fall back to DOSBox-X only if that fails.
  - Reproduce unit order and typed-constant layout before matching bodies.
  - Use whole-image comparison early. Masked routine checks missed `Round`/`Trunc` and
    `Write`/`WriteLn` differences.
