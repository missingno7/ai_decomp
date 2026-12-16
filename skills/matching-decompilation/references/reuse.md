# Choose an existing tool and test its assumptions

**Ask the registry first.** It answers which tool to start from, how well it is proven, its limits and a control
that must fail. Run from the skill directory:

```powershell
python scripts/registry.py find --for compiler:msvc-5 format:coff --family verify
```

`show ID` prints one entry, `tried WORDS` lists ideas that failed, `backlog REPO` lists improvements a project
lacks. This file adds what an entry cannot hold: how to introduce a tool, and where readers disagree.

**New project.** Identify the format, producer, model and claim first. Start with the narrowest
reader that covers them. Inspect its imports, companion tests and license. Use synthetic
inputs before a locked real sample. Keep the compiler configuration and acceptance decision local.

**Existing project.** Start with the local gate and a passing baseline. Introduce the proposed
control in scratch. Run old and proposed checks on the same inputs. Compare target identities,
unbound sites, every peer, storage, placement and exclusions. Investigate each changed verdict,
including new passes. Preserve the baseline until the project's fresh gate and review are complete.

These are **source-reviewed starting points**. A donor's tests describe what to try in your
environment. The pins are for reproducibility. The latest commit can drop a feature or move
to a port branch. Read a pin with `git -C ../jazz_recon show 8670ac9:tools/compare.py`.
Keep builds independent of other checkouts and pin verifier upgrades. If adopting code, record its
revision, paths, hashes, local changes and tests in the receiving project's existing provenance.

When a correction transfers, update the registry entry, and this file if readers disagree. Include the failing input,
the behavior expected from each variant and what was checked. For a tool that moved to a
different branch, retain the last inspected matching pin until its replacement passes the
same controls. In an ai_decomp checkout, run `python tools/check_skill.py --review OMF`
with the topic of interest to compare those pins against local branch tips.

## OMF records and 16-bit object coverage

Start with `pop2_recon@527792b:tools/omf.py` for Microsoft 16-bit records. Use
`pop2_recon@527792b:tests/test_omf.py` for FIXUPP threads, displacement and coverage,
and `pop2_recon@527792b:tests/test_omf_comdef.py` for the shared external index space.
It refuses two legal forms: fixups anchored to LIDATA, and omitted checksums. For C 7.00
CodeView objects see `simantw_recon@d2bf055:tools/omf.py`. The `omf.py` of Stunts and SimAnt checks neither
record sums nor unknown records.
For older Borland work, use `sam_recon@a885611:tools/omf.py` on the `matching-archive`
tag. The completed project's main branch retired the matching reader.

**Set checksum policy from producer evidence.** `gp_recon@d685a5c:tools/omf.py` checks the
record sum. `dostales_recon@fce7479:tests/test_omf.py` covers both computed and omitted
zero checksums. Treat omitted checksums as a distinct policy. Preserve holes separately
from explicit zero bytes. Use the [portable OMF controls](../scripts/omf_controls.py) to
test both decisions without any game files. A clean framing test still leaves fixups,
symbols and data ownership to verify.

## OMF dialects for Watcom, TASM and Borland

Select by record evidence. These forks cover different extensions.

- The widest reader is `mdk_recon@f365f89:tools/omf.py` (COMDAT, TASM, truncation and checksums). Its callers must
  look at `unsupported`.
- For TASM 2.0 location 5, use the tests in `rayman_recon@4cbcc92:tests/test_tasm.py`. Test both two-byte and four-byte fields
  and refuse an ambiguous signature. Never select a width because it produces a match.
- For Win32 Watcom C++ COMDAT and CEXTDEF, inspect `cyberstorm_recon@bb477ed:tools/omf.py`.
  Test switch keys and tables outside the function at the reader that uses them
  (`cyberstorm_recon@bb477ed:tools/test_gate.py`).
- For Borland VIRDEF, inspect `ke4_recon@7bb7420:tools/omf.py`. Check virtual segments
  addressed through external indices, including data and fixups. Verify a changed target
  at an unchanged offset with `ke4_recon@7bb7420:tests/test_dosmatch_unit.py`.

Keep unknown records visible. Require the proof layer to account for every relevant record.

## LE and DOS/4GW runners

Start with `kegg_recon@3f53b59:tools/le.py`. Compare against
`lameduke_recon@1d92453:tools/le.py` on overlapping features. Test page order,
object boundaries, a page-crossing fixup and conflicting duplicates. KE4 has Kegg's `le.py`, `dosrun.py` and
`libscan.py` unchanged, so agreement between the two proves nothing. Retain the ordered
stream alongside any site lookup map. PMW1 has a separate packing step, described in
`compilers/watcom.md`.

For the runner, inspect `ke4_recon@7bb7420:tools/dosrun.py`. Pin the actual loader
payload as well as the launcher and external host. Test a valid launcher with the wrong
payload and a failed compile with stale output. Keep lock paths and tool profiles local.
`kegg_recon@3f53b59:tools/libscan.py` produces masked candidates. Verify targets separately.

## NE, BP7 and Pascal harnesses

For a partial DPMI build, start with `jazz_recon@8670ac9:tools/compare.py` and
`jazz_recon@8670ac9:tools/selftest_compare.py`. Hold the caller bytes fixed. Replace
its callee with a stub at the same address, remove the binding, then try conflicting
bindings. Each unsupported identity should lose credit. Test near E8/E9 exits too.

**Backport to evaluate.** `t602_recon@3c87a8c:tools/compare.py` accepts equal decoded
relocation targets before consulting the binding map. Jazz requires additional identity
evidence for external code. Run that distinction on a T602 harness before drawing any
conclusion about its accepted ranges. Jazz's self-reference, auto-DS and peer rules are
scoped to its harness (`jazz_recon@8670ac9:docs/LEDGER.md`). Pin the actual Pascal
libraries as well as BPC. See `compilers/borland-pascal.md`.

## MZ, overlays and packing

For a small full-file target, `cervii_recon@8390a56:scripts/compare_exe.py` separates
header, body, ordered relocations and file equality. Change the record order, then
duplicate a site. A set hides both differences.

- LZEXE 0.91 maximum allocation differs between `duke1_recon@04ff1c0:tools/lz91.py`
  and `sam_recon@a885611:tools/lz91.py`. The latter accounts for growth when the
  maximum is finite. Test a finite maximum and 0xFFFF by exact repacking.
- Match the PKLITE variant first. Compare the 1.03 case in
  `lemmings_recon@70421ee:tools/unpack.py` with 1.12 in
  `dazzle_recon@44e8081:tools/unpack_pklite.py`. Preserve the tail.
- Separate a Borland FBOV descriptor (`m602_recon@eb542b7:tools/fbov.py`) from an
  RTLink manager fixup (`pop2_recon@527792b:tests/test_rtlink_fixups.py`). Check the
  MZ-declared boundary before classifying a tail. For RTLink/Plus 6.10, test compressed
  and stored overlays and two field kinds referencing one symbol. See the [RTLink
  controls](compilers/microsoft-c-16bit.md) and
  `pop2_recon@527792b:evidence/rtlink-probe/bucket-order/rule.md`.

## PE, COFF and binding evidence

For ordinary i386 COFF and PE32, start with `jazz2_recon@4f55efd:tools/coff.py`,
`jazz2_recon@4f55efd:tools/pe.py` and `jazz2_recon@4f55efd:tests/test_proof.py`.
Test overlapping relocations, a changed signed REL32 addend, truncated auxiliary
lengths, unbacked reads and a wrong import. A missing base relocation directory limits
the evidence available for absolute sites.

For several owners, use `hercules_recon@8976151:tests/test_group_linked_soundness.py`.
Remove a witness and recheck all dependents. Two callers must not prove one another
through a cycle. Change a data owner without changing instruction bytes. Check symbol
alias collisions with `rayman_recon@4cbcc92:tests/test_integrate.py`.

## ELF, section layout and multiple builds

Test bytes outside every function. `jng_recon@ca8e5ab:tools/test_gate.py` changes
alignment fill, data and census coverage. `jng_recon@ca8e5ab:tools/objproof.py`
states which ELF sections remain unplaced. Carry those exclusions into the result.
For relocated COFF text compare `icytower_rerecon@d9f72e3:tools/compare.py`.

Keep verdicts per build. `jng_recon@ca8e5ab:tools/both.py` measures two builds from
one source. `ke4_recon@7bb7420:tools/both.py` combines Win32 STRICT with a unique DOS
FOUND. Preserve those distinctions when aggregating results. See `verification.md`.

## Mismatch diagnostics and branch checks

Give the worker a small context packet and the first differing instructions. See
`jazz_recon@8670ac9:tools/capsule.py` and `jazz_recon@8670ac9:tools/rdiff.py`.
Test shared tails and shifted neighbors with `cyberstorm_recon@bb477ed:tools/blockers.py`.
Check whether displacement drift equals target movement minus next-instruction movement.

For deeper diagnosis, compare `lameduke_recon@1d92453:tools/blockdiff.py` and
`rayman_recon@4cbcc92:tests/test_semir.py`. Deliberately change an operation and
check that the diagnostic notices. Keep unsupported effects unknown.
`rayman_recon@4cbcc92:tools/dangling_else.py` warns about indentation. Same-line nesting
can hide the issue. Trace volatile reads and joins independently as in
`icytower_rerecon@d9f72e3:tools/check_frame_paths.py`. See `matching-loop.md`.

## Promotion, rollback and concurrency

Start with `icytower_rerecon@d9f72e3:tools/transaction.py` and
`icytower_rerecon@d9f72e3:tests/test_workflow.py`. Interrupt each write, then change
one file before recovery. Preserve the user's edit. For concurrent readers and writers
use `stunts_recon@c4adf64:tests/test_promotion_transactions.py`. Keep the writable paths,
ledger and acceptance policy under the receiving project's control.

Test child startup, failed job setup and descendant cleanup after timeouts with
`lemmings_recon@70421ee:tests/test_bounded_process.py`. Windows compiler slots in
`blood2_recon@26cae3d:scripts/build.py` share locks under a checkout. Test two distinct
roots before claiming a host-wide cap. See `blood2_recon@26cae3d:scripts/test_compile_slots.py`.
