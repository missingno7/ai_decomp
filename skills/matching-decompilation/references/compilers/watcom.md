# Watcom C/C++ 10.x (DOS/4GW LE, PMODE/W)

**Scope:** every rule here was verified on 32-bit DOS-extender targets (LE and PMW1). **No local
project has matched a Watcom-built Win32 PE yet.**

How to recognize a Watcom PE: `BEGTEXT`/`DGROUP` sections, a `WATCOM C/C++32 Run-Time system`
banner, and a WLINK 2.x linker-version field (seen in an unmatched 1996 Win32 game, `cyberstorm`).

For a Watcom PE target, take only the methods from this file:

- runtime-member identification;
- one-axis flag probes;
- fixup-order and LEDATA study;
- testing name-hash BSS order *as a hypothesis*.

Do not carry over the ABI flags, the LE and PMW1 rules, or the runners. Win32 Watcom tools are
native NT executables. Record the first verified Win32 rules here.

Provenance keys (see `../sources.md`):

- `kegg`: Watcom 10.0 GA, `-3s`. Full image from one WLINK run.
- `rayman`: Watcom 10.6 tested profile, `-5r`, PMODE/W PMW1.

Tools in `C:\tools`: `watcom-9.5b`, `watcom-10.0`, `watcom-10.0a`, `watcom-10.0-le94`,
`watcom-10.5`, `watcom-10.5-pck`, `watcom-10.6`, `pmodew-1.33`. The 2026-09-28
`C:\tools\CATALOG.md` predates them and still says "Watcom not obtained". Their hashes and
provenance are pinned in the projects that use them (`kegg_recon@2f0a659:toolchain/toolchain.json`,
and `rayman`'s `config/toolchain.json`). Verify against those before use.

**Runtime release decision rule.** Name a release only when version-unique runtime members, the
stub or the extender version match. The DOS/4GW banner version (1.95 for 10.0 GA, 1.97 for 10.0a)
is one such marker. Otherwise report "Watcom 10.x family".

## Identification

- **The runtime library gives the release.**
  - Rayman v1.12's CLIB3R is 10.5 (112 exact members, 10 unique to 10.5); v1.21's is 10.6.
  - Kegg's runtime, `wstub` and DOS/4GW 1.95 match 10.0 GA. 10.0a ships DOS/4GW 1.97, and 9.5b is
    excluded.
- **The game compiler release is often undecidable.** 10.0, 10.5 and 10.6 matched all tested
  Rayman code. Kegg's 10.0 and 10.0a controls are identical. Report the release as "strong" or
  "unknown", not as proven.
- **There is no cross-project Watcom flag recipe.** The calling convention (`-3s` stack against
  `-5r` register) and `-d2` versus `-oaxt` differ per game. Derive them from calls, prologues and
  the libraries in use.
- **The assembler can show up in fixup order.** MASM 5.10A reproduced some code bytes but changed
  WLINK fixup order. Only TASM 3.1 `/ml` reproduces the image (`kegg`).

## Rules

| Rule | Context | Effect | Status |
|---|---|---|---|
| Stack ABI | 10.0 `-3s -d2 -s`, flat32 | Stack arguments, first at `[ebp+0x14]`. Caller pops. Scalar slots are 4 bytes | Verified (`kegg`) |
| Register ABI | 10.6 `-5r` | Arguments in EAX, EDX, EBX, ECX. The callee saves the registers it uses. Prototypes change caller loads and the save set | Verified (`rayman`) |
| `-d2` changes code | 10.0 | EBP-relative arguments and locals are pushed as `mov eax,[ebp+x]; push eax`, where `-od` pushes memory directly | Verified on 242 C matches (`kegg`) |
| Narrow constants reveal prototypes | 10.0 `-3s` | A char or short parameter makes the caller load the constant through EAX and push it. An int or pointer parameter gives `push imm` | Verified |
| Post-increment | 10.0 | `i++` on a local or parameter adds a dead value load that `++i` does not | Verified |
| Conversion depth | 10.0 | Inside a binary expression the deeper conversion operand is evaluated first, so equivalent C changes load order | Verified (16 probes) |
| Signed short loads | 10.6 `-5r` | `mov r,[x-2]; sar r,16`, not `movsx`. `-4r` differs | Verified |
| LEDATA and fixup order | 10.0 + WLINK | `_TEXT` chunks break at an instruction boundary at +172 bytes, or when EXTDEF names total 192 bytes. Name lengths and debug flushes change the LE fixup table order | Verified on 242 objects |
| `_BSS` order is a hash | 10.0, confirmed on 10.5/10.6 | Size rank, then groups of 25 declarations, then `hashpjw(name) % 241`, then declaration order. Renaming a global or changing includes or prototypes moves layout | Verified with random TUs (`kegg`, `rayman`) |
| `-ot` padding leaks the source buffer | 10.0 `-ot`, host-specific | Padding after a CONST literal that is not 4-byte aligned contains stale source-buffer bytes. Host, path and CRLF become part of the output | Verified narrow exception (two `kegg` units). Do not use it as a general technique |
| `-oe` inlines | 10.6 | Inlines same-TU helpers. The project's profile excludes it | Measured negative (`rayman`) |
| Intrinsic copies and CONST order | 10.6 `-oaxt` | `memcpy` becomes REP MOVS. A local aggregate image goes at the start of `_TEXT`. The order of first string use shifts CONST | Verified |

## Formats

- **LE layout essentials.**
  - The LE header offset is the dword at MZ `0x3C`.
  - Header fields you need: `+0x14` page count, `+0x28` page size, `+0x2C` last page size,
    `+0x40`/`+0x44` object table offset and count, `+0x48` object page map, `+0x68` fixup page
    table, `+0x6C` fixup record table, `+0x80` data pages.
  - **All table offsets are relative to the LE header, except data pages (`+0x80`), which is
    relative to the start of the file.**
  - Fixup records are per page. They are indexed through the fixup page table, which has one more
    entry than there are pages.
  - The MZ stub's own relocations are separate from the LE fixups.
  - A 200-line pure parser is enough (`kegg_recon@2f0a659:tools/le.py`).
- **Kegg's LE.** An MZ stub followed by an LE header. Three objects: USE32 code, USE16 IRQ templates,
  and data/BSS/stack. Page and fixup tables. Use object:offset coordinates. WLINK drops
  `$$SYMBOLS`/`$$TYPES` unless `debug` is given.
- **Rayman's PMODE/W PMW1.** A compressed object payload. Third-party unpackers disagree in three
  places; port the official PMODE/W `DECODE.ASM`. Repacking it (and the WLINK object order) is a
  separate, still-open stage. Do not apply LE page-table assumptions to it.
- **Function files are scratch, not the end state.** Kegg's real TUs with data ownership cut raw
  debt from 55 KB to 0, and 5,000 lines of facades were deleted.

## Execution

- Use the NT-hosted `BINNT` loader stubs, which load the `BINB`/`BINW` payloads natively.
- WLINK has a native NT executable.
- DOS/4GW-hosted tools fail silently in MS-DOS Player. DOSBox-X is the independent check host:
  Kegg confirmed native and DOSBox-X objects match on 30 C objects × 3 flag sets.
- Kegg's batch checker ran 8 to 12 compiles concurrently.
