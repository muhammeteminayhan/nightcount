# Phase 3: perception

**Gate (CLAUDE.md §4).** In one aisle, detection recall against ground truth is measured and
written here. Dedup works: driven through the same aisle twice, the robot's count does not
change.

## Results

Gate run [`results/phase3/gate-20261231-054711`](../results/phase3/gate-20261231-054711):
scenario s001, aisle 1 driven twice, racks A and B scored (§7). One scenario and one aisle: a
check of the pipeline, not a metric to publish (Phase 5 runs ten or more seeds).

| | Pass 1 | Pass 2 | Both passes |
|---|---|---|---|
| Visible pallet labels read at least once | 37 / 37 | 37 / 37 | 37 / 37 |
| Pallets counted right (count recall) | 37 / 37 | 37 / 37 | 37 / 37 |
| Pallet counts over racks A and B | 37 | 37 | 37 |
| Pallet counts in all (the definition fixed before the run) | 39 | 37 | 39 |
| Hidden pallet P0022 (behind occluder O1) read | no | no | no |
| Position error of the counted pallets, mean / max | 0.051 / 0.083 m | 0.062 / 0.101 m | 0.055 / 0.087 m |
| Address right, by volume | 37 / 37 | 37 / 37 | 37 / 37 |
| Address right, by nearest marker | 23 / 37 | 23 / 37 | 23 / 37 |
| Location markers counted right | 30 / 30 | 30 / 30 | 30 / 30 |
| Sightings left without a transform | 0 of 2927 | 0 of 2741 | 0 of 5668 |

**Gate passed.**
- **Recall measured.** Every visible pallet label in racks A and B was read and counted right, on
  each pass.
- **Dedup works.** The count after both passes equals the count after the first: 39 in all, 37 over
  racks A and B. With both passes together each pallet is still counted once, including the 14
  locations that hold two or three pallets of one SKU side by side.
- **The two counts outside racks A and B** are rack D labels, read correctly as the robot left the
  dock (§7.1).

Two findings change what comes next:
- **By nearest marker gave every level-2 pallet the wrong address** (14 of 14), as §6.3 predicted
  from the geometry. By volume got all 37 right. Counting uses by volume.
- **Sightings from farther than 2.5 m are badly placed** and split the marker count: 101 counts for
  30 markers on pass 1. Left out after the run (a post-hoc analysis, §7.2), the marker count is 30
  on every pass and all are right. From Phase 4 on, counting uses only sightings within 2.5 m, the
  aisle width. Its tests on data it was not chosen on: Phase 4's full tour, which sees every
  rack, then Phase 5's suite of ten or more seeds.

## 1. First, the range: how far the robot camera reads a label

CLAUDE.md asks for this before any decision about the camera. `scripts/measure_label_range.py`
renders the s001 world headless (Gazebo Fortress, ogre2) with a camera that has the
TurtleBot3 Waffle Pi camera's lens and noise, copied from its `<camera>` element in
`model.sdf`: horizontal field of view 1.0856 rad (62.2°), Gaussian noise of standard deviation
0.007. It reads two labels at location A05-01, both on the floor level: location marker 12
(a 0.10 m plate) and the 0.15 m QR label of pallet P0015 (`SKU-0017`, slot 2).

The camera is placed at the label's height, aimed at its centre, at 0.5–4 m and 0–75° off the
label's normal, wherever it stays inside the aisle (at most 2.4 m in front of the rack face).
Each pose renders 10 frames; a frame counts as a read when the label's value is decoded within
10 px of where its truth pose projects. All of this was done at three image sizes with the same
lens: 640×480 (the robot camera's own), 1280×960, and 1640×1232 (the Raspberry Pi Camera v2's
full-field binned mode, see §4).

The largest distance [m] read in 10 of 10 frames (`results/phase3/range-20261231-051142/`,
`run.txt` has every pose; "≥" marks the farthest pose that still fits in the aisle):

| | 0° | 15° | 30° | 45° | 60° | 75° |
|---|---|---|---|---|---|---|
| 640×480, marker | 1.5 | 1.5 | 1.5 | 1.5 | 1.0 | erratic |
| 640×480, QR label | 1.5 | 1.25 | 1.25 | 0.75 | 0.75 | none |
| 1280×960, marker | ≥ 2.0 | ≥ 2.0 | ≥ 2.5 | ≥ 3.0 | 1.5 | erratic |
| 1280×960, QR label | ≥ 2.0 | ≥ 2.0 | ≥ 2.5 | 2.0 | 1.5 | 0.5 |
| 1640×1232, marker | ≥ 2.0 | ≥ 2.0 | ≥ 2.5 | ≥ 3.0 | 2.5 | 1.25 |
| 1640×1232, QR label | ≥ 2.0 | ≥ 2.0 | ≥ 2.5 | 2.5 | 2.0 | 1.0 |

What the tables show (`observations.txt` in the same directory):

- **A pose reads in every frame or in none.** Of all poses, only two gave anything between
  0/10 and 10/10. The camera noise rarely moves a label across the detectors' thresholds.
- **The limit is pixels per cell.** ArUco reads down to about 3 px per marker cell up to 45°
  (640×480 at 1.5 m and 45°: 3.1 px, read; 1280×960 at 3.0 m and 45°: 3.1 px, read). zbar reads
  a QR code down to about 1.8 px per module and fails at 1.6–1.7 px.
- **75° is unreliable at every size.** Reads there do not fall off with distance: the 640×480
  marker reads at 0.5 m and at 1.0 m but not at 0.75 m. At that angle the renderer's texture
  filtering smears the pattern (`marker_75deg_0.75m_vs_1.0m_640x480.png` shows both frames).
  Up to 60° every table falls off monotonically.

## 2. What that means for this robot: the problem is the view, not the range

From the middle of a 2.5 m aisle, the near rack's labels are about 1.3 m away: half the aisle,
plus the few centimetres the label sits behind the rack face. A camera facing the rack sees a
label up to 31° off its axis (half of 62.2°). The robot camera, though, looks ahead from
0.093 m above the floor, and that rules out reading labels at all:

- **Driving along the aisle**, every label faces sideways. A label 1.3 m to the side comes
  into the forward camera's view only once it is at least 2.2 m ahead (1.3 m / tan 31.1°). It
  is then at least 2.5 m away and at least 59° off its normal. At 640×480 the camera reads a
  QR label at 60° only to 0.75 m, and a marker only to 1.0 m.
- **Stopped and turned to face the rack**, the camera's vertical field of view is 48.7° (from
  the 62.2° horizontal one and the 4:3 image). At 1.3 m it covers 0.59 m above and below the
  camera's height: from 0.093 m, nothing above about 0.68 m. Levels 2 and 3 never come into
  view: their markers are at 1.14 m and 2.34 m, their labels at 1.74 m and 2.94 m (s001
  truth.db). Phase 2 recorded the same limit (docs/02-scenarios.md, Limitations).

A higher resolution would help with neither, so the camera has to change, not just its image
size.

## 3. The decision: a camera mast with one side camera per rack level

| Option | For | Against | |
|---|---|---|---|
| Robot camera as it is; stop and turn to each bay | no change to the robot | sees level 1 only (§2); a stop and two turns per bay | rejected |
| Higher resolution only | one number in the SDF | the view is the problem, not the range (§2) | rejected |
| One camera higher up, tilted | one camera | the three levels' codes span 0.06–2.94 m; from 1.3 m that needs a vertical field of view of about 96°, twice the lens's 48.7°. Farther back there is no room: the aisle is 2.5 m wide | rejected |
| Pan/tilt head | one camera covers all levels | moving parts; the mission has to aim it and wait for it, three times per bay | rejected |
| **Mast with one side-facing camera per level** | each level seen head-on from about 1.3 m, well inside the measured range; labels read while driving, no stops | not a stock TurtleBot3; three cameras cost simulation speed (§5) | **chosen** |

The mast's cameras look to the robot's left, so each aisle is driven both ways: east-bound
they see one rack, west-bound the other.

**Image size: 1280×960.** At the robot camera's 640×480, a QR label reads head-on to 1.5 m but
at 30° only to 1.25 m. That is the edge of the view at the 1.3 m distance, with no margin for
the robot driving off the aisle's centre line. At 1280×960 the label reads to 2.0 m up to 45°,
so the robot can wander well off the centre line. 1640×1232 reads farther still, but it renders
1.64 times as many pixels per frame, and nothing in the aisle needs the extra range.

**Rate: 5 Hz.** Nav2 drives at up to 0.22 m/s (`desired_linear_vel` in nav2_params.yaml), so
there is a frame every 4.4 cm of travel. A label stays in view while the robot covers about
1.5 m (2 × 1.3 m × tan 31.1°), which is about 35 frames.

## 4. The mast as built

`nightcount_sim/mast.py` adds it to both descriptions of the robot from one set of numbers:
Gazebo's SDF model, which decides where the cameras render, and the URDF that
robot_state_publisher turns into TF, which tells perception where they are. If the two
disagreed, every label would be placed in the map off by the difference; `test_mast.py` checks
that they agree.

| Part | Value |
|---|---|
| Pole | x = −0.064 m in `base_footprint`, straight above the LiDAR; from z = 0.20 m to 2.70 m, radius 0.01 m, 0.2 kg. It starts above the LiDAR housing (top at 0.139 m), so it crosses no beam |
| Cameras | `mast_camera_1/2/3` at z = 0.30, 1.44, 2.64 m, 0.02 m in front of the pole, looking along +y of `base_footprint` (the robot's left), level |
| Heights | halfway between each level's marker and its pallets' labels: (0.055 + 0.544) / 2, (1.14 + 1.744) / 2, (2.34 + 2.944) / 2 m. From 1.3 m a camera sees ±0.59 m about its height, so its own level's marker and labels (0.25–0.30 m away) are in view and the next level's (more than 0.84 m away) are not |
| Lens | the robot camera's `<camera>` element, copied from `model.sdf`: 62.2° horizontal field of view, clip, Gaussian noise 0.007. Image 1280×960 at 5 Hz |
| Frames | `mast_camera_N_link` (x along the view, as Gazebo renders it) and `mast_camera_N_optical_frame` (z along the view, x right, y down: the ROS convention for image data, as for the robot camera's `camera_rgb_optical_frame`) |
| Topics | `/mast_camera_N/image_raw`, `/mast_camera_N/camera_info`, through a second `parameter_bridge` (`mast_bridge`) |
| Launch | `sim.launch.py mast:=true` (the default); `nav.launch.py` passes `mast` and `world` through. `phase1_gate.sh` runs without the mast unless given `mast`, so Phase 1's results stay reproducible |

**The real-world counterpart.** The Waffle Pi carries a Raspberry Pi Camera Module v2.1
(ROBOTIS e-Manual, https://emanual.robotis.com/docs/en/platform/turtlebot3/features/). The
picamera documentation lists that camera's sensor modes
(https://picamera.readthedocs.io/en/release-1.13/fov.html): 1640×1232 uses the full field of
view with 2×2 binning at up to 40 fps, while 640×480 and 1280×720 use only part of it. 1280×960
is not one of the sensor's modes. A real build would use the 1640×1232 mode, either as it is or
scaled down, which keeps the full field that the SDF's 1.0856 rad models.

## 5. The mast check

`scripts/check_mast.sh` runs the s001 world headless, first without the mast, then with it
(`results/phase3/mast-20261231-053159/`, `observations.txt`):

| Check | Result |
|---|---|
| Real-time factor, 30 s window, both runs starting at PL1 140 W | 0.943 without the mast, **0.847 with it** |
| Rate of each mast camera | header stamps exactly 200 ms apart (5 Hz in sim time); 100 % delivered to a reliable subscriber |
| TF `base_footprint → mast_camera_N_optical_frame` | (−0.064, 0.020, z), z = 0.300 / 1.440 / 2.640 m; RPY (−1.571, 0, 0): optical z along the robot's left |
| `camera_info` | 1280×960, fx = fy = 1060.94 px, principal point (640, 480) |
| Robot moved to the middle of aisle 1 (8.3, −4.9) | facing east: camera 1 reads marker 21 (B03-01) and P0033's `SKU-0036`; camera 2 marker 22 (B03-02) and P0034's `SKU-0037`; camera 3 marker 23 (B03-03), a level with no pallet. Facing west: markers 6, 7, 8 (A03) and P0009's `SKU-0035`, the only pallet in bay A03. Each camera reads its own level and no other |

Both RTF windows ended at PL1 24 W, but the RTF held steady within each, so the lowered power
limit had not taken effect yet. Over a long run it does (§7).

## 6. From a frame to a counted pallet

### 6.1 Reading a code and locating it in the camera frame (`codes.py`)

OpenCV's ArUco detector (`DICT_4X4_100`, with sub-pixel corner refinement) finds markers, and
zbar finds QR codes. OpenCV 4.5.4's own QR decoder reads nothing on this machine
(docs/00-environment.md, finding 7). Each code's four corners and its printed size give its pose
in the camera's optical frame (`cv2.solvePnP`). The sizes come from the label specification
that the world is printed to: a 0.10 m marker plate holds a 6-cell marker (0.075 m) inside one
white cell; a 0.15 m label holds a QR code of error correction M inside four white modules. For
`SKU-NNNN` that is 21 modules, 0.109 m.

**IPPE_SQUARE gives a wrong pose for a code seen straight on.** OpenCV's square-target method
defines the square with y up. Seen head-on, that frame is turned by exactly π about x relative
to the camera's optical frame. On a synthetic head-on marker, solvePnP with IPPE_SQUARE (and
with IPPE on the same corners) returned the identity rotation, and the corners reprojected
60 px off. `codes.py` therefore defines the square with y down, the optical frame's own
orientation, and uses IPPE: head-on, the rotation is the identity, far from that singular case.
`test_codes.py` renders markers and labels at known poses (head-on, 30°, −45°) and checks the
position to 1–2 cm and the angle to 3°.

Each sighting gets a score: its pixels per cell (or module) against twice the read threshold
from §1, capped at 1. That puts a code just at the threshold at 0.5. It is a first measure of how
safely a label was read; Phase 5 builds a finding's confidence from it, together with how many
times and from how far the label was seen.

### 6.2 Into the map frame (`label_detector`)

The node subscribes to the three cameras. For every code it reads, it looks up the transform
from the image's optical frame to `map` **at the image's timestamp**, so the robot's motion
between exposure and processing does not shift the label. It publishes each sighting as a
`vision_msgs/Detection3D` on `/detections` and appends it to `sightings.jsonl` with a crop of
the image: the photo evidence for the report.

The first version waited for the transform inside the image callback (`lookup_transform` with a
timeout). In a live check most sightings were never placed, and the node fell far behind the
cameras: while the callback waited, the transforms it was waiting for could not come in. Now a sighting waits in a queue, and a 10 Hz timer places what
it can; one with no transform 2 s (sim time) after its stamp is logged with `"map": null`. It is
not counted, and not silently dropped either.

### 6.3 Which location: by volume or by nearest marker (`locations.py`)

The ERP counts stock per location (address and SKU, without slots), so every counted pallet
needs an address. CLAUDE.md asks for both approaches, measured:

- **By volume.** The location master data comes from the warehouse layout: the file the world
  is built from, the counterpart of a real warehouse's racking drawings. It holds no stock. A
  location's space runs between its bay's uprights, from its level's support (floor or beam top)
  to the underside of the next beam (open above the top level), and from the back of the rack
  to 0.3 m in front of its face. The label goes to the location whose space holds it. This also
  gives the slot.
- **By nearest marker.** The label goes to the location whose marker, where the robot saw it,
  is nearest. It needs no layout, only what the robot saw. In this layout it has a built-in
  weakness: a level-2 label sits 0.604 m above its own marker and 0.596 m below the level-3
  marker of the same bay (s001 truth.db: label 1.744 m, markers 1.14 m and 2.34 m). It is about
  equally far from both, and slightly nearer the wrong one.

### 6.4 Counting each pallet once (`dedup.py`)

A QR label holds only its SKU, so two sightings are the same pallet when they read the same
value and lie close together in the map. Sightings of one value are clustered: each joins the
nearest cluster whose centre is within the tolerance, or starts a new one; then clusters whose
centres come within the tolerance merge. The tolerance (default 0.3 m) trades two errors.
Too small, and a pallet seen on two passes, which localization puts a few centimetres apart,
counts twice. Too large, and two pallets of the same SKU side by side count once: in this
layout their labels are 0.87 m apart, and s001 has such a pair at B03-02. Phase 5 sweeps it.

## 7. The gate

`scripts/phase3_gate.sh` runs the whole stack on the s001 world: Gazebo with the mast, AMCL on
the Phase 1 map, Nav2, and `label_detector` placing sightings in `map`. The robot drives the
route in `phase3_aisle1.yaml` twice. Each pass goes from the aisle's west end to its east end
(the cameras face rack B), turns, and comes back (they face rack A). Each pass has its own
detector run and its own `sightings.jsonl`.

`evaluate_perception` then scores pass 1 alone, pass 2 alone, and both together, against
s001's truth.db for racks A and B. There, 37 pallets have a visible label; one more (P0022 at
B01-01, slot 1) is hidden behind occluder O1; and there are 30 location markers. A counted
pallet is a dedup cluster (tolerance 0.3 m). It matches a truth pallet if both have the same
SKU and they are within 0.4 m of each other. That is less than half the 0.87 m between
neighbouring slots, so a count can only match the pallet in its own slot. Matching is
one-to-one, nearest first.

- **Read recall:** visible labels whose SKU was read at least once within 0.4 m of them.
- **Count recall / precision:** matched counts over visible pallets / over all counts.
- **Dedup:** the count after both passes against the count after one; with both passes'
  sightings together, every pallet must still be counted once.
- **Association:** matched counts whose address is right, by volume and by nearest marker.
  The robot learns each marker's address from the ERP, never from the truth.

s001 has 14 locations in racks A and B with two or three pallets of one SKU side by side. Each
of those is a dedup trap: their labels are 0.87 m apart and read the same value.

### 7.1 What the run showed

All numbers are from the gate's result directory: `perception.json` (the evaluator of commit
`ee1feb0`, run by the gate script), `perception_max2.5m.json`, `error_by_distance.txt`, the
two tour JSONs and `rtf.txt`. `observations.txt` there records how the run went.

**Counts outside the evaluated racks.** Precision as defined before the run takes every count:
0.9487 on pass 1, 1.0 on pass 2, 0.9487 together. The two extra counts are SKU-0003 and SKU-0002,
read 2.45–2.49 m away. They were placed within 2 cm of the labels of rack D, bay 1, slot 1 at
levels 3 and 2: correct reads of real pallets, made as the robot left the dock at the west end of
aisle 2. Pass 2 does not start at the dock. `precision_in_racks`, added to the evaluator after
pass 1 (`ee1feb0`), leaves out counts over another rack. It is 1.0 on every pass. In a full tour
every rack is evaluated, and the distinction disappears.

**Markers.** All 30 were read and counted right on every pass, but the count of marker clusters
was 101 on pass 1, 87 on pass 2 and 114 together. The extra clusters come from sightings made from
far away. Each is badly placed and starts a new cluster. `far_sightings.txt` shows where they come
from:
- **Rack D markers, 7.2–7.4 m away.** The robot saw them from aisle 1, across racks B and C, from
  the front (their normals point south, toward aisle 1, as rack D's face does).
- **Rack C's level-1 markers, about 4.3 m away, seen from behind** (283 and 284 sightings on the
  two passes). Rack C faces north, toward aisle 2, yet these normals point south. In the
  simulation, the marker texture covers every face of the plate's box, so the back shows the code
  too. A printed plate is blank on the back. This is a flaw of the scene model (see Limitations).
- **A few sightings on pass 1 only,** of racks A, B, E and F, from 2.9–11.7 m away, made while the
  robot left the dock.

**Position error** of the counted pallets: mean 5–6 cm, max 8–10 cm. That is about the size of
the robot's own localization error while driving: mean 4.0 / 5.5 cm and max 8.7 / 9.5 cm on the
two passes (AMCL against the simulator's pose, from the tour JSONs). A label inherits the robot's
error.

**Association.** By volume: 37 of 37 on every pass. By nearest marker: 23 of 37. All 14 errors
give a level-2 label the level-3 address of its bay.

**Navigation and speed.** Both tours reached 3 of 3 goals with no failure and no recovery. Over
each whole tour, sim time over wall time was 0.348 and 0.339. Gazebo's own statistics over one
minute of pass 1's east leg gave 0.071, with 15 stalls of 50 ms or more; the cause is not
established. The power limit fell from 35 W at the start to 16.5–24 W during the passes. No other
simulation ran.

**A bug found during the run.** A crop's file name was built from stamp, camera, kind and value.
When one frame held two labels of one SKU, the second crop overwrote the first: 148 files on
pass 1 and 146 on pass 2, all QR labels. The metrics do not use crops, but the photo evidence of
one of the two pallets showed its neighbour. Fixed after the run: the name now ends with the
code's pixel centre (`crop_name`, `test_label_detector.py`). `crops_sample/` keeps one crop per
camera and code kind.

### 7.2 Post-hoc: a range limit of 2.5 m

Placement error of every sighting by its distance from the camera (`error_by_distance.txt`, both
passes; error = distance to the true position of the label or marker with that value):

| Code | Distance | Sightings | Error median | Error p95 | Share > 0.15 m | Pixels per cell (module), median |
|---|---|---|---|---|---|---|
| marker | ≤ 1.5 m | 1534 | 0.058 m | 0.082 m | 0 | 10.6 |
| marker | 1.5–2.5 m | 413 | 0.052 m | 0.074 m | 0 | 7.9 |
| marker | 2.5–4 m | 171 | 0.189 m | 0.435 m | 0.713 | 3.3 |
| marker | 4–8 m | 1002 | 0.547 m | 1.111 m | 0.902 | 1.8 |
| marker | > 8 m | 63 | 1.431 m | 1.981 m | 1.000 | 1.6 |
| QR label | ≤ 1.5 m | 1946 | 0.061 m | 0.096 m | 0 | 4.4 |
| QR label | 1.5–2.5 m | 539 | 0.034 m | 0.065 m | 0 | 3.2 |

Within 2.5 m, no sighting is more than 0.15 m from its truth (the largest error is 0.107 m).
Beyond 2.5 m, most are. The cause is the code's size in the image. A marker seen from 4–8 m
spans a median of 1.8 pixels per cell. At that size, a corner error of a fraction of a pixel
moves the PnP depth by decimetres, and that depth error grows with the square of the distance.
No QR label was read from beyond 2.5 m.

The limit is the aisle width from the layout, not a value fitted to these errors. Seen from the
aisle, a label on either of its two faces is closer than that whenever it is in view: about
1.5 m at the edge of the view, from the aisle centre. A farther label belongs to another aisle,
which surveys it from up close. With sightings beyond 2.5 m left out (`perception_max2.5m.json`;
1236 of 5668), the marker count is 30 on pass 1, on pass 2 and together, all matched. The pallet
numbers do not change.

This analysis was decided after seeing the run's data, so it is reported apart from the gate's
own numbers. The limit becomes a fixed part of the counting from Phase 4 on. Phase 4's full tour,
which sees every rack, and Phase 5's suite are its tests on data it was not chosen on. A
pixel-size threshold would be the alternative: it carries over to other cameras and label sizes,
but it needs its own calibration.

## Reproduce

```bash
scripts/shell.sh ros2 run nightcount_eval generate_scenario scenarios/s001.yaml
scripts/shell.sh python3 scripts/measure_label_range.py --size 640x480 --size 1280x960 --size 1640x1232
scripts/shell.sh scripts/check_mast.sh
scripts/shell.sh scripts/phase3_gate.sh
# re-score a gate run, with the post-hoc range limit, and tabulate error by distance
scripts/shell.sh ros2 run nightcount_eval evaluate_perception log/phase3/gate-<stamp>/pass1 \
    log/phase3/gate-<stamp>/pass2 --scenario generated/scenarios/s001 --racks A B \
    --max-distance 2.5 --out /tmp/perception_max2.5m.json
python3 results/phase3/gate-20261231-054711/error_by_distance.py
```

The gate keeps both passes' sightings in its result directory (`pass*_sightings.jsonl.gz`).
To re-score those, unzip each into a directory as `sightings.jsonl` and pass the directories.

## Limitations

- **The mast is a simulation part.** It floats 6 cm above the LiDAR housing with nothing
  holding it. A real mount would need a bracket, which would cross the scan plane or stand
  behind it. The simulated pole is rigid; a real 2.7 m pole sways when the robot brakes, and
  its frames blur.
- **Clean labels in even light.** No dirt, damage, glare or motion blur; the only image noise is
  Gaussian. The range was measured on one marker and one label in one scene.
- **The label specification is assumed** (sizes, quiet zones, error correction M). A label
  printed otherwise would be placed at the wrong distance.
- **Scores are a first heuristic** (§6.1), not a calibrated probability.
- **One scenario, one aisle, two passes.** The gate checks the pipeline; it does not measure its
  accuracy across scenarios. Phase 5 does that, on ten or more seeds.
- **The 2.5 m range limit was chosen after seeing the gate's data** (§7.2). Its value comes from
  the layout, but it has not yet been tested on other data.
- **Labels inherit the robot's localization error** (§7.1). Nothing in perception corrects it.
- **Marker plates show their code on the back as well** (§7.1). Each plate is a box whose texture
  covers every face, so the robot read rack C's level-1 plates from behind, from the next aisle.
  The 2.5 m limit leaves out those sightings, but the scene generator should put the code on the
  front face only. That is to be fixed before Phase 5's suite. (Fixed in Phase 5, `40c7329`,
  checked in `docs/05-reconcile.md` §1.6.)
