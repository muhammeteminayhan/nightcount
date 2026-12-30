#!/usr/bin/env python3
"""Show whether the machine throttles a sustained CPU load.

Runs N busy-loop processes for D seconds and prints, every 3 s, the mean frequency of the
N fastest cores, the package temperature and the package power limit (PL1) of the
intel-rapl-mmio interface, which this laptop's thermal management lowers under load:
    python3 scripts/power_limit_probe.py 8 90

Uses N cores at 100 % for D seconds: do not run it next to a measurement.
"""
import glob
import multiprocessing as mp
import sys
import time

PL1 = '/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw'


def burn(stop):
    while time.time() < stop:
        pass


def temp():
    for z in glob.glob('/sys/class/thermal/thermal_zone*'):
        if open(z + '/type').read().strip() == 'x86_pkg_temp':
            return int(open(z + '/temp').read()) / 1000
    return float('nan')


def pl1_watts():
    try:
        return f'{int(open(PL1).read()) / 1e6:.0f} W'
    except OSError:
        return 'not readable'


def main():
    n, dur = int(sys.argv[1]), float(sys.argv[2])
    stop = time.time() + dur
    ps = [mp.Process(target=burn, args=(stop,)) for _ in range(n)]
    t0 = time.time()
    for p in ps:
        p.start()
    while time.time() < stop:
        time.sleep(3)
        f = sorted(int(open(p).read()) / 1e6 for p in
                   glob.glob('/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq'))
        print(f'+{time.time() - t0:5.1f}s  top-{n} mean {sum(f[-n:]) / n:.2f} GHz  '
              f'max {f[-1]:.2f}  pkg {temp():.0f} C  MMIO PL1 {pl1_watts()}', flush=True)
    for p in ps:
        p.join()


if __name__ == '__main__':
    main()
