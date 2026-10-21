# Provenance key

**You do not need to read this file to use the skill.** It resolves the short keys used in the
references (`stunts`, `kegg` and so on) to the repository and immutable commit the evidence came
from. Use it to reproduce or challenge a finding. The guidance itself is in the other reference
files.

Repositories are siblings under `D:\Prog` or under `github.com/missingno7`. They are evidence, not
dependencies: never modify them from here, and never run their scripts to "refresh" this skill.
Evidence references use the form `repo@commit:path`. Run `python tools/check_skill.py` from the
ai_decomp root to check that they still resolve.

| Key | Repository @ commit inspected (2026-10-21) | Target, format | Toolchain (status) | Strongest proof reached |
|---|---|---|---|---|
| arabela | `arabela_recon@08d933b` (GitHub) | DOS MZ, LZEXE 0.90 | TP 6.0 (identified) | Full packed file |
| blood2 | `blood2_recon@849d295` | Win32 PE, EXE and DLLs | VC5 SP3 (reproducing), Intel C 3.0 for renderers | 5,058 strict functions across 8 images. No full PE |
| blupi | `blupi_recon@86053d0` | Win32 PE, C++ | VC5 SP3 C2 (reproducing), DX5 headers | 90.1% of game `.text` strict, 2 EQUIVALENT certificates |
| cervii | `cervii_recon@8390a56` | DOS MZ | TP 6.0 (identified) | Full file |
| cyberstorm | `cyberstorm_recon` (assets only; static onboarding exercise 2026-10-21) | Win32 PE EXE and DLL | Watcom C/C++32 runtime banner, WLINK 2.x field (unverified) | None. Not started |
| dave | `dave_recon@17f9682` | DOS MZ, LZEXE 0.91 | TC++ 1.00, TASM 2.0, TLINK 3.0 | Full packed file. Some data is decoded from the oracle at build time |
| dostales | `dostales_recon@fce7479` | DOS MZ, EXEPACK, overlays | MSC 5.10 family (reproducing) | Bootstrap: two ASM components |
| duke | `duke1_recon@9ba0d12` | DOS MZ ×3, LZEXE 0.91 | TC 2.0, TASM 1.0, TLINK 2.0 | Full packed files, all three episodes |
| empires | `empires_reconstruction@9f9adaf` | DOS MZ | TC 2.0, TASM 1.0, TLINK 2.0 (identified) | Full file from one TLINK run, plus one FIXUPP-order adapter |
| gp | `gp_recon@d685a5c` | DOS MZ ×5, EXEPACK | MSC 5.00/5.10, MASM 5.10 (reproducing) | Strict functions shared across two games |
| hercules | `hercules_recon@73c6320` | Win32 PE, EXE and DLLs | VC5 RTM/SP2 (reproducing) | 132 strict functions |
| icytower | `icytower_rerecon@70ece2a` (predecessor: GitHub `icytower_recon@a7bfbb0`) | Win32 PE with DWARF | TDM GCC 4.4.1 (family identified) | 251 of 253 strict, 2 EQUIVALENT, 24 of 25 TU texts |
| kegg | `kegg_recon@2f0a659` | DOS/4GW LE | Watcom 10.0 GA, TASM 3.1, WLINK | Full image from one WLINK run |
| lemmings | `lemmings_recon@7020f7e` | DOS MZ, PKLITE | NASM flat image (not historical) | Exact unpacked image |
| m602 | `m602_recon@eb542b7` | DOS MZ plus FBOV overlays | TP 6.01 + TV (identified) | Strict routines |
| overkill | `overkill_recon@9377201` (GitHub, history at `b2ac268`) | DOS MZ, nested packers | TASM 1.0, TLINK 2.0 (reproducing) | Exact image and relocation set |
| pop2 | `pop2_recon@e1a7ed4` | DOS MZ plus RTLink overlays | MSC 6.00 (reproducing), RTLink 6.10 fixture | Strict components |
| pre2 | `pre2_recon@1bbd8f1` | DOS MZ | TASM 1.0 (reproducing), TLINK 2.0 (strong) | Exact image and relocation set. 5 file bytes differ in order |
| rayman | `rayman_recon@48ad7a6` (earlier survey `26ec14d`) | DOS PMODE/W PMW1 | Watcom 10.6 profile (reproducing), runtime 10.5/10.6 | 1,091 strict of 1,511 recorded functions. No linked image yet |
| sam | `sam_recon@b612621` | DOS MZ ×3, LZEXE 0.91 | TP 5.0 (identified), TASM 1.0 | Accepted with documented residue (object holes) |
| simant | `simant_recon@4f5a320` | DOS MZ plus RTLink overlays | MSC 6.00AX (identified), MASM 5.10 | Strict TUs. Source build is semantically verified |
| simantw | `simantw_recon@c030975` | Win16 NE | C 7.00 (reproducing), LINK 5.30 | 813 functions in a hybrid image with RAW debt |
| stunts | `stunts_recon@b4a70de` | DOS MZ, EXEPACK | MSC 5.10 (reproducing), one TU under MSC 6.00, MASM 5.10 | HYBRID_EXACT with zero raw debt. Natural link open |
| t602 | `t602_recon@62f7af0` | DOS DPMI NE | BP 7.0 `-CP` (identified) | First strict ranges |
| tales | `tales_recon@53b92b1` | Amiga hunk with overlays | Aztec C 3.6a (reproducing) | 282 functions. Natural hunk topology |

Superseded material is not part of this skill. The ai_decomp research catalogs of 2026-09 (Stunts,
SimAnt Win16, Icy Tower predecessor, Empires snapshots) are in ai_decomp's git history before the
2026-10 consolidation.
