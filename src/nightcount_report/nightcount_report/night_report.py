"""
Write the morning report of one night.

    ros2 run nightcount_report night_report NIGHT_DIR --erp generated/scenarios/s101/erp.db \
        [--findings NIGHT_DIR/findings.json] [--crops DIR] [--out NIGHT_DIR/report.html]

NIGHT_DIR is what the night recorded (survey.json, coverage.json, sightings.jsonl[.gz]);
findings.json is what `ros2 run nightcount_reconcile reconcile` wrote for it. The photos are the
detector's crops, by default NIGHT_DIR/perception/crops; without them the report says so.
"""
import argparse
import os

from nightcount_report import data, render, warehouse_map


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0].strip())
    p.add_argument('night_dir')
    p.add_argument('--erp', required=True)
    p.add_argument('--findings', help='default: NIGHT_DIR/findings.json')
    p.add_argument('--crops', help='default: NIGHT_DIR/perception/crops')
    p.add_argument('--out', help='default: NIGHT_DIR/report.html')
    a = p.parse_args(argv)
    findings = a.findings or os.path.join(a.night_dir, 'findings.json')
    crops = a.crops or os.path.join(a.night_dir, 'perception', 'crops')
    out = a.out or os.path.join(a.night_dir, 'report.html')
    report = data.night(a.night_dir, findings, a.erp)
    page = render.html(report, warehouse_map.draw(report['status'], report['rows']),
                       crops if os.path.isdir(crops) else None)
    with open(out, 'w') as f:
        f.write(page)
    s = report['summary']
    print(f"{out}: coverage {s['coverage']}, {s['findings']} findings "
          f"({s['low_confidence']} low confidence), {len(report['not_surveyed'])} locations "
          'not surveyed')


if __name__ == '__main__':
    main()
