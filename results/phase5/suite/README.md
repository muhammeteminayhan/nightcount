# Phase 5 suite, scored

The ten nights that count (one per scenario s101-s110; s109 at its second attempt), reconciled
by `nightcount_reconcile` as frozen at `c9e4f6f` and scored against each scenario's truth.db
(docs/05-reconcile.md, sections 1.4 and 1.5). Everything here was made at `a58238b` from a clean
checkout, written outside the repository first and then copied here (each findings file
records the commit and whether tracked files differed from it).

```
scripts/shell.sh ros2 run nightcount_eval score_suite results/phase5 --scenarios generated/scenarios --out <dir>   # run.txt
scripts/shell.sh ros2 run nightcount_eval plot_suite <dir>
scripts/shell.sh scripts/phase5_perception.sh <dir> results/phase5                    # perception.txt
scripts/shell.sh python3 scripts/explain_errors.py <dir> --results results/phase5 --scenarios generated/scenarios   # errors.txt
python3 results/phase5/suite/pairing_ambiguity.py <dir>                                 # pairing_ambiguity.txt
python3 results/phase5/suite/numbers.py <dir> results/phase5                            # numbers.txt
```

| File | What it holds |
|---|---|
| `summary.json`, `summary.md` | per kind and overall TP, FP, FN, precision, recall, F1 over the ten nights; spread over nights; traps; recall where covered; located; low-confidence findings; one row per night (coverage, tour time, RTF) |
| `<scenario>-findings.json` | the reconciliation of that night: findings with confidence and count evidence, and every location's status |
| `<scenario>-score.json` | that night's score, with its false positives and false negatives |
| `sweep_tolerance.json`, `.png` | dedup tolerance 0.05 to 1.2 m, everything else frozen |
| `sweep_confidence.json`, `.png` | confidence threshold 0 to 1, findings below it dropped |
| `<scenario>-perception.json`, `perception.txt` | diagnostic: perception scored against the truth, as at the Phase 4 gate (not part of the reconciliation's score) |
| `errors.txt` | every false positive and false negative, with what the reconciliation, the truth and coverage say at the locations involved |
| `pairing_ambiguity.py`, `.txt` | post-hoc, written after scoring: whether the wrong `misplaced` findings were those whose SKU had more than one candidate |
| `numbers.py`, `.txt` | totals and ranges over the nights that docs/05 quotes |
