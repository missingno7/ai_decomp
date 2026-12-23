# Oracles, proof levels and the verifier

Before implementing a comparator, see `references/reuse.md` for starting points by format
and concrete tests that should disqualify an incorrect result.

## Proof vocabulary

Use names like these, or the project's own equivalents. Never let a lower level imply a higher one.

| Level | Required evidence | Not implied |
|---|---|---|
| DIAGNOSTIC (similar, masked, aligned, prefix, region, "relocations only") | Any comparison used to choose the next experiment | Anything strict |
| FUNCTION / COMPONENT | Independently identified target and complete owned extent, including owned fill. Compare all bytes after resolving fixups and checking transfer targets. Report the placement constraint used | Relative order in the object, gaps between functions, ownership of all referenced data |
| SECTION CONTRIBUTION | Logical span, relative starts, no unexplained extras, all fixups resolved, all bytes including internal padding equal | Other sections, complete object, object record order or debug identity |
| OBJECT / MEMBER / TU | The whole OMF or COFF contribution: code, initialized data, publics, externals, fixups and their order, private data and BSS ownership | Original filename or TU split. Byte-equal merges can be historically ambiguous |
| HYBRID IMAGE | The whole image equals the oracle. Every byte is owned by an accepted source, a pinned runtime member, linker fill, or explicit RAW debt | Natural link, completeness of the source |
| SOURCE LINK CLOSURE | Ordinary build from the stated sources and libraries resolves symbols without oracle substitution | Historical placement, byte identity or runtime behavior |
| NATURAL LINK | The historical linker reproduces layout and relocations from sources alone, with no oracle-derived ordering | Packed-file equality |
| FULL FILE | The packed or final file hash equals the oracle | Original source spelling or names |
| EQUIVALENT (separate axis) | Document the observed behavior, model assumptions, excluded paths and unresolved differences | Strict bytes or behavior outside the checked scope |

Assess [source provenance](source-authenticity.md) separately. Apply the same byte test to
natural and steered source. Projects can impose additional rules on what they publish.

Projects that drew these lines well:

- Kegg: the full WLINK image with zero raw debt (`kegg_recon@3f53b59:docs/verification.md`).
- Stunts rebuilds the packed file through an ordinary library-search link and names what it took from
  the image: the order of the library members (`stunts_recon@c4adf64:README.md`).
- In PoP2 v1.1 the build reproduced the expanded image and compressed payloads. File
  differences remained confined to relocation tables (`pop2_recon@527792b:docs/rtlink.md`).
- Pre2: the image, header fields and relocation **set** match, but five file bytes differ because
  the relocation order differs. The README's "byte-exact" overstates this
  (`pre2_recon@1bbd8f1:docs/executable.md`).
- Secret Agent: an accepted build that leaves 89, 80 and 31 bytes of undefined object storage
  explicitly unmatched (`sam_recon@30228ae:docs/object-holes.md`).

## Count coverage without double counting

- Filter by oracle version, target and accepted status. Report separate counts of records,
  unique bodies and the union of covered byte ranges. Deduplicate aliases, shared tails and
  identical-code folds. In SB1 US the verifier emitted 411 records for 407 unique accepted
  strict bodies. The six folded aliases added no bytes. The two standalone certificates
  were separate again (`blupi_recon@61c96b3:docs/STATUS.md`).
- Check what a summary counts. Ledger rows can be functions, data or repeated copies of one inline
  function in several objects. Blood II's 5,420 strict rows include such copies and two SDK
  renderers. Count unique addresses by proof kind and build (`blood2_recon@26cae3d:docs/behaviour/semantic/AUDIT.md`).
- Compare the section map independently. In one i386 COFF TU all 82 functions matched
  individually while eight starts differed. The section check used the COFF auxiliary
  symbol's logical length, excluding file alignment beyond the contribution
  (`icytower_rerecon@d9f72e3:tools/compare.py`, `icytower_rerecon@d9f72e3:FREEZE.md`).

## Near-misses that strict gates caught

These cases show what additional evidence to request.

- **CERVII:** a masked routine probe passed, then the whole-image comparison found 12 wrong bytes.
  The fixes were `Round` instead of `Trunc` and `Write` instead of `WriteLn`
  (`cervii_recon@8390a56:docs/STATUS.md`).
- **SimAnt Win16:** NE relocation-chain words were read as constants and as a shared code tail
  (`simantw_recon@c030975:docs/codegen-infrastructure.md`).
- **Grand Prix:** a 697-byte exact raster slice begins inside a routine
  (`gp_recon@d685a5c:docs/census.md`).
- **Blood II:** eight identical `IsServer` bodies. Strict status needs an expected RVA backed by the
  vtable.
- **Hercules:** a function with calls is equal only after its references are resolved. It stays
  CODEGEN_SIMILAR until each target has independent evidence. 711 functions wait for that proof, and
  no source search can help them (`hercules_recon@8976151:scripts/masked.py`).
- **MDK:** a whole-object certificate passed while the source only declared data that the original
  object defines. Add a control that turns one definition into `extern`
  (`mdk_recon@f365f89:docs/decisions.md`).
- **Icy Tower.** A skipped-path audit exposed an extra volatile read and wrong sprite selection.
  Both earlier certificates were superseded by strict matches. See `matching-loop.md`.
- **CyberStorm.** A switch key outside the public extent could change while the body still passed.
  Include a negative test that changes only the external key. Prove the table and key bytes at
  the reader and account separately for any alignment gap
  (`cyberstorm_recon@bb477ed:docs/verification.md`).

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
- Check an independent decoder against the stub. Where execution is permitted and the format
  supports it, vary the load segment and initial memory in an emulator. Compare the image,
  relocations and entry registers. For static-only projects, inspect the decoder and use known
  fixtures or exact repacking controls. Disclose which runtime checks remain unperformed.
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
| MZ overlays | RTLink/Plus 6.10 has 18-byte descriptors. Check per-overlay compression flags and expanded relocation positions (`pop2_recon@527792b:docs/rtlink.md`). Borland FBOV (TP `$O+`; `m602_recon@eb542b7:docs/notes/ovl63.md`). MS overlay INT 3F (`e_ovno` is not the INT 3F segment ID). Overlay ordinals are not stable identities |
| NE (Win16, BP7 DPMI) | Segment relocation records expand into chains. Chain words are loader metadata, not constants. Keep NE header and table bytes as LINK debt until reproduced. FARCALLTRANSLATION lowers a far call to `NOP; PUSH CS; CALL near` |
| PE/COFF (Win32) | `/Gy` COMDATs give per-function extents. ICF merges identical bodies, so prove the survivor through verified callers (Blupi FOLDED status). Prove import calls through IAT slots or exact `jmp [IAT]` thunks. Check C++ EH `.text$x`/`.xdata$x` companions. Base-relocation tables of DLLs are a separate obligation |
| LE (DOS/4GW) | Object:page:fixup tables. Watcom LEDATA chunk boundaries change fixup order. WLINK drops debug segments without `debug` |
| PMODE/W PMW1 | Compressed object payload. Third-party unpackers disagree, so port the official decoder. Recompression is a separate problem |
| Amiga hunk | Overlays and slots. Aztec small-data A4 versus absolute RELOC32. Literal tails follow `rts` |
| OMF objects | Preserve SEGDEF, GRPDEF, PUBDEF/EXTDEF, LEDATA/LIDATA, FIXUPP threads, frames, targets and addends, and record order. Fail closed on unsupported records. LEDATA cut rules shape relocation order (MSC 5.10 cuts at about 944 bytes or the 99th fixup; Watcom at +172 bytes `_TEXT` or 192 bytes of EXTDEF names) |

## Relocations and bindings

- Compare ordered records wherever observable. If a packer loses order, retain multiplicity
  and all surviving order constraints, including order within a bank. A set hides duplicates.
  Preserve the original stream alongside derived indexes. Compare only what survives and
  identify any unprovable ordering explicitly.
- Order semantics belong to each tool:
  - TLINK keeps object, then FIXUPP order.
  - MS LINK 3.65 keeps object, then FIXUPP order; EXEPACK then splits by bank.
  - RTLink/Plus 6.10 groups by output segment, symbol and field kind. See
    `compilers/microsoft-c-16bit.md` for the mixed-field counterexample.
  - MSC emits fixups in descending order within a LEDATA, while MASM and TASM emit ascending.
  - TASM single-pass forward references emit late.
- A binding needs independent evidence: a proven function start, an exact import thunk, data
  payload plus extent. A symbol name or an access width is not enough. A same-TU BYTE object can be
  read with a DWORD load (Hercules). One-past-end pointers need end-of-object evidence (Blupi).
- When bodies are duplicated, require an expected address from callers or vtables, or refuse to
  decide.
- **Audit the evidence behind each binding.** A gate that trusts the binding map can accept
  an incorrect source when the map itself is wrong. In one project a worker bound the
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

- Start a fresh run with no inherited PASS or cached object. Preserve the previous accepted
  revision until a replacement succeeds. Recompile the frozen candidate, every affected
  peer and data owner, then run all regression checks required by the gate.
- Use one writer for canonical source and accepted state, with a lock and a rollback journal or
  atomic commit. Workers produce candidates only.
- Run the full validation at acceptance and tooling boundaries, not after every hypothesis.
- A contributor without the original can still check a rename or cleanup: build base and change, and
  require the same bytes at the same addresses. This is only as good as the accepted base
  (`registry.py show oracle-free-change-check`).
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
| Hercules (PE functions, first gate) | ~500 |
| Arabela (TP6 plus LZEXE, full file) | ~530 |
| CERVII (TP6 full image) | ~710 |
| Blood II (PE functions) | ~720 |
| T602 (NE) | ~800 |
| Secret Agent | ~860 |
| Duke (three episodes, full packed files) | ~990 |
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
meaningful. In Duke the natural link came about an hour after the TU proofs. Rayman's PMWLITE `/C4` test
reproduced the packed original from decoded objects while the source link still differed.
Keep a packer control and a source-build result separate (`rayman_recon@d94c233:docs/LINK.md`,
`rayman_recon@d94c233:docs/STATUS.md`).

## Assembly-origin code is legitimate source

- When the evidence says a module was hand-written assembly, the reconstruction is assembly built
  with a real assembler and linker path. Evidence includes an author credit, a custom register ABI,
  and code that no compiler candidate reproduces under controlled probes.
- Forcing C onto it fails. Overkill tried Turbo C and MSC on ten routines. Ordinary C matched none,
  and four matched only after ABI and layout specialization
  (`overkill_recon@b2ac268:docs/c-match-diff-language.md`).
- Keep original inline-assembly regions in C as inline assembly.
- To show that a cited sequence is assembly, the gate should also find it nowhere in compiled code. Attribute each occurrence,
  and exempt no function, unit or instruction as a whole. Build the units a second time with a marker around each approved block and
  excuse only what lies between markers when the rest is the same code. Search whole instructions, not bytes: `0f57c0` (xorps) also lies
  inside `660f57c0` (xorpd), and exact bytes miss the same instructions in another stack slot. An entry that fails excuses nothing, and two
  entries cannot cite the same original bytes (`dukemp_recon@78f6431:tools/asmlist.py`, VC6; registry `inline-asm-attribution`).
- Classify carefully:
  - A MASM transliteration of compiled C is debt, not hand assembly (Grand Prix C-first).
  - Retained assembly is not proof of assembly authorship. Empires used 28 standalone plus 8
    contextual byte-negation probes before keeping its assembly
    (`empires_reconstruction@9f9adaf:docs/current/closure-frontier.md`).
