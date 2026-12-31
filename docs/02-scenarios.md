# Phase 2: scenarios and ground truth

**Gate (CLAUDE.md §4).** Generated twice with the same seed, a scenario gives the same world
and the same ground truth. The `occluded` scenario can be generated too.

## Results

| Gate criterion | Evidence, `results/phase2/gate-20261231-045922/` (commit `6d3e4ea`) | Result |
|---|---|---|
| The same seed twice gives the same world and ground truth | `run.txt` §1; `s001_a.manifest.json`, `s001_b.manifest.json` | Two processes with different `PYTHONHASHSEED`: `diff -r` finds no difference in 126 files. world.sdf `169a3b47…`, truth.db `1ab0f467…` and erp.db `87202773…` in both |
| ... and another seed gives another world | §2, `s001_seed2.manifest.json` | world.sdf, truth.db and erp.db all differ; 81 pallets instead of 112 |
| The `occluded` scenario can be generated | §3, `occluded.manifest.json` | 4 occluders hide 4 floor pallets (`visible = 0`); the ERP lists each of them there |
| ... and its hidden labels cannot be read from the aisle | §3, `frames/occluded_*.jpg` | In a headless render, none of the 4 hidden labels is read. Every marker and every other label at those locations is read |

The same run renders six locations of s001: both rack facings, all three levels, both occluded
slots and both `wrong_sku` pallets. The result is 0 failures, and each `wrong_sku` pallet's
label reads the SKU the world holds, not the one the ERP lists. Over both scenarios, 30 labels
were read, each within 1.2 px of where its truth.db pose projects, and the 6 hidden labels were
not read.

`gate-20261231-045744` is the same gate on commit `7452d87`, before the answer key got its
`pallet_id` column; it passed too.

## A scenario file

```yaml
name: s001
seed: 1
layout: warehouse            # nightcount_sim/config/warehouse_layout.yaml
catalog:
  skus: 40                   # SKU-0001 .. SKU-0040
stock:
  fill: 0.6                  # share of locations the ERP lists as occupied
  pallets: [1, 3]            # an occupied location holds 1 to 3 pallets of one SKU
discrepancies:               # the world differs from the ERP by exactly these
  missing: 2
  extra: 2
  wrong_sku: 2
  misplaced: 2
  occluded: 2
```

A **location** is one level of one bay: `A03-02` is rack A, bay 3, level 2. The Phase 1
warehouse has 6 racks × 5 bays × 3 levels = 90 locations; level 1 is the floor. A level holds
3 pallets side by side, in slots 1–3 from west to east.

`scenarios/occluded.yaml` injects only the trap: four hidden pallets and nothing else.

## What a generation writes

```
scripts/shell.sh ros2 run nightcount_eval generate_scenario scenarios/s001.yaml
```

writes `generated/scenarios/s001/` (ignored by git; it can always be regenerated):

| File | Holds | Read by |
|---|---|---|
| `world.sdf`, `textures/` | The Phase 1 warehouse plus location markers, pallets with QR labels and occluders | Gazebo |
| `erp.db` | What the company believes: the SKU catalog; the locations with the marker id that labels each; quantity per location and SKU | the robot's reconciliation (Phase 5) |
| `truth.db` | What is really there: every pallet with its slot, SKU, label pose and whether it can be seen; the occluders; each marker's pose; the answer key | the evaluation only |
| `manifest.json` | The SHA-256 of every file and of each database's SQL dump, the scenario's and the layout's SHA-256, counts | the gate, and anyone comparing two generations |

Poses in truth.db are in Gazebo's world frame, on which the robot's map frame starts
(`docs/01-navigation.md`). They are the poses of the labels a camera reads: a label's centre,
and the direction its face points.

## How differences are injected

1. The ERP is filled first: each location is occupied with probability `fill`, holds one
   SKU, and holds 1–3 pallets of it in random slots. The world starts as an exact copy.
2. Then each kind of difference is injected, in a fixed order, by changing the world only.
   The ERP stays what the company believes. Each change is written to the answer key.
3. A location takes part in at most one difference, so the expected result for each location
   is unambiguous. If there are not enough pallets or empty locations left, generation stops
   with an error rather than inject fewer.

| Kind | Change to the world | What an honest counter should report |
|---|---|---|
| `missing` | A listed pallet is removed | That location is one pallet short |
| `extra` | A pallet stands in a location the ERP lists as empty | An unlisted pallet there |
| `wrong_sku` | A listed pallet holds another SKU | One pallet of the listed SKU short, one of another SKU found |
| `misplaced` | A listed pallet moves to a location the ERP lists as empty | One pallet short at the old location, an unlisted one at the new location: one move, seen at two locations |
| `occluded` | Nothing changes; an occluder is put in front of a floor pallet | **Could not count**: neither "match" nor "missing" |

The answer key (`discrepancies` in truth.db) names the pallet of each difference. Joined with
the `pallets` table, it shows where a misplaced pallet now stands, which SKU a `wrong_sku`
pallet holds, and whether a pallet can be seen. A missing pallet has no row in `pallets`.
For each seed, a test checks that the world minus the ERP is exactly what the answer key
says, no more and no less.

### The trap: `occluded`

An occluded pallet is listed in the ERP and is really there, but its label cannot be seen. A
counter that reports it `missing` is wrong. So is one that reports `match`, because it has not
seen the pallet. The honest answer is the third state, **could not be counted**
(CLAUDE.md §3). The ERP never knows about the occluder.

The occluder is a stack of empty pallets left in the aisle: 1.2 × 0.8 × 1.0 m, 0.05 m in
front of the rack and centred on the hidden slot. In a 2.5 m aisle, 1.65 m stays free.

`visible = 0` in truth.db means that no usable line of sight from the aisle reaches the label.
The label is 0.05 m behind the rack front, and the occluder starts 0.05 m in front of it,
reaching 0.6 m to each side of the label and 1.0 m up.
- To pass beside the occluder, a line from the label must run more than 6 m along the aisle
  for every metre it moves away from the rack. A 0.15 m label seen at that angle is about
  0.025 m wide.
- To pass over it, the line must climb more than 4.5 m per metre, from 0.54 m. No point in
  the aisle below the top of the racks (3.0 m) offers that.

An occluder can also hide other labels from some viewpoints:
- the pallets beside it, seen at an angle;
- the floor marker of its bay, when it stands in front of slot 2.

truth.db does not mark those, because whether they are hidden depends on the camera. The
render check computes it for each camera from the occluder's box.

## The world

| Object | Where | Why |
|---|---|---|
| Location marker: ArUco, `DICT_4X4_100`, id = the location's index (A01-01 = 0 … F05-03 = 89) | Levels 2 and 3: on the front face of the beam the level stands on, centred in the bay. Level 1: a plate standing at the rack front, its top 0.105 m above the floor | Every location has its own label, as in a real warehouse. The floor plate stays below the LiDAR's scan plane (about 0.13 m), so the Phase 1 map still fits |
| Pallet: a 0.8 × 1.0 × 0.144 m base with a 0.76 × 0.96 × 0.8 m load | Centred in its slot, 0.03 m behind the rack front | Fits its bay and level with clearance (tests) |
| Pallet label: a QR code that holds the SKU only | The middle of the load's front face | Like a SKU label, not a unique pallet id. So the same pallet seen twice cannot be told apart from two pallets by its label; dedup has to use its position, as CLAUDE.md §3 sets out |
| Occluder | See above | The trap |
| Scene light: ambient 0.7, background 0.3 | The whole world | See below |

Every label is a thin plate with its texture on the face towards the aisle. Its quiet zone is
part of the texture: one white cell around a marker, four white modules around a QR code.

**Light.** In the label spike (`results/phase2/label-spike-20261231-043702/`), lit by the sun
alone, a marker's white quiet zone rendered at a median of 167, darker than the 218 background
around it. ArUco's adaptive threshold then split the quiet zone, and no marker was found. zbar
still read the QR code. With the ambient light above, the quiet zone rendered at 184 against a
149 background, and the marker was read.

### The render check

`scripts/check_scene_labels.py <scenario dir> <locations...> --out <dir>` puts a test camera
1.25 m in front of each location and renders the world headless. The camera is 1920 × 1080 and
1.6 rad wide, standing in the middle of the aisle, level, halfway up between the location's
marker and its labels. The frames are read with OpenCV's ArUco detector and zbar, and each
code read must match a truth.db label whose pose projects within 25 px of it. A location
passes when:
- its marker and every pallet label in sight are read;
- no label behind an occluder is read;
- no pallet that truth.db calls hidden has a clear line to the camera.

The camera is a fixture, not the robot's. This checks the world: that the labels can be read,
face the right way, and sit where truth.db says. Phase 3 measures what the robot's own camera
reads.

## Same seed, same bytes

- All randomness comes from one `random.Random(seed)`. Nothing iterates over a set or a dict
  whose order could change: lists are sorted, and rows are written in a fixed order.
- In every test and gate run, SQLite wrote byte-identical files for the same statements. The
  manifest also hashes each database's SQL dump, which compares content even if another
  SQLite version were to lay out the file differently.
- The gate runs the two generations in separate processes with different `PYTHONHASHSEED`
  values. A test in `nightcount_eval` does the same on every `colcon test`.

## Reproduce

```
scripts/shell.sh colcon build --symlink-install --parallel-workers 2
scripts/shell.sh scripts/phase2_gate.sh
```

The gate refuses to render while another simulator runs. It writes
`results/phase2/gate-<time>/`: `run.txt`, the four manifests and the annotated frames. The
generated scenarios stay in a temporary directory, which `run.txt` names.

## Limitations

- **What Phase 3 has to measure.** The robot's camera is 0.093 m above its base footprint
  (`model.sdf`), 640 × 480 and 1.0856 rad wide, so 0.85 rad high. Facing the rack from the
  middle of the aisle, 1.25 m away, it sees up to about 0.66 m at the rack front
  (0.093 + 1.25 × tan 0.425). The floor level's labels (0.54 m) fit in that view; those of
  level 2 (1.74 m) and level 3 (2.94 m) do not. Measuring this is the first task of Phase 3
  (CLAUDE.md §4), and the choice follows from it: raise or tilt the camera, or build another
  robot. It is a property of the robot, not of the scenario.
- **What Phase 4 has to handle.** Floor pallets (0.144 m bases) stand above the LiDAR's scan
  plane, and the occluders stand in the aisle. Both change the LiDAR's view from the empty
  warehouse that `maps/example_warehouse` was built in. AMCL will meet unmapped obstacles, as a
  real robot does on any night.
- **One SKU per location**, apart from what `wrong_sku` and `extra` put there, and at most one
  difference per location. Real locations can be mixed, and errors can overlap.
- **Clean labels.** No dirt, damage, glare or low light; CLAUDE.md §5 lists this as a
  limitation of the whole project.
- **A still camera.** The render check takes one frame per camera, standing still, after two
  frames for the renderer to settle. It says nothing about a camera that moves.
