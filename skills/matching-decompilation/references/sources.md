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
| blood2 | `blood2_recon@849d295` | Win32 PE, EXE and DLLs | VC5 SP3 (reproducing), Intel C 3.0 for renderers | 5,058 strict functions across 8 images. No full PE |
| blupi | `blupi_recon@61c96b3` | Win32 PE, C++ | VC5 SP3 C2 (reproducing), DX5 headers | SB1 US 90.1% strict game text bytes, two standalone certificates. Report other variants separately |
| cervii | `cervii_recon@8390a56` | DOS MZ | TP 6.0 (identified) | Full file |
| cyberstorm | `cyberstorm_recon@bb477ed` | Win32 PE 1.10A | Watcom 10.6 runtime identified, wpp386 10.6 reproducing | Strict function extents and resource checks. Full link open |
| dave | `dave_recon@17f9682` | DOS MZ, LZEXE 0.91 | TC++ 1.00, TASM 2.0, TLINK 3.0 | Full packed file. Some data is decoded from the oracle at build time |
| dostales | `dostales_recon@fce7479` | DOS MZ, EXEPACK, overlays | MSC 5.10 family (reproducing) | Bootstrap: two ASM components |
| duke | `duke1_recon@9ba0d12` | DOS MZ ×3, LZEXE 0.91 | TC 2.0, TASM 1.0, TLINK 2.0 | Full packed files, all three episodes |
| empires | `empires_reconstruction@9f9adaf` | DOS MZ | TC 2.0, TASM 1.0, TLINK 2.0 (identified) | Full file from one TLINK run, plus one FIXUPP-order adapter |
| gp | `gp_recon@d685a5c` | DOS MZ ×5, EXEPACK | MSC 5.00/5.10, MASM 5.10 (reproducing) | Strict functions shared across two games |
| hercules | `hercules_recon@73c6320` | Win32 PE, EXE and DLLs | VC5 RTM/SP2 (reproducing) | 132 strict functions |
| icytower | `icytower_rerecon@d9f72e3` | Win32 PE with DWARF | TDM-GCC 4.4.1-tdm-2 SJLJ (reproducing) | 253/253 strict game functions, 25/25 resolved game text contributions, ordinary source link closes. Full PE open |
| kegg | `kegg_recon@2f0a659` | DOS/4GW LE | Watcom 10.0 GA, TASM 3.1, WLINK | Full image from one WLINK run |
| lemmings | `lemmings_recon@7020f7e` | DOS MZ, PKLITE | NASM flat image (not historical) | Exact unpacked image |
| m602 | `m602_recon@eb542b7` | DOS MZ plus FBOV overlays | TP 6.01 + TV (identified) | Strict routines |
| overkill | `overkill_recon@9377201` (GitHub, history at `b2ac268`) | DOS MZ, nested packers | TASM 1.0, TLINK 2.0 (reproducing) | Exact image and relocation set |
| pop2 | `pop2_recon@527792b` | DOS MZ v1.1 with RTLink overlays | MSC 6.00A, RTLink/Plus 6.10 (reproducing) | Image and compressed payloads equal. File differs in relocation order |
| pre2 | `pre2_recon@1bbd8f1` | DOS MZ | TASM 1.0 (reproducing), TLINK 2.0 (strong) | Exact image and relocation set. 5 file bytes differ in order |
| rayman | `rayman_recon@d94c233` | DOS PMODE/W PMW1 | Watcom 10.6 profile (reproducing) | 1,602 STRICT and 223 NEAR_MATCH records in `config/units.json`. Original repacks exactly. Linked source image differs |
| sam | `sam_recon@b612621` | DOS MZ ×3, LZEXE 0.91 | TP 5.0 (identified), TASM 1.0 | Accepted with documented residue (object holes) |
| simant | `simant_recon@4f5a320` | DOS MZ plus RTLink overlays | MSC 6.00AX (identified), MASM 5.10 | Strict TUs. Source build is semantically verified |
| simantw | `simantw_recon@a5315054dfaa` | Win16 NE | C 7.00 (reproducing), LINK 5.30 | The manifest separates byte-matched code, semantic candidates and data. Hybrid image includes RAW debt |
| stunts | `stunts_recon@b4a70de` | DOS MZ, EXEPACK | MSC 5.10 (reproducing), one TU under MSC 6.00, MASM 5.10 | HYBRID_EXACT with zero raw debt. Natural link open |
| t602 | `t602_recon@3c87a8c` | DOS DPMI NE | BP 7.0 `-CP` (identified) | Strict application and library ranges recorded separately. Whole segments open |
| tales | `tales_recon@53b92b1` | Amiga hunk with overlays | Aztec C 3.6a (reproducing) | 282 functions. Natural hunk topology |

## External methodology

The [lemiur skill collection](https://github.com/lemiur/Game-Decompilation-Skill-For-Claude/tree/104a9bf15cfca76a074824eb3b5ba94e964f94f0/.claude/skills)
informed source review, helper discovery in exact callers, diagnosis, variant selection and the
mapping of project commands. The binary result and source assessment remain independent.
Project evidence above supplies the compiler observations. The local Git checker covers sibling repositories only.

Superseded material is not part of this skill. The ai_decomp research catalogs of 2026-09 (Stunts,
SimAnt Win16, Icy Tower predecessor, Empires snapshots) are in ai_decomp's git history before the
2026-10 consolidation.
