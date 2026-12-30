#!/usr/bin/env python3
"""Print a tour.json from nightcount_mission's tour runner as Markdown, for docs and the diary.

    python3 scripts/summarize_tour.py results/phase1/<run>/tour.json [--goals]

Every number comes from the file, so text built from this output stays traceable to it.
"""
import argparse
import json
import os
import statistics


def fmt(value, digits=2):
    return '-' if value is None else f'{value:.{digits}f}'


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('tour_json')
    parser.add_argument('--goals', action='store_true', help='also print one row per goal')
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
              'loc. error m | returns |')
        print('|---|---|---|---|---|---|---|---|---|')
        for r in results:
            print(f"| {r['lap']} | {r['name']} | {r['outcome']} | {r['sim_time_s']:.1f} | "
                  f"{fmt(r['planned_length_m'], 1)} | {r['recoveries']} | "
                  f"{fmt(r['position_error_m'], 3)} | {fmt(r.get('localization_error_m'), 3)} | "
                  f"{r.get('scan_returns', '-')} |")


if __name__ == '__main__':
    main()
