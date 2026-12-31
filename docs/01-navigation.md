# Phase 1: map and navigation

**Gate (CLAUDE.md §4).** The robot completes a 10-waypoint tour three times in a row without a
failure, and a waypoint that is blocked on purpose is reported as unreachable: as a result, not
as a swallowed error.

## Results

| Gate criterion | Run, `results/phase1/` | Result |
|---|---|---|
| The 10-waypoint tour, three times in a row without a failure | `tour-20261231-032546`, commit `a911018` | 30 of 30 goals `reached`; laps without failure: 1, 2, 3 |
| ... and the robot truly at every goal (ground truth, within 0.3 m) | same | at most 0.184 m from a goal, mean 0.161 m; laps 1, 2, 3 |
| A blocked waypoint is reported as unreachable | `blocked-20261231-041633`, commit `d32c515` | `wp07_aisle1_mid`: `unreachable`, "Nav2 aborted and the planner finds no path"; the other 9 goals `reached` |

From `python3 scripts/summarize_tour.py results/phase1/tour-20261231-032546/tour.json`:

- localization error at the goals: mean 0.033 m, max 0.060 m (30 goals);
- localization error while driving: mean 0.030 m, max 0.085 m, max yaw 0.024 rad (1247
  samples, one per sim second);
- one recovery in 30 goals, at the dock in lap 1. The controller's progress check aborted while
  Regulated Pure Pursuit switched between turning to the goal's heading and turning to the
  path; the behavior tree retried and the goal was reached (`observations.txt` of the run);
- 1247.3 s of sim time in 2023.5 s of wall time; the package power limit (PL1) varied between
  10 and 24.5 W.

In the blocked run, Nav2 tried for 44.8 s of sim time, with 14 failed plans and 15 recoveries,
and gave up 2.85 m before the goal. The tour went on, and `wp08_east_aisle1` was reached through
aisle 2 by a 30.0 m detour. The raw Nav2 log lines are in that run's `observations.txt`.

Every attempt is kept, failures included:

| Run | What happened |
|---|---|
| `map-20261231-020617` | Wheel odometry only. All 7 goals `reached` by the robot's own estimate, but up to 1.92 m from them in truth; the map was not saved (`maps/` missing) |
| `odometry-20261231-022457`, `-022853`, `-023059` | Odometry against ground truth: the wheels over-report in-place turns |
| `odometry-20261231-023449` | With the EKF (wheels + gyro): heading error at most 0.0001 rad |
| `map-20261231-023748` | EKF, default scan matcher: 1.80 m off, map 41.0 % within 0.1 m |
| `map-20261231-025058` | Stopped at startup: a lost `change_state` response stalled Nav2's lifecycle bringup (tests were running in parallel) |
| `map-20261231-025323` | Narrowed scan matcher: 1.90 m off, map 40.5 % within 0.1 m |
| `map-20261231-030550` | Scan matching off: the map in `maps/` |
| `tour-20261231-031806` | Default AMCL; stopped after 3 goals: AMCL's correction swung by up to 0.89 m |
| `tour-20261231-032546` | **Tour gate**, AMCL sized to the odometry |
| `blocked-20261231-040709` | The stack never came up: Nav2's lifecycle manager aborted its bringup after a lost `get_state` response |
| `blocked-20261231-041633` | **Blocked-waypoint gate** |

## The world

`nightcount_sim/config/warehouse_layout.yaml` describes the warehouse.
`scripts/generate_warehouse` turns it into the Gazebo world (`worlds/warehouse.sdf`) and the
layout map (`maps/warehouse_layout_map.{pgm,yaml}`), both in `nightcount_sim`, from the same
rectangles, so the two cannot drift apart.

- Six racks of five 2.7 m bays stand in four rows.
- Three 2.5 m aisles (reach-truck width) run east-west between them; 3.0 m cross-aisles join
  them at both ends.
- A rack is uprights and beams; the lowest beam's underside is 1.08 m above the floor. Below
  it a bay is open, and the robot fits through it.
- The robot's dock, where it spawns, is the world origin. The map frame starts on the world
  frame, so the simulator's ground truth can be compared with the robot's belief directly.

## Two maps: the layout for planning, the LiDAR map for localization

A 2D LiDAR scanning about 0.13 m above the floor sees the uprights of a pallet rack, not the
beams above it. On a map built from its scans an empty bay is therefore free space, and a
planner would route the robot under the beams, through the rack. Three ways to keep it out
were considered:

| Option | Why not |
|---|---|
| Paint the racks into the LiDAR map | AMCL would look for walls the LiDAR never sees; localization degrades. |
| KeepoutFilter mask | In Humble, costmap filters run after all layers, so the inflation layer never sees the zone: no cost gradient, and the planner may run the robot's centre along the zone's edge. |
| Rack mask as a second static layer | In a non-rolling Humble costmap all static layers must share one grid geometry. The LiDAR map grows while mapping, so each update would resize the master grid and wipe the other layer. |

So the costmaps use only the layout map (walls and whole rack footprints, served on
`/layout_map`), and AMCL uses only the LiDAR map (`/map`, `maps/example_warehouse`, built by
slam_toolbox; see Mapping). Navigation knowledge comes from the facility's rack plan,
localization from what the LiDAR sees. The price: the layout must be right. A rack that stands
elsewhere than the plan says is invisible to the planner until the obstacle layer sees its
uprights.

## Odometry: the heading from the gyro

Gazebo's DiffDrive system integrates the wheels alone. `scripts/check_odometry.py` drives the
robot open loop and compares its odometry with `/ground_truth/odom`. The wheel odometry is exact
on a straight run, but over-reports a left turn in place by about 0.035 rad per half turn
(`results/phase1/odometry-20261231-022457`).

The first mapping run used that odometry and ended with the SLAM pose 1.81 m from the truth
(`results/phase1/map-20261231-020617`). The LiDAR cannot correct a heading error in an aisle:
it gets returns on about 27 of its 360 beams there, all from uprights, too few for
slam_toolbox. And a heading error of 0.1 rad puts the robot 1.7 m off over a 16.6 m aisle.

Two changes to the robot model were measured first:

| Change | Wheel-only heading error after the first half turn | Results |
|---|---|---|
| none | 0.0349 rad | `odometry-20261231-022457` |
| frictionless casters | 0.0344 rad: no effect, reverted | `odometry-20261231-022853` |
| `base_footprint` with 1 g instead of the SDF default 1 kg and 1 kg m² | 0.0307 rad: kept, since a frame is not a body | `odometry-20261231-023059` |

The real TurtleBot3 does not take its heading from the wheels either: its driver takes it from
the IMU (`turtlebot3_bringup/param/waffle_pi.yaml`: `odometry.use_imu: true`). So the simulated
robot does the same. A robot_localization EKF (`nightcount_sim/config/ekf.yaml`) fuses the
wheels' velocity with the gyro's yaw rate and publishes `odom → base_footprint`; the DiffDrive's
own transform is no longer bridged. Over the same pattern
(`results/phase1/odometry-20261231-023449`):

| | Wheels alone | EKF |
|---|---|---|
| largest heading error | 0.083 rad | 0.0001 rad |
| position error at the end | 0.134 m | 0.0085 m |

The simulated gyro has white noise (σ 2·10⁻⁴ rad/s) and no bias, so this heading is better
than a real MEMS gyro's.

## Nav2 configuration

`nightcount_nav/config/nav2_params.yaml` starts from `nav2_bringup/params/nav2_params.yaml` of
the same Humble release (`turtlebot3_navigation2`'s file targets a newer Nav2). Changes:

| Parameter | Humble default | nightcount | Why |
|---|---|---|---|
| robot base frame | `base_link` | `base_footprint` | The 2D frame on the floor, used by every node. |
| `robot_radius` | 0.22 m | 0.24 m | Circumscribed radius of the model's collision box and wheels. |
| `inflation_radius`, `cost_scaling_factor` | 0.55 m, 3.0 | 1.3 m, 2.5 | The cost gradient spans the whole half-aisle (1.25 m), so the cheapest path is the aisle centre. With the defaults the middle 1.4 m of the aisle costs zero. |
| controller | DWB | Regulated Pure Pursuit, 0.22 m/s | Follows the centre-line path closely and predictably, rotates in place towards it, and costs little CPU on a power-limited laptop. |
| NavFn `tolerance` | 0.5 m | 0.0 | With a tolerance, a blocked goal is moved to the nearest free cell and Nav2 reports success there. A blocked viewpoint must fail and be reported. |
| goal tolerance | 0.25 m, 0.25 rad | 0.15 m, 0.15 rad | Viewpoints (Phase 4) must be reached closely. |
| velocity smoother `max_accel` | 2.5 m/s², 3.2 rad/s² | 0.8 m/s², 4.0 rad/s² | Below the plant's limits (1.0 m/s², 6.97 rad/s², set in the robot model), so the plant's own limiter never acts on a smoothed command. |
| obstacle layer ranges | raytrace 3.0 m, obstacle 2.5 m | 3.5 m, 3.0 m; `inf_is_valid` | The LDS-01 reaches 3.5 m; a beam without a return clears the cells along it. |
| local costmap | 3 × 3 m | 4 × 4 m | ±2 m covers both rack fronts of an aisle. |
| AMCL `max_beams`, laser range | 60, 100 m | 360, 0.12–3.5 m | AMCL skips beams without a return, and an empty aisle gives only about 27 that have one: use all of them. |
| AMCL `alpha1`–`alpha4` (motion noise) | 0.2 each | 0.001, 0.0004, 0.0004, 0.0025 | Sized to the odometry (below). |
| AMCL initial pose | from `/initialpose` | the dock, `set_initial_pose` | Uprights repeat every 2.7 m: a filter spread over the map could settle one bay off. |

### AMCL's motion noise

AMCL moves every particle by the odometry's motion plus noise, then weighs the particles by how
well the scan fits the map. nav2_amcl's `DifferentialMotionModel` draws each update's two
heading changes with sigma `sqrt(alpha1·turn² + alpha2·distance²)` and its distance with sigma
`sqrt(alpha3·distance² + alpha4·turn²)`. With the default 0.2, every 0.25 m driven adds
0.11 rad of heading noise, twice. That suits wheels that slip. This odometry drifted 0.0001 rad
in 45 m (`results/phase1/map-20261231-023748/observations.txt`).

The first tour run used the defaults. In an empty aisle the scan's ~27 returns, all on uprights
standing in a grid, could not hold the spread-out particles: the y of AMCL's `map → odom`
swung between −0.89 m and +0.33 m (`results/phase1/tour-20261231-031806/amcl_correction_trace.txt`).
The run was stopped after 3 goals and restarted with alphas sized to the odometry:

| | Value | Sigma per update |
|---|---|---|
| `alpha1` | 0.001 | 3 % of the turn |
| `alpha2` | 0.0004 | 0.005 rad per 0.25 m driven |
| `alpha3` | 0.0004 | 2 % of the distance |
| `alpha4` | 0.0025 | 0.05 m per radian turned: the robot's centre moves about 0.04 m in a half turn in place, which the wheels do not see (`results/phase1/odometry-20261231-023449`) |

The noise is still larger than the odometry's error, so the particles cover the truth, but small
enough for a sparse scan to keep them together. In the tour gate that followed
(`tour-20261231-032546`), the y of `map → odom` stayed between −0.17 m and +0.15 m, and the
localization error while driving was at most 0.085 m; in the stopped run it had reached 0.278 m.

## Mapping: slam_toolbox with scan matching off

slam_toolbox (`config/slam_params.yaml`) starts from `mapper_params_online_async.yaml`, with the
laser range of the LDS-01 (0.12–3.5 m instead of 0–20 m). Every mapping run drives
`mapping_route.yaml` once and is checked by `scripts/check_map.py`:

| Run (`results/phase1/`) | Odometry | Scan matcher | Largest localization error at a goal | Occupied cells within 0.1 m of an upright or wall | Uprights seen |
|---|---|---|---|---|---|
| `map-20261231-020617` | wheels | default | 1.81 m | map not saved | – |
| `map-20261231-023748` | EKF | default | 1.80 m | 41.0 % | 49 / 72 |
| `map-20261231-025323` | EKF | narrowed and penalized | 1.90 m | 40.5 % | 44 / 72 |
| `map-20261231-030550` | EKF | off | 0.038 m | 99.1 % | 72 / 72 |

Read-only observers during the second run (`observations.txt` and `slam_correction_trace.txt`
there) located the error. After about 45 m the EKF odometry was 0.018 m and 0.0001 rad from the
truth, while SLAM's correction, `map → odom`, had reached 0.10 rad. It then grew match by match,
up to 0.19 rad.

Karto's scan matcher searches a window around a predicted pose and scales each candidate's score
by a penalty for its distance from that prediction. In an empty aisle a scan is about 27 points
on uprights that stand in a grid. Turning or moving it a little barely changes its score, so
each match picks a slightly wrong pose. The third run narrowed the window to ±0.1 m and ±4° and
made deviations cost score, and its map frame still turned 0.1–0.5° per match. The prediction is
the previous scan's corrected pose plus the odometry's motion, so the penalty resists each step
but not the sum of the steps.

So the map is built with scan matching off, from the odometry's poses: mapping with known poses,
not SLAM. That works because this simulation's odometry, with a gyro that has no bias, is better
than anything the LiDAR can add in an empty aisle. A real robot's odometry drifts. There the map
would need scan matching, and this warehouse would need more for the LiDAR to see, such as
pallets at floor level or reflectors.

## Every goal ends with an outcome

Humble's `NavigateToPose` result is empty: there is no error code. `nightcount_mission`'s
`Navigator.go()` decides how a goal ended from the action status, a planner query and the
robot's final pose (from TF, not from ground truth):

| Outcome | When | For Phase 4 |
|---|---|---|
| `reached` | Nav2 succeeded and the robot is within 0.2 m / 0.2 rad of the goal | surveyed |
| `unreachable` | the planner finds no path before starting, or Nav2 aborted and the planner still finds none from where the robot stopped | the bays seen from here are `not_surveyed` |
| `failed` | Nav2 aborted although a path exists (stuck, controller failure) | worth a retry |
| `stopped_short` | Nav2 reported success away from the goal | not surveyed from the intended pose |
| `timeout` | no result within a sim-time budget (120 s + planned length / 0.1 m/s); the goal is canceled | navigation hangs |
| `rejected`, `canceled` | the action server refused the goal, or someone else canceled it | |

Budgets count sim time, so a simulation slowed down by the laptop's power limit stretches wall
time but cannot change an outcome. A missing action server, clock or transform is not a fact
about the warehouse: it raises instead of becoming an outcome. The tests run `Navigator` against
fake Nav2 action servers on their own ROS domain and produce every outcome without a simulator.

`tour.py` drives a route lap after lap and writes one JSON file: every goal with its outcome,
reason, sim and wall time, recoveries, the package power limit, the localization error against
`/ground_truth/odom`, and how many LiDAR beams had a return. It writes the file even when the
run is interrupted, with the reason and the goal it stopped at.

`reached` is judged from the robot's own pose, which is all a real robot has. The first mapping
run reached all 7 goals that way and really stopped up to 1.92 m from them. In simulation the
truth is known, so the gate checks it too (next section).

## How the gate runs

`scripts/shell.sh scripts/phase1_gate.sh {map|tour|blocked}`:

1. refuses to start if another Gazebo or a nightcount stack is running, and logs the package
   power limit (PL1) and the load; while the run lasts, it looks for another simulator every
   5 s, by executable (ruby running `ign gazebo` or `gz sim`, or `gzserver`);
2. starts the stack as its own process group (`scripts/run_group.sh`) and waits until
   `bt_navigator` (and AMCL) are `active`; it stops at once if a lifecycle manager aborts its
   bringup;
3. checks a costmap section across aisle 2: lethal at both rack faces, passable in the middle;
4. `blocked` only: spawns a box across aisle 1 whose near face is 0.1 m before
   `wp07_aisle1_mid`;
5. drives the route; one 60 s RTF window is measured a minute into the drive;
6. `map` only: saves the LiDAR map and compares it with the layout (`scripts/check_map.py`);
7. stops the process group and checks that no Gazebo server is left.

Each attempt keeps its own `results/phase1/<mode>-<time>/` directory, failures included:
`run.txt` (the log above), `tour.json`, `rtf.txt`, `costmap_section.txt` and, for the map,
`map_check.txt`. Launch logs go to `log/phase1/` and are not committed.

`scripts/summarize_tour.py <tour.json>` turns a run into the numbers this page quotes. A lap
counts for the gate when every goal in it is `reached` **and** the robot truly stopped within
0.3 m of every goal, by ground truth: the wrapper's 0.2 m tolerance on its own pose, plus 0.1 m
for that pose's error. The 0.3 m was fixed before the tour runs (commit `51c6012`).

## Reproduce

```bash
scripts/shell.sh colcon build --symlink-install --parallel-workers 2
scripts/shell.sh scripts/phase1_gate.sh map
scripts/shell.sh scripts/phase1_gate.sh tour
scripts/shell.sh scripts/phase1_gate.sh blocked
python3 scripts/summarize_tour.py results/phase1/<run>/tour.json --goals
```

The odometry check needs only the simulation, in one terminal, and the check in another:

```bash
scripts/shell.sh ros2 launch nightcount_sim sim.launch.py world:=warehouse headless:=true
scripts/shell.sh python3 scripts/check_odometry.py --out odometry.txt
```

## Limitations

- **The robot stops at the edge of the goal tolerance.** Regulated Pure Pursuit stops driving
  once the goal is within the goal checker's 0.15 m, so every goal ended 0.14–0.15 m away by the
  robot's own estimate. Whether to turn to the goal's heading is decided anew every control
  cycle from that same distance; at the dock, after half a turn in place, this caused the one
  recovery of the tour gate. Phase 4's viewpoints need a fix (for example a latched turn, or
  Humble's `PoseProgressChecker`, which counts turning as progress).
- **Nav2's bringup can fail at startup.** In 2 of the 9 gate runs a lifecycle service response
  was lost ("failed to send response ... (timeout)"), once on an idle machine. The gate script
  stops at once when that happens and the run is repeated; it does not retry on its own.
- **The map is not SLAM.** It is built from the odometry's poses (see Mapping). That only works
  because the simulated odometry is nearly perfect.
- **The odometry is better than a real robot's.** Wheel contact in this simulation slips only
  in turns, and the gyro has white noise but no bias.
- **The warehouse is empty.** At the LiDAR's height an aisle shows only uprights, about 27
  returns per scan. Pallets at floor level (Phase 2) will add structure, and also obstacles the
  map does not contain.
- **The power limit varies.** The laptop's package power limit swung between 10 and 140 W during
  these runs, and the real-time factor with it. Budgets count sim time, so outcomes do not
  depend on it; wall times do. `run.txt` and `tour.json` log it per run and per goal.

