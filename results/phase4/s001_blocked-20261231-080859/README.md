# Phase 4 gate run 2: s001_blocked

Written by `scripts/phase4_gate.sh generated/scenarios/s001_blocked` at commit `1f85ee0`
(`survey.json` records `2140b7d`, the commit made while the stack started, which adds only run
1's results): `run.txt`, `survey.json`, `scans.jsonl.gz`, `sightings.jsonl.gz`,
`coverage.json`, `expected.txt`, `perception.json`. The first attempt at this run failed at its
first goal and is kept in `../s001_blocked-20261231-075457`.

Added after the run:
- `slot_views_C03-02_2.txt`: every scan in which slot 2 of C03-02, right behind the forklift,
  was in view, and how the coverage report judged it:
  `scripts/shell.sh python3 scripts/slot_views.py results/phase4/s001_blocked-20261231-080859/scans.jsonl.gz C03-02 2`
- `dropouts_and_turning.py`, `.txt`: scans with an empty camera-side LiDAR face against the
  robot's yaw rate, and where the robot was when the extra marker was seen.
- `false_marker_85.jpg`: the image crop of the one marker sighting counted where there is no
  marker (`perception.json`, `aruco.extra`), copied from the run's crops
  (`log/phase4/s001_blocked-20261231-080859/perception/crops/715.200000000_mast_camera_2_aruco_85_699x667.jpg`,
  not committed with the rest).
