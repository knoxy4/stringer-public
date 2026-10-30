---
name: stringer-ci
description: Run STRINGER's CI before any commit or merge — fmt, clippy, tests, golden fixtures, fixture replay, data check, ABI header compile. Use when asked to "run CI", "check it", or before committing sim/, data/, tools/ or sim/include changes.
---

# STRINGER CI

1. Where am I?
   - On THOR (Windows, `X:\STRINGER`): `pwsh -NoProfile -File tools\ci_local.ps1`. It tests the last **commit** in a throwaway worktree (S5), so commit first. Heavy cargo breaks quiet GPU (CLAUDE.md, THOR traffic).
   - Anywhere else (Linux, macOS, cloud session): `bash tools/ci.sh`. It tests the working tree and needs no commit.
2. Report each step's ok/FAIL line. On a FAIL, read its log before changing anything.
3. A `golden` FAIL after a data or sim edit means behavior changed. Ask whether that change was intended. Only then `cargo run -q -p stringer_bench -- golden --write`, and say so in the commit.
4. Neither script compiles UE. If `sim/include/stringer_abi.h` or `ue/Source` changed, the UE build still has to pass on THOR (`tools\build_ue.ps1`, build lease). A red UE build blocks every lane.
