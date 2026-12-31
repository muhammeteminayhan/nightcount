# The marker fix, checked before the Phase 5 suite

The scene generator now builds each marker plate as a thin coded box in front of a blank one, so
the code shows on the front only (a textured box shows its texture on every face). This smoke
run drove aisle1_east of s001 with the fixed plates:

    scripts/shell.sh scripts/phase4_gate.sh generated/scenarios/s001 --runs aisle1_east --no-dock

at `51e84ec` with the fix not yet committed (`run.txt` says "+ uncommitted changes"; the fix is
the next commit). Files: `run.txt`, `console.txt`, `survey.json`, `coverage.json`,
`perception.json` (scored for all racks, so the recall is over the whole warehouse while one
rack was driven), `sightings.jsonl.gz`, `scans.jsonl.gz`.

`compare.py` / `compare.txt`: reads from behind a plate on the same route, before the fix (Phase
4's gate run 1, up to the east end of aisle 1) and after it (this run). Rack B's 15 markers
were read, counted and matched (`perception.json`).
