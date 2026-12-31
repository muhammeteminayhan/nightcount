# Smoke test: s001_blocked, aisle 2 only (`--runs aisle2_east aisle2_west --no-dock`)

Code: 936d295. What it shows, from `survey.json` (the survey's own record, written when it
finished at 07:17:13):

- Both runs in aisle 2 stopped before waypoint 4 with a blocked step: "the planner goes round:
  37.7 m for 2.8 m" (the forklift stands between waypoints 3 and 4).
- The recovery finished both from the other end: from waypoint 4 to the last, 7.
- 16 goals reached, 2271 scans logged, 5 dropped; 454.1 s sim time in 1266.42 s wall time,
  RTF 0.359.

What it does not show: coverage. While the survey ran, the gate script was edited and committed
(f1093ea). Bash reads a script as it runs it, so when the survey finished bash went on reading
the changed file at its old byte offset, landed in the middle of a comment
(`console.txt`: "line 66: moves: command not found") and started the survey a second time with
the same output paths. Opening its scan log, the second survey emptied the first one's; the
first scan log is lost, so this run's coverage cannot be computed. The second survey was
stopped at 07:20:53 (SIGTERM to the gate script, whose exit trap stopped the detector and the
stack; the survey then failed for want of a transform, as `console.txt` ends). `survey.json`
here is the first survey's, copied before the second could overwrite it. Since then the gate
script is one `{ ... exit; }` block, which bash reads whole before running it.
