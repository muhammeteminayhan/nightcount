# Phase 5 development data: the reconciliation built and tuned on s001 and s001_blocked

The suite (s101-s110) is held out until the reconciliation is frozen (docs/05-reconcile.md
section 1.1). Everything here comes from Phase 4's gate runs of s001 and s001_blocked
(`results/phase4/s001-20261231-072209`, `results/phase4/s001_blocked-20261231-080859`).

- `confidence_inputs.py`, `.txt`: what a finding's confidence could rest on, measured on those
  two nights (docs/05-reconcile.md section 2.2):
  `scripts/shell.sh python3 results/phase5/dev/confidence_inputs.py`
- `suite/`: both nights reconciled and scored, pooled, and both tradeoffs swept, by the same
  tool the suite is scored with:
  `scripts/shell.sh ros2 run nightcount_eval score_suite results/phase4 --scenarios generated/scenarios --out results/phase5/dev/suite`
  (`results/phase4` also holds the failed first attempt at s001_blocked, which the tool leaves
  out because its survey did not complete.)
