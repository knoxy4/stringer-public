#!/usr/bin/env bash
# Portable CI for Linux / macOS / cloud Claude Code sessions: the cargo + data + fixture-replay half of
# tools/ci_local.ps1 (no UE, no lease, no worktree: it tests the working tree, not a commit).
#   bash tools/ci.sh            exit code = number of failed steps
set -u
cd "$(dirname "$0")/.."
fail=0
step() { local name=$1; shift; if "$@" >/tmp/stringer_ci_"$name".log 2>&1; then echo "ok       $name"; else echo "FAIL     $name (log /tmp/stringer_ci_$name.log)"; fail=$((fail+1)); fi; }
py=$(command -v python3 || command -v python)
( cd sim
  step fmt    cargo fmt --all --check
  step clippy cargo clippy --workspace --all-targets -- -D warnings
  step test   cargo test --workspace
  step golden cargo run -q -p stringer_bench -- golden --check
  for f in ../ue/Fixtures/*.jsonl; do
    [ -e "$f" ] || continue
    step "replay_$(basename "$f" .jsonl)" cargo run -q -p stringer_bench -- replay --log "$f"
  done
  exit $fail ); fail=$?
step data "$py" tools/check_data.py data
step gate_desk "$py" tools/test_gate_desk.py
if command -v gcc >/dev/null; then
  printf '#include "stringer_abi.h"\nint main(void){return 0;}\n' > /tmp/stringer_abi_check.c
  step abi_c   gcc -fsyntax-only -Isim/include /tmp/stringer_abi_check.c
  step abi_cxx g++ -fsyntax-only -x c++ -Isim/include /tmp/stringer_abi_check.c
fi
echo "ci: $fail failed"
exit $fail
