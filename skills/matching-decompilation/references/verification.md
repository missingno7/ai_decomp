# Oracles, proof levels and the verifier

## Proof vocabulary

Use names like these, or the project's own equivalents. Never let a lower level imply a higher one.

| Level | Required evidence | Not implied |
|---|---|---|
| DIAGNOSTIC (similar, masked, aligned, prefix, region, "relocations only") | Any comparison used to choose the next experiment | Anything strict |
| FUNCTION / COMPONENT | Complete extent including alignment padding. Every non-relocation byte equal. Every relocation or fixup bound to an independently proven target (call to a proven function start, import via its IAT slot or exact thunk, data into the proven payload). Unique placement | Object identity, TU, data ownership |
| OBJECT / MEMBER / TU | The whole OMF or COFF contribution: code, initialized data, publics, externals, fixups and their order, private data and BSS ownership | Original filename or TU split. Byte-equal merges can be historically ambiguous |
| HYBRID IMAGE | The whole image equals the oracle. Every byte is owned by an accepted source, a pinned runtime member, linker fill, or explicit RAW debt | Natural link, completeness of the source |
| NATURAL LINK | The historical linker reproduces layout and relocations from sources alone, with no oracle-derived ordering | Packed-file equality |
| FULL FILE | The packed or final file hash equals the oracle | Original source spelling or names |
| EQUIVALENT (separate axis) | A behavioural certificate under stated assumptions | Any byte claim. It contributes 0 strict bytes |

Provenance labels are a separate axis: NATURAL source versus STEERED source (source chosen only to
influence the compiler; see `matching-loop.md`). Both pass the same byte gate.

Projects that drew these lines well:

- Kegg: the full WLINK image with zero raw debt (`kegg_recon@2f0a659:docs/freeze.md`).
- Stunts: HYBRID_EXACT with zero raw debt, while the natural link still differs at 565 of 2,588
  relocation positions (`stunts_recon@b4a70de:docs/freeze.md`).
- Pre2: the image, header fields and relocation **set** match, but five file bytes differ because
  the relocation order differs. The README's "byte-exact" overstates this
  (`pre2_recon@1bbd8f1:docs/executable.md`).
- Secret Agent: an accepted build that leaves 89, 80 and 31 bytes of undefined object storage
  explicitly unmatched (`sam_recon@b612621:docs/object-holes.md`).

## Near-misses that strict gates caught

Each of these looked like a match and was not:

- **CERVII:** a masked routine probe passed, then the whole-image comparison found 12 wrong bytes.
  The fixes were `Round` instead of `Trunc` and `Write` instead of `WriteLn`
  (`cervii_recon@8390a56:docs/STATUS.md`).
- **SimAnt Win16:** NE relocation-chain words were read as constants and as a shared code tail
  (`simantw_recon@c030975:docs/codegen-infrastructure.md`).
- **Grand Prix:** a 697-byte exact raster slice begins inside a routine
  (`gp_recon@d685a5c:docs/census.md`).
- **Blood II:** eight identical `IsServer` bodies. Strict status needs an expected RVA backed by the
  vtable.
- **Hercules:** call-bearing functions are equal only after resolving REL32 in a scratch buffer.
  They stay CODEGEN_SIMILAR.
- **Stunts:** a real LINK run equals the image only when it is given oracle-derived order. That is
  diagnostic.
- **Icy Tower and Blupi:** two near-matches each are kept as certificates, never matches.

## Build the oracle

**First triage the file. Do not assume a packer.**

1. Compare the MZ-declared length (`cp`, `cblp`) with the physical file size. A tail after the
   declared root means overlays, resources or appended data. It is not compressed code until a
   structure says so. Look for an overlay manager's strings (RTLink, FBOV/Borland overlay, MS
   overlay `INT 3F`) and parse its directory.
2. Look for a packer signature: `LZ91`/`LZ09`, EXEPACK `RB` with its error string, the PKLITE
   banner, PMODE/W `PMW1`, or a tiny relocation table with an entry stub that copies itself.
3. Each executable in the release gets its own triage. An installer or editor shipped with a game
   can use a different packer and compiler.
4. Keep three things apart:
   - **installer or archive compression** (InstallShield `.Z`, disk-set archives, `.EX_` names);
     extract the member and do not reproduce it;
   - **compression code inside the program** (for example a PKWARE DCL banner); it is part of the
     program;
   - **an executable packer**, which wraps the program.

   Only an executable packer brings unpack and repack obligations, and only when you claim
   full-file equality.

Only when a packer is positively identified, apply the packer steps below: your own decoder, a
stub cross-check and a repacking test.

- Keep the original files outside Git, hashed in a lock file. Keep a separate identity for each
  representation: packed file, unpacked MZ, load image, header fields and relocation stream.
  Record the relocation stream as ordered, multiset (duplicates matter) and set.
- Unpack with your own decoder, then check it against the original stub. Run the stub in an emulator
  at two or more load segments with different memory poison. Compare the image, relocations and
  entry registers. Secret Agent, Lemmings and Grand Prix did this.
- **Check early that repacking reproduces the file.** LZEXE 0.91 reproduced the packed files for
  Duke, Dave and Secret Agent before any matching. Arabela's LZEXE 0.90 needed a TP allocation
  formula, because unpacking loses MZ allocation fields. Standalone EXEPACK 4.06 did **not**
  reproduce DuckTales DOS's 16-byte RB header. Find this out on day one.
- Put all address conversions in one checked module: file offset, load offset, segment:offset,
  RVA/VA, object:offset. Dave's main offset was 512 bytes wrong until the census was rooted at
  `_main`. Use the container's native coordinates (Rayman: PMW1 object:offset, not file offsets).
- The original never feeds compilation or linking. A clean clone with only the assets and pinned
  tools must reproduce acceptance. Stunts removed hidden dependencies on ignored state before its
  freeze. Dave's whole-file build still decodes original assets into structured data on a fresh
  checkout, so it is "exact from source plus oracle-derived data" until fixed.

## Format notes

| Format | What bites |
|---|---|
| MZ | The relocation table is part of the proof. Header fields can be normalized by packers: LZEXE changes min/max alloc, and TP5's default max heap interacts with this. Packers: LZEXE 0.90/0.91 (sorts relocations, so order is lost), EXEPACK (stable-partitions relocations into 64 KB banks, so cross-bank order is lost), PKLITE, nested multi-stage wrappers (Overkill has three LZ stages and one EXEPACK stage) |
| MZ overlays | RTLink/Plus (18-byte section records; groups relocations by target symbol; `pop2_recon@e1a7ed4:docs/rtlink.md`). Borland FBOV (TP `$O+`; `m602_recon@eb542b7:docs/notes/ovl63.md`). MS overlay INT 3F (`e_ovno` is not the INT 3F segment ID). Overlay ordinals are not stable identities |
| NE (Win16, BP7 DPMI) | Segment relocation records expand into chains. Chain words are loader metadata, not constants. Keep NE header and table bytes as LINK debt until reproduced. FARCALLTRANSLATION lowers a far call to `NOP; PUSH CS; CALL near` |
| PE/COFF (Win32) | `/Gy` COMDATs give per-function extents. ICF merges identical bodies, so prove the survivor through verified callers (Blupi FOLDED status). Prove import calls through IAT slots or exact `jmp [IAT]` thunks. Check C++ EH `.text$x`/`.xdata$x` companions. Base-relocation tables of DLLs are a separate obligation |
| LE (DOS/4GW) | Object:page:fixup tables. Watcom LEDATA chunk boundaries change fixup order. WLINK drops debug segments without `debug` |
| PMODE/W PMW1 | Compressed object payload. Third-party unpackers disagree, so port the official decoder. Recompression is a separate problem |
| Amiga hunk | Overlays and slots. Aztec small-data A4 versus absolute RELOC32. Literal tails follow `rts` |
| OMF objects | Preserve SEGDEF, GRPDEF, PUBDEF/EXTDEF, LEDATA/LIDATA, FIXUPP threads, frames, targets and addends, and record order. Fail closed on unsupported records. LEDATA cut rules shape relocation order (MSC 5.10 cuts at about 944 bytes or the 99th fixup; Watcom at +172 bytes `_TEXT` or 192 bytes of EXTDEF names) |

## Relocations and bindings

- Never sort or mask relocations for convenience. Compare the order when it is observable. When a
  packer destroyed the order, compare the set and say so.
- Order semantics belong to each tool:
  - TLINK keeps object, then FIXUPP order.
  - MS LINK 3.65 keeps object, then FIXUPP order; EXEPACK then splits by bank.
  - RTLink groups by target symbol.
  - MSC emits fixups in descending order within a LEDATA, while MASM and TASM emit ascending.
  - TASM single-pass forward references emit late.
- A binding needs independent evidence: a proven function start, an exact import thunk, data
  payload plus extent. A symbol name or an access width is not enough. A same-TU BYTE object can be
  read with a DWORD load (Hercules). One-past-end pointers need end-of-object evidence (Blupi).
- When bodies are duplicated, require an expected address from callers or vtables, or refuse to
  decide.
- **The strict gate checks that references agree with the bindings, not that the bindings are
  true.** A wrong binding therefore certifies a wrong source. In one project a worker bound the
  compiler's `IF@DSIN` to the address of the cosine entry. Every candidate calling `sin()` would
  then verify against a `cos` call (`rayman`). Rules that follow:
  - A binding proposed only because the candidate's own call lands there is circular. Require
    evidence from somewhere else: a library member's public offset, a dispatcher or probe, another
    caller, or a symbol file.
  - Bindings for compiler- and runtime-generated names (`IF@*`, `__*`) need library or probe
    evidence.
  - When integrating, never silently drop or rename a proposed binding that collides with an
    existing name at the same address. Compiler-generated names never appear in the source, so the
    rename does nothing, and a later conflicting claim then merges without any conflict. Record an
    alias or refuse.

## Regression protection

- Acceptance means a fresh build with no cache. Invalidate earlier success first, because a failed
  build must not leave a stale PASS behind (Empires). Recompile the frozen candidate. Rebuild and
  re-prove every accepted peer and data owner.
- Use one writer for canonical source and accepted state, with a lock and a rollback journal or
  atomic commit. Workers produce candidates only.
- Run the full validation at acceptance and tooling boundaries, not after every hypothesis.
- Write small negative tests for the verifier itself: an equal-length wrong byte, a tampered oracle,
  a diagnostic that must not override a strict failure (Kegg, Stunts).
- Profile the verifier when it gets slow. DuckTales Amiga's full gate went from 24.5 to 7 minutes
  after removing about 400,000 repeated Capstone constructions. One function check spent 1 s
  compiling and 59 s in evidence handling.

## The smallest useful verifier

Strict cores in finished or advanced projects, roughly measured in lines of Python:

| Project | Strict core |
|---|---|
| Pre2 (TASM/TLINK MZ) | ~270 |
| Overkill (TASM MZ) | ~280 |
| Hercules (PE functions) | ~500 |
| Arabela (TP6 plus LZEXE, full file) | ~530 |
| CERVII (TP6 full image) | ~710 |
| Blood II (PE functions) | ~720 |
| T602 (NE) | ~800 |
| Secret Agent | ~860 |
| Duke (three episodes, full packed files) | ~990 |
| Icy Tower | ~1,700 |
| Blupi | ~2,300 |
| Kegg | ~1,300, plus a 1,700-line WLINK image builder because a one-link image was the goal |

Stunts needed about 8,900 lines because its hybrid OMF binding, DGROUP and BSS ownership is the hard
part. Build that only when your proof goal requires it.

Build it in two steps:

1. **A read-only census, on day one.** An oracle lock, plus a format and relocation reader that
   fails closed on unknown structures and accounts for every byte of the file. A few hundred lines.
2. **The acceptance gate, when the first candidate exists.** A hashed compiler wrapper (isolated
   scratch directory, fixed environment, timeout), an OMF or COFF reader, a strict comparator with
   relocation resolution, one accepted-state file, and a `validate` command.

Add a whole-image or linker reproducer when function and TU proofs are dense enough to make it
meaningful. In Duke the natural link came about an hour after the TU proofs. Rayman deliberately
defers PMW1 repacking.

## Assembly-origin code is legitimate source

- When the evidence says a module was hand-written assembly, the reconstruction is assembly built
  with a real assembler and linker path. Evidence includes an author credit, a custom register ABI,
  and code that no compiler candidate reproduces under controlled probes.
- Forcing C onto it fails. Overkill tried Turbo C and MSC on ten routines. Ordinary C matched none,
  and four matched only after ABI and layout specialization
  (`overkill_recon@b2ac268:docs/c-match-diff-language.md`).
- Keep original inline-assembly regions in C as inline assembly.
- Classify carefully:
  - A MASM transliteration of compiled C is debt, not hand assembly (Grand Prix C-first).
  - Retained assembly is not proof of assembly authorship. Empires used 28 standalone plus 8
    contextual byte-negation probes before keeping its assembly
    (`empires_reconstruction@9f9adaf:docs/current/closure-frontier.md`).
