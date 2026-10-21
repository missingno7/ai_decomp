# Manx Aztec C 68k (Amiga hunk executables)

Provenance key: `tales` (DuckTales Amiga). The active reproducer is Aztec C 3.6a. **No historical
release is selected.** 282 functions are accepted. The highest individual proof level is
FUNCTION_WITH_DATA. A natural 16-hunk topology with 13 overlays and 14 slots is reproduced.

Candidates and what was found:

| Release | Finding |
|---|---|
| 3.6a | The current reproducer: default flags for game C, `+X3` for runtime objects |
| 5.0a | Different codegen: always emits `movem.l`, inlines `long*3`, different default int width |
| 3.20a | Emits bare byte returns, but other code differs |
| 3.6b | A DOS-hosted cross compiler. Widens char returns |
| 3.4a/3.4b | Not publicly available (searched Archive.org/TOSEC, Aminet, Aztec C Museum, WinWorld and Bitsavers; one set is behind a members-only area). Four original functions with bare signed-byte returns point to a missing 3.3x/3.4x release (hypothesis) |

3.6a and 5.0a produce an identical 244-byte `segload`, including its relocations. One shared
runtime member does not select a release.

## Rules (Aztec 3.6a reproducer)

| Rule | Effect |
|---|---|
| Small and large data | The default addresses globals as `d16(a4)`, where A4 = H1 + 0x7FFE. `+D` addresses eligible globals with absolute `xxxx.l` plus RELOC32. Choose the profile per object |
| ABI | `int` and `short` are 16-bit; `long` and pointers 32-bit. Arguments go on the stack and the caller pops with `addq.w`. Results in D0. A5 is the frame pointer |
| Locals | Slots at -2, -4 and so on, in declaration order. A type change moves the later slots |
| Register variables | Explicit `register` takes D4, D5 and so on, then A2/A3. There is no `movem` when nothing is saved |
| Char returns | A signed char return gets `ext.w` (and `ext.l` for long); an unsigned one zeroes D0. Four originals omit `ext.w`, see the release table above |
| Zero tests and unsigned compares | `tst.w` then a branch. `bcc`/`bcs`/`bls` indicate unsigned comparisons |
| Loops | `while(n--)` and bottom-test loops have specific load, decrement and test sequences. A similar-looking `for(;;)` changes the layout |
| Switches | Dense cases get a PC-relative word table with an indexed jump. Sparse cases get a compare chain. An empty `default: break` adds dispatch and end branches |
| Casts and scaling | Casting before scaling can swap D0 and D1. Record-pointer arithmetic may omit `ext.l`, while a byte view adds it |
| Literals | A function's string literals follow its `rts` as one tail per function. Code contributions are longword-padded |
| Calls | `bsr.b` suggests the callee is in the same object. `jsr d16(pc)` means a separate object. `jsr d16(a4)` routes through a jump slot |
| COMMON order | The order of first references to uninitialized externs, together with link order, sets DATA/H1 and the A4 offsets |
| Runtime `+X3` | Merges adjacent caller cleanups. Do not apply it to game C |

## Execution

- **Guest tools.** `cc`, `as` and `ln` run inside WinUAE as hidden, headless, hash-checked jobs,
  one instance at a time.
- **`vamos` (amitools) is much faster.** It was byte-identical on 58 float-free inputs. Route
  float and math-library jobs to WinUAE.
- **Command-line limit.** The AmigaDOS shell rejects commands longer than about 510 characters.
  Use `ln -f` response files for links over 480 characters.
- **Assembler input.** `as` rejects CRLF and some long `public` lines.
- **Measure where the verifier spends time.** One function check spent 1 s compiling and 59 s
  handling evidence, so a faster compiler alone did not help.

## Using another platform's version of the same game

The same C source compiled with MSC 5.10 `/AM /Os` reproduced DOS functions after six external
fields were bound. The result was four strong shared-source pairs, plus some divergent pairs.

Cross-platform pairs narrow the source hypotheses. Each platform still needs its own exact proof.
Overlay numbers do not correspond across platforms.
