# nightcount

A ROS 2 robot counts an empty warehouse at night and gives the morning shift a list of where the shelves differ from the ERP, with a photo and a confidence for each difference, and its own accuracy measured in simulation.

![The robot moves along aisle 1; its three mast cameras read the location labels (ArUco, blue: the address) and pallet labels (QR, orange: the SKU) of rack B](assets/demo.gif)

<sub>Simulated night s107, rack B, aisle 1. The robot is placed every 0.15 m along the aisle (Gazebo's set_pose, not Nav2), and each frame shows the three mast cameras (one per rack level) with what label_detector's reader finds in them. Made with [scripts/make_demo_gif.py](scripts/make_demo_gif.py).</sub>

[![ROS 2 Humble](https://img.shields.io/badge/ROS_2-Humble-22314E?logo=ros)](https://docs.ros.org/en/humble/)
[![CI](https://github.com/muhammeteminayhan/nightcount/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/muhammeteminayhan/nightcount/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## Problem

Physical stock counts are still mostly done by hand, so they are slow and costly, and some sites stop production to do them. Between counts the ERP's stock and the shelves drift apart, and material the system shows as available cannot be found when production needs it. A count that ran every night, and said exactly where it looked and what it could not see, would turn a quarterly event into a daily reconciliation.

## Key results

Ten held-out scenarios (seeds 101 to 110), one full night each, with 8 discrepancies and 2 occlusion traps injected per night. The reconciliation was frozen before the suite was scored ([docs/05-reconcile.md](docs/05-reconcile.md)).

| Metric | Value | Source |
|---|---|---|
| Discrepancies found (all kinds) | 76 of 80; 4 false positives | [summary.md](results/phase5/suite/summary.md) |
| Precision / recall / F1 | 0.95 / 0.95 / 0.95 | [summary.md](results/phase5/suite/summary.md) |
| `missing` / `extra` / `wrong_sku` / `misplaced` F1 | 0.95 / 0.95 / 1.0 / 0.9 | [summary.md](results/phase5/suite/summary.md) |
| Occluded traps held (not reported missing) | 20 of 20 | [summary.md](results/phase5/suite/summary.md) |
| Coverage per night (locations wholly seen, of 90) | 0.9111 to 0.9333 | [numbers.txt](results/phase5/suite/numbers.txt) |
| Tour time per night | 635.47 to 666.37 s simulated; 1481.62 to 1741.03 s wall clock (RTF 0.374 to 0.44) | [numbers.txt](results/phase5/suite/numbers.txt) |
| Scenarios | 10 | [summary.md](results/phase5/suite/summary.md) |

All four errors come from two `misplaced` pairings, in nights s106 and s109. In each, the same SKU had more than one shortage or surplus that night. Perception itself counted all 1023 visible pallets right ([numbers.txt](results/phase5/suite/numbers.txt)).

A sample morning report: [assets/sample-report-s107.html](assets/sample-report-s107.html) (download and open it in a browser).

## Architecture

```mermaid
flowchart LR
  subgraph before[Before the night]
    Y[scenario.yaml] --> G[generate_scenario]
    G --> W[world.sdf]
    G --> T[(truth.db)]
    G --> E[(erp.db)]
  end
  subgraph night[The night, ROS 2]
    GZ[Gazebo Fortress<br/>warehouse + robot] -->|"/scan /odom /clock<br/>/mast_camera_1..3/image_raw"| BR[ros_gz_bridge]
    BR --> NAV[Nav2 + AMCL]
    BR --> DET[label_detector]
    SUR[survey] -->|"NavigateToPose<br/>ComputePathToPose"| NAV
    NAV -->|/cmd_vel| GZ
    BR -->|/scan| SUR
  end
  W --> GZ
  DET -->|"sightings.jsonl<br/>+ photo crops"| REC[reconcile]
  SUR -->|"survey.json<br/>scans.jsonl"| COV[coverage_report]
  COV -->|coverage.json| REC
  E --> REC
  REC -->|findings.json| REP[night_report]
  REP --> H[report.html]
  REC --> EV[score_reconcile<br/>score_suite]
  T --> EV
  EV --> M[precision, recall, F1<br/>tradeoff curves]
```

The truth database is read only by the scoring. Everything to the left of it would exist in a real warehouse: the ERP, the racking layout, and what the robot recorded.

| Package | What it does |
|---|---|
| `nightcount_sim` | The warehouse world (6 racks, 3 aisles, 90 locations of 3 pallet slots), ArUco and QR label textures, and the TurtleBot3 Waffle Pi ported to Gazebo Fortress with a three-camera mast |
| `nightcount_nav` | Nav2 with AMCL on a saved slam_toolbox map, and costmaps sized for 2.5 m aisles |
| `nightcount_perception` | `label_detector`: reads ArUco location labels and QR pallet labels, places them in the map frame with tf2, saves a crop of each; address assignment and dedup |
| `nightcount_mission` | Coverage planning from the layout, `survey` (drives every run, reports every goal's outcome, finishes a blocked aisle from the far end), `coverage_report` (which slots the cameras really saw) |
| `nightcount_reconcile` | The night against the ERP: per location `match`, `discrepancy` or `not_surveyed`, findings with a confidence |
| `nightcount_report` | `night_report`: the morning report as one HTML page |
| `nightcount_eval` | Scenario generator (world, truth, ERP from one YAML file and seed), scoring, suite pooling, tradeoff curves |
| `nightcount_bringup` | Placeholder for a single bringup launch; the stack is started by `nightcount_nav`'s launch file and the scripts in `scripts/` |

## Quickstart

With Docker (the image is built and these commands are run by [CI](.github/workflows/ci.yml); no GPU needed, sensors render with Mesa):

```bash
git clone https://github.com/muhammeteminayhan/nightcount.git && cd nightcount
docker compose up        # Gazebo (headless) with the robot in the warehouse, Nav2 with AMCL
```

Nav2 brings its nodes up through lifecycle service calls, and under load a lost call can abort the bringup. The image therefore starts the stack with [scripts/nav_up.sh](scripts/nav_up.sh): if `bt_navigator` and `amcl` are not active within 10 minutes, it stops the stack and compose starts it again.

In a second terminal:

```bash
docker compose exec nightcount scripts/shell.sh ros2 lifecycle get /bt_navigator   # active [3]
docker compose run --rm nightcount scripts/reproduce_findings.sh out/reproduce     # rebuilds the 10 suite nights' findings from results/, writes out/reproduce/s107-report.html
docker compose run --rm nightcount scripts/sim_smoke.sh s107 out/smoke             # every sensor publishes, sim time advances
```

Natively, on Ubuntu 22.04 with ROS 2 Humble (setup and checks: [docs/00-environment.md](docs/00-environment.md)):

```bash
rosdep install --from-paths src --ignore-src -y
scripts/shell.sh colcon build
scripts/shell.sh ros2 run nightcount_eval generate_scenario scenarios/s101.yaml
scripts/shell.sh scripts/phase5_night.sh generated/scenarios/s101   # one whole night into results/phase5/
```

`scripts/shell.sh` opens a clean environment with only ROS 2 Humble and this workspace, on `ROS_DOMAIN_ID=31`, localhost-only DDS and its own Gazebo partition, so it does not see other ROS 2 projects on the machine.

## How it works

**Labels.** Every storage location has an ArUco marker (its address, such as `C02-03`) and every pallet a QR code (its SKU). A stock TurtleBot3 camera looks forward from 0.093 m above the floor and cannot see a side-facing label above the first level. The robot carries a mast with one side-facing camera per rack level, 1280×960 at 5 Hz, reading labels while it drives ([docs/03-perception.md](docs/03-perception.md) §2–3, with the measured read ranges).

**Frame transforms.** A label's corners give its pose in the camera's optical frame (`solvePnP` with the camera's intrinsics). tf2 transforms it into the `map` frame at the image's timestamp: camera optical frame → camera link → `base_link` → `base_footprint` (robot_state_publisher) → `odom` (robot_localization EKF) → `map` (AMCL). A sighting whose transform is not yet available waits in a queue rather than being placed with a stale pose. Sightings farther than 2.5 m are not counted: in the Phase 3 run they were placed badly enough to split one marker into several counts.

**Bay association.** Two ways were built and measured on the same run. *By volume*: the location whose space (between its uprights, from its beam to the next, from the rack's back to 0.3 m in front of its face) holds the label, from the racking layout. *By nearest marker*: the location whose observed marker is nearest. By volume got 37 of 37 addresses right; by nearest marker 23 of 37, every level-2 pallet wrong, because a level-2 label sits slightly nearer the marker above it than its own ([docs/03-perception.md](docs/03-perception.md) results, from `results/phase3/gate-20261231-054711`). Counting uses by volume.

**Dedup.** A QR code holds only the SKU, so two sightings are one pallet when they read the same SKU and lie within a tolerance in the map. Too small a tolerance and one pallet seen twice counts twice; too large and two neighbouring pallets of one SKU (0.87 m apart) count once. The Phase 5 sweep shows the range where neither happens (0.1 to 0.8 m) and both failures at its ends ([sweep_tolerance.png](results/phase5/suite/sweep_tolerance.png)). The default is 0.3 m.

**Occlusion and the third state.** A pallet behind another object cannot be seen, and "not seen" must not become "missing". Coverage is computed per slot from where the cameras actually looked, not from what perception read (an empty slot has no label to read). In each logged scan a slot is *seen* when its label's place is wholly in a camera's image, within 2.5 m and 60° off the label's normal, and the LiDAR finds nothing in the aisle along the way. A slot seen in at least 3 scans is covered; a location is surveyed when all its slots are. Reconciliation then follows one rule: **presence needs one read; absence needs coverage.** A counted pallet is there, whatever the coverage. A shortage is claimed only for the units that the location's unseen slots could not hold. A location with an unseen slot is `not_surveyed`, and the report lists it with the reason and the units it cannot confirm ([docs/05-reconcile.md](docs/05-reconcile.md) §1.3).

**Coverage honesty.** When an aisle is blocked, `survey` asks the planner for a path before each leg; a path much longer than the direct distance means a blockage, and the run is finished from the far end. Every goal's outcome is recorded, and slots the cameras never saw are `not_surveyed`, never skipped ([docs/04-mission.md](docs/04-mission.md)).

**Findings and confidence.** Within a location, a shortage and a surplus pair as `wrong_sku`. Across locations, a `missing` and an `extra` of the same SKU pair as `misplaced`, nearest first. Confidence for something counted grows with its number of sightings and its corner fit; for a shortage, with how often the empty slot was seen. Below 0.5 a finding is shown apart in the report as low confidence.

## Evaluation methodology

- **Scenarios.** `generate_scenario` turns one YAML file (layout, catalog, fill, seed, and the number of discrepancies of each kind) into the Gazebo world, `truth.db` (what the world really holds) and `erp.db` (what the ERP believes). The two databases differ by exactly the injected discrepancies. The same file and seed give byte-identical outputs; a manifest lists every file's SHA-256 ([docs/02-scenarios.md](docs/02-scenarios.md)).
- **Discrepancy kinds.** `missing`, `extra`, `wrong_sku`, `misplaced`, and `occluded`: a pallet the ERP lists that is really there, but hidden from the aisle. Reporting it missing is a false positive (a sprung trap).
- **Held out and pre-registered.** The experiment (scenarios, one night each, scoring rules, which nights count) was committed before the first suite night. The reconciliation was built on development nights only and frozen at commit `c9e4f6f` before the suite was scored. Analyses decided after seeing the suite are labelled post-hoc.
- **Scoring.** One-to-one matching of findings to injected discrepancies on kind and keys (for `misplaced`: the ERP's address, the SKU and where the pallet really stands). A discrepancy in an unsurveyed location still counts as missed; recall over wholly covered locations is reported apart (73 of 76). Metrics are micro-averaged over the ten nights, with the spread over nights.
- **Reproduce.** Every number above is in a file under [results/phase5/suite/](results/phase5/suite/); its [README](results/phase5/suite/README.md) lists the commands that made each file. CI rebuilds all ten nights' findings from the committed night records and checks they are identical to the committed ones.

## Design decisions and tradeoffs

| Decision | Alternatives considered | Why |
|---|---|---|
| ArUco markers for location addresses | OCR of printed labels | Fiducials decode reliably, give a pose from four corners, and real warehouses already use fiducial location labels. OCR adds a recognition error to every read and gives no pose |
| QR codes for SKUs, decoded with pyzbar | OpenCV's QR decoder | Ubuntu 22.04's OpenCV failed to decode the QR labels in this setup; pyzbar decoded them ([docs/00-environment.md](docs/00-environment.md)) |
| ROS 2 Humble, Gazebo Fortress, Ubuntu 22.04 | Jazzy, Gazebo Harmonic, Ubuntu 24.04 (supported to 2029) | Humble has the widest ecosystem of ported drivers, packages and worked examples, and Humble with Fortress is the recommended pairing. All three reach end of life in **May 2027**: [Ubuntu](https://ubuntu.com/about/release-cycle) (standard security maintenance), [ROS 2 Humble](https://github.com/ros-infrastructure/rep/blob/master/rep-2000.rst), [Gazebo Fortress](https://gazebosim.org/docs/latest/releases/) ([pairing](https://gazebosim.org/docs/latest/ros_installation/)). Moving to Jazzy changes the stack, not the method |
| TurtleBot3 ported to Fortress | Gazebo Classic's official `turtlebot3_gazebo` | The official package needs Gazebo Classic plugins; the port keeps its meshes and sensor values and uses Fortress systems and `ros_gz_bridge` |
| Camera mast, one side camera per level | Stock camera; higher resolution; one tilted camera; pan/tilt head | The stock camera never sees levels 2 and 3; resolution does not fix the view; one camera would need twice its lens's vertical field of view; a pan/tilt head adds moving parts and stops ([docs/03-perception.md](docs/03-perception.md) §3) |
| Address by volume | Nearest marker | Measured: 37 of 37 against 23 of 37 on the same run |
| Coverage from camera geometry and LiDAR line of sight | "Waypoint reached" means "bays seen" | Reaching a waypoint does not mean the camera saw past an occluder; the trap results depend on this |
| Absence needs coverage, per slot | Counted versus ERP only | A hidden pallet would otherwise be reported missing; 20 of 20 traps held |
| SQLite for the mock ERP and the truth | PostgreSQL | One file per scenario, versioned with its manifest, no server to run in CI |
| Self-contained HTML report | PDF generator (wkhtmltopdf, WeasyPrint) | No extra system dependency; the page embeds its photos and map and prints to PDF from any browser |
| Docker image with Mesa offscreen rendering | GPU-only image | Runs on any machine and in CI; a GPU makes the simulation faster but is not needed |

## Limitations

- **Simulation only.** No real robot, camera or warehouse; the sim-to-real gap is not measured.
- **One warehouse, one spec.** One layout, ten seeds of one scenario spec (40 SKUs, 2 discrepancies of each kind per night, aisles open). The spread over ten nights is a range, not a confidence interval.
- **Single robot.** No fleet, no coordination.
- **Fiducial dependence.** Every location and pallet carries a clean, readable label. Damaged, dirty, missing or badly lit labels, and lighting changes, are not modelled.
- **Perfect counts in the suite.** Perception counted every visible pallet right, so the reconciliation and the confidence values were never tested against a wrong count.
- **Ambiguous moves.** When an SKU has more than one shortage or surplus in a night, the nearest-first pairing can pick the wrong partner; both errors in the suite are this case, and confidence does not flag it.
- **Nav2 bringup under load.** A lifecycle service call lost in DDS can abort Nav2's bringup. It happened in one of the suite's eleven night attempts (s109's first, run again) and in one CI run of `docker compose up`. The night script stops when Nav2 is not active and the suite runs the night again; the Docker wrapper restarts the stack. The cause is not fixed.
- **Traps depend on coverage.** Every trap held because coverage marked the hidden slot unseen; they are only as safe as that check.
- **Slow simulation.** With three 1280×960 cameras the suite ran at RTF 0.374 to 0.44 on the development machine's GPU. Without a GPU (the Docker image, CI) the sensors render on the CPU and the simulation is far slower still; CI checks that the stack comes up and every sensor publishes, but whole nights were only run natively, with the GPU.

## Roadmap

- Flag a `misplaced` pairing as ambiguous when the SKU had another candidate, and measure it on a new held-out suite.
- Test confidence against wrong counts: inject unreadable and damaged labels and missed reads.
- Scenarios with blocked aisles, other layouts and more SKUs in the suite.
- Measure localization error along the tour, and its effect on address assignment.
- A single bringup launch file in `nightcount_bringup` for a whole night.
- Move to ROS 2 Jazzy, Gazebo Harmonic and Ubuntu 24.04 before May 2027.
