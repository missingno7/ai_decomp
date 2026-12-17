# Watcom C/C++ 9.5 to 11.0 (DOS/4GW LE, PMODE/W, Win32 PE)

## Select the target first

| Target | Tested context | First discriminator |
|---|---|---|
| DOS/4GW LE (`kegg`) | Watcom 10.0 GA, `-3s` | Check stack arguments and WLINK page/fixup tables |
| PMODE/W PMW1 (`rayman`) | Watcom 10.6, `wcc386 -zq -oaxt -s -5r -fpc` | Check register calls and separate WLINK's LE output from PMWLITE packing |
| DOS/4GW LE (`lameduke`) | Watcom 9.5, run under DOSBox-X | `_BSS` constants differ from 10.x |
| Win32 PE (`mdk`) | Watcom 11.0, `wcc386 -mf -5r -s -oaxt -of+ -fpi` | Register calls. Nearly every rule below must be tested again for 11.0 |
| Win32 PE (`cyberstorm`) | Watcom 10.6, `wpp386 -4s -s -bm`, per-module optimizations | Check stack calls, function alignment and switch-table placement |

Use the pinned tool inventories for each target. See `kegg_recon@3f53b59:toolchain/toolchain.json`,
`rayman_recon@4cbcc92:docs/STATUS.md` and `cyberstorm_recon@bb477ed:config/toolchain.json`.

## Win32 PE controls

These observations apply to the 1.10A executable. Verify the compiler of companion DLLs
independently. The 10.6 runtime identification rests on 17 release-specific CLIB3S members.
The tested 10.5 compiler could reproduce the same function and both linkers wrote 2.18.
Keep the compiler version labelled reproducing (`cyberstorm_recon@bb477ed:docs/toolchain.md`).

| Trigger | Discriminating test | Evidence and limits |
|---|---|---|
| 16-byte function alignment versus adjacent functions | Compare the base profile above with `-oxt` added. Try a whole TU | Verified on aligned timer and unaligned input controls. Adjacent modules can share a boundary with no visible fill |
| One TU benefits from `-bm` or `-oe` | Compare every peer and the out-of-line copies of inlined functions | `-bm` helped menu and was neutral in 25 other TUs. `-ox` alone missed same-TU inlining. Adding `-oe` helped some modules and hurt others |
| A byte test suggests C in a file named `.c` | Compile both a bare truth test and explicit comparison to zero using C and C++ | In tested C++ cases the explicit test widened and the bare test stayed byte-sized. A byte test alone cannot identify the front end |
| A switch changes with predecessor size | Check the table address modulo four and follow the reader. Compare table targets and any separate word keys | Observed leading tables with plain and plain plus `-oe`, trailing tables with `-oxt`. Changing an external key alone must fail verification |

See `cyberstorm_recon@bb477ed:docs/codegen_rules.md` and
`cyberstorm_recon@bb477ed:docs/verification.md`. These PE results do not establish DOS ABI,
linker layout or runner behavior.

## DOS extender controls

- Identify the runtime, extender and game compiler separately. Rayman v1.12's CLIB3R
  matches 10.5 (112 exact members, 10 unique in the comparison). The v1.21 library matches
  10.6. Kegg's runtime, `wstub` and DOS/4GW 1.95 agree with 10.0 GA. A banner alone
  identifies only the component that supplied it.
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
| Register ABI | 10.6 `-5r` | Arguments in EAX, EDX, EBX, ECX. The callee saves the registers it uses. Prototypes change caller loads and the save set. A wrong parameter order or width, or an invented `modify exact` clause, keeps all callers open | Verified (`rayman`) |
| Stack homes follow declaration order | 10.6, 11.0 | The order of locals decides equal-sized homes through an unstable sort. It can be computed: 44 of 52 orders recovered exactly on 11.0 | Verified (`mdk_recon@f365f89:research/stackslots/REPORT.md`). Not for other compilers. If no order works, a local is missing |
| Memory layout changes code | 11.0 | Equal text compiles differently in a few places of a batch: 8 of 60 copies for one function, 1 to 3 of 60 for five others, none for most. The length of the working directory matters too. Judge a layout by the majority of copies, and fix the directory length | Verified (`mdk_recon@f365f89:docs/decisions.md`, D42, and `matchkit` calibration). 9.5 and 10.6: not seen |
| `-d2` changes code | 10.0 | EBP-relative arguments and locals are pushed as `mov eax,[ebp+x]; push eax`, where `-od` pushes memory directly | Verified on 242 C matches (`kegg`) |
| Narrow constants reveal prototypes | 10.0 `-3s` | A char or short parameter makes the caller load the constant through EAX and push it. An int or pointer parameter gives `push imm` | Verified |
| Post-increment | 10.0 | `i++` on a local or parameter adds a dead value load that `++i` does not | Verified |
| Conversion depth | 10.0 | Inside a binary expression the deeper conversion operand is evaluated first, so equivalent C changes load order | Verified (16 probes) |
| Signed short loads | 10.6 `-5r` | `mov r,[x-2]; sar r,16`, not `movsx`. `-4r` differs | Verified |
| LEDATA and fixup order | 10.0 + WLINK | `_TEXT` chunks break at an instruction boundary at +172 bytes, or when EXTDEF names total 192 bytes. Name lengths and debug flushes change the LE fixup table order | Verified on 242 objects |
| `_BSS` order is a hash | 10.0, confirmed on 10.5/10.6 | Size rank, then groups of 25 declarations, then `hashpjw(name) % 241`, then declaration order. Renaming a global or changing includes or prototypes moves layout. 9.5 has other constants and 11.0 counts declarations differently | Verified with random TUs (`kegg`, `rayman`, `lameduke`, `mdk`). Use the model of your release: `registry.py show bss-order-watcom` |
| `-ot` padding leaks the source buffer | 10.0 `-ot`, host-specific | Padding after a CONST literal that is not 4-byte aligned contains stale source-buffer bytes. Host, path and CRLF become part of the output | Verified narrow exception (two `kegg` units). Do not use it as a general technique |
| `-oe` inlines | 10.6 | Inlines same-TU helpers. The project's profile excludes it | Measured negative (`rayman`) |
| Intrinsic copies and CONST order | 10.6 `-oaxt` | `memcpy` becomes REP MOVS. A local aggregate image goes at the start of `_TEXT`. The order of first string use shifts CONST | Verified |
| `-oa` caches globals | 10.6 `-oaxt -5r` | A global is kept in a register and written back at exit, after the return value is in EAX. Never add a manual write-back. `-oa` needs `-ot` (`-oxa` does not reproduce it) | Verified (`rayman` rand object) |
| Signed byte loads | 10.6 `-5r` | `mov r,[x-3]; sar r,24` reads a plain `signed char`. The displacement is not another field. (The short form is `[x-2]; sar 16`, row above) | Verified |
| Default packing and alignment | 10.6 | Structs pack to 1 byte with no `-zp`. File-scope initialized objects are naturally aligned (short 2, int 4, double 8). Bitfields are allocated LSB-first in `unsigned char` units. A bitfield read compiles differently from the equivalent mask arithmetic | Verified (`rayman`) |
| Intrinsics need the headers | 10.6 `-oaxt` | `memcpy` from `<string.h>` becomes an inline `rep movsd` with an `F2` prefix. A hand-written prototype disables the intrinsic. `memset` stays a call. The runtime has no `memcpy_`/`strlen_` members | Verified |
| Software floating point | 10.6 `-fpc` | Calls the CLIB `__FD*`/`__I4FD` helpers and MATH3R entries. `-fpi`/`-fpi87` emit x87 code plus `__CHP` | Verified (`rayman`) |
| Return and parameter width | 10.6 `-5r` | The function's own return width is visible in its prologue and save set. A callee's prototype width changes how callers test the result (`test al` against `test eax`). Prototypes really did differ between original objects: one shared prototype header regressed between 3 and 143 strict functions | Verified across about 25 units. Copy the prototype from a strict caller in the same object |
| Signedness of a parameter | 10.6 `-5r` | An `s16` widened again without a write in between (`movsx edx,si` after `movsx esi,si`) points to an unsigned 32-bit parameter: the two conversions are different expressions, so nothing is shared. For a `u8` variable, `mov r,[x-3]; sar r,24` means an `s8` parameter and `xor r,r; mov r8,[x]` a `u8` one | Verified on two functions that closed with it (`rayman_recon@3e86806:docs/COMPILER.md`). A scan over prototypes finds it, but rank it by instructions that become equal: one true case gained 4 % of the score |
| Comparison operand order | 10.6 | Operands load in source order. `a < b` and `b > a` swap the loads and the branch condition | Verified |
| Empty and identical functions | 10.6 | An empty function shares the aligned `ret` of the preceding one, so an unexplained no-op before `ret` can mean a missing empty function. Identical adjacent bodies merge into one address with a size-0 alias public. An empty same-TU callee disappears from its callers. A function can fall through into the next one | Verified (`rayman`) |
| String literal pool | 10.6 | CONST holds literals in order of first appearance, with duplicates merged, except literals of 29 to 32 bytes. A missing literal shows up as a CONST gap and points to a missing statement | Verified |
| Option probes on a fixed sample | 10.6 `-oaxt -5r -fpc` | `-on/-oi/-ol/-om/-or/-oc/-ou` gave no strict gain in about 40 units. `-d1` changes nothing. `-d2` changes every function and gains nothing. `-j` loses one function. `-ei` changes nothing. Compilers 10.0, 10.5 and 10.6 give identical code; 10.0a is worse | Measured negatives (`rayman`; `-d1/-d2/-j/-ei` measured on 1,497 functions on 2026-10-21) |
| Inline helpers (`#pragma aux`) | 10.6 game code, `rayman` | Look for recurring shift, range-check, sign and copy sequences with the same register contract. Test the surrounding spills and reloads at a separate call site. The clobbers advertised to the compiler can differ from registers physically written. | Project-specific ORIGINAL_INLINE evidence in `rayman_recon@4cbcc92:src/include/inline_helpers.h`. Check the receiving project's assembly policy before using this technique. |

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
  - See the LE checks in [tool selection](../reuse.md#le-and-dos4gw-runners).
- **Kegg's LE.** An MZ stub followed by an LE header. Three objects: USE32 code, USE16 IRQ templates,
  and data/BSS/stack. Page and fixup tables. Use object:offset coordinates. WLINK drops
  `$$SYMBOLS`/`$$TYPES` unless `debug` is given.
- **PMODE/W PMW1.** With WLINK 10.6 `system pmodew`, inspect the intermediate LE first.
  In small probes the first DATA-class segment declaration fixed the relative order of
  `_DATA`, CONST and CONST2 even when DGROUP listed them differently. Vary that declaration
  before introducing linker order directives.
- **Test encoding separately.** PMWLITE 1.22 `/C4` with the shipped stub reproduced all 428,743
  bytes from decoded objects and ordered fixups. Levels 0–3 decoded identically but encoded
  different bytes. Preserve duplicate page-crossing records. A successful repack leaves the
  source-built image to verify (`rayman_recon@4cbcc92:docs/LINK.md`).
- **Function files are scratch, not the end state.** Kegg's real TUs with data ownership cut raw
  debt from 55 KB to 0, and 5,000 lines of facades were deleted.

## Execution

- Use the NT-hosted `BINNT` loader stubs, which load the `BINB`/`BINW` payloads natively.
- **Keep paths short.** The 10.6 `BINNT\WCC386.EXE` loader crashed with a register dump when the
  source and working directory were about 150 characters long. The same source compiled from a
  50-character path, and the first, shorter unit compiled even from the long path. Use a short
  scratch root (measured 2026-10-21).
- **Keep the length of the working directory constant.** On 11.0 it changes the generated code
  (`mdk_recon@f365f89:tools/cc.py`). On 9.5 it did not. 10.6 is untested.
- **Batching works** with a separate code segment per renamed copy, at the function's own place: 188 of 189
  and 1,330 of 1,392 functions agreed on 10.6, 141 of 143 on 9.5 `-4r -s -otexan -oe=3000`, but only 56 of 103
  on 9.5 `-4r -s -or`, where more return tails are shared. Copies in `_TEXT` share return tails and agreed less often
  (`rayman_recon@4cbcc92:docs/BSEARCH.md`). See [template search](../template-search.md).
- WLINK has a native NT executable.
- DOS/4GW-hosted tools fail silently in MS-DOS Player. DOSBox-X is the independent check host:
  Kegg confirmed native and DOSBox-X objects match on 30 C objects × 3 flag sets.
- Kegg's batch checker ran 8 to 12 compiles concurrently.
