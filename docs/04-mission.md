# Phase 4: mission and coverage

**Gate (CLAUDE.md §4).** A full night survey runs end to end. With an aisle blocked, the
coverage report shows the locations it hides as `not_surveyed`.

## Results

Gate runs, both scored for all racks with the 2.5 m counting rule:
[`results/phase4/s001-20261231-072209`](../results/phase4/s001-20261231-072209) (s001, the full
night, code `7bf247d`) and [`results/phase4/s001_blocked-20261231-080859`](../results/phase4/s001_blocked-20261231-080859)
(s001_blocked, aisle 2 closed by a forklift at bay 3, code `1f85ee0`, the second attempt: see
below). One scenario each: checks of the mission, not metrics to publish (Phase 5 runs ten or
more seeds).

| | s001 | s001_blocked |
|---|---|---|
| Survey completed, robot back at the dock | yes | yes |
| Goals reached | 49 of 49 (48 waypoints + dock) | 49 of 49 (40 forward, 8 in recovery, dock) |
| Runs driven to the last waypoint without a blocked step | 6 of 6 | 4 of 6 |
| Blocked steps found (planner's path vs straight line) | none | 2: aisle 2, both directions, before the forklift (37.7 m planned for 2.8 m) |
| Unfinished runs finished from the far end | none needed | 2 of 2 |
| Locations surveyed | 84 / 90 (93.3%) | 78 / 90 (86.7%) |
| Locations not surveyed, against the expectation written beforehand | 6, all as expected | 12, all as expected |
| Scans logged / dropped / unchecked (empty camera-side LiDAR face) | 3265 / 4 / 173 | 5654 / 5 / 451 |
| Pallets counted right, all racks (110 visible) | 110, precision 1.0 | 109, precision 1.0 |
| Hidden pallets read (2 hidden) | 0 | 0 |
| Location markers counted right (90) | 90, precision 1.0 | 86, precision 0.9885 (one false marker) |
| Sim time / wall time / RTF | 652.94 s / 1772.56 s / 0.368 | 1130.6 s / 3100.95 s / 0.365 |
| PL1 at the end of each goal (min-max) | 10-26 W | 10-25.5 W |

**Gate passed.** Both conditions written before the runs (§6) hold.
- *Run 1:* the survey completed, all six runs were driven to their last waypoint without a
  blocked step, the robot went back to the dock, and the coverage report and the perception score
  were written.
- *Run 2:* both aisle 2 runs stopped before the forklift with a blocked step: the east-bound run
  after its waypoint at x = 6.95, the west-bound one after x = 9.65. The recovery finished each
  from the other end. The coverage report lists the six locations of bay 3 in racks C and D as not
  surveyed, beside the six behind the occluders, and surveys the other 78. So every location is
  surveyed or listed with a reason. In [`expected.txt`](../results/phase4/s001_blocked-20261231-080859/expected.txt): "surveyed 78/90;
  expected 78/90", all twelve "as expected".

Two things did not go as written:
- *The two runs were not at the same commit.* §6 planned both at one.
  - Run 2's first attempt, at `273b1d2`, failed at its first goal: Fast DDS dropped the planner's
    goal response. The attempt is kept, with the planner's log line, in
    [`s001_blocked-20261231-075457`](../results/phase4/s001_blocked-20261231-075457).
  - The fix (`f23f62c`) sends a goal again when its response is lost, up to 4 times, and counts
    the resends. It changed `navigator.py` and added one field to `survey.json`. Nothing else in
    `src/` or `scripts/` changed between the runs (`git diff --stat 7bf247d 1f85ee0 -- src
    scripts`).
  - Run 2 lost no goal response (`lost_goal_responses: 0`), so every goal in either run went
    through the code path run 1 used.
- *Slot 2's reason was forecast wrong.* §6 said the middle slots of C03 and D03 could never be in
  view. They were, while the robot turned on the spot at the stops either side of the forklift.
  - Slot 2 of C03-02 was in view in 20 scans and slot 2 of D03-02 in 16; neither was ever seen.
  - In scans where the LiDAR's camera-side face returned anything, the forklift blocked the beam:
    5 and 3 scans.
  - The other scans had an empty face: 15 and 13 ([`slot_views_C03-02_2.txt`](../results/phase4/s001_blocked-20261231-080859/slot_views_C03-02_2.txt)).

  By the rule of §4.4 the reason therefore reads `view unchecked: LiDAR face empty`, not
  `view blocked`. The slots are not surveyed either way, but the reason says less than it could
  (Limitations).

**Run 2's perception misses are the slots the coverage report flags.**
- *P0064*, the one visible pallet not read, stands in D03-01 slot 1. The report calls that slot
  `view blocked`: O2 shadows it from the west and the forklift from the east. Run 1, with no
  forklift, read it.
- *The four markers not read* (C03-01, C03-02, D03-01, D03-02) sit at x = 8.3, right behind the
  forklift. The level-3 markers of the same bays are above the forklift's 2.2 m, and perception
  read them.

In Phase 5 these become `not_surveyed`, not `missing`.

**One false marker.** Run 2 counted a marker 85 on rack E, at (14.11, 3.53, 1.20), where there is
none; the real marker 85 is on rack F, across the aisle.
- It rests on a single sighting: 1.37 m away and 47.4° off the normal, with a corner fit off by a
  reprojection error of 4.09 px. In the same frame, the real marker 73 fitted to 0.10 px.
- Its crop ([`false_marker_85.jpg`](../results/phase4/s001_blocked-20261231-080859/false_marker_85.jpg)) holds no marker. The detector found
  a four-cornered outline where there is no marker and decoded a valid code inside it.
- The 2.5 m rule cannot reject it, since it is close. A count resting on one sighting with a bad
  corner fit can be rejected: that is the job of Phase 5's confidence value.

**LiDAR dropouts come with turning** ([`dropouts_and_turning.txt`](../results/phase4/s001_blocked-20261231-080859/dropouts_and_turning.txt)).
Run 2 left 451 scans unchecked against 173 in run 1. It also turned more, round the forklift and
back. The count below is limited to the aisles, where the cameras' side always has a rack front
within reach:

| Robot | Scans | Empty face |
|---|---|---|
| Not turning (yaw rate under 0.05 rad/s) | 3312 | 4 (0.1%) |
| Turning | 444 | 88 (13.6% to 39.4% by yaw-rate band, rising with the rate) |

Why a turning sensor loses whole faces I have not found out; this is measured, not explained.
Coverage pays for it where the robot turns in front of a slot, as at the forklift.

**The 2.5 m counting rule on data it was not chosen on.** Phase 3 picked the rule after seeing
aisle 1's data (`docs/03-perception.md` §7.2). Run 1 is its first test on all six racks: every
visible pallet and every marker counted once, none outside its rack. In Phase 3, without the
rule, pass 1 counted 41 marker clusters in racks A and B for their 30 markers, and 60 more
elsewhere. Run 2 counted nothing outside a rack either. Its one false marker is a detection
error close up, which a range rule is not meant to catch (above). One scenario per run; Phase 5's
suite is the real test.

**What the 2D check cost** ([`blocked_slots_read.txt`](../results/phase4/s001-20261231-072209/blocked_slots_read.txt)):
of the six slots run 1 reported `view blocked`, four hold a pallet. Two are the hidden ones
(P0022, P0061), which perception never read; the other two (P0026 on B01-03, P0063 on D02-02)
stand above the occluders, and perception read and counted them.

## 1. The coverage plan (`coverage.py`)

The plan comes from the layout alone (`nightcount_sim/config/warehouse_layout.yaml`): no map
reading, no search. Each aisle is driven twice, once in each direction. The mast cameras look to
the robot's left, so an east-bound run faces the aisle's north rack and a west-bound run its
south rack:

| Run | Rack on the cameras' side | Waypoints (x, m), all on the aisle's centre line |
|---|---|---|
| `aisle1_east` / `aisle1_west` | B / A | 0.0, 1.55, 4.25, 6.95, 9.65, 12.35, 15.05, 16.6 (west-bound: reversed) |
| `aisle2_east` / `aisle2_west` | D / C | same x, y = 0 |
| `aisle3_east` / `aisle3_west` | F / E | same x, y = 4.9 |

The first and last waypoints are in the cross aisles; the others are the bay boundaries. They are
there so that the robot can be stopped, and the aisle judged, one bay at a time (§2); the
cameras record all the way, not only at the waypoints. Driving at 0.22 m/s with 5 Hz cameras,
the robot moves 4.4 cm between frames, so every label passes through several frames of its
level's camera (Phase 3, `docs/03-perception.md` §4).

The runs are driven in the order of the table. Two runs per aisle also means that a run blocked
half-way can be finished from the other end, by the run that starts there (§2).

## 2. The survey (`survey.py`)

`survey` drives each run waypoint by waypoint with the Phase 1 navigator (`navigator.py`: one
`NavigateToPose` goal per waypoint, its outcome classified, budgets in sim time).

**Detecting a blocked aisle.** Before each step along an aisle, the survey asks the planner for
a path to the next waypoint (`ComputePathToPose`, which plans and does not move the robot). If
there is none, or the path is longer than 1.5 × the straight line + 1 m, the aisle is blocked
there and the run stops. The rule exists because Nav2 does not fail on a blocked aisle: it plans
round it, through another aisle, and reports the goal reached. Reached is not seen: the robot
would never have passed the bays in between. A way round through the next aisle adds at least
two aisle spacings (2 × 4.9 m) to a step of 2.7 m, while a path down a clear aisle bends by
centimetres (it swerves round the occluders), so the threshold sits in a wide gap and its exact
value does not matter. A goal that is not reached also stops the run.

**Finishing a blocked run from the far end.** After the last run, each unfinished run is tried
once more: the robot goes (by any path) to the first waypoint it did not reach, turns to the
run's heading, and drives on to the end with the same check. If that first waypoint cannot be
reached, the next one is tried. What stays undriven is recorded with the reason. Leaving the
recovery to the end saves a way round per blockage: by then the robot has usually driven the
run that starts at the far end anyway.

**Then back to the dock** at (0, 0).

## 3. What is logged

- `survey.json`: the git revision; every goal with its run, phase (`forward`, `recovery`,
  `dock`), outcome, reason, sim and wall time, and the package power limit (PL1) when it ended;
  each blocked step with the planner's path length and the straight line; each run's summary
  (last waypoint reached, why it stopped, recovery attempts); sim time, wall time, RTF; how many
  scans were logged and how many dropped.
- The scan log (`scans.jsonl`, committed gzipped): a header with the scan geometry and the
  LiDAR's offset from `base_footprint` (from TF), then one line per LiDAR scan: its stamp, the
  robot's pose in the map frame at that stamp (TF `map` → `base_footprint`, looked up the way
  `label_detector` does it, Phase 3 §6.2), and the ranges in centimetres (0: no return). A scan
  whose pose cannot be looked up within 2 s of sim time is dropped and counted.

## 4. Coverage (`view.py`, `coverage_report`)

Coverage is worked out from where the cameras were and what was between them and the racks, not
from what perception read. If it came from perception, an empty slot would always look
"not looked at", since it holds no label to read, and `missing` could never be told from
`not_surveyed`.

### 4.1 In view

For every logged scan and every mast camera, a slot is **in view** when the place of its label
(where a pallet's label is, or would be) satisfies all of:
- it is in front of the camera and wholly inside the image (the label's half-size of 0.075 m
  inside the horizontal and the vertical field of view);
- it is within 2.5 m of the camera: the counting range (Phase 3 §7.2);
- it is at most 60° off the label's normal (the reading limit measured in Phase 3 §1).

### 4.2 A clear line of sight

A slot in view is **seen** in that scan when the LiDAR beam towards its label (and the beam
either side) finds nothing in the aisle: no return shorter than the distance to the rack front
along the beam, minus 0.15 m. Otherwise it is **blocked** in that scan.

The LiDAR scans one plane, 0.13 m above the floor, and cannot tell how tall an obstacle is.
Anything crossing that plane is taken to hide all three levels behind it: right for a forklift,
too careful for a 1 m stack of empty pallets, whose upper levels the cameras can see over. That
is on purpose: a slot wrongly reported not surveyed costs coverage, one wrongly reported
surveyed turns a hidden pallet into a missing one.

### 4.3 LiDAR dropouts

Gazebo's GPU LiDAR renders its 360° scan as four 90° faces, and a face can come back with no
return at all. In the first smoke test, 20 of 350 scans in aisle 2 had both side faces empty,
in one stretch of 4 s of sim time, where the rack front is never farther than 1.8 m; in every
other scan the cameras' side had at least 21 returns
([`results/phase4/smoke-s001-20261231-064343/lidar_dropouts.txt`](../results/phase4/smoke-s001-20261231-064343/lidar_dropouts.txt)).
An empty face says nothing about the view: such a scan counts for its slots as **unchecked**,
neither seen nor blocked, and the report lists these scans. Before this rule, the occluded trap
slot D02-01/3 came out covered, from 7 dropout scans alone
([`without_dropout_rule.txt`](../results/phase4/smoke-s001-20261231-064343/without_dropout_rule.txt)).

In gate run 2 they came mostly while the robot turned (Results).

The dropouts matter for navigation too: with `inf_is_valid: True` (Phase 1) a beam without a
return clears the costmap along it, so a dropout can wipe a night obstacle from the obstacle
layer for a moment. The racks are in the static layout layer and are not affected.

### 4.4 Covered, surveyed, and why not

A slot is **covered** when it was seen in at least 3 scans. A location (rack, bay, level) is
**surveyed** when all three of its slots are covered. A slot that is not covered gets a reason:
- `not in view`: in view in fewer than 3 scans (the robot never came past it);
- `view blocked`: blocked at least as often as unchecked;
- `view unchecked: LiDAR face empty`: otherwise.

The report gives the coverage over the 90 locations, per rack, and lists every location not
surveyed with its slots' reasons, beside the survey's runs (which say where each run stopped and
why).

## 5. The blocked scenario

`scenarios/s001_blocked.yaml` is s001 (same seed: the same stock, discrepancies and occluders)
with one blocker: a forklift with its load, 1.2 m along the aisle, 2.3 m across and 2.2 m tall,
parked in aisle 2 in front of bay 3 (x = 8.3 m). It leaves 0.1 m to each rack front, less than
the robot's radius (0.24 m), so the aisle is closed. The blocker is a night condition: it is not
in the map, and only the LiDAR sees it. Without blockers the generator's output is what it was,
so s001 still regenerates byte for byte.

## 6. The gate

`scripts/phase4_gate.sh` runs one scenario end to end: the stack with the camera mast under AMCL
and Nav2, `label_detector` recording, `survey` driving every run and returning to the dock,
then `coverage_report` and `evaluate_perception` (all racks, sightings within 2.5 m). Two runs,
at the same commit: s001, then s001_blocked.

**What passing means, written before the runs** (from the geometry in §1, §4 and §5, not from
results):

1. *s001, a full night end to end.* The survey completes: all six runs driven to their last
   waypoint without a blocked step, the robot back at the dock, the coverage report and the
   perception score written.
2. *s001_blocked, the blocked aisle shown.* Both runs in aisle 2 stop before the forklift with a
   blocked step, and the recovery finishes each from the other end. The coverage report shows
   the locations the forklift hides as not surveyed, and nothing is silently missing: every
   location is either surveyed or listed with a reason.

**Expected coverage, worked out beforehand:**
- *The occluders.* O1 stands in front of B01-01 slot 1, O2 in front of D02-01 slot 3. The LiDAR
  sees both, so the 2D check (§4.2) reports slot 1 of B01-01, B01-02, B01-03 and slot 3 of
  D02-01, D02-02, D02-03 as `view blocked`, in both runs: 6 locations not surveyed. Only the
  level-1 slots are truly hidden; the upper two are the price of the 2D check.
- *s001:* every other location surveyed: 84 of 90.
- *s001_blocked:* in addition, bay 3 of racks C and D, all levels: their middle slots (x = 8.3)
  sit right behind the forklift and can never be in view (`not in view`). Slot 1 of D03 is also
  in O2's shadow from the west. Slots 1 and 3 of C03 and slot 3 of D03 are in view from the
  stops either side of the forklift. Every other location in aisle 2 is covered by the forward
  runs and the recoveries: 78 of 90.

## Reproduce

```bash
scripts/shell.sh ros2 run nightcount_eval generate_scenario scenarios/s001.yaml
scripts/shell.sh ros2 run nightcount_eval generate_scenario scenarios/s001_blocked.yaml
scripts/shell.sh scripts/phase4_gate.sh generated/scenarios/s001
scripts/shell.sh scripts/phase4_gate.sh generated/scenarios/s001_blocked
# coverage again from a committed scan log
scripts/shell.sh ros2 run nightcount_mission coverage_report results/phase4/<run>/scans.jsonl.gz \
    --survey results/phase4/<run>/survey.json
```

## Limitations

- **The line-of-sight check is 2D.** The LiDAR cannot tell a forklift from a 1 m stack of empty
  pallets, so anything crossing its plane hides all three levels behind it. The upper levels
  behind the occluders are reported not surveyed although the cameras see over them (in the first
  smoke test perception read P0063, above O2, in a slot reported `view blocked`). The rule
  handed to Phase 5: a pallet that was read counts, whatever the coverage says; coverage is
  what a claim of absence needs. A depth camera on the mast would give the check its third
  dimension.
- **Coverage counts scans, not viewpoints.** A robot standing still in front of a slot (while
  the planner is asked, or while it turns) adds a view every 0.2 s of sim time. Three scans is a
  low bar; it says the cameras looked, not that they looked from different places.
- **Coverage does not model the image.** Motion blur, lighting, dirt and damaged labels are not
  simulated (CLAUDE.md §1), so "in view" means geometrically in view.
- **A blockage is judged one bay at a time.** The survey stops at the bay boundary before a
  blockage and the recovery restarts at the first boundary after it, so the stretch between a
  blockage and the next boundary is seen only as far as the cameras reach from there.
- **One recovery per run.** A run that is blocked again during its recovery is not tried a third
  time; what stays undriven is reported, not retried.
- **A blockage is seen only within the LiDAR's range.** The planner knows of a night obstacle
  once the LiDAR has seen it (3.5 m). An obstacle farther away when a step is checked passes the
  check; the robot then fails to reach the waypoint, which stops the run in the same way, only
  later.
- **The GPU LiDAR drops faces** (§4.3), mostly while the robot turns. In gate run 2, inside the
  aisles, 0.1% of the scans taken while it was not turning had an empty camera-side face,
  against 13.6% to 39.4% while it turned. Scans with an empty face are left unchecked. That
  costs coverage where the robot turns in front of a slot. With `inf_is_valid` they also wipe
  night obstacles from the obstacle layer for a moment.
- **The reason follows the majority of a slot's views.** By §4.4, a slot that was never seen
  reads `view unchecked` when it has more unchecked views than blocked ones. Behind the
  forklift, slot 2 was blocked in every scan whose LiDAR face returned anything, yet it reads
  `view unchecked`, because most of its views came while the robot turned. A slot with blocked
  views and not one clear view could read `view blocked` whatever its unchecked count. Changing
  that changes only the reason, never surveyed or not; it is left for a later decision, not made
  after the gate.
- **Simulation artefacts.** The marker plates show their code on both faces (Phase 3); coverage
  does not depend on perception, so this does not change it, and the 2.5 m counting rule keeps
  reads from behind out of the counts. To be fixed in the scene generator before Phase 5.
  (Fixed in Phase 5, `40c7329`.)
