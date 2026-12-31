#!/usr/bin/env bash
# Rebuild every Phase 5 suite night's reconciliation from what is committed, and compare it with
# the committed findings (results/phase5/suite/<s>-findings.json). The scenarios are generated
# again from scenarios/<s>.yaml, the nights' records are read from results/phase5/, and the
# reconciliation runs with its defaults, which are the frozen parameters. Then one night's report
# is written, to show the report command works on real records.
#
#   scripts/shell.sh scripts/reproduce_findings.sh [WORK_DIR]
set -euo pipefail
ROOT="${NIGHTCOUNT_ROOT:?source scripts/env.sh first, or run through scripts/shell.sh}"
WORK="${1:-$(mktemp -d)}"
cd "$ROOT"
mkdir -p "$WORK"
failed=0
for f in results/phase5/suite/s1*-findings.json; do
  s=$(basename "$f" -findings.json)
  night=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["night"])' "$f")
  [ -f "$WORK/$s/erp.db" ] || ros2 run nightcount_eval generate_scenario "scenarios/$s.yaml" \
    --out "$WORK/$s" > /dev/null
  ros2 run nightcount_reconcile reconcile "$night" --erp "$WORK/$s/erp.db" \
    --out "$WORK/$s-findings.json" > /dev/null
  if python3 - "$f" "$WORK/$s-findings.json" <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:])
for d in (a, b):
    for key in ('git', 'night', 'erp'):   # where and at which commit it ran
        d.pop(key, None)
sys.exit(a != b)
PY
  then echo "$s: same findings ($night)"
  else echo "$s: DIFFERENT findings ($night)"; failed=1
  fi
done
night=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["night"])' \
  results/phase5/suite/s107-findings.json)
ros2 run nightcount_report night_report "$night" --erp "$WORK/s107/erp.db" \
  --findings "$WORK/s107-findings.json" --out "$WORK/s107-report.html"
exit $failed
