"""
Drive a route of waypoints with Nav2, lap after lap, and write every outcome to JSON.

    ros2 run nightcount_mission tour --route ROUTE.yaml --laps 3 --out results/x.json

Each goal ends with a GoalResult (navigator.py); a failed goal is recorded and the tour
goes on to the next waypoint. For evaluation the robot's belief (TF map -> base_footprint)
is compared with the simulator's ground truth (/ground_truth/odom) at every goal and once
per sim second while driving. Ground truth is never fed back into navigation.
"""
import argparse
from collections import deque
import datetime
import json
import math
import os
import statistics
import subprocess
import sys
import time

from nav_msgs.msg import Odometry
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
import yaml

from nightcount_mission.navigator import Navigator, yaw_of
from nightcount_mission.outcome import angle_difference, OUTCOMES, REACHED

PL1 = '/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw'
TRUTH_MATCH_S = 0.05  # largest stamp gap between a belief and the truth it is compared with


def nearest_by_stamp(messages, stamp_ns):
    """Return the message whose header stamp is nearest to stamp_ns, and the gap [s]."""
    def gap(msg):
        return abs(Time.from_msg(msg.header.stamp).nanoseconds - stamp_ns)
    best = min(messages, key=gap)
    return best, gap(best) * 1e-9


def package_power_limit_w():
    try:
        with open(PL1) as f:
            return int(f.read()) / 1e6
    except OSError:
        return None


class Tour(Node):

    def __init__(self):
        super().__init__('tour', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.navigator = Navigator(self)
        self.truths, self.scan = deque(maxlen=90), None  # 3 s of truth at 30 Hz
        self.create_subscription(Odometry, '/ground_truth/odom', self.on_truth, 10)
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
        self.samples = []  # localization error while driving: (position [m], yaw [rad])
        self.create_timer(1.0, self.sample)

    def on_truth(self, msg):
        self.truths.append(msg)

    def on_scan(self, msg):
        self.scan = msg

    def scan_returns(self):
        """Return (beams with a return, beams) of the last scan: structure the LiDAR sees."""
        if self.scan is None:
            return None
        lo, hi = self.scan.range_min, self.scan.range_max
        return (sum(lo <= r <= hi for r in self.scan.ranges), len(self.scan.ranges))

    def localization_error(self):
        """
        Return (truth [x, y, yaw], position error, yaw error) for the newest belief.

        The belief is TF map -> base_footprint at its newest stamp, the truth the
        /ground_truth/odom message nearest to it. Looking up TF at the truth's stamp instead
        fails whenever the odometry filter's newest transform is a few ms older.
        """
        tf = self.navigator.tf
        if not self.truths or not tf.can_transform('map', 'base_footprint', Time()):
            return None
        stamped = tf.lookup_transform('map', 'base_footprint', Time())
        msg, gap = nearest_by_stamp(self.truths, Time.from_msg(stamped.header.stamp).nanoseconds)
        if gap > TRUTH_MATCH_S:
            return None
        t = stamped.transform
        p = msg.pose.pose
        truth = [p.position.x, p.position.y, yaw_of(p.orientation)]
        return (truth, math.hypot(t.translation.x - truth[0], t.translation.y - truth[1]),
                abs(angle_difference(yaw_of(t.rotation), truth[2])))

    def sample(self):
        error = self.localization_error()
        if error is not None:
            self.samples.append(error[1:])

    def run_goal(self, lap, wp, budget):
        """Drive to one waypoint; return its JSON entry, with localization error and PL1."""
        result = self.navigator.go(wp['name'], wp['x'], wp['y'], wp['yaw'], budget)
        entry = {'lap': lap, **result.to_dict(), 'pl1_w': package_power_limit_w()}
        error = self.localization_error()
        if error is not None:
            entry['truth_pose'] = [round(v, 4) for v in error[0]]
            entry['localization_error_m'] = round(error[1], 4)
            entry['localization_yaw_error_rad'] = round(error[2], 4)
        returns = self.scan_returns()
        if returns is not None:
            entry['scan_returns'], entry['scan_beams'] = returns
        print(f"lap {lap} {wp['name']}: {result.outcome:13} {result.reason} "
              f"[{result.sim_time_s:.1f} s sim, {result.wall_time_s:.1f} s wall, "
              f"loc err {entry.get('localization_error_m')} m]", flush=True)
        return entry


def git_revision(root):
    """Return the checkout's commit, and whether tracked files differ from it."""
    def git(*args):
        return subprocess.run(['git', '-C', root, *args], capture_output=True, text=True)
    head = git('rev-parse', 'HEAD')
    if head.returncode != 0:
        return None
    return {'commit': head.stdout.strip(),
            'tracked_changes': git('diff', '--quiet', 'HEAD', '--').returncode != 0}


def summarize(results, laps, waypoints, samples):
    counts = {o: sum(r['outcome'] == o for r in results) for o in OUTCOMES}
    clean_laps = []
    for lap in range(1, laps + 1):
        outcomes = [r['outcome'] for r in results if r['lap'] == lap]
        if len(outcomes) == waypoints and all(o == REACHED for o in outcomes):
            clean_laps.append(lap)
    positions = [s[0] for s in samples]
    return {
        'goals': len(results), 'outcomes': counts, 'laps': laps,
        'laps_without_failure': clean_laps,
        'localization_error_while_driving': {
            'samples': len(samples),
            'mean_m': round(statistics.fmean(positions), 4) if positions else None,
            'max_m': round(max(positions), 4) if positions else None,
            'max_yaw_rad': round(max(s[1] for s in samples), 4) if samples else None,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('--route', required=True, help='YAML file with a waypoints list')
    parser.add_argument('--laps', type=int, default=1)
    parser.add_argument('--out', required=True, help='JSON file to write')
    parser.add_argument('--budget', type=float, default=None,
                        help='sim seconds per goal (default: 120 s + path length / 0.1 m/s)')
    args = parser.parse_args(argv)
    root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
    with open(args.route) as f:
        route = yaml.safe_load(f)
    waypoints = route['waypoints']

    revision = git_revision(root)  # at the start: what the run ran, not what came after
    rclpy.init()
    tour = Tour()
    results, error, start_sim, doing = [], None, None, 'startup'
    started, start_wall = datetime.datetime.now().astimezone(), time.monotonic()
    try:
        tour.navigator.wait_for_servers()
        start_sim = tour.navigator.sim_now()
        for lap in range(1, args.laps + 1):
            for wp in waypoints:
                doing = f"lap {lap} {wp['name']}"
                results.append(tour.run_goal(lap, wp, args.budget))
    except BaseException as exc:  # an interrupted run still writes what it did, and why
        error = f'{type(exc).__name__} during {doing}: {exc}'
        raise
    finally:
        sim_s = (0.0 if start_sim is None
                 else (tour.navigator.sim_now() - start_sim).nanoseconds * 1e-9)
        wall_s = time.monotonic() - start_wall
        report = {
            'route': os.path.relpath(os.path.abspath(args.route), root),
            'git': revision, 'started': started.isoformat(),
            'finished': datetime.datetime.now().astimezone().isoformat(),
            'completed': error is None, 'error': error,
            'sim_time_s': round(sim_s, 2), 'wall_time_s': round(wall_s, 2),
            'rtf': round(sim_s / wall_s, 3) if wall_s > 0 else None,
            'summary': summarize(results, args.laps, len(waypoints), tour.samples),
            'results': results,
        }
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, 'w') as f:
            json.dump(report, f, indent=2)
        print(json.dumps(report['summary'], indent=2))
        tour.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())
