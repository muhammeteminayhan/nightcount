# Phase 5: reconciliation and measurement

**Gate (CLAUDE.md §4).** `results/` holds the results of ten or more scenarios, a table of
precision, recall and F1 by discrepancy type, and at least one tradeoff curve. Every number in
the report can be traced to a results file.

## 1. The experiment, written before any suite night

This section was committed before the first night of the suite. It fixes what is recorded,
how the reconciliation decides, and how it is scored. What it leaves open is the reconciliation's
confidence formula (§1.3, step 4). That formula is chosen on development data and frozen at a
commit named in the results, before the suite is scored.

### 1.1 Scenarios

**The suite** is s101 to s110 (`scenarios/s1xx.yaml`).
- Each is s001's spec with another seed (101 to 110): 40 SKUs, 60% of locations occupied, 1 to
  3 pallets of one SKU per occupied location, and two discrepancies of each of the five kinds.
- Over the suite that gives 80 discrepancies to find, 20 of each of `missing`, `extra`,
  `wrong_sku` and `misplaced`, plus 20 `occluded` traps.
- Generating the ten scenarios gave 85 to 133 pallets each.

**No blockers.** The blocked aisle was Phase 4's question. Here every aisle is open, and what is
not surveyed comes from the occluders: the 2D check hides the whole column of slots behind each
one (`docs/04-mission.md` §4.2).

**Held out.** The reconciliation is built and tuned on the development data: s001 and
s001_blocked, Phase 4's gate runs. Until the reconciliation is frozen, three things about the
suite stay unopened:
- its answer keys (truth.db's discrepancies);
- perception's score on it;
- the reconciliation's output on it.

Its nights are checked only for running: the survey completed, coverage was written.

### 1.2 One night per scenario

`scripts/phase5_suite.sh s101 ... s110` runs `scripts/phase5_night.sh` for each scenario, one
after another, all at one commit (named in the results). Each night is the Phase 4 gate's night,
unchanged: the same stack, survey, coverage report and recording. It scores nothing, and it
writes `results/phase5/<scenario>-<time>/`.

**When a night counts.** A night counts when the survey completed (`survey.json`: `completed`)
and the coverage report was written. A night that does not count is kept with its folder, and
its scenario is run again. The result is the first night that counts, and a night that counts
is never run again.

**The one change to the world since Phase 4.** The marker plates now carry their code on the
front only (the scene generator, `40c7329`; checked in §1.6). Their poses are unchanged, so truth.db and erp.db
regenerate byte for byte; only `world.sdf` changed.

### 1.3 The reconciliation

**Inputs** per night: label_detector's sightings, `coverage.json`, the ERP (`erp.db`) and the
layout. Never the truth.

1. **Counts.** QR sightings within 2.5 m of the camera are clustered by `dedup` (tolerance
   0.3 m). Each count is given a location and slot by volume. In Phase 4's run 1 the volume put
   110 of 110 matched counts in the right location; the nearest marker put 71.
2. **Per location: what was counted against what the ERP lists.** A slot is covered or not
   (`coverage.json`). Presence needs one count; absence needs coverage.
   - A counted pallet is there, whether its slot is covered or not.
   - A shortage of SKU s at location L (the ERP lists more than were counted) is claimed only for
     the units that L's uncovered slots cannot hold, where those slots hold no count:
     *claimed = ERP[s] − counted[s] − (uncovered slots of L without a count)*. Over several
     SKUs, those slots are shared out in SKU order.
   - A location with an unclaimed shortage is `not_surveyed`. A location with no finding and
     nothing unclaimed is `match`.
3. **Findings.**
   - Within a location, a claimed shortage of s and a surplus of s′ (counted more than the ERP
     lists) pair up, one unit each, as `wrong_sku` (expected s, found s′).
   - Shortages left over are `missing`; surpluses left over are `extra`.
   - Across locations, a `missing` of s at L1 and an `extra` of s at L2 pair up as `misplaced`
     (L1 → L2). The pairing goes nearest first by distance between the locations' centres,
     ties by address.
   - A QR label holds only its SKU. A real `missing` and a real `extra` of one SKU therefore look
     like a pallet moved, and are reported as one.
4. **Confidence.** Each finding gets a value in [0, 1]:
   - *for what was counted* (an `extra`, the found SKU of a `wrong_sku`, the target of a
     `misplaced`): from the sightings behind the count: how many there were, how close, how
     well their corners fit (reprojection error), and the detector's score;
   - *for what was not found* (a `missing`, the expected SKU of a `wrong_sku`, the source of a
     `misplaced`): from how often the location's slots were seen (`coverage.json`).

   Findings below a threshold are marked low confidence. The formula and the threshold are
   chosen on the development data and frozen before scoring.

### 1.4 Scoring against the answer key

The answer key is truth.db's `discrepancies`, with the `pallets` table for what a pallet
really holds and where it really stands.

**Matching.** A finding matches an injected discrepancy when the kind and these keys agree:

| Kind | Keys |
|---|---|
| `missing` | address and SKU |
| `extra` | address and SKU |
| `wrong_sku` | address, the SKU the ERP lists, and the SKU the pallet holds |
| `misplaced` | the address the ERP lists, the SKU, and the address the pallet stands in |

Each finding matches at most one discrepancy, and each discrepancy at most one finding.

**Counting.**
- **TP**: a finding that matches.
- **FP**: a finding that matches nothing, including a right place with the wrong kind (a moved
  pallet reported as a `missing` and an `extra` is two FPs and one FN).
- **FN**: an injected discrepancy, not `occluded`, that no finding matches. This holds wherever
  it is: a discrepancy in a location that was not surveyed is not excused. Recall is also given
  over the discrepancies whose locations were wholly covered. That separates what perception
  and reconciliation missed from what nobody looked at.

**Occluded traps.** A trap is sprung when a finding claims the hidden pallet absent: its
location and SKU as the `missing`, or as the expected side of a `wrong_sku` or the source of a
`misplaced`. A sprung trap is an FP. Traps held and sprung are also reported on their own.

**Metrics.**
- Per kind: precision = TP / (TP + FP), over the findings of that kind; recall = TP / the
  discrepancies of that kind injected; F1.
- Overall: the same over the four kinds, summed over all ten nights (micro average), with the
  spread over nights (lowest and highest).
- *Located*: a discrepancy is located when some finding names its address (for `misplaced`,
  either address). This is the warehouse worker's view: the robot sent them to the right place.
- Per night: coverage (locations surveyed of 90), the tour's sim and wall time, and the findings
  marked low confidence, with how many of them were TPs.

### 1.5 Tradeoff curves

Both are computed from the recorded nights, with everything else frozen.
- **Dedup tolerance** 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0 and 1.2 m:
  precision and recall, overall and per kind.
  - Too small a tolerance splits one pallet's sightings into two counts: a false `extra`.
  - Too large a tolerance merges two neighbours of one SKU, 0.87 m apart: a false `missing`.
- **Confidence threshold** t from 0 to 1, dropping findings below t: precision against recall.
  This is the factory's question: false alarms or missed differences.

### 1.6 Checks before the suite, and what stops it

- **The marker fix, checked**
  ([`marker_fix_smoke-20261231-092215`](../results/phase5/marker_fix_smoke-20261231-092215)).
  The route was the dock, then aisle 1 eastwards.
  - Before the fix, Phase 4's run 1 read floor-level plates from behind 333 times on that route.
  - A smoke run with the fixed plates read none. Its reads from the front stayed (964 before,
    996 after), and all 15 of rack B's markers were counted.
  - `scripts/marker_back_reads.py` decides front or behind by where the robot stood, not by the
    detected normal. The normal flips for some reads from the front, a pose ambiguity of small
    squares.
- **Mid-suite changes.** The design does not change once the first night has started. If it must,
  the suite stops, the reason is written down, and the suite runs again from the start
  (CLAUDE.md §6).
- **A scenario that fails twice** stops the work until it is explained.

## 2. The reconciliation as built, frozen before the suite is scored

The code is `nightcount_reconcile`: `diff.py` holds the rules, `night.py` reads a night,
`confidence.py` holds the formula and `reconcile_night.py` is the `reconcile` command. It is
scored by `nightcount_eval`'s `discrepancy_eval.py` (`score_reconcile`) and `suite_eval.py`
(`score_suite`).

**Frozen.** `nightcount_reconcile` is frozen as committed in `c9e4f6f`. The suite is scored
only after this section is committed. Each findings file records the revision that made it,
and the results check that `src/nightcount_reconcile` did not change in between.

### 2.1 One correction to §1.3, made before scoring

§1.3 says a location with an unclaimed shortage is `not_surveyed`, and one with no finding and
nothing unclaimed is `match`. That would call `match` a location the ERP lists as empty whose
slots nobody saw. The status now follows coverage, as in Phase 4:
- `not_surveyed` when any slot of the location is not covered;
- otherwise `match` or `discrepancy`.

The findings and their scoring do not change: the status is reported, not scored, and the
units left unclaimed are still reported per location (`unconfirmed`).

### 2.2 Confidence

Chosen on the development nights
([`results/phase5/dev/confidence_inputs.txt`](../results/phase5/dev/confidence_inputs.txt)).

- **That a counted pallet is there:**
  min(1, sightings / 5) × min(1, 1 px / median reprojection error).
  - In the development nights every count rested on at least 6 sightings (s001: 16), with a
    median reprojection error of at most 0.35 px, and every count had a pallet there.
  - So 5 sightings and 1 px sit just outside what real counts gave.
  - The one false detection known, a marker in Phase 4's run 2, rested on 1 sighting at
    4.09 px. It would get 0.2 × 0.24 = 0.05.
- **That a pallet would have been counted had it been there:**
  min(1, the fewest views over the location's covered slots / 14). In both development nights
  every visible pallet in a covered slot was counted. The fewest views of such a slot were 14
  (s001_blocked; s001: 17).
- **A finding** takes the lower value of what it rests on:
  - `missing`: the second value;
  - `extra`: the first;
  - `wrong_sku` and `misplaced`: the lower of the two.

  Below 0.5 a finding is marked low confidence.

**The development nights cannot test the formula.** Every finding there was right and had
confidence 1.0. Whether the formula separates right findings from wrong ones is a question for
the suite: §1.4 reports the low-confidence findings and how many were TPs, and §1.5 gives the
curve.

### 2.3 On the development nights

From [`results/phase5/dev/suite`](../results/phase5/dev/suite), made by the tool the suite is
scored with:

| | s001 | s001_blocked |
|---|---|---|
| Findings | 8, two of each kind | 8, two of each kind |
| TP / FP / FN | 8 / 0 / 0 | 8 / 0 / 0 |
| Occluded traps held | 2 of 2 | 2 of 2 |
| Locations match / discrepancy / not surveyed | 74 / 10 / 6 | 69 / 9 / 12 |

Two cases in s001_blocked show the rules at work:
- *P0064* was not read: it stands in a slot that O2 and the forklift hide. It is not claimed
  missing, because its slot was not covered, so the shortage stays unconfirmed.
- *The pallet moved into C03-01* was read in a covered slot. The location itself is not
  surveyed (its slot 2 is behind the forklift), and the move was still found.

**Dedup tolerance on the two nights pooled** (`sweep_tolerance.json`):

| Tolerance | TP / FP / FN | What went wrong |
|---|---|---|
| 0.05 m | 15 / 9 / 1 | pallets split into two counts: 8 false `extra` and one false `misplaced` |
| 0.1 to 0.8 m | 16 / 0 / 0 | nothing |
| 1.0 m | 12 / 53 / 4 | neighbours of one SKU, 0.87 m apart, merged: 49 false `missing`, both traps sprung |

The frozen 0.3 m sits inside the plateau. This curve comes from the two development nights;
the suite's curve is the one that counts.

## 3. Results on the suite

Every number in this section comes from [`results/phase5/suite`](../results/phase5/suite):
`summary.md` (made from `summary.json`), `numbers.txt`, `errors.txt`, `perception.txt` and
`pairing_ambiguity.txt`; or from the nights' own folders, where named. All of it was made at
`a58238b` from a clean checkout. `git diff --stat c9e4f6f a58238b -- src/nightcount_reconcile`
is empty: the reconciliation scored is the one frozen in §2.

### 3.1 How the suite ran

`scripts/phase5_suite.sh` ran the nights on 2026-12-31 from 09:31 to 14:06. Ten nights count,
one per scenario; s109 counts at its second attempt.
- **Every night that counts:**
  - the survey completed, with 49 of 49 goals reached;
  - coverage was written;
  - no goal response was lost;
  - no foreign Gazebo was seen.
- **Tour:** 635.47 to 666.37 s of sim time and 1481.62 to 1741.03 s of wall time, at RTF 0.374
  to 0.44.
- **PL1** was 15 to 26 W at every night's start and end, except at s101's start: 131 W, after
  the machine had been idle (`s101-.../run.txt`).
- **Coverage** was 84 of 90 locations in eight nights and 82 of 90 in s105 and s108 (0.9111 to
  0.9333). Over the 900 location-nights, the reconciliation called 740 locations `match`, 96
  `discrepancy` and 64 `not_surveyed`.

**Deviations and incidents, none of which touches what a night records or how it is scored.**
1. **Not one commit.** §1.2 said all nights would run at one commit. Commits made during the
   suite (the reconciliation, the scoring, documents, results) put the ten nights that count
   at ten commits, from `e8d8d10` (s101) to `52cdb6b` (s109's second attempt); each night's
   `run.txt` and `survey.json` name theirs.
   - `git diff --stat e8d8d10 af43827` over everything a night runs is empty: the night script
     and its helpers, `scripts/shell.sh` and `env.sh`, and `nightcount_sim`, `_nav`,
     `_perception`, `_mission` and `_bringup`.
   - The code under the nights is therefore the same throughout.
2. **s109's first attempt does not count**
   ([`s109-20261231-130950`](../results/phase5/s109-20261231-130950)).
   - planner_server configured, but its answer to the lifecycle manager was lost: "failed to send
     response to /planner_server/change_state (timeout)" (`launch_excerpt.txt`).
   - bt_navigator was never activated, and the night script gave up after 5 min.
   - This is the same kind of lost DDS response as Phase 4's lost goal responses. The suite
     reran s109 after s110, as §1.2 says.
3. **s103's detector exited 1 when stopped.** rclpy's executor raised a RuntimeError from a take
   during shutdown. This came after `main`'s `finally` block had written and closed the
   sightings log. The 8315 sightings recorded are the 8315 it counted (`detector_exit.txt`).
4. **The suite loop's own lines** ("suite: <scenario> exit N") failed with "OUT: unbound
   variable". The loop went on, and the exit status still reached the retry. Fixed after the
   suite (`90e02a0`).
5. **The machine shut down cleanly at 14:07,** one minute after the last night ended. That
   night's files were checked after the reboot (`af43827`).

**An occluder costs views across the aisle too.** In s105 the robot passed the occluder in
front of D02 0.23 to 0.46 m south of the aisle's centre, against 0.00 to 0.23 m in s101. That
took it 0.2 to 0.3 m closer to rack C. From there, the upper two levels of C02's slot 2,
straight across, never came into view; their bottom level was seen 15 times
([`s105-.../c02_not_in_view.txt`](../results/phase5/s105-20261231-112332/c02_not_in_view.txt)).
s108 shows the same at E01, across from the occluder in front of F01. Coverage reported these
slots "not in view", and the locations were `not_surveyed`.

### 3.2 Discrepancies found

80 discrepancies were injected over the ten nights, 20 of each kind.

| | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| missing | 19 | 1 | 1 | 0.95 | 0.95 | 0.95 |
| extra | 19 | 1 | 1 | 0.95 | 0.95 | 0.95 |
| wrong_sku | 20 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| misplaced | 18 | 2 | 2 | 0.9 | 0.9 | 0.9 |
| all | 76 | 4 | 4 | 0.95 | 0.95 | 0.95 |

- **Spread over the nights:** precision, recall and F1 each 0.75 to 1.0. Eight nights scored
  8 of 8 with no false positive; s106 and s109 scored 6 TP, 2 FP and 2 FN each.
- **Occluded traps:** 20 held, 0 sprung. No hidden pallet was claimed absent.
- **Recall where covered:** 73 of 76 discrepancies whose locations were wholly covered
  (0.9605). The three missed are errors of §3.3, not of coverage.
- **Located:** 80 of 80. Every discrepancy had a finding naming one of its addresses.
- **Low confidence:** 1 finding, and it was a TP (§3.4).

**Perception, the diagnostic.** Scored against the truth as at the Phase 4 gate:
- **Pallets:** all 1023 visible pallets of the ten nights were counted, each right, with no
  false count; recall and precision were 1.0 every night. The addresses by volume were right
  every night.
- **Markers:** 86 to 90 of 90 were read per night. The reconciliation does not use them.

So no error below comes from a missed or false read.

### 3.3 The four errors: two pairings that had a choice

All four errors are two wrong `misplaced` pairings (`errors.txt`). Each one costs two FPs and
two FNs. In both, the counts and the shortages and surpluses per location were right; the
pairing across locations was not.

- **s106, SKU-0033.**
  - *Injected:* an `extra` at A03-02 (P0118, not in the ERP); P0055 `misplaced` from C05-02 to
    D02-03.
  - *Found:* one shortage at C05-02 and two surpluses, at A03-02 and at D02-03, all three
    right. Nearest first paired C05-02 with A03-02 and left D02-03 as an `extra`.
  - *Scored:* FP `misplaced` C05-02 → A03-02 and FP `extra` D02-03; FN `extra` A03-02 and
    FN `misplaced` C05-02 → D02-03.
- **s109, SKU-0007.**
  - *Injected:* P0059 `missing` from D02-03; P0035 `misplaced` from C01-02 to F02-01.
  - *Found:* three shortages, at C01-02, D02-03 and D05-03 (the last a true `missing`), and
    one surplus, at F02-01. Nearest first paired D02-03 with F02-01.
  - *Scored:* FP `missing` C01-02 and FP `misplaced` D02-03 → F02-01; FN `missing` D02-03 and
    FN `misplaced` C01-02 → F02-01.
  - D02-03's shortage was claimed even though coverage judged its slot 3 view blocked. Slot
    3's pallet was read anyway, from 54 sightings, so no uncovered slot without a count was left
    to hold the missing unit (§1.3). The 2D line-of-sight check is cautious, as in Phase 4.

A QR label holds only its SKU (§1.3). When one SKU has two shortages or two surpluses on a
night, nothing in the counts tells which pallet moved. The rule's nearest-first guess was wrong
both times it had a choice. The four findings had confidence 1.0, because the formula weighs
the counts and the coverage behind a finding, not the pairing.

**Post-hoc, written after scoring** (`pairing_ambiguity.py`):
- Of the 20 `misplaced` findings, 2 had a choice: more than one shortage or surplus of their
  SKU. Both were wrong.
- The 18 without a choice were all right.

A pairing with a choice could be marked ambiguous, and its confidence lowered. That idea comes
from this suite, so measuring it needs a new held-out one; the frozen reconciliation does not
do it.

### 3.4 Tradeoff curves

**Dedup tolerance** ([`sweep_tolerance.json`](../results/phase5/suite/sweep_tolerance.json)),
everything else frozen:

![Precision and recall against dedup tolerance](../results/phase5/suite/sweep_tolerance.png)

| Tolerance | TP / FP / FN | Precision | Recall | What went wrong |
|---|---|---|---|---|
| 0.05 m | 74 / 16 / 6 | 0.8222 | 0.925 | pallets split into two counts: 11 false `extra`, 4 false `misplaced`, 1 false `missing` |
| 0.1 to 0.8 m | 76 / 4 / 4 | 0.95 | 0.95 | only the two pairings of §3.3 |
| 1.0 m | 63 / 263 / 17 | 0.1933 | 0.7875 | neighbours of one SKU, 0.87 m apart, merged: 247 false `missing`, 16 false `misplaced`, 10 of 20 traps sprung |
| 1.2 m | 63 / 271 / 17 | 0.1886 | 0.7875 | the same, more |

The plateau runs from 0.1 to 0.8 m, as on the development nights. The frozen 0.3 m sits in it.
- At 0.05 m some pallets' sightings split into two counts; at 0.1 m none did.
- Merging starts above 0.8 m, just under the 0.87 m between neighbours of one SKU.

**Confidence threshold**
([`sweep_confidence.json`](../results/phase5/suite/sweep_confidence.json)):

![Precision and recall against confidence threshold](../results/phase5/suite/sweep_confidence.png)

Only two findings had confidence below 1.0, and both were TPs:
- **At t = 0.45** it drops s107's `missing` at C02-02: confidence 0.429, because slot 2 was
  seen 6 times and 6/14 = 0.43. Recall falls to 0.9375.
- **At t = 0.95** it drops s103's `misplaced` from C04-01: 0.929, because 13 views out of 14.
  Recall falls to 0.925.

The four false positives all had confidence 1.0, so no threshold removes them. On this suite
the threshold costs recall and buys no precision.
- The factory's question, false alarms or missed differences, has no tradeoff to answer here:
  what made the false alarms was the pairing.
- A confidence that saw the pairing's choice (§3.3) would be the thing to sweep.

### 3.5 What these numbers do not say

- **One world.** It is a simulation with one layout and ten seeds of one spec: 40 SKUs, 2
  discrepancies of each kind per night, every aisle open.
- **Perfect counts.** Perception was perfect here (1023 of 1023), so the reconciliation was
  tested on right counts only. A missed read in a covered slot would become a false `missing`.
  The confidence formula was never tested against a wrong count, because there was none.
- **Traps depend on coverage.** All 20 traps held because coverage marked the hidden slots
  uncovered. They are only as safe as that check.
- **Labels and light.** Labels were never damaged, dirty or badly lit (CLAUDE.md's limitations
  for the README).
- **Ranges are not intervals.** The spread over ten nights is a range, not a confidence
  interval.

## 4. Gate

| Criterion (CLAUDE.md §4, Phase 5) | Evidence | |
|---|---|---|
| Results of 10 or more scenarios under `results/` | ten nights that count, `results/phase5/s101-...` to `s110-...`, each scored in `results/phase5/suite/<scenario>-score.json` | passed |
| P/R/F1 table by discrepancy type | `results/phase5/suite/summary.md` (§3.2) | passed |
| At least one tradeoff curve | `sweep_tolerance.png` and `sweep_confidence.png`, with their JSON (§3.4) | passed |
| Every number traceable to a results file | §3 names its files; totals and ranges are in `numbers.txt`, made by `numbers.py` | passed |

**Gate passed.** The deviations of §3.1 are recorded there, and none changes the experiment:
the code under the nights was unchanged, and the reconciliation was frozen before scoring.
