# Provenance key

**You do not need to read this file to use the skill.** It resolves the short keys used in the
references (`stunts`, `kegg` and so on) to the repository and immutable commit the evidence came
from. Use it to reproduce or challenge a finding. The guidance itself is in the other reference
files.

Repositories are siblings under `D:\Prog` or under `github.com/missingno7`. They are evidence, not
dependencies: never modify them from here, and never run their scripts to "refresh" this skill.
Evidence references use the form `repo@commit:path`. Run `python tools/check_skill.py` from the
ai_decomp root to check that they still resolve. These rows describe specific historical
snapshots. For tool selection, use the file-specific pins and controls in `references/reuse.md`.
They can point to different revisions of the same repository, including older matching branches.
Use `python tools/check_skill.py --review` to identify cited files that differ on local branches.

| Key | Repository @ commit inspected | Target, format | Toolchain (status) | Evidence at that revision |
|---|---|---|---|---|
| arabela | `arabela_recon@08d933b` (GitHub) | DOS MZ, LZEXE 0.90 | TP 6.0 (identified) | Full packed file |
| blood2 | `blood2_recon@26cae3d` | Win32 PE, EXE and DLLs | VC5 SP3 (reproducing), Intel C 3.0 and 2.4 for renderers | 5,420 strict rows across 8 images. Rows include duplicate copies and two SDK renderers. No full PE |
| ignition | `ignition_recon@acbc2af` | Win32 PE (one EXE), DOS LE sibling | MSVC 4.2 (CL 10.20.6166, historical), Watcom 10.x DOS build, TASM32 asm modules | 180 strict functions of 1,012; function proofs only, no object or PE |
| blupi | `blupi_recon@0722e7e` | Win32 PE, C++ | VC5 SP3 C2 (reproducing), DX5 headers | SB1 US 90.1% strict game text bytes, two standalone certificates. Report other variants separately |
| cervii | `cervii_recon@8390a56` | DOS MZ | TP 6.0 (identified) | Full file |
| cyberstorm | `cyberstorm_recon@bb477ed` | Win32 PE 1.10A | Watcom 10.6 runtime identified, wpp386 10.6 reproducing | Strict function extents and resource checks. Full link open |
| dave | `dave_recon@17f9682` | DOS MZ, LZEXE 0.91 | TC++ 1.00, TASM 2.0, TLINK 3.0 | Full packed file. Some data is decoded from the oracle at build time |
| dazzle | `dazzle_recon@44e8081` | DOS MZ, PKLITE 1.12 | BC++ 3.0 (reproducing) | Object and segment comparison |
| dostales | `dostales_recon@fce7479` | DOS MZ, EXEPACK, overlays | MSC 5.10 family (reproducing) | Bootstrap: two ASM components |
| duke | `duke1_recon@04ff1c0` (tag `matching-archive`) | DOS MZ ×3, LZEXE 0.91 | TC 2.0, TASM 1.0, TLINK 2.0 | Full packed files, all three episodes |
| empires | `empires_reconstruction@9f9adaf` | DOS MZ | TC 2.0, TASM 1.0, TLINK 2.0 (identified) | Full file from one TLINK run, no adapter left |
| gp | `gp_recon@d685a5c` | DOS MZ ×5, EXEPACK | MSC 5.00/5.10, MASM 5.10 (reproducing) | Strict functions shared across two games |
| hercules | `hercules_recon@8976151` | Win32 PE, EXE and DLLs | VC5 RTM (reproducing) | 1,633 accepted functions, 1,442 of them with proven references. 711 more are instruction-equal with open references |
| dukemp | `dukemp_recon@a7fe65b` | Win32 PE, one EXE and 11 DLLs, C++ | VC6 SP5 + Processor Pack, LINK 6.00.8447 (reproducing) | 9,884 strict functions, about 96% of the first-party code. Whole modules: only small DLLs link nearly equal |
| wormsrt | `wormsrt_recon@a454aec` | Win32 PE (one EXE) | VC6 SP4 + Processor Pack, LINK 6.00.8447 (identified) | 39 of 149 functions in 4 TUs: three STRICT, one STRICT_PENDING on cross-TU calls. Data layout of all four reproduced. Whole PE open |
| icytower | `icytower_rerecon@d9f72e3` | Win32 PE with DWARF | TDM-GCC 4.4.1-tdm-2 SJLJ (reproducing) | 253/253 strict game functions, 25/25 resolved game text contributions, ordinary source link closes. Full PE open |
| jazz | `jazz_recon@8670ac9` | DOS DPMI NE | BP 7.0 (reproducing) | Whole NE. A checked step rewrites 11 loader-name bytes |
| jazz2 | `jazz2_recon@4f55efd` | Win32 PE | VC5 SP3 and VC6 (candidates) | Tools and controls only |
| jng | `jng_recon@ca8e5ab` | Linux ELF and Win32 PE | GCC 4.6.3, MSVC 2012 (reproducing) | Functions matched in both builds |
| ke4 | `ke4_recon@7bb7420` | DOS/4GW LE and Win32 PE | Borland C++ 5.0 (reproducing) | Functions, two builds |
| kegg | `kegg_recon@3f53b59` | DOS/4GW LE | Watcom 10.0 GA, TASM 3.1, WLINK | Full image from one WLINK run |
| lameduke | `lameduke_recon@1d92453` | DOS/4GW LE | Watcom 9.5, MASM 5.10 (reproducing) | Strict functions. Whole file open |
| lemmings | `lemmings_recon@7020f7e` | DOS MZ, PKLITE | NASM flat image (not historical) | Exact unpacked image |
| m602 | `m602_recon@eb542b7` | DOS MZ plus FBOV overlays | TP 6.01 + TV (identified) | Strict routines |
| mdk | `mdk_recon@f365f89` | Win32 PE | Watcom 11.0 `-mf -5r -s -oaxt -of+ -fpi` (reproducing) | 1,226 accepted functions |
| overkill | `overkill_recon@9377201` (GitHub, history at `b2ac268`) | DOS MZ, nested packers | TASM 1.0, TLINK 2.0 (reproducing) | Exact image and relocation set |
| pop2 | `pop2_recon@527792b` | DOS MZ v1.1 with RTLink overlays | MSC 6.00A, RTLink/Plus 6.10 (reproducing) | Image and compressed payloads equal. File differs in relocation order |
| pre2 | `pre2_recon@314aa21` | DOS MZ, shipped as LZW `PRE2.SQZ` | TASM 1.0 (reproducing), TLINK 2.0 (strong) | Exact image and relocation set of the expanded file. 5 file bytes differ in order |
| rayman | `rayman_recon@4cbcc92` | DOS PMODE/W PMW1 | Watcom 10.6 profile (reproducing) | 1,756 STRICT records, 140 of them steered. Original repacks exactly. Linked source image differs |
| sam | `sam_recon@b612621` | DOS MZ ×3, LZEXE 0.91 | TP 5.0 (identified), TASM 1.0 | Accepted with documented residue (object holes) |
| simant | `simant_recon@af2d293` | DOS MZ plus RTLink overlays | MSC 6.00AX (identified), MASM 5.10 | 1,639 of 1,644 functions exact. Whole EXE not built |
| simantw | `simantw_recon@d2bf055` | Win16 NE | C 7.00 (reproducing), LINK 5.30, RC 3.10 | Natural build equals the whole file. Steered functions and inferred line layouts are listed |
| stunts | `stunts_recon@c4adf64` | DOS MZ, EXEPACK | MSC 5.10 (reproducing), one TU under MSC 6.00, MASM 5.10 | HYBRID_EXACT, and a library-search link that equals the packed file. Library member order comes from the image |
| t602 | `t602_recon@3c87a8c` | DOS DPMI NE | BP 7.0 `-CP` (identified) | Strict application and library ranges recorded separately. Whole segments open |
| tales | `tales_recon@53b92b1` | Amiga hunk with overlays | Aztec C 3.6a (reproducing) | 282 functions. Natural hunk topology |
| ugh | `ugh_recon@1000dba` | DOS MZ, PKLITE 1.15 | BC++ 3.0, TASM 3.0, TLINK 5.0 (reproducing) | Full packed file through a derived variant for 35 relocation positions |

## External methodology

External tools are linked in the registry (`external` fields).

The [lemiur skill collection](https://github.com/lemiur/Game-Decompilation-Skill-For-Claude/tree/104a9bf15cfca76a074824eb3b5ba94e964f94f0/.claude/skills)
informed source review, helper discovery in exact callers, diagnosis, variant selection and the
mapping of project commands. The binary result and source assessment remain independent.
Project evidence above supplies the compiler observations. The local Git checker covers sibling repositories only.

Superseded material is not part of this skill. The ai_decomp research catalogs of 2026-09 (Stunts,
SimAnt Win16, Icy Tower predecessor, Empires snapshots) are in ai_decomp's git history before the
2026-10 consolidation.
