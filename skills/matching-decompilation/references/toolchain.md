# Historical toolchain: identify, pin, run

## Identity versus reproducing configuration

Keep two separate claims for every component (compiler, its passes, runtime library, assembler,
linker, packer):

- **Historically identified:** independent evidence shows this build was used.
- **Output-reproducing:** this configuration reproduces the accepted output. Others might as well.

Usually some components end up historically identified and others only reproducing. That is
fine as long as you say which is which. Typical cases:

- **Two compiler releases give identical output for all accepted code.** One example is MSC 5.00
  against 5.10 (`stunts`), where the 5.00 *runtime* members are falsified but the compiler release
  stays open. Others are VC5 RTM against SP2 (`hercules`) and Watcom 10.0/10.5/10.6 (`rayman`).
- **The runtime release is identified exactly while the game compiler is not.** Watcom 10.0 GA
  runtime, stub and DOS/4GW, with 10.0 and 10.0a indistinguishable (`kegg`).

Evidence strength, weakest to strongest:

1. PE linker-version field or Rich entry. Hint only. Linker 5.0 or 5.10 identifies neither CL nor
   the LINK build.
2. Banners and copyright strings. The banner can hide pass differences: VC5 CL 11.00.7022 ships with
   different C1/C2 builds, and the TP 6.01 maintenance release still reports 6.0.
3. Whole runtime or library member equality. This identifies the runtime family. The same member is
   often byte-identical across releases: MSC 6.00, 6.00A and QuickC 2.50 share DOS libraries, and
   Aztec 3.6a and 5.0a produce the same `segload`.
4. Startup code and fingerprints that differ between releases. For example the TP6.01 SYSTEM
   changes, or the MSC 5.10 `crt0` 197-byte match.
5. Discriminating codegen probes on real target functions: a function that matches under one
   candidate and fails under another.
   - SimAnt `DoAntLions` is 1,002 bytes under MSC 6.00AX and 1,001 under 6.00A.
   - Blupi `Display` matches the SP3 C2 and differs from RTM by 16 bytes.
   - Blood II renderers use Intel C 3.0 `call [reg+disp]` versus 2.4 load-then-call.
6. Natural reproduction of the whole image together with the tool's acquisition provenance, as in
   Duke, Kegg, Empires, CERVII and Arabela.

## Identification procedure

1. Start from reconnaissance evidence (runtime, startup, strings, format, packer, OMF records) to
   choose a compiler *family*. Then read the matching file in `compilers/` for known
   discriminators and rules.
2. Check `C:\tools` (`C:\tools\CATALOG.md`, `catalog.json`, `C:\tools\provenance\`). Most DOS and
   Win32 compilers we have met are already there with hashes and provenance. The catalog can lag
   behind the directory. Before you rely on a directory with no catalog entry (for example `tp601`,
   `bp70`, the Watcom and MSVC trees), find its own `provenance.json` or a project lock that pins
   it. Failing that, hash it and record it as unverified. A directory name is not a pinned tool.
3. Write tiny controlled probes that change **one axis** each: version, memory model, optimization
   flag, CPU, calling convention. Run them on functions whose bytes differ between candidates. A
   broad flag grid wastes time. Kegg separated `-d2` from `-od` with two unrelated exact functions.
4. Expect **per-module settings**:
   - SimAnt: `/Oe` only in its RNG module, `/Gs` per module, one fastcall module.
   - Blood II: the game modules each use different `.dsp` flags, and the renderers are built with
     Intel C instead of VC5.
   - Stunts: the final `seg007` object needs MSC 6.00 while everything else is MSC 5.10.
   - Grand Prix: some Circuit routines match only MSC 5.00 `/Oa`.
   - M602: `$S+` in some overlays and `$S-` in resident code.

   A single global flag line is a hypothesis you must test.
5. Record each settled profile and its negative controls in one place. Retire dead option and
   release trials explicitly so no one reruns them. Rayman's `docs/COMPILER.md` lists settled
   negatives.

## Things that change output that you might not expect

- **Debug-info switches change code or object records even when the shipped binary has no debug
  info.**
  - MSC 5.x `/Zd` (or `/Zi`) keeps a final `add sp,N` that the optimizer otherwise drops. This
    broke a Grand Prix plateau (`gp_recon@d685a5c:docs/status.md`).
  - MSC 6 `/Zi` splits LEDATA at function boundaries, which reproduces the fixup grouping in
    18 of 22 complete SimAnt C modules in the cited comparison. Two controls lose the
    correct order with `/Zi`. Decide per module (`simant_recon@6ae20563:docs/codegen-rules.md`).
  - Watcom 10.0 `-3s -d2` changes argument pushes relative to `-od` in the tested cases
    (`kegg_recon@3f53b59:docs/compiler-notes.md`).
- **The build environment leaks into output.**
  - MSC 5.10: the pass directory and `TEMP` strings share a near-heap budget with the TU's
    symbols. Near the limit, path length changes C2 output
    (`stunts_recon@76b6bfc:docs/msc510-codegen.md`). Pin the DOS-visible paths.
  - Watcom 10.0 `-ot`: CONST padding leaks stale source-buffer bytes, so host, path and CRLF
    become part of the output (Kegg T06/T08).
  - TP5.0: undefined `DB ?` object storage holds compiler buffer reuse (Secret Agent residue).
  - VC5: the `__FILE__` path is a compile input (Blupi `F:/Profil`).
  - MSC passes inspect their own directory and environment (SimAnt pins its physical tool
    directories).
- **The assembler can be part of the fingerprint through fixup order, not code bytes.** In Kegg,
  MASM 5.10A matched the code but changed WLINK fixup order, so TASM 3.1 is the only option. The
  forward-jump NOP and single-pass behaviour separate TASM 2.0 from 1.0 in Dave. Often no
  assembler can be told apart: TASM 1.0 to 2.01 and MASM 4 to 5.1 were byte-identical on Secret
  Agent probes.
- **Host linker behaviour.** VC5 LINK 5.10.7303's host CRT `qsort` can reorder tied ICF and archive
  members. Blood II reproduced import order only after binding the historical MSVCRT.

## Acquiring tools

Inspect `C:\tools` first. If a tool is missing:

- Prefer archived original media: PCjs disks pinned by commit and blob hash, WinWorld,
  archive.org, Discmaster, vendor ISO images.
- Extract it into a **new** `C:\tools\<product>-<version>[-variant]` directory. Do not run
  installers when you can avoid it.
- Record the source URL, archive hash, extraction method, per-file hashes and banner smoke test in
  `provenance.json`. Add the tool to `C:\tools\catalog.json` / `CATALOG.md`.

A verified tree is immutable. A patched, expanded or "bound" variant gets its own directory.
Examples: `msc-6.00a-c2l-bound`, `dosbox-x-...-simant-acceptance`. Truncated media happen (Rayman's
10.5 compiler payload was rebuilt from the ISO's packed images and CRC-checked). Hash everything.

## Running historical tools on Windows (local defaults)

| Tool kind | Runner | Notes |
|---|---|---|
| Real-mode DOS CLI tools: TCC, TPC, MSC 5/6 `CL`, MASM, TASM, MS LINK 3.x, RTLink, BINOBJ | `C:\tools\nmlgcdos\msdos.exe` (ReC98 P0281 fork), usually `-e -v5.00` | Fast: compiles take tens to hundreds of ms. Pass a reduced environment with only the tool directory on `PATH` and the scratch directory as `TEMP`/`TMP`. MSC 6.00 hangs were cured by a minimal environment |
| TLINK linking about 20 or more objects | `C:\tools\msdos\binary\i86_x64\msdos.exe` (upstream build) | The fork fails with DOS error 6. Upstream linked 276 objects identically in 30 of 30 runs (`empires_reconstruction@9f9adaf:docs/dos-runner.md`). Upstream builds mis-execute large TCC and TASM jobs, so use them for TLINK only |
| MSC 6.00 LINK 5.10 | Player gives L1093/L1089 | Older LINK or DOSBox-X instead. `C:\tools\bind-test` shows DOS LINK working where OS/2 LINK fails |
| BP 7.0 `BPC` (runtime-manager DPMI client) | MS-DOS Player, with `RTM.EXE` and `DPMI16BI.OVL` next to `BPC.EXE` | About 0.08 s per compile, byte-identical to DOSBox-X (0.7–0.9 s), which stays as the fallback. Without the RTM files it exits with 255 (`t602`; details in `compilers/borland-pascal.md`) |
| BC++ 3.0, 3.1 and TC++ 3.0 (`BCC`, `TCC`) | MS-DOS Player, with the `DPMI*` files next to the compiler and `PATH=.` | `Unable to open 'dpmimem.dll'` means that the directory name is too long: 66 characters work, 68 fail (measured with BC++ 3.1) |
| Other DPMI or protected-mode compilers: MSC 6.00AX `/EM`, MSC 7 `CL` (needs DPMI, R6901) | `C:\tools\dosbox-x\dosbox-x.exe`, headless | MS-DOS Player provides no general DPMI host. MSC 7 ran under Win 3.x in DOSBox-X (SimAnt Win16 compiler service). HX HDPMI32 timed out. Before you settle on DOSBox-X, check whether the tool ships its own DPMI host, as BP 7 does |
| Watcom tools hosted on DOS/4GW | Use the NT-hosted `BINNT` variants natively | These fail silently in MS-DOS Player. DOSBox-X serves as an independent cross-check host (Kegg verified parity) |
| LZEXE 0.90/0.91, some unpackers | DOSBox-X headless | They hang in MS-DOS Player |
| Win32 compilers: VC5/VC6, Intel C, Watcom NT, TDM GCC | Native processes, isolated `PATH/INCLUDE/LIB/TMP`, `CL`/`_CL_` cleared | VC5 `cl.exe` finds `c1/c1xx/c2` next to itself, and `link.exe` needs `msvcp50.dll` next to it. Restricted sandboxes can fail with WinError 623 (a host problem, not a compiler negative) |
| Amiga guest tools (Aztec C) | WinUAE (one instance at a time). `vamos` (amitools) for float-free jobs, which was byte-identical on 58 inputs | Route float and math-library jobs to WinUAE |

Benchmarks and DPMI probes for these backends are in `C:\tools\dos-backends\bench\`.

Other pitfalls:

- Git Bash rewrites `/AM`-style switches. Set `MSYS_NO_PATHCONV=1` or use `-X` switch syntax.
- Capstone in 16-bit mode prints `98`/`99` as `cwde`/`cdq`. They are `CBW`/`CWD`.
- DOS tools may need CRLF sources (Turbo C) or reject CRLF (Aztec `as`). Use Latin-1 or the
  original codepage. Pin encoding with `.gitattributes`.

**Concurrency:** measure before you fan out.

- Blupi's parallel VC5 builds froze the host twice. Its wrapper now caps the whole machine at six
  compiles.
- SimAnt's C7 service measured 20.1 compiles/s with 16 workers against 6.8/s with 4. Unbounded
  DOSBox sessions stalled at about 160 jobs; 96-job sessions worked.
- Never let a worker start a persistent compiler service. It dies with that worker.
- Give each compile a unique scratch directory. Shared output files (`build/omf.json`) collided in
  DuckTales DOS.

## Recording a toolchain

Put one machine-readable lock in the project. It contains per-file hashes of the compiler, passes,
libraries, startup objects and headers, the runner and its arguments, the DOS-visible paths and
environment, and one profile per module. Put one human note next to it listing the evidence,
confidence and open questions. Good models:

- `t602_recon@3c87a8c:config/toolchain.json` with `docs/notes/compiler_id.md`
- `stunts_recon@76b6bfc:layout/toolchain.json`
- `kegg_recon@2f0a659:docs/evidence.md`
