"""
Night survey: drive the coverage runs, finish blocked ones from the far end, log the view.

    ros2 run nightcount_mission survey --out results/x/survey.json --log log/x/scans.jsonl

Every run (coverage.py) is driven waypoint by waypoint. Before each step along an aisle the
planner is asked for a path. If it finds none, or one much longer than the straight line (a
way round through another aisle), the aisle counts as blocked there and the run stops. After
the last run, each unfinished run is tried again from its far end: the robot goes round,
drives towards the blockage, turns and drives the rest. Whatever stays undriven is not skipped
silently: the coverage report shows its locations as not surveyed.

While the robot drives, every LiDAR scan is logged with the robot's pose at the scan's stamp
(TF map -> base_footprint). From those the coverage report works out where the cameras looked
and whether their view was clear. Coverage never depends on what perception found.
"""
import argparse
from collections import deque
import datetime
import json
import math
import os
import sys
import time

import rclpy
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
import yaml

from nightcount_mission.coverage import is_detour, plan
from nightcount_mission.navigator import Navigator, yaw_of
from nightcount_mission.outcome import REACHED
from nightcount_mission.tour import git_revision, package_power_limit_w

SCAN_WAIT_S = 2.0   # sim time a scan may wait for its pose before it is dropped (and counted)


class Survey(Node):

    def __init__(self, log_path):
        super().__init__('survey', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.navigator = Navigator(self)
        self.scans, self.logged, self.dropped = deque(), 0, 0
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
        self.log, self.header = open(log_path, 'w'), None
        self.create_subscription(LaserScan, '/scan', self.scans.append, qos_profile_sensor_data)
        self.create_timer(0.1, self.write_scans)

    def write_header(self, scan):
        tf = self.navigator.tf
        if not tf.can_transform('base_footprint', scan.header.frame_id, Time()):
            return False
        t = tf.lookup_transform('base_footprint', scan.header.frame_id, Time()).transform
        self.header = {'scan_frame': scan.header.frame_id,
                       'scan_offset': [round(t.translation.x, 4), round(t.translation.y, 4)],
                       'angle_min': scan.angle_min, 'angle_increment': scan.angle_increment,
                       'ranges': len(scan.ranges), 'unit': 'cm, 0 = no return'}
        self.log.write(json.dumps({'header': self.header}) + '\n')
        return True

    def write_scans(self, flush=False):
        """Log each queued scan with the pose at its stamp; drop (and count) late ones."""
        tf, now = self.navigator.tf, self.get_clock().now()
        while self.scans:
            scan = self.scans[0]
            when = Time.from_msg(scan.header.stamp)
            if self.header is None and not self.write_header(scan):
                return
            if tf.can_transform('map', 'base_footprint', when):
                t = tf.lookup_transform('map', 'base_footprint', when).transform
                pose = [round(t.translation.x, 4), round(t.translation.y, 4),
                        round(yaw_of(t.rotation), 4)]
                cm = [round(r * 100) if scan.range_min <= r <= scan.range_max else 0
                      for r in scan.ranges]
                self.log.write(json.dumps({'t': round(when.nanoseconds * 1e-9, 3),
                                           'pose': pose, 'cm': cm}) + '\n')
                self.logged += 1
            elif flush or now - when > Duration(seconds=SCAN_WAIT_S):
                self.dropped += 1
            else:
                return
            self.scans.popleft()

    def go(self, run, i, phase, name=None):
        x, y, yaw = run.pose(i) if run else (0.0, 0.0, 0.0)
        result = self.navigator.go(name or f'{run.name}[{i}]', x, y, yaw)
        entry = {'run': run and run.name, 'phase': phase, 'waypoint': i, **result.to_dict(),
                 'pl1_w': package_power_limit_w()}
        print(f'{phase:9} {result.name:16} {result.outcome:13} {result.reason} '
              f'[{result.sim_time_s:.1f} s sim, {result.wall_time_s:.1f} s wall]', flush=True)
        return entry

    def drive(self, run, start, phase, entries):
        """Get to waypoint start, then step along; return (last one reached, why it stopped)."""
        entries.append(self.go(run, start, phase))
        if entries[-1]['outcome'] != REACHED:
            return start - 1, f"waypoint {start} not reached: {entries[-1]['reason']}"
        for i in range(start + 1, len(run.waypoints)):
            here, goal = self.navigator.robot_pose(), run.pose(i)
            direct, planned = math.dist(here[:2], goal[:2]), self.navigator.plan_length(goal)
            if planned is None or is_detour(planned, direct):
                why = ('the planner finds no path' if planned is None else
                       f'the planner goes round: {planned:.1f} m for {direct:.1f} m')
                entries.append({'run': run.name, 'phase': phase, 'waypoint': i,
                                'outcome': 'blocked', 'reason': why, 'direct_m': round(direct, 3),
                                'planned_length_m': planned and round(planned, 3)})
                print(f'{phase:9} {run.name}[{i}]  blocked       {why}', flush=True)
                return i - 1, f'blocked before waypoint {i}: {why}'
            entries.append(self.go(run, i, phase))
            if entries[-1]['outcome'] != REACHED:
                return i - 1, f"waypoint {i} not reached: {entries[-1]['reason']}"
        return len(run.waypoints) - 1, None


def survey_runs(node, runs, entries):
    """Drive every run, then try each unfinished one again from its far end."""
    summary = []
    for run in runs:
        reached, why = node.drive(run, 0, 'forward', entries)
        summary.append({'run': run.name, 'rack': run.rack, 'waypoints': len(run.waypoints),
                        'forward': {'reached': reached, 'stopped': why}, 'recovery': []})
    for run, s in zip(runs, summary):
        last = len(run.waypoints) - 1
        if s['forward']['reached'] == last:
            continue
        for j in range(s['forward']['reached'] + 1, last):   # at least one step left after j
            reached, why = node.drive(run, j, 'recovery', entries)
            s['recovery'].append({'from': j, 'reached': reached, 'stopped': why})
            if reached >= j:
                break
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('--out', required=True, help='JSON file to write')
    parser.add_argument('--log', required=True, help='JSONL file for the scans and poses')
    parser.add_argument('--layout', default=None, help='warehouse layout YAML '
                        '(default: nightcount_sim config/warehouse_layout.yaml)')
    parser.add_argument('--runs', nargs='+', help='drive only these runs, e.g. aisle2_east')
    parser.add_argument('--no-dock', action='store_true', help='do not drive back to the dock')
    args = parser.parse_args(argv)
    if args.layout is None:
        from ament_index_python.packages import get_package_share_directory
        args.layout = os.path.join(get_package_share_directory('nightcount_sim'), 'config',
                                   'warehouse_layout.yaml')
    with open(args.layout) as f:
        runs = plan(yaml.safe_load(f))
    if args.runs:
        unknown = set(args.runs) - {r.name for r in runs}
        if unknown:
            parser.error(f'unknown runs: {sorted(unknown)}')
        runs = [r for r in runs if r.name in args.runs]
    root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
    revision = git_revision(root)
    rclpy.init()
    node = Survey(args.log)
    entries, summary, error, start_sim, doing = [], [], None, None, 'startup'
    started, start_wall = datetime.datetime.now().astimezone(), time.monotonic()
    try:
        node.navigator.wait_for_servers()
        start_sim, doing = node.navigator.sim_now(), 'the runs'
        summary = survey_runs(node, runs, entries)
        if not args.no_dock:
            doing = 'the way back to the dock'
            entries.append(node.go(None, None, 'dock', name='dock'))
    except BaseException as exc:   # an interrupted survey still writes what it did, and why
        error = f'{type(exc).__name__} during {doing}: {exc}'
        raise
    finally:
        node.write_scans(flush=True)
        node.log.close()
        sim_s = 0.0 if start_sim is None else (
            node.navigator.sim_now() - start_sim).nanoseconds * 1e-9
        wall_s = time.monotonic() - start_wall
        report = {
            'git': revision, 'layout': os.path.relpath(os.path.abspath(args.layout), root),
            'started': started.isoformat(),
            'finished': datetime.datetime.now().astimezone().isoformat(),
            'completed': error is None, 'error': error,
            'sim_time_s': round(sim_s, 2), 'wall_time_s': round(wall_s, 2),
            'rtf': round(sim_s / wall_s, 3) if wall_s > 0 else None,
            'scan_log': os.path.relpath(os.path.abspath(args.log), root),
            'scans_logged': node.logged, 'scans_dropped': node.dropped,
            'lost_goal_responses': node.navigator.lost_goal_responses,
            'runs': summary, 'goals': entries}
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, 'w') as f:
            json.dump(report, f, indent=1)
        print(f'survey: {len(entries)} goals, {node.logged} scans logged, '
              f'{node.dropped} dropped; ' + ('completed' if error is None else error), flush=True)
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())
