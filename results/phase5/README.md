# Phase 5 results: reconciliation and measurement

See docs/05-reconcile.md for the experiment, written before the suite (section 1), the
reconciliation as frozen (section 2) and the results (section 3).

| Folder | What it is |
|---|---|
| `marker_fix_smoke-20261231-092215/` | the marker plates' fix checked before the suite (section 1.6) |
| `dev/` | the reconciliation built and tuned on the development nights, Phase 4's s001 runs (section 2) |
| `s101-...` to `s110-...` | the suite's nights, raw records, written by `scripts/phase5_night.sh` through `scripts/phase5_suite.sh`: run.txt, survey.json, scans.jsonl.gz, sightings.jsonl.gz, coverage.json |
| `s109-20261231-130950/` | s109's first attempt, which does not count: the stack never came up (`launch_excerpt.txt`) |
| `suite/` | the suite scored, the tradeoff curves, and the diagnostics |

Analyses kept with a night: `s103-.../detector_exit.txt` (the detector's exit after writing
everything), `s105-.../c02_not_in_view.py` (slots across the aisle from an occluder).
