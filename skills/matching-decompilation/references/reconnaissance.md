# Reconnaissance: find stronger evidence before decompiling

The cheapest matched byte is one you did not have to reverse-engineer. Before you write any
matching source, spend a bounded effort (hours, not days) on the searches below. Write down
positive and negative results. Provenance keys in parentheses resolve through `sources.md`.

## 1. Choose the oracle deliberately

List and hash every copy of the program: installed and archive files, patches, localized builds,
demos, repacks, episodes, packed and unpacked forms. Diff them before you pick a primary.

- **The installed EXE is often patched.** A one-byte no-CD `ret` patch separated the installed EXE
  from the original InstallShield member (`hercules`). A second shipped copy differed by five
  bytes (`pop2`). Prefer the archive member. Keep the installed file as runtime evidence only.
- **Two variants can share a load image and still differ in relocations,** for example by a
  duplicate entry (`gp`). Compare the ordered relocation stream, the multiset and the set, not just
  the image hash.
- **Localized builds and demos may share `.text`.** Keep them as secondary evidence for source
  differences and object sizes (`blupi`).
- **Check the content of each variant.** A store build redirects `WINMM.dll` to `_INMM.dll`.
  The comparison also found changes in code, data, resources and the PE checksum
  (`cyberstorm_recon@bb477ed:docs/evidence.md`). Compare section hashes, imports, exports,
  entry points, resources and debug directories even when sizes and timestamps agree.
- **Patchers and updaters are evidence about versions, not oracles.** They are often packed
  separately (PKLITE), and they document the version chain.
- **Lock packed and unpacked identities separately,** and note what unpacking loses. LZEXE sorts
  relocations and rewrites the allocation fields (`sam`, `arabela`). EXEPACK partitions
  relocations by 64 KB bank (`stunts`).

## 2. Read the binary for embedded evidence

| Evidence | What it gives you | Caveat |
|---|---|---|
| DWARF or COFF symbols in the EXE | Check which ranges, CU paths, declaration lines, types, scopes and location lists survive | Index on demand. Distinguish source order from emission order. A symbol alone establishes neither a complete extent nor a variable's lifetime (`icytower`) |
| Shipped SYM or MAP files | Public names and segment identities | The generator version may be unknown (`simantw`) |
| `__FILE__` and assertion paths | Original filenames and paths. The path is a compile input you must reproduce | Do not fake it with `#line` (`blupi`). A debug build of a sibling can expose dozens of paths (`blood2`) |
| OMF comment records, compiler banners | Exact compiler release (`TC86 Borland Turbo C++ 1.00`) | EXEPACK and similar packers strip OMF records. Compile a probe and read its record instead (`dave`) |
| Runtime copyright strings, library banners | Runtime family, third-party libraries (ProGraphx, Genus PCX, Turbo Vision, MFC) | A family, not a release |
| Header GUIDs, import sets | SDK version (DirectX 5 versus 6) | Exact GUID matches are strong |
| PE linker version, Rich header | Hints only | Linker 5.0 or 5.10 identifies neither CL nor the LINK build |

## 3. Identify library and runtime code instead of decompiling it

- **Compare whole library members, including fixups,** against candidate libraries. A matching
  member is attributed and rebuilt from the original library, not rewritten.
- **Report library coverage separately** from game code.
- **Expect identical members across compiler releases.** They identify the family, not the release
  (see `toolchain.md`).
- **Third-party libraries can be identified across games.** A graphics toolbox shared between two
  games from one publisher was confirmed through shared tables and routine bytes (`sam`, `duke`).

## 4. Search for source and related builds

Search in this order of usual leverage. Record each query.

1. **Official source releases and SDKs.** These are usually partial: game modules plus API headers,
   without the engine. Another title's release from the same studio may supply a missing library
   member (`blood2`).
2. **Debug or unoptimised builds of the same engine.** Use their assertion paths, `/Od` statement
   forms and decorated names.
3. **Earlier and later versions, sequels, sibling games on the same engine, episodes.** Expect mixed
   ancestry. Support and UI code is often shared while gameplay is not (`blupi`). Episodes usually
   build from one parameterized source (`duke`, `sam`).
4. **Ports and console versions.** These give names, types, table layouts and semantics, never x86
   bytes. Exported Android symbols, PS1 decompilations, MIPS overlays that share level tables, and
   symbol-bearing FM Towns builds have all helped (`rayman`, `hercules`, `pop2`).
5. **Community decompilations and tools.** In an ai_decomp checkout, `python tools/catalog.py find NAME --all`
   searches public ones by game, and `find --compiler "visual c++ 4.2"` lists projects that already fought the same compiler.
   Before you use one:
   - Check that its specimen hash matches your oracle.
   - Derive its address convention: file offset, IDA address or DS-relative.
   - Assume it was edited. One community `asmorig` rewrote CRT instructions (`stunts`).
   - Treat its claims as hypotheses that you check instruction by instruction (`dave`).
6. **Earlier internal projects for the same game.** Import candidates only after a fresh compile
   and fixup check. Skip stale receipts (`empires`).

## 5. Establish ancestry, not resemblance

Shared behaviour does not prove shared source. Evidence, from strongest to weakest:

- **The same maintained source passes strict checks on every target,** each built with its own
  evidenced profile. This proves source compatibility with both targets, not one original file or
  TU (`gp`).
- **Exact identities:** byte-identical headers or files, identical initializer byte runs, shared
  decorated names or assertion paths, dated intermediate builds.
- **Two or more independent structural anchors** when compilers or CPUs differ. Anchors include
  rare strings, constants, CRT calls, switch cardinality, call-graph neighbourhood and member
  offsets (`simant`).
- **Opcode similarity across different compilers or ABIs is not evidence.** Neither is a matching
  algorithm or matching names alone.

Seeding from related source speeds up the start but does not finish the hard tail:

- Drafting untouched objects from a port's source gave 30 to 45% strict starts. Hard-tail targets
  gave 0 of 15 (`rayman`).
- Calibrate any seeder or adapter on already-matched functions first. A 198-function positive
  control (44% came back strict) exposed a rewrite bug before the tool was used on new code.
  Recovering names that exist only in the port gave 0 new matches from 13 functions; that line
  was stopped for poor return (`rayman`).
- The same source in two DLLs of one game still differed by two immediates (`hercules`).

## 6. Record negative searches

Write one line per search:

- the date;
- the place: archive.org, GitHub, cover discs, FTP mirrors, publisher pages, Discmaster, vendor
  media;
- the query and scope;
- the result;
- "not proof of absence".

Never upgrade "not recorded" into "searched and absent". Good examples: `blood2` "Hunt 7287" and
`hercules` bounded search.

Query templates. Run each against archive.org, GitHub and a general web search:

- `"<title>" source code`, `"<title>" decompilation` or `reverse engineering`
- `"<developer>" "<engine or library>" source`
- `"<exact EXE name>" "<version>"`
- `"<oracle SHA-256 or MD5>"`
- `"<distinctive banner or error string>"`
- `"<title>" debug build / beta / prototype / demo`
- `"<title>" <other platform> symbols`

Use three distinct states:

- **searched, nothing found** (with the scope);
- **not searched yet**;
- **out of scope for this task** (for example the task forbids web access or other repositories).

The last two are not negatives.

## Output

Keep one short evidence note per project, not a framework. It covers:

- the oracle set and the chosen primary;
- the format and packer;
- runtime and library identifications;
- candidate toolchains;
- source and ancestry leads, with how strong each is;
- negative searches.

Then decide what needs reconstructing:

- Skip library code, runtime code and code with available source.
- Classify each region as compiled C/C++/Pascal or hand assembly.
- Count a MASM transliteration of compiled C as debt, not as hand assembly (`gp`).
