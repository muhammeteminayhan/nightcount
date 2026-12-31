"""
Why slot 2 of C02-02 and C02-03 was never in view in s105 (it was in s101).

    python3 results/phase5/s105-20261231-112332/c02_not_in_view.py

For both passes along aisle 2 past rack C bay 02 (x 4.8 to 6.4 m), the robot's lateral position
in s105 and s101, and where each night's occluders stand (truth.db's occluders: world geometry,
not the answer key). Slot 2 of bay 02 is at x 5.6 m, on rack C's face at y -1.3 m.
"""
import gzip
import json
import sqlite3

for scenario, night in (('s105', 's105-20261231-112332'), ('s101', 's101-20261231-093133')):
    db = sqlite3.connect(f'generated/scenarios/{scenario}/truth.db')
    occluders = list(db.execute('SELECT occluder_id, hides_address, hides_slot, x, y, size_x, '
                                'size_y FROM occluders'))
    print(f'{scenario} occluders (id, hides, slot, x, y, size x, size y): {occluders}')
    rows = []
    with gzip.open(f'results/phase5/{night}/scans.jsonl.gz', 'rt') as f:
        for line in f:
            r = json.loads(line)
            if 'pose' in r and 4.8 < r['pose'][0] < 6.4 and abs(r['pose'][1]) < 1.0:
                rows.append(r['pose'])
    for name, keep in (('eastward', lambda yaw: abs(yaw) < 0.6),
                       ('westward', lambda yaw: abs(abs(yaw) - 3.14) < 0.6)):
        ys = [y for x, y, yaw in rows if keep(yaw)]
        print(f'  {name}: {len(ys)} scans, robot y from {min(ys):.2f} to {max(ys):.2f} m')
with open('results/phase5/s105-20261231-112332/coverage.json') as f:
    locations = json.load(f)['locations']
for address in ('C02-01', 'C02-02', 'C02-03'):
    s = locations[address]['slots']['2']
    print(f"s105 {address} slot 2: covered {s['covered']}, seen {s['seen']}, blocked "
          f"{s['blocked']}, unchecked {s['unchecked']}, reason {s['reason']}")
