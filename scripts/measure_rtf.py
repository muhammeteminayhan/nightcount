#!/usr/bin/env python3
"""Measure the Gazebo Fortress real-time factor (RTF) from the /stats topic.

Run inside the nightcount environment while a simulation is running:
    scripts/shell.sh python3 scripts/measure_rtf.py --duration 30

Reports the instantaneous RTF values Gazebo publishes and the window RTF:
elapsed sim time divided by elapsed real time over the whole window, so a
short stall shows up in the minimum instead of disappearing in an average.
"""
import argparse
import re
import statistics
import subprocess

# Proto3 text omits zero fields, so both sec and nsec are optional.
TIME = re.compile(r'(sim_time|real_time) \{\s*(?:sec: (\d+)\s*)?(?:nsec: (\d+)\s*)?\}')
RTF = re.compile(r'^real_time_factor: ([\d.eE+-]+)$', re.MULTILINE)


def to_seconds(match):
    return int(match.group(2) or 0) + int(match.group(3) or 0) * 1e-9


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--duration', type=float, default=30.0, help='window length [s]')
    parser.add_argument('--topic', default='/stats')
    args = parser.parse_args()

    out = subprocess.run(
        ['ign', 'topic', '-e', '-t', args.topic, '-d', str(args.duration)],
        capture_output=True, text=True, check=True).stdout
    times = {'sim_time': [], 'real_time': []}
    for match in TIME.finditer(out):
        times[match.group(1)].append(to_seconds(match))
    rtfs = [float(value) for value in RTF.findall(out)]
    if len(rtfs) < 2:
        raise SystemExit(f'only {len(rtfs)} messages on {args.topic}; is the simulation running?')

    sim, real = times['sim_time'], times['real_time']
    print(f'messages    : {len(rtfs)} in a {args.duration:.0f} s window')
    print(f'sim time    : {sim[0]:.3f} -> {sim[-1]:.3f} s')
    print(f'real time   : {real[0]:.3f} -> {real[-1]:.3f} s')
    print(f'window RTF  : {(sim[-1] - sim[0]) / (real[-1] - real[0]):.3f}')
    print(f'instant RTF : min {min(rtfs):.3f}  median {statistics.median(rtfs):.3f}  '
          f'mean {statistics.fmean(rtfs):.3f}  max {max(rtfs):.3f}')


if __name__ == '__main__':
    main()
