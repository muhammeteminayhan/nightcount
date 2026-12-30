#!/usr/bin/env python3
"""Print a tour.json from nightcount_mission's tour runner as Markdown, for docs and the diary.

    python3 scripts/summarize_tour.py results/phase1/<run>/tour.json [--goals]

Every number comes from the file, so text built from this output stays traceable to it.
"""
import argparse
import json
import math
import os
import statistics


def fmt(value, digits=2):
    return '-' if value is None else f'{value:.{digits}f}'


# The Phase 1 gate's lap also needs the robot to really stop near each goal: the wrapper's
# 0.2 m tolerance on its own pose, plus 0.1 m for the error of that pose. Fixed before the
# gate's tour runs; see docs/01-navigation.md.
TRUTH_TOLERANCE_M = 0.3


def true_distance(entry):
    """Distance [m] from the goal to where the robot really stopped."""
    return math.hypot(entry['truth_pose'][0] - entry['goal'][0],
                      entry['truth_pose'][1] - entry['goal'][1])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('tour_json')
    parser.add_argument('--goals', action='store_true', help='also print one row per goal')
    parser.add_argument('--truth-tolerance', type=float, default=TRUTH_TOLERANCE_M,
                        help='a lap also needs the robot truly within this many metres of '
                             'every goal (default: %(default)s)')
    args = parser.parse_args()
    with open(args.tour_json) as f:
        run = json.load(f)
    s, results = run['summary'], run['results']
    git = run.get('git') or {}
    print(f"**{os.path.relpath(args.tour_json)}**: route `{run['route']}`, "
          f"commit {git.get('commit', '?')[:7]}"
          f"{' + uncommitted changes' if git.get('tracked_changes') else ''}, "
          f"{'completed' if run['completed'] else 'NOT completed: ' + str(run['error'])}")
    print()
    outcomes = ', '.join(f'{k} {v}' for k, v in s['outcomes'].items() if v)
    print(f"- goals: {s['goals']} ({outcomes}); laps without failure: "
          f"{s['laps_without_failure']} of {s['laps']}")
    print(f"- time: {run['sim_time_s']:.1f} s sim, {run['wall_time_s']:.1f} s wall, "
          f"RTF {fmt(run['rtf'], 3)}")
    at_goal = [r['localization_error_m'] for r in results if 'localization_error_m' in r]
    if at_goal:
        print(f"- localization error at the goals: mean {statistics.fmean(at_goal):.3f} m, "
              f"max {max(at_goal):.3f} m ({len(at_goal)} goals)")
    reached = [r for r in results if r['outcome'] == 'reached' and 'truth_pose' in r]
    if reached:
        # 'reached' is judged from the robot's own pose; this is where it really stopped.
        true_miss = [true_distance(r) for r in reached]
        print(f"- true distance from the goal when reached (ground truth): mean "
              f"{statistics.fmean(true_miss):.3f} m, max {max(true_miss):.3f} m "
              f"({len(reached)} goals)")
    truly_clean = [lap for lap in s['laps_without_failure']
                   if all('truth_pose' in r and true_distance(r) <= args.truth_tolerance
                          for r in results if r['lap'] == lap)]
    print(f"- laps without failure and truly within {args.truth_tolerance:g} m of every goal: "
          f"{truly_clean} of {s['laps']}")
    drive = s['localization_error_while_driving']
    if drive['samples']:
        print(f"- localization error while driving: mean {drive['mean_m']:.3f} m, "
              f"max {drive['max_m']:.3f} m, max yaw {drive['max_yaw_rad']:.3f} rad "
              f"({drive['samples']} samples, one per sim second)")
    returns = [r['scan_returns'] for r in results if 'scan_returns' in r]
    if returns:
        beams = results[0].get('scan_beams', '?')
        print(f"- LiDAR beams with a return at the goals: min {min(returns)}, median "
              f"{statistics.median(returns):.0f}, max {max(returns)} of {beams}")
    pl1 = sorted({r['pl1_w'] for r in results if r.get('pl1_w') is not None})
    if pl1:
        print(f"- package power limit during the run: {', '.join(f'{p:g}' for p in pl1)} W")
    if args.goals:
        print()
        print('| lap | goal | outcome | sim s | planned m | recoveries | final error m | '
              'loc. error m | true distance m | returns |')
        print('|---|---|---|---|---|---|---|---|---|---|')
        for r in results:
            print(f"| {r['lap']} | {r['name']} | {r['outcome']} | {r['sim_time_s']:.1f} | "
                  f"{fmt(r['planned_length_m'], 1)} | {r['recoveries']} | "
                  f"{fmt(r['position_error_m'], 3)} | {fmt(r.get('localization_error_m'), 3)} | "
                  f"{fmt(true_distance(r) if 'truth_pose' in r else None, 3)} | "
                  f"{r.get('scan_returns', '-')} |")


if __name__ == '__main__':
    main()
