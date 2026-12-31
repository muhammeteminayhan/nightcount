#!/usr/bin/env bash
# Phase 5: the suite's nights, one after another. Inside scripts/shell.sh:
#
#   scripts/shell.sh scripts/phase5_suite.sh s101 s102 ... s110
#
# Runs scripts/phase5_night.sh for each scenario under generated/scenarios/ in the order given.
# A failed night does not stop the suite: it is kept, and the scenario is run again at the end
# (docs/05-reconcile.md says when a night counts). Before each night it waits for the last
# night's stack to be gone. Prints one line per night, also kept in results/phase5/run.txt.
# (Until 2027-01-01 OUT was not set, so those lines failed with "OUT: unbound variable";
# the suite of 2026-12-31 ran so. The exit status was returned all the same.)
# One { ... exit; } block, so that an edit to this file cannot change a suite in progress.
{
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; exit 2; }
cd "$NIGHTCOUNT_ROOT"
ROOT="$NIGHTCOUNT_ROOT"
OUT="$ROOT/results/phase5"   # gate_lib's log appends to $OUT/run.txt: the suite's own lines
# shellcheck source=gate_lib.sh
. "$NIGHTCOUNT_ROOT/scripts/gate_lib.sh"
[ $# -gt 0 ] || { echo "usage: phase5_suite.sh <scenario name> ..." >&2; exit 2; }
failed=()
night() {
  for _ in $(seq 60); do [ -z "$(our_stack)" ] && break; timeout 2 tail -f /dev/null; done
  scripts/phase5_night.sh "generated/scenarios/$1"
  local status=$?
  log "suite: $1 exit $status"
  return "$status"
}
for scenario in "$@"; do night "$scenario" || failed+=("$scenario"); done
for scenario in "${failed[@]}"; do night "$scenario" || log "suite: $scenario failed twice"; done
log "suite: done"
exit 0
}
